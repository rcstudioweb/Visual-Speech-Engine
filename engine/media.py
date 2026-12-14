"""The import boundary. Only the normalized silent video goes on to computer vision."""

import re
import shutil
import subprocess
from pathlib import Path

import cv2
from imageio_ffmpeg import get_ffmpeg_exe

FPS = 25
cv2.setNumThreads(1)


def normalize(source, dest, update=lambda *a: None):
    # Local containers only. No playlists, attached covers, external references or subtitle filters.
    common = [
        get_ffmpeg_exe(),
        "-hide_banner",
        "-nostdin",
        "-y",
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        "mov,matroska,webm,avi,mpegts,mpeg,flv,asf,gif",
        "-threads",
        "3",
        "-an",
        "-sn",
        "-dn",
        "-i",
        str(source),
    ]
    vf = (
        "setpts=PTS-STARTPTS,fps=25,"
        "scale=w='min(1920,iw)':h='min(1920,ih)':force_original_aspect_ratio=decrease:"
        "force_divisible_by=2:flags=lanczos,setsar=1"
    )
    args = common + [
        "-map",
        "0:V:0",
        "-an",
        "-sn",
        "-dn",
        "-map_metadata",
        "-1",
        "-map_metadata:s:v",
        "-1",
        "-map_chapters",
        "-1",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "12",
        "-preset",
        "veryfast",
        "-threads",
        "3",
        "-g",
        "50",
        "-movflags",
        "+faststart",
        "-progress",
        "pipe:2",
        "-nostats",
        str(dest),
    ]
    duration, source_fps = None, None
    with subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    ) as proc:
        try:
            for line in proc.stderr:
                match = re.match(r"\s*Duration: (\d+):(\d+):([\d.]+)", line)
                if match and not duration:
                    h, m, s = map(float, match.groups())
                    duration = h * 3600 + m * 60 + s
                if "Stream #" in line and "Video:" in line and not source_fps:
                    match = re.search(r"(\d+[.]?\d*) fps", line)
                    if match:
                        source_fps = float(match.group(1))
                if line.startswith("out_time_us="):
                    t = line.strip().split("=")[1]
                    update(
                        "Preparando cópia sem áudio",
                        min(0.995, max(0, int(t) / 1e6 / duration))
                        if duration and t.isdigit()
                        else None,
                    )
                    if shutil.disk_usage(Path(dest).parent).free < 256 * 1024**2:
                        raise ValueError(
                            "Pouco espaço livre. Libere espaço e tente novamente."
                        )
            if proc.wait() != 0:
                raise ValueError(
                    "Não consegui abrir esse vídeo. Tente um MP4, MOV, WebM, MKV ou AVI válido."
                )
        except BaseException:
            if proc.poll() is None:
                proc.kill()
            raise
    cap = cv2.VideoCapture(str(dest))
    try:
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width, height = (
            int(cap.get(k))
            for k in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT)
        )
        if frames < 10 or not cap.read()[0]:
            raise ValueError("Sem vídeo legível de pelo menos 0,4 s.")
        return dict(
            frames=frames,
            duration=frames / FPS,
            width=width,
            height=height,
            fps=FPS,
            source_fps=source_fps,
        )
    finally:
        cap.release()


def frames(path, first, last):
    cap = cv2.VideoCapture(str(path))
    try:
        if first:
            cap.set(cv2.CAP_PROP_POS_FRAMES, first)
        for i in range(first, last):
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f"Falha na decodificação no quadro {i}.")
            yield i, frame
    finally:
        cap.release()
