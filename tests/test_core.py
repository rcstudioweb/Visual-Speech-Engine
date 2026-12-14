import subprocess
import time

import cv2
import numpy as np
import pytest
from imageio_ffmpeg import get_ffmpeg_exe

from bench.evaluate import distance, metrics, norm
from engine.decode import Network, disagreement, greedy, policy
from engine.media import normalize
from engine.pipeline import chunks, segment
from engine.vision import Face, Sample, crop, match


def test_decoder_repeats():
    tokens = ["<blank>", "b", "<space>", "a", "<eos>"]
    arr = np.eye(5)[[0, 1, 1, 0, 1, 2, 3, 3, 4]]
    assert greedy(arr, tokens) == "bb a"
    assert disagreement("uma certa frase", ["uma outra frase"]) == [1]


def test_errors():
    assert distance("livro", "liro") == 1
    assert norm("ÁGUA! Não…") == "água não"
    rows = [dict(reference="um dois", text="dois"), dict(reference="um", text="")]
    result = metrics(rows, "text")
    assert result["WER"] == 0.66667 and result["abstain"] == 1


def test_policy(monkeypatch):
    monkeypatch.setattr("engine.decode.installed", lambda: {"full": False})
    assert policy("en", "max")[0] == "int8"
    assert policy("pt", "max")[0] == "pt"
    with pytest.raises(ValueError):
        policy("es", "auto")


def test_reject_context_shape():
    with pytest.raises(ValueError):
        Network.predict(None, np.zeros((25, 360, 480), np.uint8), 3)
    with pytest.raises(ValueError):
        Network.predict(None, np.zeros((25, 88, 88, 3), np.uint8), 3)


def face(box=(0.2, 0.2, 0.32, 0.4)):
    return Face(
        np.array([[102.0, 94.0], [156.0, 94.0], [129.0, 136.0], [129.0, 158.0]]),
        np.array(box),
        0.2,
        45.0,
        0.03,
    )


def test_ignore_outside_with_fixed_track():
    a = np.random.default_rng(89).integers(0, 256, (300, 300), np.uint8)
    f = face()
    x, _ = crop(a, f, [f])
    b = 255 - a
    b[108:210, 78:180] = a[108:210, 78:180]
    cv2.putText(b, "LEGENDAS", (10, 280), cv2.FONT_HERSHEY_PLAIN, 2, 255, 3)
    y, _ = crop(b, f, [f])
    assert np.array_equal(x, y) and not np.array_equal(a, b)
    b[145:170, 100:155] = 0
    assert not np.array_equal(x, crop(b, f, [f])[0])


def test_routing():
    a = face()
    b = face((0.7, 0.2, 0.28, 0.4))
    assert match(a.box, [b, a]) is a
    assert match(a.box, [b]) is None
    assert match(a.box, [a, face()]) is None


def test_blank_abstention():
    s = segment([Sample(i) for i in range(100)], None, "pt", "balanced", False)
    assert s["status"] == "unreadable" and s["text"] == ""
    still = [
        Sample(
            i,
            np.full((88, 88), 127, np.uint8),
            np.ones((4, 2)) * 0.5,
            50,
            0.1,
            0.12,
            28,
            100,
        )
        for i in range(90)
    ]
    assert segment(still, None, "en", "auto", False)["text"] == ""


def test_stream_partition():
    data = (
        Sample(i, True if i % 530 < 500 else None, gap=0.1 + 0.09 * (i % 2))
        for i in range(65000)
    )
    end = 0
    for section in chunks(data):
        assert len(section) <= 250 and section[0].idx == end
        end = section[-1].idx + 1
    assert end == 65000


def test_bad_container(tmp_path):
    f = tmp_path / "bad.mp4"
    f.write_bytes(b"not a video")
    with pytest.raises(ValueError):
        normalize(f, tmp_path / "normalized.mp4")


def test_local_api(tmp_path):
    from fastapi.testclient import TestClient as Client

    import server

    def poll(client, path):
        for _ in range(240):
            j = client.get(path).json()
            if j["state"] in ("ready", "error"):
                return j
            time.sleep(0.1)
        raise TimeoutError(path)

    with Client(server.app, base_url=f"http://127.0.0.1:{server.PORT}") as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/setup").status_code == 403
        client.headers.update({"X-VSE": "local"})
        assert (
            client.get(
                "/api/setup", headers={"Origin": "https://example.org"}
            ).status_code
            == 403
        )
        assert (
            client.get("/api/setup", headers={"Host": "example.org"}).status_code == 403
        )
        assert client.get("/api/setup").status_code == 200
        key = client.post("/api/import", content=b"broken").json()["id"]
        path = "/api/job/" + key
        assert poll(client, path)["state"] == "error"
        assert client.delete(path).status_code == 200
        video = tmp_path / "black.mp4"
        subprocess.run(
            [
                get_ffmpeg_exe(),
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=black:s=128x128:r=25:d=1",
                "-c:v",
                "libx264",
                str(video),
            ],
            check=True,
        )
        key = client.post("/api/import", content=video.read_bytes()).json()["id"]
        path = "/api/job/" + key
        info = poll(client, path)
        assert info["state"] == "ready" and not info["faces"]
        assert not (server.jobs[key].dir / "input.bin").exists()
        assert (
            client.get("/silent/" + key, headers={"Range": "bytes=0-7"}).status_code
            == 206
        )
        opts = dict(
            start=0, end=1, language="pt", profile="auto", target=[0.2, 0.2, 0.4, 0.4]
        )
        assert client.post(path, json={**opts, "end": 0.1}).status_code == 422
        assert client.post(path, json=opts).status_code == 200
        r = poll(client, path)
        assert r["results"][0]["status"] == "unreadable"
        assert client.delete(path).status_code == 200
        assert client.get(path).status_code == 404
        assert not (server.base / key).exists()
