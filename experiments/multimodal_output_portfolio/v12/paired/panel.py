"""Pinned V10 encoder and splits. Truth is never passed to the planner."""
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
import hashlib

ROOT = Path(__file__).resolve().parents[2] / "v10" / "generation"
sys.path.insert(0, str(ROOT))
from sensors import observation, read, np, encode
from spelling import sketch
from acoustic import cheap, extract
from request import restore

WEIGHTS = ROOT / "stratified.npz"
CHECKPOINT = hashlib.sha256(WEIGHTS.read_bytes()).hexdigest()
SITES, ENC, DIRECT, FIRST, SECOND, _ = restore(WEIGHTS)
SIZES = (12288, 8192, 8192)


def draft(packet):
    values = [sketch(packet[0])] + [cheap(packet, j, 3, SITES) for j in (1, 2, 3)]
    return np.array([read(ENC[0][j], feat[None])[0] for j, feat in enumerate(values)])


def refine(packet, j):
    x = extract(packet)[0] if j == 1 else encode(packet, j, True)
    return read(ENC[1][j], x[None])[0]


def labels(split):
    return np.random.default_rng(462431 + split).integers(4, size=(SIZES[split], 4))


def instance(y, split, i):
    return observation(y, 341000000 + split * 1000000 + i, split == 2)


def build(args):
    split, start, ys = args
    out = []
    for i, y in enumerate(ys, start):
        packet = instance(y, split, i)
        out.append([draft(packet), [refine(packet, j) for j in range(4)]])
    return np.array(out)


def collect(directory):
    directory.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(3) as pool:
        for split in range(3):
            y = labels(split)
            parts = [(split, start, y[start:start+512]) for start in range(0, len(y), 512)]
            s = np.concatenate(list(pool.map(build, parts)))
            np.savez(directory / f"{split}.npz", s=s, y=y, checkpoint=CHECKPOINT)
            print(split, s.shape, CHECKPOINT, flush=True)


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
