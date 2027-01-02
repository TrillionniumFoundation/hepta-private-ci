"""Recover only ZIP metadata for the exact original DAVIS future-frame source."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import signal
import struct
import time
import urllib.request

URL = "https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip"
ETAG = '"74b4f757-585a1da143ce4"'
SIZE = 1958016855
ROOT = Path("/home/qian-qi/ndu-future-source-recovery-288d085a-20270102-v1/index")
SPLITS = {
    "train": "bear bmx-bumps breakdance-flare bus car-turn elephant flamingo hike kite-walk lucia mallard-fly motorbike paragliding rhino rollerblade scooter-gray soccerball surf swing tennis train".split(),
    "validation": "blackswan car-roundabout cows dog kite-surf paragliding-launch soapbox".split(),
    "test": "bmx-trees car-shadow dance-twirl horsejump-high libby scooter-black".split(),
}
PINS = {
    "train": [258048, "aaf8ee682d9140ed0ca8f9789b0d4784dbb65005d79a804666a5ec3d7a691f24"],
    "validation": [86016, "21bc49498e1830d6d2c38151cd444b230e538fe9df808309e51965d0bd066b68"],
    "test": [73728, "654428065b2491d3f85fdb36b3170be2f30e9c8a6843a4ed75d5c2be0ab40f83"],
}
RECEIPTS = []
START = time.monotonic()


def save_json(name, value):
    with (ROOT / name).open("x", encoding="utf-8") as out:
        json.dump(value, out, ensure_ascii=False, sort_keys=True, indent=2)
        out.write("\n")


def stop(signum, frame):
    raise TimeoutError("predeclared 70 second index deadline")


def get_range(start, end, name):
    expected = end - start + 1
    assert 0 <= start <= end < SIZE and expected <= 16777216
    row = {"start": start, "end": end, "bytes_requested": expected, "body_bytes": 0}
    RECEIPTS.append(row)
    req = urllib.request.Request(URL, headers={
        "Range": f"bytes={start}-{end}", "If-Match": ETAG,
        "Accept-Encoding": "identity", "User-Agent": "Hepta-original-input-recovery/1",
    })
    then = time.monotonic()
    with urllib.request.urlopen(req, timeout=20) as response:
        row.update(status=response.status, etag=response.headers.get("ETag"),
                   content_range=response.headers.get("Content-Range"),
                   content_length=response.headers.get("Content-Length"),
                   final_url=response.url)
        assert response.status == 206 and response.url == URL
        assert response.headers.get("ETag") == ETAG
        assert response.headers.get("Content-Range") == f"bytes {start}-{end}/{SIZE}"
        assert response.headers.get("Content-Encoding") in (None, "identity")
        assert int(response.headers["Content-Length"]) == expected
        body = response.read(expected + 1)
        row["body_bytes"] = len(body)
        assert len(body) == expected
    row["seconds"] = time.monotonic() - then
    row["sha256"] = hashlib.sha256(body).hexdigest()
    row["file"] = name
    with (ROOT / name).open("xb") as out:
        out.write(body)
    return body


def main():
    ROOT.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(70)
    result = {"schema": "hepta.future-original-zip-index.v1", "status": "FAILED",
              "url": URL, "etag": ETAG, "object_bytes": SIZE, "http_gets_limit": 2,
              "metadata_body_bytes_limit": 65557 + 16777216, "image_member_fetches": 0,
              "pixels_decoded": 0, "model_calls": 0, "training": False}
    try:
        tail = get_range(SIZE - 65557, SIZE - 1, "ZIP_TAIL.bin")
        pos = tail.rfind(b"PK\x05\x06")
        assert pos >= 0 and pos + 22 <= len(tail)
        e = struct.unpack_from("<4s4H2LH", tail, pos)
        _, disk, central_disk, disk_n, total_n, cd_size, cd_start, comment_n = e
        assert pos + 22 + comment_n == len(tail)
        assert disk == central_disk == 0 and disk_n == total_n and 0 < total_n < 65535
        assert 0 < cd_size <= 16777216 and cd_start < 0xffffffff
        assert cd_start + cd_size == SIZE - 65557 + pos
        central = get_range(cd_start, cd_start + cd_size - 1, "CENTRAL_DIRECTORY.bin")
        wanted = {}
        for split, captures in SPLITS.items():
            for capture_index, capture in enumerate(captures):
                for frame in range(4, 8):
                    name = f"DAVIS/JPEGImages/480p/{capture}/{frame:05d}.jpg"
                    wanted[name] = (split, capture_index, capture, frame)
        assert len(wanted) == 136
        found = {}
        cursor = 0
        for _ in range(total_n):
            assert cursor + 46 <= len(central)
            z = struct.unpack_from("<4s6H3L5H2L", central, cursor)
            assert z[0] == b"PK\x01\x02"
            name_n, extra_n, note_n = z[10:13]
            end = cursor + 46 + name_n + extra_n + note_n
            assert end <= len(central)
            raw_name = central[cursor + 46:cursor + 46 + name_n]
            name = raw_name.decode("utf-8" if z[3] & 0x800 else "cp437")
            if name in wanted:
                assert name not in found and ".." not in PurePosixPath(name).parts
                assert raw_name == name.encode("ascii")
                assert z[3] & ~0x808 == 0 and z[4] in (0, 8) and z[13] == 0
                assert 0 < z[8] <= 8388608 and 0 < z[9] <= 8388608
                assert z[16] + 30 + name_n + z[8] < cd_start
                mode_type = (z[15] >> 16) & 0o170000
                assert mode_type in (0, 0o100000)
                split, ci, capture, frame = wanted[name]
                found[name] = {
                    "name": name, "split": split, "capture_index": ci, "capture": capture,
                    "frame": frame, "flags": z[3], "method": z[4], "crc32": z[7],
                    "compressed_bytes": z[8], "uncompressed_bytes": z[9],
                    "local_header_offset": z[16], "filename_bytes": name_n,
                    "local_extra_bytes_limit": 65535,
                }
            cursor = end
        assert cursor == len(central) and set(found) == set(wanted)
        members = [found[name] for name in wanted]
        compressed = sum(x["compressed_bytes"] for x in members)
        planned_transfer_cap = sum(30 + x["filename_bytes"] + 65535 + x["compressed_bytes"] for x in members)
        assert planned_transfer_cap <= 33554432
        plan = {"schema": "hepta.future-original-member-plan.v1", "url": URL, "etag": ETAG,
                "object_bytes": SIZE, "central_directory_offset": cd_start,
                "central_directory_sha256": hashlib.sha256(central).hexdigest(),
                "splits": SPLITS, "frame_indices": [4, 5, 6, 7], "members": members,
                "compressed_bytes": compressed, "planned_transfer_bytes_cap": planned_transfer_cap,
                "original_future_pins": PINS,
                "acceptance": "Only exact original FUTURE byte lengths and SHA256 qualify recovery",
                "no_model_or_metric_execution": True}
        save_json("MEMBER_PLAN.json", plan)
        result.update(status="PASSED", zip_entries=total_n, selected_members=len(members),
                      compressed_bytes=compressed, planned_transfer_bytes_cap=planned_transfer_cap,
                      central_directory_bytes=len(central))
    except BaseException as exc:
        result["error_type"] = type(exc).__name__
        result["error"] = str(exc)
        raise
    finally:
        signal.alarm(0)
        result.update(seconds=time.monotonic() - START, requests=RECEIPTS,
                      actual_metadata_body_bytes=sum(x["body_bytes"] for x in RECEIPTS))
        save_json("INDEX_RESULT.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
