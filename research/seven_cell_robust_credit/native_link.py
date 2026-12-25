"""Deliver features from the native ACT readback and compare all three artifacts."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def run(live, actions, lib, rows, pin, out):
    out.mkdir(mode=0o700)
    expected = json.loads((HERE/"meter.json").read_bytes())["arms"]["label"]
    elapsed = {}

    def job(name, *args):
        start = time.perf_counter()
        result = subprocess.run([sys.executable, "-B", HERE/"paid.py", name, *map(str, args)],
                                check=True, stdout=subprocess.PIPE)
        elapsed[name] = round(time.perf_counter()-start, 6)
        return result.stdout

    orders, delivery, predictions = [out/name for name in ("orders", "delivery", "predictions")]
    job("plan", live/"visible.npz", actions, lib, "label", orders, rows, pin)
    job("provide", live/"features.bin", orders, delivery)
    job("predict", live/"visible.npz", orders, delivery, predictions)
    summary = json.loads(job("score", live/"answers.npz", predictions, "label"))
    for name, path in zip(("order", "delivered", "prediction"),
                          (orders, delivery, predictions), strict=True):
        if sha256(path.read_bytes()).hexdigest() != expected[name+"_sha256"]:
            raise ValueError(name)
    print(json.dumps(dict(seconds=elapsed, matching_panels=len(summary),
                          suffix_bytes=delivery.stat().st_size,
                          native_digest=pin, matched=["order", "delivered", "prediction"]),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5], Path(sys.argv[6]))
