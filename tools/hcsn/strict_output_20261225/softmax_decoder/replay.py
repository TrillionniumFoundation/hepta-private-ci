"""All registered SHD heads with a fixed decoder; no query calibration."""
import argparse
import gzip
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

from decoder import decode, metrics

MODULE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE))
from strict_output import StrictOutput
from target_domain import ProbabilityTargets, paired


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(cache_path, baseline_root, output, resume=False):
    started = perf_counter(); output = Path(output)
    if resume:
        if not output.is_dir() or (output/"result.json").exists():
            raise ValueError("resume requires an unfinished output directory")
    else:
        output.mkdir(parents=True, exist_ok=False)
    baseline_root = Path(baseline_root).resolve(); cache_path = Path(cache_path)
    primary = json.loads(gzip.decompress((MODULE/"evidence/full-v1_result.json.gz").read_bytes()))
    if digest(cache_path) != primary["cache_sha256"]:
        raise ValueError("fixed cache identity differs")
    for part in ("probability_write_20261225", "conserved_write_20261225", "paired_renewal_20261225/active"):
        sys.path.insert(0, str(baseline_root/part))
    from probability_write import ProbabilityBox, solve_domain
    from conserved_write import ConservedGuard
    from guarded_write import basis
    for name in ("guarded_write", "conserved_write", "probability_write", "polytope"):
        source = Path(sys.modules[name].__file__)
        expected = [sha for path,sha in primary["source_sha256"].items() if Path(path).name == source.name]
        if expected != [digest(source)]:
            raise ValueError("frozen baseline source differs: "+name)
    for name in ("strict_output.py", "target_domain.py"):
        expected = [sha for path,sha in primary["source_sha256"].items() if Path(path).name == name]
        if expected != [digest(MODULE/name)]:
            raise ValueError("frozen strict source differs")
    spec = importlib.util.spec_from_file_location("frozen_shd_compare", baseline_root/"conserved_write_20261225/real_compare.py")
    old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    at = perf_counter(); cache = old.load_cache(cache_path)
    registered, _ = old.registrations(baseline_root/"paired_renewal_20261225/active")
    groups = list(old.groups(cache, registered)); columns = basis(cache["prior"])
    preparation_seconds = perf_counter()-at; w0 = cache["w0"]; wclass = paired(w0.numpy())
    methods = ("target_only", "strict_output")
    records = []
    if resume:
        records = [json.loads(line) for line in (output/"records.jsonl").read_text().splitlines()]
        heads = np.load(output/"heads_paired.npy", mmap_mode="r+")
        if heads.shape != (324, 2, *w0.shape) or heads.dtype != np.float64:
            raise ValueError("cached head shape or dtype differs")
        if len(records) > 324:
            raise ValueError("cached record count exceeds the fixed design")
        for index, row in enumerate(records):
            original = primary["records"][index]
            if any(row[key] != original[key] for key in ("group", "protected", "level")):
                raise ValueError("completed records are not a registered prefix")
            for method_index, method in enumerate(methods):
                if hashlib.sha256(heads[index, method_index].tobytes()).hexdigest() != row["heads"][method]["weight_sha256"]:
                    raise ValueError("cached completed weight bytes differ")
    else:
        heads = np.lib.format.open_memmap(output/"heads_paired.npy", mode="w+", dtype=np.float64,
            shape=(324, 2, *w0.shape))
    completed_prefix = len(records)
    prior_logits = old.equal(cache["prior"] @ w0).numpy()
    prior_probability = decode(prior_logits)[0]
    costs = dict(factors=0., reconstruction=0., decoder=0., label_evaluation=0., head_forward=0.)

    def evaluate(keys, labels, weights):
        at = perf_counter(); logits = old.equal(keys @ weights).numpy(); costs["head_forward"] += perf_counter()-at
        at = perf_counter(); p, logp, decision, numerical = decode(logits); costs["decoder"] += perf_counter()-at
        at = perf_counter(); quality = metrics(p, logp, decision, labels.numpy()); costs["label_evaluation"] += perf_counter()-at
        return dict(**quality, **numerical)

    pair_index = 0
    with (output/"records.jsonl").open("a" if resume else "x") as stream:
        for group_index, group in enumerate(groups):
            if pair_index + 12 <= completed_prefix:
                pair_index += 12
                continue
            keys = group["keys"]; base = keys @ w0
            before = {panel:evaluate(*group[panel], w0) for panel in ("query", "older")}
            for protected in (False, True):
                if pair_index + 6 <= completed_prefix:
                    pair_index += 6
                    continue
                at = perf_counter(); protected_columns = columns if protected else columns[:, :0]
                guard = ConservedGuard(keys, protected_columns)
                strict = StrictOutput(keys.numpy(), wclass, protected_columns.numpy())
                costs["factors"] += perf_counter()-at
                for level in old.LEVELS:
                    if pair_index < completed_prefix:
                        pair_index += 1
                        continue
                    reference = primary["records"][pair_index]
                    assert (reference["group"],reference["protected"],reference["level"]) == (group_index,protected,level)
                    lo, hi = [v[group["pick"]] for v in cache["coded"][level]]
                    at = perf_counter(); domain = ProbabilityBox(lo-base, hi-base, base)
                    bd, _, bi = solve_domain(guard, domain, maxiter=4096, tol=1e-10, require_convergence=False)
                    first_cost = perf_counter()-at; costs["reconstruction"] += first_cost
                    at = perf_counter(); domain = ProbabilityTargets(strict.base, lo.numpy(), hi.numpy())
                    sd, _, si = strict.solve(domain, maxiter=4096, tol=1e-8, inner_maxiter=2048,
                        inner_tol=1e-11, require_convergence=False)
                    second_cost = perf_counter()-at; costs["reconstruction"] += second_cost
                    # Both edits have finished before label-based decoder metrics are evaluated.
                    candidates = ((bd, bi, first_cost), (torch.from_numpy(paired(sd)), si, second_cost))
                    evaluated = {}
                    for method_index, (method, (delta, info, elapsed)) in enumerate(zip(methods,candidates)):
                        weights = w0+delta; heads[pair_index,method_index] = weights.numpy()
                        decoded = {panel:evaluate(*group[panel], weights) for panel in ("query", "older")}
                        matches = {panel:decoded[panel]["hits"] == reference["editors"][method][panel]["hits"] for panel in decoded}
                        anchor_logits = old.equal(cache["prior"] @ weights).numpy()
                        anchor_probability = decode(anchor_logits)[0]
                        logit_drift = float(np.max(abs(anchor_logits-prior_logits)))
                        probability_drift = float(np.max(abs(anchor_probability-prior_probability)))
                        raw = old.equal(keys @ weights).numpy(); support = decode(raw)
                        decoded_paired = paired(support[0]); raw_paired = paired(raw)
                        interval_error = lambda p:float(max(0., np.max(lo.numpy()-p), np.max(p-hi.numpy())))
                        status = "passed" if all(matches.values()) and info["converged"] else "failed_reconstruction"
                        evaluated[method] = dict(status=status, panels=decoded, matches_primary=matches,
                            support_probability=support[3], raw_support_interval_violation=interval_error(raw_paired),
                            decoded_support_interval_violation=interval_error(decoded_paired),
                            anchor_logit_drift=logit_drift, anchor_probability_drift=probability_drift,
                            half_logit_bound=logit_drift/2,
                            floating_excess_over_real_bound=max(0.,probability_drift-logit_drift/2),
                            reconstruction_seconds=elapsed, converged=info["converged"], gap=info["gap"],
                            weight_sha256=hashlib.sha256(weights.numpy().tobytes()).hexdigest())
                    row = dict(group=group_index, protected=protected, level=level,
                        k=group["metadata"]["k"], seed=group["metadata"]["seed"], shots=group["metadata"]["shots"],
                        before=before, heads=evaluated)
                    records.append(row); stream.write(json.dumps(row,allow_nan=False)+"\n"); stream.flush()
                    heads.flush()
                    (output/"continuation_clock.json").write_text(json.dumps(dict(
                        completed_prefix=completed_prefix, completed_pairs=len(records), cost=costs,
                        preparation_seconds=preparation_seconds, wall_seconds=perf_counter()-started),
                        indent=2, allow_nan=False)+"\n")
                    pair_index += 1
            print(json.dumps(dict(completed_group=group_index+1,head_pairs=pair_index)),flush=True)
    heads.flush(); del heads
    result = dict(records=records, cache_sha256=digest(cache_path), primary_result_sha256=
        hashlib.sha256(gzip.decompress((MODULE/"evidence/full-v1_result.json.gz").read_bytes())).hexdigest(),
        cost=costs, preparation_seconds=preparation_seconds, wall_seconds=perf_counter()-started,
        cost_coverage=dict(resumed=resume, completed_prefix_pairs=completed_prefix,
            resumed_pairs=len(records)-completed_prefix,
            cost_and_wall_scope="this invocation only",
            recorded_reconstruction_seconds_all_completed_heads=sum(
                head["reconstruction_seconds"] for row in records for head in row["heads"].values()),
            original_wall_seconds=None if resume else perf_counter()-started,
            original_uncommitted_work_seconds=None if resume else 0.,
            complete_lifetime_clock=not resume,
            interruption_receipt="evidence/interruption.json" if resume else None),
        temperature=1., heads_sha256=digest(output/"heads_paired.npy"),
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, torch=torch.__version__,
        cpu_affinity=sorted(os.sched_getaffinity(0)), threadpools=threadpool_info(),
        sources={p.name:digest(p) for p in Path(__file__).parent.iterdir() if p.suffix in (".py", ".md")},
        scope=dict(query_calibration=False, new_training=False, classifier_decision="original logit argmax",
            complete_primary_head_bytes_previously_saved=False, matched_primary_counts_required=True,
            raw_linear_minimax_guarantee_transferred_to_softmax=False,
            physical_interval_guarantee_for_decoded_probability=False, production_adoption=False))
    (output/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser=argparse.ArgumentParser(); parser.add_argument("--cache",required=True)
    parser.add_argument("--baseline-root",required=True); parser.add_argument("--out",required=True)
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args(); result=run(args.cache,args.baseline_root,args.out,args.resume)
    print(json.dumps(dict(heads=2*len(result["records"]),seconds=result["wall_seconds"])))
