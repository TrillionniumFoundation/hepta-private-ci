"""Frozen SHD paired comparison; queries are used only after edits return."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
from time import perf_counter

import numpy as np
import scipy
import torch
from threadpoolctl import threadpool_info

from strict_output import OutputInfeasible, StrictOutput
from target_domain import ProbabilityTargets, paired


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(cache_path, baseline_root, output, smoke, strict_tol=1e-8, inner_tol=1e-11):
    started = perf_counter(); here = Path(__file__).resolve().parent
    baseline_root = Path(baseline_root).resolve(); cache_path = Path(cache_path)
    for part in ("probability_write_20261225", "conserved_write_20261225", "paired_renewal_20261225/active"):
        sys.path.insert(0, str(baseline_root/part))
    from probability_write import ProbabilityBox, solve_domain
    from conserved_write import ConservedGuard
    from guarded_write import basis
    # Avoid importing this runner by its own filename.
    spec = importlib.util.spec_from_file_location("frozen_real_compare", baseline_root/"conserved_write_20261225/real_compare.py")
    old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    receipt_path = cache_path.with_suffix(".receipt.json")
    receipt = json.loads(receipt_path.read_text())
    cache_hash = digest(cache_path)
    if (receipt["cache_sha256"] != cache_hash or not receipt["all_historical_baselines_match"]
            or receipt["source_commit"] != "59031e4f17081770275c27619b8ca7d8d5ef52ab"
            or len(receipt["historical_baselines"]) != 27):
        raise ValueError("cache reconstruction identity or historical baselines failed")
    at = perf_counter(); cache = old.load_cache(cache_path)
    registered, registration_hashes = old.registrations(baseline_root/"paired_renewal_20261225/active")
    groups = list(old.groups(cache, registered)); load_seconds = perf_counter()-at
    at = perf_counter(); protected_basis = basis(cache["prior"])
    basis_seconds = perf_counter()-at
    w0 = cache["w0"]; wclass = paired(w0.numpy())
    levels = ("physical12", "direct12") if smoke else old.LEVELS
    chosen_groups = groups[:1] if smoke else groups
    records, factors = [], []
    with (output/"records.jsonl").open("x") as stream, (output/"strict_traces.jsonl").open("x") as traces:
        for index, group in enumerate(chosen_groups):
            x = group["keys"]; base = x @ w0
            before = dict(support=old.simplex_stats(old.equal(base)),
                query=old.panel(*group["query"], w0), older=old.panel(*group["older"], w0))
            if before["query"]["hits"] != group["expected_hits"]:
                raise ArithmeticError("historical baseline changed")
            for protected in (False, True):
                columns = protected_basis if protected else protected_basis[:, :0]
                at = perf_counter(); guard = ConservedGuard(x, columns)
                baseline_factor_seconds = perf_counter()-at
                at = perf_counter(); strict_error = None
                try:
                    model = StrictOutput(x.numpy(), wclass, columns.numpy())
                except (OutputInfeasible, ArithmeticError, ValueError) as err:
                    strict_error = dict(type=type(err).__name__, message=str(err), report=getattr(err, "report", None))
                strict_factor_seconds = perf_counter()-at
                factors.append(dict(group=index, protected=protected,
                    baseline_seconds=baseline_factor_seconds, strict_seconds=strict_factor_seconds,
                    strict_feasibility=model.feasibility if strict_error is None else strict_error))
                for level in levels:
                    lo, hi = [v[group["pick"]] for v in cache["coded"][level]]
                    candidates, information = {}, {}
                    at = perf_counter()
                    try:
                        domain = ProbabilityBox(lo-base, hi-base, base)
                        delta, target, info = solve_domain(guard, domain, maxiter=4096,
                            tol=1e-10, require_convergence=False)
                        candidates["target_only"] = (delta, target)
                        information["target_only"] = dict(info, status="returned", total_edit_seconds=perf_counter()-at)
                    except (ArithmeticError, ValueError) as err:
                        information["target_only"] = dict(status="failed", error=str(err), total_edit_seconds=perf_counter()-at)
                    at = perf_counter()
                    if strict_error:
                        information["strict_output"] = dict(status="failed_feasibility", error=strict_error,
                            total_edit_seconds=0.)
                    else:
                        try:
                            domain = ProbabilityTargets(model.base, lo.numpy(), hi.numpy())
                            domain_seconds = perf_counter()-at
                            delta, target, info = model.solve(domain, maxiter=4096, tol=strict_tol,
                                inner_maxiter=2048, inner_tol=inner_tol, require_convergence=False)
                            traces.write(json.dumps(dict(group=index, protected=protected, level=level,
                                trace=info.pop("trace")), allow_nan=False)+"\n"); traces.flush()
                            # Keep editor inputs free of query keys, query labels and point teacher values.
                            candidates["strict_output"] = (torch.from_numpy(paired(delta)), torch.from_numpy(paired(target)))
                            information["strict_output"] = dict(info, status="returned", worst=info["lower"],
                                domain_seconds=domain_seconds, total_edit_seconds=perf_counter()-at)
                        except (ArithmeticError, ValueError) as err:
                            information["strict_output"] = dict(status="failed", error=str(err),
                                last_solve=model.last_solve, total_edit_seconds=perf_counter()-at)
                    # Teacher and query/retention labels first affect metrics here, after both edits.
                    truth = cache["target"][group["pick"]]-base
                    for name, (delta, target) in candidates.items():
                        at = perf_counter(); weights = w0+delta; prediction = x @ delta
                        values = paired(delta.numpy()); common = values.mean(1, keepdims=True)
                        info = information[name]
                        info.update(actual_teacher_credit=float(2*(truth*prediction).sum()
                            -prediction.square().sum()-.25*delta.square().sum()),
                            anchor_drift=float((cache["prior"] @ delta).abs().max()),
                            support=old.simplex_stats(old.equal(x @ weights)),
                            query=old.panel(*group["query"], weights), older=old.panel(*group["older"], weights),
                            target=old.simplex_stats(old.equal(base+target)),
                            common_update_energy=float(values.shape[1]*np.sum(common**2)),
                            contrast_update_energy=float(np.sum((values-common)**2)))
                        info["evaluation_seconds"] = perf_counter()-at
                        if protected and info["anchor_drift"] > 1e-9:
                            info.update(status="failed_protection_check", converged=False)
                        if name == "strict_output" and info["support"]["simplex_violation"] > 1e-9:
                            info.update(status="failed_actual_output_check", converged=False)
                    if all(name in candidates for name in ("target_only", "strict_output")):
                        if information["strict_output"]["worst"] > information["target_only"]["upper"]+1e-7:
                            raise ArithmeticError("inconsistent constrained/unconstrained robust bounds")
                    record = dict(group=index, protected=protected, level=level, **group["metadata"],
                        support_n=len(x), query_n=len(group["query"][1]), older_n=len(group["older"][1]),
                        query_digest=group["query_digest"], before=before, editors=information)
                    records.append(record); stream.write(json.dumps(record, allow_nan=False)+"\n"); stream.flush()
                    if index == 0 and not protected and level == "physical12" and "strict_output" in candidates:
                        delta, target = candidates["strict_output"]
                        np.savez(output/"real_edit_example.npz", features=x.numpy(), weights_before=wclass,
                            delta=paired(delta.numpy()), weights_after=paired((w0+delta).numpy()),
                            lower=lo.numpy(), upper=hi.numpy(), protected_columns=columns.numpy())
                        (output/"real_edit_example.json").write_text(json.dumps(dict(
                            evidence_kind="registered_SHD_fixed_feature_readout_edit", production_claim=False,
                            cache_sha256=cache_hash, source_group=record["support"], source=information["strict_output"],
                            query_features_used_by_editor=False, query_labels_used_by_editor=False,
                            arrays_sha256=digest(output/"real_edit_example.npz")), indent=2)+"\n")
                    print(json.dumps(dict(group=index, protected=protected, level=level,
                        statuses={name:row["status"] for name, row in information.items()},
                        strict_seconds=information["strict_output"]["total_edit_seconds"])), flush=True)
    summary = []
    for protected in (False, True):
        for level in levels:
            rows = [r for r in records if r["protected"] == protected and r["level"] == level]
            for method in ("target_only", "strict_output"):
                good = [r for r in rows if r["editors"][method]["status"] == "returned"]
                details = [r["editors"][method] for r in good]
                summary.append(dict(protected=protected, level=level, method=method, planned=len(rows),
                    returned=len(good), failed=len(rows)-len(good), unconverged=sum(not v["converged"] for v in details),
                    query_exposures=sum(r["query_n"] for r in good), query_hits=sum(v["query"]["hits"] for v in details),
                    older_hits=sum(v["older"]["hits"] for v in details),
                    edit_seconds=sum(r["editors"][method]["total_edit_seconds"] for r in rows),
                    max_gap=max((v["gap"] for v in details), default=None),
                    max_support_violation=max((v["support"]["simplex_violation"] for v in details), default=None),
                    max_query_violation=max((v["query"]["simplex_violation"] for v in details), default=None)))
    sources = [here/p for p in ("strict_output.py", "target_domain.py", "real_compare.py", "REAL_PROTOCOL_ZH.md")]
    sources += [Path(sys.modules[p].__file__) for p in ("guarded_write", "conserved_write", "probability_write", "polytope")]
    result = dict(cache_sha256=cache_hash, cache_receipt_sha256=digest(receipt_path), smoke=smoke,
        registration_sha256=registration_hashes, python=platform.python_version(), torch=torch.__version__,
        numpy=np.__version__, scipy=scipy.__version__, device="cpu", threads=1,
        controls=dict(target_only_tol=1e-10, strict_tol=strict_tol, inner_tol=inner_tol,
                      outer_budget=4096, inner_budget=2048, output_tolerance=1e-9),
        cpu_affinity=sorted(os.sched_getaffinity(0)), threadpools=threadpool_info(),
        thread_environment={name:os.environ.get(name) for name in
                            ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        cache_load_seconds=load_seconds, protection_seconds=basis_seconds, factors=factors,
        preparation_seconds=receipt["preparation_seconds"], teacher_total_seconds=receipt["teacher_total_seconds"],
        cache_setup=cache["setup"], source_sha256={str(p):digest(p) for p in sources},
        records=records, summary=summary, elapsed_seconds=perf_counter()-started,
        strict_traces_sha256=digest(output/"strict_traces.jsonl"),
        scope=dict(fixed_features=True, query_features_enter_editor=False, query_labels_enter_editor=False,
            independent_edits=True, repeated_query_exposures=True, support_only_output_constraint=True,
            equal_precision_timing_comparison=strict_tol==1e-10, end_to_end_training_benchmark=False))
    (output/"result.json").write_text(json.dumps(result, allow_nan=False, indent=2)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--cache", required=True)
    parser.add_argument("--baseline-root", required=True); parser.add_argument("--out", required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--strict-tol", type=float, default=1e-8)
    parser.add_argument("--inner-tol", type=float, default=1e-11); args = parser.parse_args()
    result = run(args.cache, args.baseline_root, args.out, args.smoke, args.strict_tol, args.inner_tol)
    print(json.dumps(dict(records=len(result["records"]), seconds=result["elapsed_seconds"])))
