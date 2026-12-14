"""No face embeddings. Geometry is used only to route, stabilize and reject images."""

from collections import deque
from dataclasses import dataclass

import cv2
import numpy as np

from .assets import verified
from .media import frames

# Eye, nose and lip centers of the mean face used by Auto-AVSR, in its 256px reference.
REF = np.array(
    [[102.074, 94.272], [156.361, 93.578], [129.004, 135.903], [129.313, 157.823]]
)
REF -= REF.mean(0)
norm = np.linalg.norm


@dataclass
class Face:
    xy: np.ndarray
    box: np.ndarray
    gap: float
    width: float
    yaw: float

    def public(self):
        return dict(box=self.box.round(6).tolist(), width=round(self.width, 1))


class Detector:
    def __init__(self):
        import mediapipe as mp

        self.mp = mp
        opts = mp.tasks.vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(
                model_asset_buffer=verified("face.task").read_bytes()
            ),
            num_faces=6,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
        )
        self.model = mp.tasks.vision.FaceLandmarker.create_from_options(opts)

    def close(self):
        self.model.close()

    def find(self, img):
        h, w = img.shape[:2]
        scale = min(1, 960 / max(h, w))
        if scale < 1:
            img = cv2.resize(
                img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
            )
        data = self.mp.Image(
            image_format=self.mp.ImageFormat.SRGB,
            data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB),
        )
        found = []
        for mesh in self.model.detect(data).face_landmarks:
            p = np.array([(v.x, v.y) for v in mesh])
            lo, hi = np.clip([p.min(0), p.max(0)], 0, 1)
            p *= [w, h]
            l, r = p[[33, 133]].mean(0), p[[362, 263]].mean(0)
            axis = r - l
            dist = norm(axis)
            if dist < 5:
                continue
            nose = p[1]
            mouth = p[[61, 291, 13, 14]].mean(0)
            width = norm(p[61] - p[291])
            gap = norm(p[13] - p[14]) / dist
            yaw = abs(np.dot(nose - (l + r) / 2, axis)) / dist**2
            found.append(
                Face(np.array([l, r, nose, mouth]), np.r_[lo, hi - lo], gap, width, yaw)
            )
        return sorted(found, key=lambda x: x.box[0])


def locate(path, index, detector):
    _, frame = next(frames(path, index, index + 1))
    return [x.public() for x in detector.find(frame)]


def match(box, faces):
    if not faces:
        return None
    box = np.asarray(box)

    def cost(face):
        b = face.box
        center = ((box[:2] - b[:2]) + 0.5 * (box[2:] - b[2:])) / np.maximum(
            0.01, box[2:]
        )
        return norm(center) + 0.45 * norm(
            np.log(np.maximum(b[2:], 0.001) / np.maximum(box[2:], 0.001))
        )

    ordered = sorted(faces, key=cost)
    if cost(ordered[0]) > 0.62 or (
        len(ordered) > 1 and cost(ordered[1]) - cost(ordered[0]) < 0.12
    ):
        return None
    return ordered[0]


def crop(gray, face, window):
    # Similarity, with a smoothed shape but immediate translation to follow head motion.
    shape = np.mean([f.xy - f.xy.mean(0) for f in window], axis=0)
    denom = (shape**2).sum()
    a = (shape * REF).sum() / denom
    b = (shape[:, 0] * REF[:, 1] - shape[:, 1] * REF[:, 0]).sum() / denom
    mat = np.array([[a, -b], [b, a]])
    center = face.xy.mean(0) + shape[-1]
    M = np.column_stack([mat, 43.5 - mat @ center])
    patch = cv2.warpAffine(gray, M, (88, 88), flags=cv2.INTER_LINEAR)
    inv = cv2.invertAffineTransform(M)
    corners = cv2.transform(np.array([[[0.0, 0.0], [87, 0], [87, 87], [0, 87]]]), inv)[
        0
    ]
    coords = corners / np.array(gray.shape[::-1])
    return patch, coords


@dataclass
class Sample:
    idx: int
    patch: object = None
    coords: object = None
    width: float = 0
    gap: float = 0
    yaw: float = 0
    contrast: float = 0
    sharp: float = 0


def tracked(path, start, stop, target, detector, tick):
    window = deque()
    previous = deque(maxlen=6)
    lost = 0

    def take():
        idx, gray, f = window.popleft()
        if f is None:
            previous.clear()
            return Sample(idx)
        look = []
        for _, _, other in window:
            if other is None:
                break
            look.append(other)
        k = min(len(previous), len(look))
        group = (list(previous)[-k:] if k else []) + [f] + look[:k]
        previous.append(f)
        patch, coords = crop(gray, f, group)
        inner = patch[24:64, 14:74]
        return Sample(
            idx,
            patch,
            coords,
            f.width,
            f.gap,
            f.yaw,
            float(inner.std()),
            float(cv2.Laplacian(inner, cv2.CV_32F).var()),
        )

    for idx, bgr in frames(path, start, stop):
        tick(idx)
        f = match(target, detector.find(bgr)) if lost < 15 else None
        if f is not None:
            target = f.box
            lost = 0
        else:
            lost += 1
        window.append((idx, cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if f else None, f))
        if len(window) > 6:
            yield take()
    while window:
        yield take()
