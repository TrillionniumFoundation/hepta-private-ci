"""Preregistered proper-logit writes on a metadata-selected SHD subset."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
from random import Random
import sys
from time import perf_counter

import numpy as np
import scipy
import torch
from threadpoolctl import threadpool_info

from domains import PairedTargets
from logit_edit import ProtectedLogit

MODULE = Path(__file__).resolve().parent
sys.path.insert(0, str(MODULE.parent))
sys.path.insert(0, str(MODULE.parent / "softmax_decoder"))
from strict_output import StrictOutput
from target_domain import ProbabilityTargets, paired
from decoder import decode, metrics


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(cache_path, baseline_root, output):
    started = perf_counter()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    baseline_root = Path(baseline_root).resolve()
    protocol = json.loads((MODULE / "PROTOCOL.json").read_text())
    primary = json.loads(gzip.decompress((MODULE.parent / "evidence/full-v1_result.json.gz").read_bytes()))
    if digest(cache_path) != protocol["cache_sha256"] or digest(cache_path) != primary["cache_sha256"]:
        raise ValueError("fixed cache identity differs")
    for part in ("probability_write_20261225", "conserved_write_20261225", "paired_renewal_20261225/active"):
        sys.path.insert(0, str(baseline_root / part))
    from probability_write import ProbabilityBox, solve_domain
    from conserved_write import ConservedGuard
    from guarded_write import basis
    for name in ("guarded_write", "conserved_write", "probability_write", "polytope"):
        source = Path(sys.modules[name].__file__)
        expected = [sha for path, sha in primary["source_sha256"].items() if Path(path).name == source.name]
        if expected != [digest(source)]:
            raise ValueError("frozen baseline source differs: " + name)
    for name in ("strict_output.py", "target_domain.py"):
        expected = [sha for path, sha in primary["source_sha256"].items() if Path(path).name == name]
        if expected != [digest(MODULE.parent / name)]:
            raise ValueError("frozen strict source differs")
    spec = importlib.util.spec_from_file_location("frozen_shd_logit_compare", baseline_root / "conserved_write_20261225/real_compare.py")
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    at = perf_counter()
    cache = old.load_cache(cache_path)
    registered, _ = old.registrations(baseline_root / "paired_renewal_20261225/active")
    groups = list(old.groups(cache, registered))
    cache_load_seconds = perf_counter() - at
    at = perf_counter()
    columns = basis(cache["prior"])
    protection_seconds = perf_counter() - at
    w0 = cache["w0"]
    wclass = paired(w0.numpy())
    prior_logits = old.equal(cache["prior"] @ w0).numpy()
    prior_probability = decode(prior_logits)[0]
    sources = {p.name: digest(p) for p in MODULE.iterdir() if p.suffix in (".py", ".md")}
    sources["PROTOCOL.json"] = digest(MODULE / "PROTOCOL.json")
    rows = []
    factors = []
    heads = []
    order = Random(protocol["method_order_seed"])
    result = dict(schema="hcsn.proper-logit.shd.v1", complete=False, records=rows, factors=factors,
                  cache_sha256=digest(cache_path), source_sha256=sources, protocol=protocol,
                  shared_setup=dict(cache_load_seconds=cache_load_seconds, protection_seconds=protection_seconds,
                                    cached_teacher_setup=cache["setup"], teacher_recomputed=False),
                  environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                                   torch=torch.__version__, cpu_affinity=sorted(os.sched_getaffinity(0)),
                                   threadpools=threadpool_info()),
                  scope=dict(fixed_features=True, query_calibration=False, query_labels_enter_updates=False,
                             same_interval_geometry=True, equal_objectives=False, reverse_autodiff=False,
                             production_adoption=False, repeated_query_exposures=True))

    def evaluate(group, weights):
        evaluated = {}
        for panel in ("query", "older"):
            keys, labels = group[panel]
            probability, logp, decision, numerical = decode(old.equal(keys @ weights).numpy())
            evaluated[panel] = dict(**metrics(probability, logp, decision, labels.numpy()), **numerical)
        logits = old.equal(cache["prior"] @ weights).numpy()
        evaluated["anchor"] = dict(logit_drift=float(np.max(abs(logits - prior_logits))),
                                   probability_drift=float(np.max(abs(decode(logits)[0] - prior_probability))))
        return evaluated

    with (output / "records.jsonl").open("x") as stream:
        for group_index in protocol["group_indices"]:
            group = groups[group_index]
            if group["metadata"]["shots"] != 1 or group["metadata"]["seed"] != 151:
                raise ValueError("subset metadata differs from frozen selection")
            keys = group["keys"]
            base = keys @ w0
            before = None
            for protected in protocol["protected"]:
                pc = columns if protected else columns[:, :0]
                at = perf_counter()
                guarded = ConservedGuard(keys, pc)
                guard_seconds = perf_counter() - at
                at = perf_counter()
                strict = StrictOutput(keys.numpy(), wclass, pc.numpy())
                strict_seconds = perf_counter() - at
                at = perf_counter()
                proper = ProtectedLogit(keys.numpy(), wclass, pc.numpy(), lam=protocol["ridge"])
                proper_seconds = perf_counter() - at
                factors.append(dict(group=group_index, protected=protected, target_only=guard_seconds,
                                    strict_output=strict_seconds, proper_logit=proper_seconds,
                                    reused_across_levels=len(protocol["levels"])))
                for level in protocol["levels"]:
                    lo, hi = [value[group["pick"]] for value in cache["coded"][level]]
                    methods = ["target_only", "strict_output", "proper_logit"]
                    order.shuffle(methods)
                    edits = {}
                    completed = {}
                    for method in methods:
                        at = perf_counter()
                        try:
                            if method == "target_only":
                                domain = ProbabilityBox(lo - base, hi - base, base)
                                delta, _, info = solve_domain(guarded, domain, maxiter=4096, tol=1e-10,
                                                              require_convergence=False)
                            elif method == "strict_output":
                                domain = ProbabilityTargets(strict.base, lo.numpy(), hi.numpy())
                                change, _, info = strict.solve(domain, maxiter=4096, tol=1e-8,
                                                                inner_maxiter=2048, inner_tol=1e-11,
                                                                require_convergence=False)
                                delta = torch.from_numpy(paired(change))
                            else:
                                domain = PairedTargets(lo.numpy(), hi.numpy())
                                change, info = proper.solve(domain, **protocol["proper_budget"],
                                                            require_convergence=False)
                                delta = torch.from_numpy(paired(change))
                            completed[method] = w0 + delta
                            edits[method] = dict(status="returned", audit=info)
                        except Exception as error:
                            edits[method] = dict(status="execution_failure", failure=type(error).__name__ + ": " + str(error),
                                                 audit=proper.last_result if method == "proper_logit" else None)
                        finally:
                            edits[method]["edit_seconds"] = perf_counter() - at
                    # Label metrics are evaluated after this condition's edits.
                    if before is None:
                        before = evaluate(group, w0)
                    for method, weights in completed.items():
                        at = perf_counter()
                        edits[method]["evaluation"] = evaluate(group, weights)
                        edits[method]["evaluation_seconds"] = perf_counter() - at
                        edits[method]["weight_sha256"] = hashlib.sha256(weights.numpy().tobytes()).hexdigest()
                        heads.append(weights.numpy().copy())
                        if method != "proper_logit":
                            reference = next(row for row in primary["records"] if row["group"] == group_index
                                             and row["protected"] == protected and row["level"] == level)
                            edits[method]["matches_primary"] = {
                                panel: edits[method]["evaluation"][panel]["hits"] == reference["editors"][method][panel]["hits"]
                                for panel in ("query", "older")}
                    row = dict(group=group_index, protected=protected, level=level,
                               k=group["metadata"]["k"], seed=151, shots=1, method_order=methods,
                               before=before, methods=edits)
                    rows.append(row)
                    stream.write(json.dumps(row, allow_nan=False) + "\n")
                    stream.flush()
                    result["elapsed_seconds"] = perf_counter() - started
                    (output / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
                    print(json.dumps(dict(completed=len(rows), group=group_index, protected=protected, level=level,
                                          proper_status=(edits["proper_logit"].get("audit") or {}).get("status"),
                                          proper_seconds=edits["proper_logit"]["edit_seconds"])), flush=True)
    np.save(output / "heads_execution_order.npy", np.array(heads))
    result.update(complete=True, elapsed_seconds=perf_counter() - started,
                  heads_sha256=digest(output / "heads_execution_order.npy"))
    (output / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", required=True)
    parser.add_argument("--baseline-root", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = run(args.cache, args.baseline_root, args.out)
    print(json.dumps(dict(complete=result["complete"], conditions=len(result["records"]),
                         elapsed_seconds=result["elapsed_seconds"])))
