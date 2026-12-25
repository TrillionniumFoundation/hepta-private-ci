"""Compare registered SHD edits; teacher truth enters only coverage and evaluation."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
from time import perf_counter

import numpy as np
import torch
from conserved_write import ConservedGuard, SumBox
from guarded_write import basis

LEVELS = ("physical12", "physical16", "physical20", "direct12", "direct16", "direct20")
ACTIVE = Path(__file__).resolve().parent.parent / "paired_renewal_20261225" / "active"


def digest(value):
    return hashlib.sha256(value.contiguous().numpy().tobytes()).hexdigest()


def file_digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def equal(value):
    a, d = value.chunk(2, -1)
    return torch.cat((a + d, a - d), -1) / (2.0**0.5)


def simplex_stats(p):
    """Inspect raw scores as probabilities, without applying a corrective softmax."""
    negative = float((-p).clamp_min(0).max())
    upper = float((p - 1).clamp_min(0).max())
    mass = (p.sum(1) - 1).abs()
    return dict(
        minimum=float(p.min()), maximum=float(p.max()),
        negative_violation=negative, upper_violation=upper,
        mass_error=float(mass.max()),
        simplex_violation=max(negative, upper, float(mass.max())),
        violated_rows=int(((p.min(1).values < -1e-10) | (mass > 1e-10)).sum()),
    )


def update_components(delta):
    value = equal(delta)
    common = value.mean(1, keepdim=True)
    return dict(
        common_class_energy=float(value.shape[1] * common.square().sum()),
        class_contrast_energy=float((value - common).square().sum()),
        total_energy=float(value.square().sum()),
    )


def common_diagnostics(guard, base, delta, worst, fixed_mass):
    """Post-edit decomposition; does not pass exact teacher targets to any solver."""
    classes = base.shape[1]
    root_classes = classes ** 0.5
    common_target = (1 - equal(base).sum(1)) / root_classes
    common_update = equal(delta).sum(1) / root_classes
    prediction = guard.x @ common_update
    optimal_update = guard.gain @ common_target
    optimal_guarantee = float(common_target @ (guard.h @ common_target))
    actual_credit = float(
        2 * (common_target * prediction).sum()
        - prediction.square().sum() - guard.lam * common_update.square().sum())
    gap = optimal_guarantee - actual_credit
    return dict(
        target_common_fixed=fixed_mass,
        fixed_common_guarantee=optimal_guarantee,
        normalization_reference_common_credit=actual_credit,
        common_optimality_gap=gap,
        common_update_max_error=float((common_update-optimal_update).abs().max()),
        worst_minus_fixed_common=worst-optimal_guarantee if fixed_mass else None,
        contrast_worst=worst-actual_credit if fixed_mass else None,
    )


def panel(keys, labels, weights):
    p = equal(keys @ weights)
    return dict(hits=int((p.argmax(1) == labels).sum()), **simplex_stats(p))


def registrations(directory):
    rows = {}
    identity = {}
    for part in ("development", "official"):
        path = Path(directory) / ("enroll_" + part + ".json")
        identity[path.name] = file_digest(path)
        for person in json.loads(path.read_text())["speakers"]:
            for row in person["records"]:
                key = (person["speaker"], row["seed"], row["shots"])
                if key in rows:
                    raise ValueError("duplicate historical registration")
                rows[key] = row
    if len(rows) != 27:
        raise ValueError("expected 27 historical registrations")
    return rows, identity


def load_cache(path):
    cache = torch.load(path, map_location="cpu", weights_only=True)
    expected = {"setup", "features", "prior", "w0", "rows", "target", "coded"}
    if not isinstance(cache, dict) or not expected <= cache.keys():
        raise ValueError("not a price_targets.prepare cache")
    if len(cache["rows"]) != 27 or not set(LEVELS) <= cache["coded"].keys():
        raise ValueError("expected 27 groups and six original interval levels")
    w0, target, prior = cache["w0"], cache["target"], cache["prior"]
    for value in (w0, target, prior):
        if value.ndim != 2 or value.dtype != torch.float64 or not torch.isfinite(value).all():
            raise ValueError("invalid fixed cache matrix")
    if w0.shape[1] != 20 or target.shape[1] != 20 or prior.shape[1] != w0.shape[0]:
        raise ValueError("paired 20-class coordinates required")
    if digest(target) != cache["setup"]["sha"]:
        raise ValueError("target cache identity")
    # Exact targets audit interval coverage; they are never supplied to an editor.
    for name in LEVELS:
        lo, hi = cache["coded"][name]
        if lo.shape != target.shape or hi.shape != target.shape:
            raise ValueError("interval shape")
        if lo.dtype != target.dtype or hi.dtype != target.dtype:
            raise ValueError("interval dtype")
        if not bool(torch.isfinite(lo).all() & torch.isfinite(hi).all()):
            raise ValueError("nonfinite interval")
        if not bool(((lo <= target) & (target <= hi)).all()):
            raise ValueError("uncovered cached target")
    return cache


def groups(cache, registered):
    offset = 0
    identities = set()
    data = cache["features"]
    for item in cache["rows"]:
        identity = (item["k"], item["seed"], item["shots"])
        if identity in identities or identity not in registered:
            raise ValueError("unexpected registered group")
        identities.add(identity)
        fixed = registered[identity]
        keys, labels = data[item["k"]]
        support, query = item["support_idx"], item["query_idx"]
        if support.ndim != 1 or query.ndim != 1 or not len(support) or not len(query):
            raise ValueError("invalid split")
        if set(support.tolist()) & set(query.tolist()):
            raise ValueError("support/query overlap")
        if digest(support) != item["support"] or item["support"] != fixed["support"]:
            raise ValueError("historical support identity differs")
        if len(query) != fixed["n"]:
            raise ValueError("historical query count differs")
        if min(int(support.min()), int(query.min())) < 0:
            raise ValueError("negative split index")
        if max(int(support.max()), int(query.max())) >= len(keys):
            raise ValueError("split outside feature matrix")
        if keys.dtype != torch.float64 or keys.shape[1] != cache["w0"].shape[0]:
            raise ValueError("fixed feature profile")
        if not bool(torch.isfinite(keys).all()) or len(labels) != len(keys):
            raise ValueError("invalid fixed features")
        older = [v for k, v in data.items() if (k == 11) != (item["k"] == 11)]
        pick = slice(offset, offset + len(support))
        offset += len(support)
        yield dict(
            metadata={k: v for k, v in item.items() if k not in ("support_idx", "query_idx")},
            keys=keys[support], query=(keys[query], labels[query]),
            older=tuple(torch.cat([v[i] for v in older]) for i in (0, 1)),
            pick=pick, query_digest=digest(query), expected_hits=fixed["hits"]["hybrid"][0],
        )
    if offset != len(cache["target"]) or identities != set(registered):
        raise ValueError("cache does not cover exactly the historical 27 groups")


def summarize(records, methods):
    output = []
    for protected in (False, True):
        for level in LEVELS:
            cells = [r for r in records if r["protected"] == protected and r["level"] == level]
            for method in methods:
                chosen = [r["editors"][method] for r in cells]
                differences = [r["editors"][method]["query"]["hits"] - r["editors"]["box"]["query"]["hits"] for r in cells]
                output.append(dict(
                    protected=protected, level=level, method=method, groups=len(cells),
                    query_exposures=sum(r["query_n"] for r in cells),
                    query_hits=sum(v["query"]["hits"] for v in chosen),
                    gain_groups=sum(d > 0 for d in differences),
                    loss_groups=sum(d < 0 for d in differences),
                    tie_groups=sum(d == 0 for d in differences),
                    min_worst_difference=min(r["editors"][method]["worst"] - r["editors"]["box"]["worst"] for r in cells),
                    max_gap=max(v["gap"] for v in chosen),
                    unconverged=sum(not v["converged"] for v in chosen),
                    solver_seconds=sum(v["solver_seconds"] for v in chosen),
                    max_support_simplex_violation=max(v["support"]["simplex_violation"] for v in chosen),
                    max_query_simplex_violation=max(v["query"]["simplex_violation"] for v in chosen),
                    max_target_simplex_violation=max(v["target"]["simplex_violation"] for v in chosen),
                ))
    return output


@torch.no_grad()
def run(cache_path, out_dir, registration_dir, maxiter=4096, tol=1e-10, include_full=True):
    if include_full:
        location = Path(__file__).resolve().parent.parent / "probability_write_20261225"
        sys.path.insert(0, str(location))
        from probability_write import ProbabilityBox, solve_domain
    methods = ("box", "sum", "probability") if include_full else ("box", "sum")
    modules = ["guarded_write", "conserved_write"] + (["probability_write", "polytope"] if include_full else [])
    source_hashes = {name + ".py":file_digest(sys.modules[name].__file__) for name in modules}
    source_hashes["real_compare.py"] = file_digest(__file__)
    torch.set_num_threads(1)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    progress = out_dir / "records.jsonl"
    if progress.exists() or (out_dir / "result.json").exists():
        raise FileExistsError("use a new result directory")
    started = perf_counter()
    cache = load_cache(cache_path)
    registered, registration_hashes = registrations(registration_dir)
    load_seconds = perf_counter() - started
    at = perf_counter()
    columns = basis(cache["prior"])
    protection_seconds = perf_counter() - at
    records, factors = [], []
    w0 = cache["w0"]
    controls = dict(maxiter=maxiter, tol=tol, require_convergence=False)
    with progress.open("x") as stream:
        for group_index, group in enumerate(groups(cache, registered)):
            keys = group["keys"]
            base = keys @ w0
            # This law uses only normalization and the current model, not teacher values.
            sums = 1 / (2.0**0.5) - base[:, :10].sum(1)
            before = dict(
                support=simplex_stats(equal(base)),
                query=panel(*group["query"], w0), older=panel(*group["older"], w0),
            )
            if before["query"]["hits"] != group["expected_hits"]:
                raise ArithmeticError("historical frozen baseline accuracy differs")
            for protected in (False, True):
                at = perf_counter()
                guard = ConservedGuard(keys, columns if protected else columns[:, :0])
                factors.append(dict(group=group_index, protected=protected, seconds=perf_counter()-at))
                for level in LEVELS:
                    lo, hi = [v[group["pick"]] - base for v in cache["coded"][level]]
                    at = perf_counter()
                    bd, bt, _, _, _ = guard.protected(lo, hi, **controls)
                    box_info = guard.last_solve.copy()
                    box_info["solver_seconds"] = perf_counter() - at
                    at = perf_counter()
                    sd, st, sum_info = guard.solve(lo, hi, sums, 10, **controls)
                    sum_info["solver_seconds"] = perf_counter() - at
                    candidates = {"box":(bd, bt, box_info), "sum":(sd, st, sum_info)}
                    domains = {"sum":SumBox(lo, hi, sums, 10)}
                    if include_full:
                        at = perf_counter()
                        full_domain = ProbabilityBox(lo, hi, base)
                        fd, ft, full_info = solve_domain(guard, full_domain, **controls)
                        full_info["solver_seconds"] = perf_counter() - at
                        candidates["probability"] = (fd, ft, full_info)
                        domains["probability"] = full_domain
                    # The first use of exact teacher values in this loop is after all edits.
                    truth = cache["target"][group["pick"]] - base
                    for name, (delta, chosen, info) in candidates.items():
                        at = perf_counter()
                        if name == "box":
                            info.update(guard.evaluate(delta, lo, hi, chosen, truth))
                        else:
                            info.update(guard.evaluate_set(delta, domains[name], chosen, truth))
                        drift = float((cache["prior"] @ delta).abs().max()) if cache["prior"].numel() else 0.0
                        if protected and drift > 1e-10:
                            raise ArithmeticError("protected historical scores changed")
                        weights = w0 + delta
                        info.update(
                            anchor_drift=drift,
                            update_components=update_components(delta),
                            common_guarantee=common_diagnostics(guard, base, delta, info['worst'], name != 'box'),
                            difference_from_box=update_components(delta - bd),
                            target_mass_error=float((chosen[:, :10].sum(1)-sums).abs().max()),
                            target=simplex_stats(equal(base + chosen)),
                            support=simplex_stats(equal(keys @ weights)),
                            query=panel(*group["query"], weights),
                            older=panel(*group["older"], weights),
                        )
                        info["evaluation_seconds"] = perf_counter() - at
                    for smaller, larger in (("sum", "box"), ("probability", "sum")):
                        if smaller in candidates:
                            if candidates[smaller][2]["upper"] < candidates[larger][2]["worst"] - 1e-8:
                                raise ArithmeticError("inconsistent nested-set bounds")
                    record = dict(
                        **group["metadata"], group=group_index, protected=protected, level=level,
                        support_n=len(keys), query_n=len(group["query"][1]),
                        older_n=len(group["older"][1]), query_digest=group["query_digest"],
                        before=before, editors={name:v[2] for name,v in candidates.items()},
                    )
                    records.append(record)
                    stream.write(json.dumps(record, allow_nan=False) + "\n")
                    stream.flush()
            print(json.dumps({"completed_group":group_index+1,"records":len(records)}), flush=True)
    result = dict(
        cache_sha256=file_digest(cache_path), registration_sha256=registration_hashes,
        torch=torch.__version__, numpy=np.__version__, python=sys.version,
        platform=platform.platform(), source_sha256=source_hashes,
        device="cpu", threads=1, maxiter=maxiter, tol=tol,
        groups=27, levels=list(LEVELS), methods=methods, records=records,
        protection_rank=columns.shape[1], protection_seconds=protection_seconds,
        factorizations=factors, cache_load_seconds=load_seconds,
        elapsed_seconds=perf_counter()-started, summary=summarize(records, methods),
        historical_cache_metadata=cache["setup"],
        scope=dict(
            fixed_features=True, teacher_enters_editor=False,
            independent_edits_from_same_w0=True,
            teacher_used_for="coverage and post-edit evaluation",
            target_constraints_do_not_constrain_updated_predictions=True,
            corrective_softmax_applied=False,
            retention_groups="speaker 11 versus speakers 4+5, matching original price_write.py",
            repeated_query_exposures=True, end_to_end_training_benchmark=False,
        ),
    )
    with (out_dir / "result.json").open("x") as stream:
        json.dump(result, stream, allow_nan=False, indent=2)
        stream.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--registration-dir", default=str(ACTIVE))
    parser.add_argument("--maxiter", type=int, default=4096)
    parser.add_argument("--tol", type=float, default=1e-10)
    parser.add_argument("--sum-only", action="store_true")
    args = parser.parse_args()
    result = run(args.cache, args.out, args.registration_dir, args.maxiter, args.tol, not args.sum_only)
    print(json.dumps({"groups":result["groups"],"records":len(result["records"]),
                      "elapsed_seconds":result["elapsed_seconds"]}, allow_nan=False))
