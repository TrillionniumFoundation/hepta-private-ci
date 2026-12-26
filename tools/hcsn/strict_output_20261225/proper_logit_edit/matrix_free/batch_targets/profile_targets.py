"""Profile the immutable target domain before selecting an optimization."""
import argparse
import cProfile
import hashlib
import io
import json
from pathlib import Path
import pstats
import sys
from time import perf_counter

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from domains import PairedTargets
from target_domain import paired


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(data, panel):
    module = Path(__file__).resolve().parent
    protocol = json.loads((module/"PROFILE_PROTOCOL.json").read_text())
    data, panel = Path(data), Path(panel)
    assert digest(data/"RECEIPT.json") == protocol["data_receipt_sha256"]
    assert digest(module.parent/"MANIFEST.json") == protocol["frozen_mf_manifest_sha256"]
    base = np.load(data/"base.npz", allow_pickle=False)
    weights = paired(base["w0"])
    random = np.random.default_rng(protocol["seed"])
    records = []
    profiles = {}
    for speaker in protocol["speakers"]:
        task = np.load(data/f"speaker{speaker}_shots20.npz", allow_pickle=False)
        lo, hi = task["lo_physical12"], task["hi_physical12"]
        domain = PairedTargets(lo, hi)
        feasible = domain.project(np.full_like(lo, 1/lo.shape[1]))
        value = feasible + .1*random.normal(size=feasible.shape)
        cost = base[f"features_{speaker}"][task["support"]] @ weights + random.normal(size=feasible.shape)
        operations = dict(construct=lambda: PairedTargets(lo, hi), project=lambda: domain.project(value),
                          linear=lambda: domain.linear(cost), check=lambda: domain.check(feasible))
        clocks = {}
        for name, operation in operations.items():
            for _ in range(protocol["warmup_calls"]): operation()
            samples = []
            for _ in range(protocol["measured_repeats"]):
                at = perf_counter(); operation(); samples.append(perf_counter()-at)
            clocks[name] = dict(seconds=samples, median_seconds=float(np.median(samples)))
        records.append(dict(speaker=speaker, support_n=len(lo), clocks=clocks))
        if speaker == 11:
            for name in ("project", "linear"):
                profiler = cProfile.Profile(); profiler.enable(); operations[name](); profiler.disable()
                stream = io.StringIO()
                pstats.Stats(profiler, stream=stream).strip_dirs().sort_stats("cumulative").print_stats(24)
                profiles[name] = stream.getvalue()
    previous = json.loads((panel/"result.json").read_text())
    references = []
    for row in previous["records"]:
        case, result = row["case"], row["result"]
        if case["shots"] != 20 or case["level"] != "physical12": continue
        audit = result["audit"]
        target_seconds = sum(audit["counters"][name]["seconds"] for name in
                             ("target_projection", "target_linear", "target_validation"))
        references.append(dict(case=case, status=audit["status"], solve_seconds=audit["solve_seconds"],
                               target_seconds=target_seconds, target_fraction=target_seconds/audit["solve_seconds"],
                               counters=audit["counters"]))
    return dict(schema="hcsn.batch-targets.profile-results.v1", protocol_sha256=digest(module/"PROFILE_PROTOCOL.json"),
                source_sha256=digest(__file__), records=records, cprofile=profiles, frozen_solver_references=references,
                decision="The finite-breakpoint algorithm already exists. Batch the same paired-wedge geometry to remove Python per-row overhead; keep the outer algorithm unchanged for a first isolated comparison.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--data", required=True)
    parser.add_argument("--panel", required=True); parser.add_argument("--out", required=True)
    args = parser.parse_args(); result = run(args.data, args.panel)
    Path(args.out).write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(dict(groups=len(result["records"]), target_fractions=[row["target_fraction"] for row in result["frozen_solver_references"]])))
