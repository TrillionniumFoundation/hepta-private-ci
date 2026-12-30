"""Explicit resource and immutable-source checks before scientific imports."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys

AS_BYTES = 16 * 1024 ** 3
ENTRY = "research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/qualify_training.py"


def file_identity(path, maximum=262144):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("bounded exact regular scientific source")
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def sources(repo, freeze_path, freeze_sha256):
    repo = Path(repo).resolve()
    freeze_path = Path(freeze_path)
    if file_identity(freeze_path)["sha256"] != freeze_sha256:
        raise ValueError("external scientific freeze identity")
    doc = json.loads(freeze_path.read_bytes())
    if doc["schema"] != "hepta.global-ndu-training-source-freeze.v1" or not 16 <= len(doc["files"]) <= 64:
        raise ValueError("bounded complete training source freeze")
    observed = {}
    for row in doc["files"]:
        name = row["relative_path"]
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative) != name or name in observed:
            raise ValueError("unique canonical source path")
        actual = file_identity(repo / relative)
        if actual != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("frozen scientific source changed: " + name)
        observed[name] = actual
    if ENTRY not in observed or sum(row["bytes"] for row in observed.values()) > 2 * 1024 * 1024:
        raise ValueError("entry inclusion and uncompressed source budget")
    return observed


def environment(expected_torch, expected_python):
    if expected_torch not in ("2.9.1+cpu", "2.14.1+cpu"):
        raise ValueError("explicit qualified CPU Torch version")
    if sys.version.split()[0] != expected_python:
        raise RuntimeError("frozen actual Python version differs")
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("no allowed CPU")
    os.sched_setaffinity(0, allowed[:1])
    limits = resource.getrlimit(resource.RLIMIT_AS)
    if any(v != resource.RLIM_INFINITY and v < AS_BYTES for v in limits):
        raise RuntimeError("inherited AS below the fixed contract")
    resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
    import torch
    if str(torch.__version__) != expected_torch or torch.version.cuda is not None:
        raise RuntimeError("exact CPU Torch environment required")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    observed = None
    try:
        paths = [line.split("::", 1)[1] for line in Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::")]
        if len(paths) == 1:
            root = Path("/sys/fs/cgroup") / paths[0].lstrip("/")
            observed = dict(path=str(root), memory_max=(root / "memory.max").read_text().strip(),
                cpu_max=(root / "cpu.max").read_text().strip(), own_pid=os.getpid(),
                own_pid_present=str(os.getpid()) in (root / "cgroup.procs").read_text().split())
    except (OSError, ValueError) as error:
        observed = dict(error_type=type(error).__name__, error=str(error)[:512])
    report = dict(python=sys.version, executable=sys.executable, torch=str(torch.__version__),
        torch_cuda=torch.version.cuda, torch_git=getattr(torch.version, "git_version", None),
        torch_build=torch.__config__.show(), affinity=sorted(os.sched_getaffinity(0)),
        address_space=list(resource.getrlimit(resource.RLIMIT_AS)),
        threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads(),
        cgroup_observation=observed, aggregate_limit_not_inferred_from_AS=True,
        official214_requires_separately_reviewed_migration_run=True,
        scientific_seconds=450, full_tree_seconds=540, external_seconds=600)
    if report["threads"] != 1 or report["interop_threads"] != 1 or len(report["affinity"]) != 1:
        raise RuntimeError("actual one-CPU/thread contract")
    return report
