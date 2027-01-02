"""Recover original FUTURE bytes; fixed decoder, no model or quality metric."""
import hashlib
import io
import json
from pathlib import Path
import platform
import resource
import signal
import time
import numpy as np
import PIL
from PIL import Image

BASE = Path("/home/qian-qi/ndu-future-source-recovery-288d085a-20270102-v1")
OUT = BASE / "decode_v1"
PLAN_SHA = "c45df9d36da4f1d74442be9c9c57182cbba92578bc0c1cb220651a261eae82f8"
FETCH_SHA = "531212471010dd1a17556899128955d1e72dcb3a4b7d3760ea3c8d791d127c04"
START = time.monotonic()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pin(path, size, digest):
    raw = path.read_bytes()
    assert len(raw) == size and sha(raw) == digest
    return raw


def stop(signum, frame):
    raise TimeoutError("predeclared 60 second decoder deadline")


def main():
    pr = read_pin(BASE / "index/MEMBER_PLAN.json", 57516, PLAN_SHA)
    fr = read_pin(BASE / "fetch_v1/FETCH_RESULT.json", 106991, FETCH_SHA)
    plan, fetch = json.loads(pr), json.loads(fr)
    assert fetch["status"] == "PASSED" and fetch["passed_members"] == 136
    assert fetch["source_plan_sha256"] == PLAN_SHA and fetch["http_attempts"] == 136
    assert fetch["model_calls"] == fetch["pixels_decoded"] == 0
    assert len(fetch["rows"]) == len(plan["members"]) == 136
    rows = {r["index"]: r for r in fetch["rows"]}
    assert set(rows) == set(range(136))
    for i, m in enumerate(plan["members"]):
        assert rows[i]["status"] == "PASSED" and rows[i]["name"] == m["name"]
        assert rows[i]["jpeg_bytes"] == m["uncompressed_bytes"]
    OUT.mkdir(exist_ok=False)
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(60)
    frames, files = [], {}
    result = {
        "schema": "hepta.future-original-decode.v1", "status": "FAILED",
        "plan_sha256": PLAN_SHA, "fetch_result_sha256": FETCH_SHA,
        "operation": "JPEG decode; RGB; Pillow BILINEAR 32x32; numpy uint8 C order",
        "original_producer_blob": "cee65e47c4cf2d186ed71889cd00e28952cb26cc",
        "splits": plan["splits"], "frames": frames, "files": files,
        "environment": {"python": platform.python_version(), "pillow": PIL.__version__,
                        "numpy": np.__version__, "libjpeg": Image.core.jpeglib_version},
        "model_calls": 0, "training": False, "quality_metrics_computed": False,
        "network_requests": 0, "original_bytes_accepted": False,
    }
    try:
        for split in ("train", "validation", "test"):
            buffer = bytearray()
            for ci, capture in enumerate(plan["splits"][split]):
                for frame in range(4, 8):
                    indices = [i for i, m in enumerate(plan["members"])
                               if (m["split"], m["capture_index"], m["capture"], m["frame"])
                               == (split, ci, capture, frame)]
                    assert len(indices) == 1
                    i = indices[0]
                    row = rows[i]
                    raw = read_pin(BASE / "fetch_v1/jpeg" / f"{i:03d}.jpg",
                                   row["jpeg_bytes"], row["jpeg_sha256"])
                    with Image.open(io.BytesIO(raw)) as image:
                        assert image.format == "JPEG" and max(image.size) <= 8192
                        assert image.width * image.height <= 8388608
                        image.load()
                        dims = list(image.size)
                        array = np.array(image.convert("RGB").resize(
                            (32, 32), Image.Resampling.BILINEAR), dtype=np.uint8)
                    assert array.shape == (32, 32, 3) and array.flags.c_contiguous
                    rgb = array.tobytes(order="C")
                    assert len(rgb) == 3072
                    buffer.extend(rgb)
                    frames.append({"index": i, "split": split, "capture_index": ci,
                                   "capture": capture, "frame": frame,
                                   "source_jpeg_sha256": row["jpeg_sha256"],
                                   "source_jpeg_bytes": len(raw), "original_size": dims,
                                   "rgb32_sha256": sha(rgb)})
            output = bytes(buffer)
            n, h = plan["original_future_pins"][split]
            name = split + ".FUTURE.u8"
            with (OUT / name).open("xb") as f:
                f.write(output)
            assert (OUT / name).read_bytes() == output
            files[split] = {"name": name, "bytes": len(output), "sha256": sha(output),
                            "expected_bytes": n, "expected_sha256": h,
                            "matches_original": len(output) == n and sha(output) == h}
        assert len(frames) == 136
        assert all(x["matches_original"] for x in files.values()), "original FUTURE bytes differ"
        assert read_pin(BASE / "index/MEMBER_PLAN.json", 57516, PLAN_SHA) == pr
        assert read_pin(BASE / "fetch_v1/FETCH_RESULT.json", 106991, FETCH_SHA) == fr
        result.update(status="PASSED", original_bytes_accepted=True)
    except BaseException as exc:
        result.update(error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        signal.alarm(0)
        result.update(images_decoded=len(frames), images_resized=len(frames),
                      source_image_pixels=sum(x["original_size"][0] * x["original_size"][1]
                                              for x in frames),
                      seconds=time.monotonic() - START,
                      max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        with (OUT / "DECODE_RESULT.json").open("x") as f:
            json.dump(result, f, sort_keys=True, indent=2)
            f.write("\n")
        print(json.dumps({k:v for k,v in result.items() if k not in ("frames", "splits")},
                         sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
