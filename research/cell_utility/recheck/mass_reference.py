"""Load only the pinned upstream implementation to compare offline per-request actions."""
from hashlib import sha256
from pathlib import Path
import sys
from .mass_inputs import need,code

PINS = dict(
    capture="ef12c067ec0e931e09382d3d0d0a5e26506a7b4ee9ba4909fec0e8174329d1c1",
    cell="58d90d3e2b9b3ead9b59a737a91b90b115d1885950f3e51140a0816dd71b109a",
    data="1810976d1378c469e9bfebff7c9ed63766efb8db3b890a4bba715c0b7877ec04",
    panel="0c2bbd23efb164e0ea050604bc37590366f63867e2560a15db9ca84c69be51f4",
    score="55d98ec3f91f12f891d32654c75e6952f0787163d78202e3469d2aff0b4dbb1b")
OUTPUT = dict(
    counts="a8f29eaf82ec8e0fbc96f8200bcc10afbf1c641fc04d3d194c8973d8aaac8a2e",
    result="8d3a223e4751d2bc89c2074ca9aa32b3958e63c74eeec6aa3351ed70176dd6bc",
    paired="7da12111fad0bd15f5258ff56eeb2665586d51ea5f7acf5f805de428858fd76f")


def upstream(root):
    folder = Path(root).resolve()
    for k,pin in PINS.items():
        path = folder/f"massive_{k}.py"
        need(sha256(path.read_bytes()).hexdigest()==pin,"pinned "+k)
    sys.path.append(str(folder))
    try:
        from massive_score import evidence,dataset
        for k in PINS:
            need(Path(sys.modules["massive_"+k].__file__).resolve()==folder/f"massive_{k}.py","upstream")
        results,cache = evidence(*dataset())
    finally:
        sys.path.pop()
    for key,pin in OUTPUT.items():
        expected = results[f"massive_{key}.json"]
        need(sha256((code(expected)+"\n").encode()).hexdigest()==pin,"archived "+key)
    return cache


if __name__=="__main__":
    cache = upstream(sys.argv[1])
    print(code({k:sha256(v.astype("u1").tobytes()).hexdigest() for k,v in cache.items()}))
