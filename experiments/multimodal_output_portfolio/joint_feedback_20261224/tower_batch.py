"""All training subjects and all coordinates, before any new validation."""
import json
import sys
from pathlib import Path
import time

import torch
from tower import ROOT, Study, file_hash, TRAIN, assets, output, check, peak


def run(store, source, model, dst, private, out):
    begin = time.monotonic()
    first = json.loads((store/"tower-first.json").read_bytes())
    check(all(file_hash(ROOT/k) == v for k, v in first["sources"].items()), "pilot binding")
    check(not out.exists() and not private.exists(), "new run")
    s = Study(store, source, model, dst)
    check(s.stamp == first["gradient"]["original"], "same baseline")
    r = s.pull(TRAIN)
    check(abs(r["base_ce"]-json.loads((store/"join-replay.json").read_bytes())["utility"]["train"]) < 1.e-12,
          "old joint value")
    s.ctx.check()
    check(assets(model) == s.revision, "model files")
    with private.open("xb") as f:
        torch.save({k: p.grad for k, p in s.all.items()}, f)
    names = ("tower.py", "tower_batch.py", "tower-first.json", "join-replay.json", "join-freeze.json")
    output(out, dict(gradient=r, tensor_file=file_hash(private), peak_kib=peak(), seconds=time.monotonic()-begin,
                     sources={k: file_hash(ROOT/k) for k in names}))


if __name__ == "__main__":
    run(*(Path(k) for k in sys.argv[1:]))
