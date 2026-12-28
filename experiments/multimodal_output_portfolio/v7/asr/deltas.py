"""Compare serialized live delivery with the registered cache-adapter baseline."""
from array import array
import hashlib
import json
from pathlib import Path
import sys
import wave


def read_pcm(path):
    pcm = array("h")
    with wave.open(str(path), "rb") as src:
        assert (src.getframerate(), src.getnchannels(), src.getsampwidth(), src.getnframes()) == (2048, 1, 2, 1024)
        pcm.frombytes(src.readframes(1024))
    if sys.byteorder == "big":
        pcm.byteswap()
    return pcm


def compare(cached, live):
    cached_meta, live_meta = [json.loads((root/"results.json").read_bytes()) for root in (cached, live)]
    result = {}
    for split, n in (("external", 128), ("replica", 256)):
        changed = [0]*4
        peaks = 0
        changed_samples = 0
        hashes = [hashlib.sha256(), hashlib.sha256()]
        for j in range(n):
            directories = cached/split/"learned"/str(j), live/split/str(j)
            for k, item in enumerate(("text.txt", "audio.wav", "image.png", "video.apng")):
                paths = [d/item for d in directories]
                digests = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
                for h, d in zip(hashes, digests, strict=True):
                    h.update(d.encode())
                changed[k] += int(digests[0] != digests[1])
                if k == 1:
                    for a, b in zip(*map(read_pcm, paths), strict=True):
                        peaks = max(peaks, abs(a-b))
                        changed_samples += int(a != b)
        assert hashes[0].hexdigest() == cached_meta[split]["learned"]["bundle_sha256"]
        assert hashes[1].hexdigest() == live_meta[split]["bundle_sha256"]
        result[split] = dict(sha256_checked=[h.hexdigest() for h in hashes],
                             byte_changed_files=changed, sample_count=n*1024,
                             changed_samples=changed_samples, max_abs_pcm=peaks)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    compare(*map(Path, sys.argv[1:]))
