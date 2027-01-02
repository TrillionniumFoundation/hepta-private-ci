"""Bounded evidence and work accounting for one immutable readout run."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time


def identity(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular evidence file required")
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def frozen(repo, manifest, expected):
    if identity(manifest)["sha256"] != expected:
        raise ValueError("external source manifest identity")
    declaration = json.loads(Path(manifest).read_text())
    if declaration["schema"] != "hepta.analytic-speech-readout-source.v1":
        raise ValueError("source contract")
    seen = set()
    for row in declaration["files"]:
        name = Path(row["path"])
        if name.is_absolute() or ".." in name.parts or str(name) in seen:
            raise ValueError("canonical unique relative source")
        seen.add(str(name))
        if identity(Path(repo)/name) != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError("scientific source changed: " + str(name))
    if len(seen) != 36 or sum(r["bytes"] for r in declaration["files"]) > 262144:
        raise ValueError("fixed complete 36-source payload")
    return declaration


def cpu_environment(expected_python, expected_torch, expected_numpy):
    """New CPU-execution contract; preserve all historical environment source."""
    if sys.version.split()[0] != expected_python:
        raise RuntimeError("preobserved exact Python version changed")
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("no available CPU")
    os.sched_setaffinity(0, allowed[:1])
    bound = 16*1024**3
    if any(x != resource.RLIM_INFINITY and x < bound for x in resource.getrlimit(resource.RLIMIT_AS)):
        raise RuntimeError("inherited address-space bound is below the contract")
    resource.setrlimit(resource.RLIMIT_AS, (bound, bound))
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "-1":
        raise RuntimeError("CPU-only visibility required before Torch import")
    import torch
    import numpy as np
    if str(torch.__version__) != expected_torch or np.__version__ != expected_numpy:
        raise RuntimeError("preobserved exact Torch/NumPy versions changed")
    if torch.cuda.is_initialized():
        raise RuntimeError("a preinitialized GPU is outside this CPU execution contract")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1:
        raise RuntimeError("one-thread Torch execution required")
    return dict(python=sys.version, torch=str(torch.__version__), numpy=np.__version__,
        torch_cuda_build=torch.version.cuda, all_model_tensor_devices_required="cpu",
        gpu_initialized=torch.cuda.is_initialized(), affinity=sorted(os.sched_getaffinity(0)),
        threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads(),
        address_space=list(resource.getrlimit(resource.RLIMIT_AS)),
        rss_tree_limit_requires_outer_supervisor=True,
        historical_cpu_only_build_qualification_inherited=False)


class Evidence:
    def __init__(self, directory):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=False)
        (self.root/"private").mkdir(mode=0o700)
        self.start = time.monotonic()
        self.counts = dict(model_batches_attempted=0, model_batches_completed=0,
            model_forward_dense_macs_attempted=0, head_rows_attempted=0,
            head_dense_macs_attempted=0, ridge_solves_attempted=0,
            ridge_solves_completed=0, ridge_dense_products_macs_attempted=0,
            folded_bias_dense_macs_attempted=0, backward_calls=0)
        self.sequence = 0

    def guard(self):
        if time.monotonic()-self.start > 450:
            raise TimeoutError("450-second scientific bound")

    def document(self, name, content):
        raw = (json.dumps(content, sort_keys=True, ensure_ascii=False,
                          allow_nan=False, indent=2)+"\n").encode()
        if "/" in name or len(raw) > 1024*1024:
            raise ValueError("bounded top-level JSON evidence")
        temporary = self.root/(name+".tmp")
        with temporary.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, self.root/name)
        return identity(self.root/name)

    def event(self, kind, detail):
        self.guard()
        c = self.counts
        if kind == "model.begin":
            c["model_batches_attempted"] += 1
            c["model_forward_dense_macs_attempted"] += detail["rows"]*detail["macs_per_row"]
        elif kind == "model.end":
            c["model_batches_completed"] += 1
        elif kind == "head.begin":
            c["head_rows_attempted"] += detail["rows"]
            c["head_dense_macs_attempted"] += detail["rows"]*64*4096
        elif kind == "ridge.solve.begin":
            c["ridge_solves_attempted"] += 1
            n, d, k = detail["rows"], detail["dimension"], detail["columns"]
            c["ridge_dense_products_macs_attempted"] += n*d*d+n*d*k+d*d*k
        elif kind == "ridge.solve.end":
            c["ridge_solves_completed"] += 1
        elif kind == "ridge.fold.begin":
            c["folded_bias_dense_macs_attempted"] += detail["rows"]*detail["columns"]
        if (c["model_batches_attempted"] > 72 or c["head_rows_attempted"] > 576
                or c["ridge_solves_attempted"] > 260 or self.sequence > 2048):
            raise RuntimeError("predeclared work bound")
        record = dict(sequence=self.sequence, kind=kind, detail=detail,
                      elapsed_seconds=time.monotonic()-self.start)
        raw = json.dumps(record, sort_keys=True, allow_nan=False)+"\n"
        if len(raw.encode()) > 8192:
            raise ValueError("bounded event")
        with (self.root/"EVENTS.jsonl").open("a") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        self.sequence += 1
