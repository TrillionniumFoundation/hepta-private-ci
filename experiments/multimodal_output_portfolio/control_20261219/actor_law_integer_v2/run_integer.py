"""One frozen ideal-menu LP and MILP attempt; no neural-network or dev calls."""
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
from fractions import Fraction as F

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SOURCE_FILES = {"integer_core.py", "run_integer.py", "verify_integer.py", "PROTOCOL.json",
                "SOURCE_CONTRACT.json", "DESIGN_ZH.md"}
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
              "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
sys.dont_write_bytecode = True


def need(ok, message):
    if not ok:
        raise ValueError(message)


def git_bytes(commit, path):
    return subprocess.check_output(["git", "show", commit + ":" + path], cwd=REPO, timeout=20)


def identity(raw, pin):
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "pinned input bytes")
    return raw


def save(output, name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= 16 << 20 and sum(p.stat().st_size for p in output.iterdir()) + len(raw) <= 64 << 20,
         "fixed output byte budget")
    with (output / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return raw


def bind(args):
    protocol = json.loads((HERE / "PROTOCOL.json").read_bytes())
    need(set(protocol["source_files"]) == SOURCE_FILES, "complete scientific source set")
    binding = {}
    for name in sorted(SOURCE_FILES):
        path = HERE / name
        raw = path.read_bytes()
        need(raw == git_bytes(args.freeze_commit, path.relative_to(REPO).as_posix()), "source freeze: " + name)
        binding[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    contract, objects = json.loads((HERE / "SOURCE_CONTRACT.json").read_bytes()), {}
    for role, pin in contract["git_objects"].items():
        commit = args.freeze_commit if pin["commit"] == "CURRENT_FREEZE" else pin["commit"]
        objects[role] = identity(git_bytes(commit, pin["path"]), pin)
    asset_contract = json.loads(objects["asset_contract"])
    for name, pin in contract["assets"].items():
        need(not name.startswith("dev/") and all(pin[k] == asset_contract["assets"][name][k]
             for k in ("bytes", "sha256")), "original source-only asset whitelist")
        objects[name] = identity((args.assets / name).read_bytes(), pin)
    return protocol, contract, objects, binding


def module(name, raw):
    value = types.ModuleType(name)
    exec(compile(raw, "bound:" + name, "exec"), value.__dict__)
    return value


def run(args, output):
    protocol, contract, objects, binding = bind(args)
    from integer_core import (allocator_from_source, geometry, leaf_check, mip_model,
                              probability_words, propose_mip, recover_counts)
    from verify_integer import verify
    old, interval = module("pinned_oracle_math", objects["old_math"]), module("pinned_interval", objects["sources/interval.py"])
    mapping, prior, objective = [json.loads(objects[name]) for name in ("mapping", "prior_problem", "prior_objective")]
    geo = geometry(mapping, prior, old)
    costs = [[old.pair(v) for v in objective[name]] for name in ("cost_lower", "cost_upper")]
    rec = lambda v: F(int(v["numerator"]), int(v["denominator"]))
    baseline = objective["baseline_interval"]
    ce_base = [rec(baseline["ce_interval"][side]) for side in ("lower", "upper")]
    for side, c in zip(("lower", "upper"), costs):
        need(old.dot(dict(enumerate(c)), geo["baseline"]) == rec(baseline["partition_interval"][side]), "same fixed baseline partition")
    save(output, "INPUT_BINDING.json", {"freeze": args.freeze_commit, "sources": binding, "contract": contract,
                                       "new_model_calls": 0, "development_reads": 0})
    save(output, "PROBLEM.json", old.encode({"groups": geo["groups"], "K_rows": geo["K_rows"],
         "dimensions": {"H_K_counts": 280, "H_K_equalities": 152, "C_K_equalities": 272, "C_K_inequalities": 1992}}))
    model = mip_model(mapping, geo, costs[1])
    save(output, "MILP_MODEL.json", old.encode(model))
    work = {"exp_terms": 0, "exp_squares": 0, "log_terms": 0}
    log_two, center = interval.log_unit(F(2), work), F(mapping["center_q32_raw"], mapping["Q"])
    thread_samples = {"before_scipy": len(list(Path("/proc/self/task").iterdir()))}
    inequalities = geo["F"] + geo["K_rows"]
    scaled, transforms = old.scale_quality(geo["E_C"], inequalities, geo["flows"])
    started = time.monotonic()
    y, lam, _, proposal = old.propose(geo["E_C"], scaled, costs[0], transforms, protocol["linprog_options"])
    proposal["wall_seconds"] = time.monotonic() - started
    save(output, "C_K_PROPOSAL.json", old.encode({**proposal, "transforms": transforms}))
    thread_samples["after_LP"] = len(list(Path("/proc/self/task").iterdir()))
    dual = old.repair_dual(geo["E_C"], inequalities, costs[0], y, lam, geo["flows"])
    need(min(F(v[0], objective["grid"]) for v in objective["unique_exponential_intervals"].values()) >= F(1, 8192), "universal positive partition floor")
    bound = max(dual["cost_lower"], F(1, 8192))
    need(bound <= rec(baseline["partition_interval"]["upper"]) <= 1, "exact dual versus feasible baseline")
    ce_upper = old.bounded(center - F(interval.log_positive(bound, log_two, work)[0], interval.GRID))
    save(output, "C_K_DUAL_BOUND.json", old.encode(dual))
    summary = {"cost_lower": bound, "ce_upper": ce_upper, "quantized_gain_upper": ce_upper - ce_base[0],
               "unquantized_gain_upper": ce_upper - ce_base[0] + F(1, 2**32),
               "all_F32_actor_upper_bound_claimed": False, "exact_dual_valid": True}
    candidate, separation = None, None
    started = time.monotonic()
    x, proposal = propose_mip(model, protocol["milp_options"])
    proposal["wall_seconds"] = time.monotonic() - started
    save(output, "H_K_PROPOSAL.json", proposal)
    thread_samples["after_MILP"] = len(list(Path("/proc/self/task").iterdir()))
    try:
        counts, values = recover_counts(x, geo)
        law, means, slacks = leaf_check(mapping, geo, values, old)
    except ValueError as error:
        save(output, "H_K_REJECTED_OR_UNKNOWN.json", {"error": str(error), "retries": 0,
             "baseline_proves_nonempty_domain": True, "integer_infeasibility_claimed": False})
    else:
        raw = save(output, "H_K_INTERVAL_INPUT.json", law)
        enclosed = interval.enclose(raw)
        partition = [old.dot(dict(enumerate(c)), values) for c in costs]
        need(partition == [rec(enclosed["partition_interval"][s]) for s in ("lower", "upper")], "new same-law direct exponential interval")
        save(output, "H_K_INTERVAL.json", enclosed)
        allocator = allocator_from_source(objects["sources/tree.py"])
        rows = []
        for nodes in sorted([[9 * c] for c in range(8)] + geo["groups"], key=min):
            node = nodes[0]
            reach = sum(values[5 * node:5 * node + 5], F(0))
            row = [v * 16 / reach for v in values[5 * node:5 * node + 5]]
            need(all(v.denominator == 1 for v in row), "exact per-history menu counts")
            rows.append({"nodes": nodes, **probability_words([int(v) for v in row], allocator)})
        candidate = {"counts": counts, "values": values, "quality_means": means, "original_and_K_slacks": slacks,
                     "partition_interval": partition, "ce_lower": rec(enclosed["ce_interval"]["lower"]),
                     "quantized_gain_lower": rec(enclosed["ce_interval"]["lower"]) - ce_base[1],
                     "unquantized_gain_lower": rec(enclosed["ce_interval"]["lower"]) - ce_base[1] - F(1, 2**32),
                     "abstract_public_law_only": True, "shared_nn_realized": False}
        save(output, "H_K_WITNESS.json", old.encode(candidate))
        save(output, "ALLOCATOR_WORDS.json", old.encode({"rows": rows, "torch_forwards": 0, "full_1320_enumeration": False}))
        proved = partition[1] < bound
        gap = max(F(0), -F(interval.log_positive(partition[1] / bound, log_two, work)[1], interval.GRID)) if proved else None
        separation = {"strict_cost_separation": proved, "quantized_ce_gap_lower": gap,
                      "unquantized_ce_gap_lower": None if gap is None else gap - F(1, 2**32),
                      "unquantized_strictly_positive": gap is not None and gap > F(1, 2**32),
                      "shared_nn_gap_claimed": False}
    for name, pin in binding.items():
        identity((HERE / name).read_bytes(), pin)
    for name, pin in contract["assets"].items():
        identity((args.assets / name).read_bytes(), pin)
    import numpy
    import scipy
    save(output, "RESULT.json", old.encode({"schema": "hepta.fixed677d.ideal-menu-law.v2", "status": "completed",
         "C_K": summary, "H_K_verified": candidate is not None, "alias_separation": separation,
         "baseline_ce_interval": ce_base, "interval_work_after_reuse": work, "LP_calls": 1, "MILP_calls": 1,
         "model_calls": 0, "development_reads": 0, "optimizer_steps": 0, "checkpoint_adopted": False,
         "integer_global_optimum_claimed": False, "all_F32_menu_theorem_claimed": False,
         "thread_samples": thread_samples, "single_native_thread_observed": all(n == 1 for n in thread_samples.values()),
         "thread_scope": "point observations; external launcher records additional samples",
         "python": sys.version, "numpy": numpy.__version__, "scipy": scipy.__version__,
         "affinity": sorted(os.sched_getaffinity(0)), "rlimit_as": resource.getrlimit(resource.RLIMIT_AS),
         "rlimit_cpu": resource.getrlimit(resource.RLIMIT_CPU), "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))
    save(output, "INDEPENDENT_CHECKS.json", old.encode(verify(output, mapping, prior, objective, objects["independent_log"])))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-commit", required=True)
    parser.add_argument("--assets", type=Path, required=True)
    args = parser.parse_args()
    need(sys.flags.optimize == 0, "independent exact assertions must remain enabled")
    need(len(args.freeze_commit) == 40 and all(c in "0123456789abcdef" for c in args.freeze_commit), "published commit identity")
    output = HERE / "actual_local_v1"
    output.mkdir(exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    save(output, "ATTEMPT.json", {"freeze": args.freeze_commit, "argv": sys.argv, "pid": os.getpid(),
                                 "started_unix_seconds": time.time(), "automatic_retries": 0})
    class BudgetExpired(BaseException):
        pass
    try:
        for name in THREAD_ENV:
            os.environ[name] = "1"
        resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
        resource.setrlimit(resource.RLIMIT_CPU, (300, 301))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        def timeout(_signum, _frame):
            raise BudgetExpired("300-second total scientific wall budget")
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
             "completed_exact_artifacts_remain_verifiable": True, "scientific_retries": 0})
        raise


if __name__ == "__main__":
    main()
