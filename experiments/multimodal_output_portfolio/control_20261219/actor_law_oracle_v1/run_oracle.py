"""One frozen, bounded LP experiment; no model calls, dev reads, or new weights."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import types

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SOURCE_FILES = {"run_oracle.py", "oracle_math.py", "oracle_problem.py", "PROTOCOL.json", "METHOD_ZH.md"}
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
              "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
sys.dont_write_bytecode = True


def git_bytes(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=REPO, timeout=20)


def save(output, name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 16 * 1024**2 or sum(p.stat().st_size for p in output.iterdir()) + len(raw) > 64 * 1024**2:
        raise ValueError("artifact byte budget")
    with (output / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def threads():
    return len(list(Path("/proc/self/task").iterdir()))


def run(args, output):
    from fractions import Fraction as F
    protocol_raw = (HERE / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    if set(protocol["source_files"]) != SOURCE_FILES:
        raise ValueError("complete scientific source set")
    binding = {}
    for name in sorted(SOURCE_FILES):
        path = HERE / name
        raw = path.read_bytes()
        if raw != git_bytes(args.freeze_commit, path.relative_to(REPO).as_posix()):
            raise ValueError("scientific source differs from freeze: " + name)
        binding[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    from oracle_math import (bounded, dot, encode, independent_controls, need, pair, propose,
                             reconstruct, repair_dual, round_d16, scale_quality)
    from oracle_problem import assemble, digest, identity
    contract_spec = protocol["asset_contract"]
    contract_raw = identity((REPO / contract_spec["path"]).read_bytes(), contract_spec)
    need(contract_raw == git_bytes(args.freeze_commit, contract_spec["path"]), "frozen asset contract")
    contract = json.loads(contract_raw)
    assets, asset_identities = {}, {}
    for name in protocol["assets"]:
        need(not name.startswith("dev/"), "training-only input whitelist")
        assets[name] = identity((args.assets / name).read_bytes(), contract["assets"][name])
        asset_identities[name] = {"bytes": len(assets[name]), "sha256": digest(assets[name])}
    upstream = {}
    for name, spec in protocol["upstream"].items():
        upstream[name] = json.loads(identity(git_bytes(protocol["upstream_commit"], spec["path"]), spec))
    identity_record = upstream["PROBLEM_IDENTITY.json"]
    need(identity_record["current_checkpoint_sha256"] == contract["current_checkpoint"]
         and identity_record["current_functional_identity"] == contract["current_functional"]
         and identity_record["floor_checkpoint_sha256"] == contract["floor_checkpoint"]
         and identity_record["floor_functional_identity"] == contract["floor_functional"], "same generator and floors")
    save(output, "INPUT_BINDING.json", {"freeze": args.freeze_commit, "sources": binding,
         "assets": asset_identities, "upstream_commit": protocol["upstream_commit"],
         "upstream": protocol["upstream"], "new_model_calls": 0, "dev_files_read": 0})
    interval = types.ModuleType("pinned_677d_interval")
    exec(compile(assets["sources/interval.py"], "frozen:interval.py", "exec"), interval.__dict__)
    mapping = upstream["MAPPING.json"]
    variants, inequalities, flows, baseline, groups = assemble(mapping, assets)
    save(output, "PROBLEM.json", encode({"actual_input_groups": groups,
         "extra_equalities": {name: rows[112:] for name, rows in variants.items()},
         "variant_dimensions": {name: [360, len(rows), len(inequalities)] for name, rows in variants.items()}}))
    baseline_interval = interval.enclose(assets["train/current/interval_input.json"])
    need(baseline_interval == json.loads(assets["train/current/interval.json"]), "original CE interval recomputation")
    rec = lambda v: F(int(v["numerator"]), int(v["denominator"]))
    ce_baseline = [rec(baseline_interval["ce_interval"][side]) for side in ("lower", "upper")]
    work = {"exp_terms": 0, "exp_squares": 0, "log_terms": 0}
    cache = {}
    for leaf in mapping["leaves"]:
        exponent = leaf["shifted_exponent_numerator_q32"]
        if exponent not in cache:
            cache[exponent] = interval.exp_negative(F(exponent, mapping["Q"]), work)
    lower, upper = [], []
    for terms in mapping["objective_terms_by_variable"]:
        costs = [sum((pair((n, d)) * F(cache[mapping["leaves"][j]["shifted_exponent_numerator_q32"]][side],
                                     interval.GRID) for j, n, d in terms), F(0)) for side in (0, 1)]
        lower.append(bounded(costs[0]))
        upper.append(bounded(costs[1]))
    for side, costs in zip(("lower", "upper"), (lower, upper)):
        need(dot(dict(enumerate(costs)), baseline) == rec(baseline_interval["partition_interval"][side]),
             "same baseline partition from mapped coefficients")
    save(output, "OBJECTIVE.json", encode({"grid": interval.GRID, "unique_exponential_intervals": cache,
         "cost_lower": lower, "cost_upper": upper, "baseline_interval": baseline_interval}))
    save(output, "INDEPENDENT_CONTROLS.json", encode(independent_controls(
         variants["free_root_public_history"], inequalities, lower, flows)))
    log_two = interval.log_unit(F(2), work)
    center = F(mapping["center_q32_raw"], mapping["Q"])
    summaries, witnesses, thread_samples = {}, {}, {"before_scipy": threads()}
    import scipy
    import numpy
    thread_samples["after_scipy"] = threads()
    for name, equalities in variants.items():
        scaled, transforms = scale_quality(equalities, inequalities, flows)
        start = time.monotonic()
        y, lam, x, proposal = propose(equalities, scaled, lower, transforms, protocol["linprog_options"])
        proposal["wall_seconds"] = time.monotonic() - start
        save(output, name + "_PROPOSAL.json", encode({**proposal, "transforms": transforms}))
        thread_samples[name] = threads()
        dual_bound = repair_dual(equalities, inequalities, lower, y, lam, flows)
        cost_bound = max(dual_bound["cost_lower"], F(1, 8192))
        baseline_upper = rec(baseline_interval["partition_interval"]["upper"])
        need(cost_bound <= baseline_upper <= 1, "dual contradicts baseline feasible witness")
        ce_upper = bounded(center - F(interval.log_positive(cost_bound, log_two, work)[0], interval.GRID))
        need(ce_upper >= ce_baseline[0], "negative improvement upper bound")
        summaries[name] = {"cost_lower": cost_bound, "ce_upper": ce_upper,
                           "baseline_ce_interval": ce_baseline,
                           "quantized_gain_upper": ce_upper - ce_baseline[0],
                           "unquantized_gain_upper": ce_upper - ce_baseline[0] + F(1, 2**32),
                           "float_solver_status": proposal["status"], "exact_dual_valid": True}
        save(output, name + "_DUAL_BOUND.json", encode(dual_bound))
        if name == "fixed_root_public_history":
            try:
                witness = reconstruct(equalities, inequalities, scaled, x)
                witness["cost_upper"] = dot(dict(enumerate(upper)), witness["values"])
                witnesses["continuous"] = witness
                save(output, "CONTINUOUS_WITNESS.json", encode(witness))
            except ValueError as error:
                save(output, "CONTINUOUS_WITNESS_REJECTED.json", {"error": str(error), "retries": 0})
            if "continuous" in witnesses:
                try:
                    witness = round_d16(witnesses["continuous"]["values"], equalities, inequalities)
                    witness["cost_upper"] = dot(dict(enumerate(upper)), witness["values"])
                    witnesses["D16"] = witness
                    save(output, "D16_WITNESS.json", encode(witness))
                except ValueError as error:
                    save(output, "D16_WITNESS_REJECTED.json", {"error": str(error), "retries": 0})
    separation = {}
    alias_lower = summaries["fixed_root_actor_input"]["cost_lower"]
    for kind, witness in witnesses.items():
        proved = witness["cost_upper"] < alias_lower
        gap = (max(F(0), -F(interval.log_positive(witness["cost_upper"] / alias_lower, log_two, work)[1], interval.GRID))
               if proved else F(0))
        separation[kind] = {"strict_positive_cost_separation": proved, "quantized_ce_gap_lower": gap,
                            "strict_positive_ce_lower_resolved": gap > 0,
                            "unquantized_ce_gap_lower": max(F(0), gap - F(1, 2**32)),
                            "shared_nn_realization_claimed": False}
    for name, expected in binding.items():
        identity((HERE / name).read_bytes(), expected)
    save(output, "RESULT.json", encode({"schema": "hepta.fixed677d.actor-law-oracle.v1", "status": "completed",
         "summaries": summaries, "alias_separation": separation, "interval_work": work,
         "input_alias_gap_upper": summaries["fixed_root_public_history"]["ce_upper"] - ce_baseline[0],
         "upper_bound_differences_are_not_alias_gap_proofs": True, "thread_samples": thread_samples,
         "single_native_thread_observed": all(n == 1 for n in thread_samples.values()),
         "thread_sample_scope": "point observations only; not a continuously monitored maximum",
         "python": sys.version, "numpy": numpy.__version__, "scipy": scipy.__version__,
         "actual_affinity": sorted(os.sched_getaffinity(0)), "rlimit_as": resource.getrlimit(resource.RLIMIT_AS),
         "rlimit_cpu": resource.getrlimit(resource.RLIMIT_CPU), "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
         "model_calls": 0, "dev_files_read": 0, "checkpoint_adopted": False}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-commit", required=True)
    parser.add_argument("--assets", type=Path, required=True)
    args = parser.parse_args()
    output = HERE / "actual_local_v1"
    output.mkdir(exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    save(output, "ATTEMPT.json", {"freeze": args.freeze_commit, "argv": sys.argv, "pid": os.getpid(),
                                  "started_unix_seconds": time.time(), "automatic_retries": 0})
    try:
        for variable in THREAD_ENV:
            os.environ[variable] = "1"
        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
        resource.setrlimit(resource.RLIMIT_CPU, (300, 301))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        def timeout(_signum, _frame):
            raise TimeoutError("300-second total experiment wall budget")
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(300)
        run(args, output)
        signal.alarm(0)
        save(output, "COMPLETION.json", {"wall_seconds": time.monotonic() - start,
                                        "cpu_seconds": time.process_time() - cpu, "exit_code": 0})
    except BaseException:
        signal.alarm(0)
        save(output, "FAILED_OR_UNKNOWN.json", {"traceback": traceback.format_exc(),
             "wall_seconds": time.monotonic() - start, "cpu_seconds": time.process_time() - cpu,
             "completed_dual_bound_files_remain_verifiable": True, "scientific_retries": 0})
        raise


if __name__ == "__main__":
    main()
