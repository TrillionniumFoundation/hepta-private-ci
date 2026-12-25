"""Reproduce the locked workload locally with the exact packed source and private checkpoint."""
import os
from pathlib import Path
import runpy

import torch
from av_data import digest, dump
from verify_spoken import require, read, sources


def run(root):
    program = root/"tree_public.py"
    meta = read("tree-source.json")
    sources(meta)
    r = read("tree-compute.json")
    require(r["state"] == "REJECTED" and r["disposition"] == "released_not_dispatched" and
            r["runtime_submit_attempts"] == r["kernel_submit_attempts"] == 0 and
            digest(program) == meta["program"] == r["source_sha256"])
    module = runpy.run_path(str(program))
    built = []

    def capture(*args):
        model = module["Program"](*args)
        built.append(model)
        return model

    study = module["study"]
    study.__globals__["Program"] = capture
    result = study("cpu")
    model, = built
    require(module["fingerprint"](model) == result["final"])
    file = root/"tree-final.pt"
    with file.open("xb") as h:
        torch.save(model.state_dict(), h)
    result["checkpoint"] = digest(file)
    result["sources"] = {k: digest(k) for k in ("tree_cpu.py", "tree-compute.json", "tree-source.json")}
    dump(Path("tree-cpu.json"), result)


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(os.environ["GRID_ROOT"]))
