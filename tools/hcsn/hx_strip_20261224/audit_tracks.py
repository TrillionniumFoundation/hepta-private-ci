"""Hash compressed media independently of file tags. Verify duplicates using FFmpeg."""

from collections import defaultdict, Counter
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import numpy as np
from clips import pointers, COMMIT
from media import DEFECTS


def streams(raw):
    if raw[:4] != b"FLV\x01":
        raise ValueError("FLV header")
    cursor = int.from_bytes(raw[5:9], "big") + 4
    digests = {8: sha256(), 9: sha256()}
    sizes = Counter()
    while cursor < len(raw):
        kind = raw[cursor]
        size = int.from_bytes(raw[cursor + 1 : cursor + 4], "big")
        end = cursor + 11 + size
        if end + 4 > len(raw) or int.from_bytes(raw[end : end + 4], "big") != size + 11:
            raise ValueError("tag length")
        if kind in digests:
            # These panels contain MP3 and either VP6 or AVC.
            start = cursor + 11
            header = raw[start]
            if kind == 8:
                assert header >> 4 == 2
                start += 1
            else:
                assert header & 15 in (4, 7)
                start += 2 if header & 15 == 4 else 5
            digests[kind].update(raw[start:end])
            sizes[kind] += end - start
        cursor = end + 4
    assert cursor == len(raw) and min(sizes[8], sizes[9]) > 0
    return [v.hexdigest() for v in digests.values()]


def decode_audio(path):
    y = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-threads",
            "1",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            "f32le",
            "-",
        ]
    )
    assert len(y) > 4 * 1600 and np.frombuffer(y, dtype="<f4").std() > 1e-6
    return len(y) // 4, sha256(y).hexdigest()


def audit():
    root = Path(os.environ["AV_CACHE"]) / "files"
    repo = os.environ["CREMA"]
    hits = [defaultdict(list), defaultdict(list)]
    index = {}
    files = sha256()
    for opts in ({}, {"followup": True}, {"intensity": True}):
        for name, (key, size) in pointers(repo, **opts).items():
            assert name not in index
            raw = (root / name).read_bytes()
            assert len(raw) == size and sha256(raw).hexdigest() == key
            index[name] = key
            if name in DEFECTS:
                continue
            a, v = streams(raw)
            hits[0][a].append(name)
            hits[1][v].append(name)
            files.update(name.encode() + b"\0" + bytes.fromhex(key + a + v))
    repeat = []
    for track, h in zip(("audio", "video"), hits, strict=True):
        for key, names in h.items():
            if len(names) < 2:
                continue
            r = dict(track=track, digest=key, names=names, containers=[index[n] for n in names])
            if track == "audio":
                decoded = [decode_audio(root / n) for n in names]
                assert len(set(decoded)) == 1
                r["decoded"] = decoded[0]
            repeat.append(r)
    return dict(
        revision=COMMIT,
        files=len(index),
        skipped=sorted(DEFECTS),
        manifest=files.hexdigest(),
        counts=[len(x) for x in hits],
        repeats=repeat,
    )


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
