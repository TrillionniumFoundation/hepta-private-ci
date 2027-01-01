"""Exhaustive, forward-PMF reference for the separately implemented DAG oracle.

This module never reads real-world graphs, checkpoints, or cloud state. Execution
requires a matching frozen protocol, a new output directory, and resource caps.
"""
import argparse
from dataclasses import asdict, is_dataclass
from fractions import Fraction as F
from itertools import combinations_with_replacement, product
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

import dag_oracle as candidate


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(x):
    if isinstance(x, F):
        return str(x)
    if is_dataclass(x):
        return encode(asdict(x))
    if isinstance(x, dict):
        return {str(k): encode(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [encode(v) for v in x]
    return x


def reference_keys(raw):
    """Independent DFS on formal original edges, including zero-mass edges."""
    pending = [(int(raw.get("root", 0)), F(raw.get("initial_fee", "0")))]
    seen = set()
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        state, fee = key
        for edges in raw["nodes"][state]["continuations"].values():
            pending.extend((e["target"], fee + F(e["fee"])) for e in edges)
    return tuple(sorted(seen))


def reference_legal(raw, keys):
    return tuple(tuple(sorted(raw["nodes"][s]["terminal_actions"] +
                              [int(a) for a in raw["nodes"][s]["continuations"]])) for s, _ in keys)


def reference_atoms(raw, keys):
    values = set()
    for state, fee in keys:
        actions = raw["nodes"][state]["terminal_actions"]
        if 0 in actions:
            values.add(fee)
        if any(a in actions for a in (4, 5)):
            values.update((fee - 1, fee + 1))
    return tuple(sorted(values))


def reference_pmf(raw, keys, policy):
    """Forward flow on ORIGINAL (state, exact fee) keys; no candidate rows."""
    root = int(raw.get("root", 0)), F(raw.get("initial_fee", "0"))
    flow, pmf = {root: F(1)}, {}
    chosen = dict(zip(keys, policy))
    for state, fee in keys:
        amount = flow.get((state, fee), F(0))
        action = chosen[(state, fee)]
        node = raw["nodes"][state]
        if action in (1, 2, 3):
            raw_row = node["continuations"][str(action)]
            denominator = sum((F(e["mass"]) for e in raw_row), F(0))
            for edge in raw_row:
                target = edge["target"], fee + F(edge["fee"])
                flow[target] = flow.get(target, F(0)) + amount * F(edge["mass"]) / denominator
        elif action == 0:
            pmf[fee] = pmf.get(fee, F(0)) + amount
        else:
            p = F(node["p_positive"])
            # Explicit class outcomes rather than the candidate's win formula.
            for positive, probability in ((False, 1 - p), (True, p)):
                correct = (action == 5) == positive
                loss = fee - 1 if correct else fee + 1
                pmf[loss] = pmf.get(loss, F(0)) + amount * probability
    pmf = {loss: mass for loss, mass in pmf.items() if mass}
    assert all(mass > 0 for mass in pmf.values()) and sum(pmf.values(), F(0)) == 1
    return pmf


def reference_mean(pmf):
    return sum((-loss * weight for loss, weight in pmf.items()), F(0))


def reference_hinge(pmf, eta):
    return sum((weight * (loss - eta) for loss, weight in pmf.items() if loss > eta), F(0))


def reference_tail(pmf, alpha):
    """Integrate the worst tau mass, splitting a boundary atom exactly."""
    tau = 1 - alpha
    cumulative, integral = F(0), F(0)
    for loss, weight in sorted(pmf.items(), reverse=True):
        next_cumulative = cumulative + weight
        included = min(next_cumulative, tau) - min(cumulative, tau)
        integral += included * loss
        cumulative = next_cumulative
    assert cumulative == 1
    return integral / tau


def reference_mixture(pmfs, indices, weights):
    combined = {}
    for i, weight in zip(indices, weights):
        for loss, mass in pmfs[i].items():
            combined[loss] = combined.get(loss, F(0)) + weight * mass
    return {loss: mass for loss, mass in combined.items() if mass}


def enumerated_reference(raw, alpha, cap):
    keys = reference_keys(raw)
    legal = reference_legal(raw, keys)
    count = math.prod(len(row) for row in legal)
    assert count <= 128, "frozen exhaustive-policy cap"
    policies = tuple(product(*legal))
    pmfs = tuple(reference_pmf(raw, keys, policy) for policy in policies)
    rewards = tuple(reference_mean(pmf) for pmf in pmfs)
    atoms = reference_atoms(raw, keys)
    table = {eta: tuple(reference_hinge(pmf, eta) for pmf in pmfs) for eta in atoms}
    results, feasible_intervals = {}, 0
    for eta in atoms:
        best = None
        limit = (1 - alpha) * (cap - eta)
        for i, j in combinations_with_replacement(range(count), 2):
            initial, change = table[eta][i], table[eta][j] - table[eta][i]
            allowance = limit - initial
            lo, hi = F(0), F(1)
            if change > 0:
                hi = min(hi, allowance / change)
            elif change < 0:
                lo = max(lo, allowance / change)
            elif allowance < 0:
                continue
            if lo > hi:
                continue
            assert 0 <= lo <= hi <= 1
            feasible_intervals += 1
            t = hi if rewards[j] > rewards[i] else lo
            reward = rewards[i] + t * (rewards[j] - rewards[i])
            h = initial + t * change
            assert h <= limit
            if best is None or reward > best["reward"]:
                best = dict(reward=reward, hinge=h, pair=(i, j), second_weight=t,
                            feasible_interval=(lo, hi))
        if best is not None:
            pmf = reference_mixture(pmfs, best["pair"], (1 - best["second_weight"], best["second_weight"]))
            assert reference_mean(pmf) == best["reward"]
            assert reference_tail(pmf, alpha) <= cap
            best["cvar"] = reference_tail(pmf, alpha)
        results[eta] = best
    feasible = [best["reward"] for best in results.values() if best is not None]
    return dict(keys=keys, atoms=atoms, policies=policies, pmfs=pmfs,
                rewards=rewards, eta_results=results, optimum=max(feasible) if feasible else None,
                deterministic_policies=count, pairs_per_eta=count * (count + 1) // 2,
                eta_count=len(atoms), feasible_intervals=feasible_intervals)


def verify_witness(raw, keys, witness):
    """Local Bellman witness checks plus an independent original-graph PMF."""
    index = {key: i for i, key in enumerate(keys)}
    legal = reference_legal(raw, keys)
    assert len(witness.policy) == len(keys) == len(witness.values) == len(witness.q_values)
    q_checks = 0
    for i, (state, fee) in enumerate(keys):
        node = raw["nodes"][state]
        values = {}
        for action in legal[i]:
            if action in (1, 2, 3):
                row = node["continuations"][str(action)]
                total = sum((F(e["mass"]) for e in row), F(0))
                reward, h = F(0), F(0)
                for edge in row:
                    child = witness.values[index[(edge["target"], fee + F(edge["fee"]))]]
                    probability = F(edge["mass"]) / total
                    reward += probability * child.reward
                    h += probability * child.hinge
            else:
                leaf = {}
                if action == 0:
                    leaf[fee] = F(1)
                else:
                    probability = F(node["p_positive"])
                    for positive, mass in ((False, 1 - probability), (True, probability)):
                        loss = fee + (F(-1) if (action == 5) == positive else F(1))
                        leaf[loss] = leaf.get(loss, F(0)) + mass
                reward, h = reference_mean(leaf), reference_hinge(leaf, witness.eta)
            values[action] = (reward, h)
            saved = witness.q_values[i][action]
            assert (saved.reward, saved.hinge) == (reward, h)
            q_checks += 1
        def local_key(action):
            reward, h = values[action]
            if witness.mode == "max_reward":
                return reward, -h, -action
            if witness.mode == "min_hinge":
                return -h, reward, -action
            assert witness.mode == "support"
            return reward - witness.slope * h, -h, -action
        selected = max(legal[i], key=local_key)
        assert selected == witness.policy[i]
        assert values[selected] == (witness.values[i].reward, witness.values[i].hinge)
    pmf = reference_pmf(raw, keys, witness.policy)
    root_index = index[(int(raw.get("root", 0)), F(raw.get("initial_fee", "0")))]
    assert witness.point == witness.values[root_index]
    assert (reference_mean(pmf), reference_hinge(pmf, witness.eta)) == (witness.point.reward, witness.point.hinge)
    return q_checks


def verify_candidate(raw, keys, candidate_result, alpha, cap, eta=None):
    if candidate_result is None:
        return
    pmfs = [reference_pmf(raw, keys, policy) for policy in candidate_result["policies"]]
    combined = reference_mixture(pmfs, tuple(range(len(pmfs))), candidate_result["weights"])
    assert reference_mean(combined) == candidate_result["reward"]
    assert reference_tail(combined, alpha) <= cap
    if eta is not None:
        h = reference_hinge(combined, eta)
        assert h == candidate_result["hinge"] and h <= (1 - alpha) * (cap - eta)


def check_eta(raw, ref, result, alpha, cap):
    expected = ref["eta_results"][result["eta"]]
    best = result["best"]
    if result["status"] == "optimal":
        assert expected is not None and best["reward"] == result["upper"] == expected["reward"]
    elif result["status"] == "infeasible":
        assert expected is None and best is None and result["upper"] is None
    else:
        assert result["status"] == "incomplete" and result["certificate"] is None
        if expected is not None:
            assert result["upper"] >= expected["reward"]
            if best is not None:
                assert best["reward"] <= expected["reward"]
        else:
            assert best is None
    verify_candidate(raw, ref["keys"], best, alpha, cap, result["eta"])
    return sum(verify_witness(raw, ref["keys"], witness) for witness in result["trace"])


def run_cases(data, protocol, emit):
    outputs, budget_outputs, reference_cache = [], [], {}
    counters = dict(oracle_calls_requested=0, oracle_calls_started=0, oracle_calls_completed=0,
                    oracle_state_visits=0, bellman_q_witness_checks=0,
                    deterministic_policies_enumerated=0, root_pairs_eta_checked=0)
    for case in data["cases"]:
        emit(dict(stage="case_start", case=case))
        raw = data["graphs"][case["graph"]]
        alpha, cap = F(case["alpha"]), F(case["cap"])
        begin = time.process_time()
        graph = candidate.expand(raw)
        preparation_cpu = time.process_time() - begin
        begin = time.process_time()
        result = candidate.solve(graph, alpha, cap, candidate.Budget(protocol["oracle_call_cap_per_case"],
                                                                   protocol["oracle_state_visit_cap_per_case"]))
        planner_cpu = time.process_time() - begin
        emit(dict(stage="planner_completed", case=case["name"], result=result, cpu_seconds=planner_cpu))
        begin = time.process_time()
        ref = enumerated_reference(raw, alpha, cap)
        reference_cpu = time.process_time() - begin
        emit(dict(stage="reference_completed", case=case["name"], reference=ref, cpu_seconds=reference_cpu))
        reference_cache[(case["graph"], alpha, cap)] = ref
        begin = time.process_time()
        assert tuple(zip(graph.physical, graph.fees)) == ref["keys"]
        assert graph.legal == reference_legal(raw, ref["keys"])
        assert candidate.full_support(graph) == ref["atoms"]
        assert result["status"] in ("optimal", "infeasible")
        assert (None if result["best"] is None else result["best"]["reward"]) == ref["optimum"]
        assert result["upper"] == ref["optimum"]
        verify_candidate(raw, ref["keys"], result["best"], alpha, cap)
        checks = sum(check_eta(raw, ref, row, alpha, cap) for row in result["eta_results"])
        if case.get("require_fee_split"):
            assert len(set(graph.physical)) < len(graph.physical)
            fixed = (1, 5, 5)
            assert reference_pmf(raw, ref["keys"], fixed) == {F(-1):F(3,8), F(1):F(1,8), F(-2,5):F(3,8), F(8,5):F(1,8)}
        if case.get("require_zero_edges"):
            assert graph.formal_zero_edges == case["require_zero_edges"]
            assert len(graph.physical) == 3
        if "require_eta" in case:
            row = next(row for row in result["eta_results"] if row["eta"] == F(case["require_eta"]))
            assert sum(w.mode == "support" for w in row["trace"]) == case["require_support_calls"]
        verification_cpu = time.process_time() - begin
        receipt = result["budget"]
        counters["oracle_calls_requested"] += receipt["requested"]
        counters["oracle_calls_started"] += receipt["started"]
        counters["oracle_calls_completed"] += receipt["completed"]
        counters["oracle_state_visits"] += receipt["state_visits"]
        counters["bellman_q_witness_checks"] += checks
        counters["deterministic_policies_enumerated"] += ref["deterministic_policies"]
        counters["root_pairs_eta_checked"] += ref["pairs_per_eta"] * ref["eta_count"]
        outputs.append(dict(case=case, augmented_states=len(graph.physical), keys=ref["keys"],
                            formal_zero_edges=graph.formal_zero_edges, planner=result, reference=ref,
                            exact_optimum_agrees=True, bellman_q_witness_checks=checks,
                            cpu_seconds=dict(preparation=preparation_cpu, planner=planner_cpu,
                                             reference=reference_cpu, verification=verification_cpu)))
        emit(dict(stage="case_verified", case=case["name"], exact_optimum_agrees=True,
                  bellman_q_witness_checks=checks, verification_cpu_seconds=verification_cpu))
    for case in data["budget_cases"]:
        emit(dict(stage="budget_case_start", case=case))
        raw = data["graphs"][case["graph"]]
        alpha, cap = F(case["alpha"]), F(case["cap"])
        ref = reference_cache[(case["graph"], alpha, cap)]
        graph = candidate.expand(raw)
        budget = candidate.Budget(case["max_calls"], case["max_state_visits"])
        begin = time.process_time()
        if "eta" in case:
            policy = tuple(legal[0] for legal in graph.legal)
            pmf = candidate.forward_pmf(graph, policy)
            baseline = dict(policy=policy, pmf=pmf, reward=candidate.mean(pmf))
            result = candidate.solve_eta(graph, F(case["eta"]), alpha, cap, budget, baseline)
            emit(dict(stage="budget_planner_returned", case=case["name"], result=result))
            assert result["status"] == "incomplete"
            checks = check_eta(raw, ref, result, alpha, cap)
            true_value = ref["eta_results"][F(case["eta"])]["reward"]
        else:
            result = candidate.solve(graph, alpha, cap, budget)
            emit(dict(stage="budget_planner_returned", case=case["name"], result=result))
            assert result["status"] == "incomplete"
            true_value = ref["optimum"]
            assert result["upper"] >= true_value
            assert result["best"] is not None and result["best"]["reward"] <= true_value
            checks = sum(check_eta(raw, ref, row, alpha, cap) for row in result["eta_results"])
            verify_candidate(raw, ref["keys"], result["best"], alpha, cap)
        assert result["best"] is not None, "the feasible baseline must survive every tested cap"
        assert result["best"]["reward"] <= true_value <= result["upper"]
        assert result["upper"] > result["best"]["reward"], "test must retain a nonzero certified gap"
        receipt = result["budget"]
        for suffix in ("requested", "started", "completed"):
            counters["oracle_calls_" + suffix] += receipt[suffix]
        counters["oracle_state_visits"] += receipt["state_visits"]
        counters["bellman_q_witness_checks"] += checks
        budget_outputs.append(dict(case=case, result=result, exact_reference_optimum=true_value,
                                   valid_incomplete_bounds=True, cpu_seconds=time.process_time()-begin,
                                   bellman_q_witness_checks=checks))
        emit(dict(stage="budget_case_verified", case=case["name"], bounds_cover_reference=True))
    return dict(cases=outputs, budget_cases=budget_outputs, counters=counters)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha", required=True)
    args = parser.parse_args()
    start = time.monotonic()
    output = None
    events = []
    used_bytes = 0
    protocol_path = Path(args.protocol).resolve()
    protocol_bytes = protocol_path.read_bytes()
    assert sha(protocol_bytes) == args.protocol_sha
    protocol = json.loads(protocol_bytes)
    assert protocol["status"] == "FROZEN_SYNTHETIC_ONLY"
    limits = protocol["resources"]
    resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_soft_seconds"], limits["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"], limits["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["file_bytes"], limits["file_bytes"]))
    resource.setrlimit(resource.RLIMIT_NOFILE, (limits["open_files"], limits["open_files"]))
    os.nice(limits["nice_increment"])
    if hasattr(os, "sched_getaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    def timeout(_signum, _frame):
        raise TimeoutError("FROZEN_RESOURCE_LIMIT")
    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    signal.alarm(limits["wall_seconds"])
    root = protocol_path.parent
    allowed_reads = {protocol_path}
    for relative in protocol["source_pins"]:
        path = (root / relative).resolve()
        assert path.parent == root
        allowed_reads.add(path)
    output_path = Path(protocol["output_root"]).resolve()
    assert output_path.parent == root
    stdlib = Path(os.__file__).resolve().parent
    def audit(event, arguments):
        if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "os.posix_spawn"):
            raise PermissionError("external process or network access forbidden")
        if event == "import" and str(arguments[0]).split(".")[0] in ("numpy", "torch"):
            raise PermissionError("model/numeric library import forbidden")
        if event != "open":
            return
        filename, mode, flags = arguments
        if isinstance(filename, int):
            assert filename in (0, 1, 2)
            return
        path = Path(filename).resolve()
        writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        allowed = path.parent == output_path if writing else (path in allowed_reads or
                    (stdlib in path.parents and "site-packages" not in path.parts))
        events.append(dict(path=str(path), writing=writing, allowed=allowed))
        if not allowed:
            raise PermissionError("unmanifested file access: " + str(path))
    sys.addaudithook(audit)
    def write_event(item):
        nonlocal used_bytes
        encoded = (json.dumps(encode(item), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if used_bytes + len(encoded) > limits["total_output_bytes"] - limits["result_reserve_bytes"]:
            raise RuntimeError("EVENT_OUTPUT_BUDGET")
        with (output_path / "CASE_LOG.jsonl").open("ab") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        used_bytes += len(encoded)
    try:
        for relative, pin in protocol["source_pins"].items():
            raw = (root / relative).read_bytes()
            assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
        assert Path(candidate.__file__).resolve() == root / "dag_oracle.py"
        assert Path(__file__).resolve() == root / "validate_synthetic.py"
        data = json.loads((root / protocol["case_file"]).read_bytes())
        assert len(data["cases"]) == protocol["case_count"]
        assert len(data["budget_cases"]) == protocol["budget_case_count"]
        output_path.mkdir(mode=0o700, exist_ok=False)
        output = output_path
        write_event(dict(stage="frozen_inputs_verified", protocol_sha256=args.protocol_sha,
                         source_pins=protocol["source_pins"], model_calls=0, real_world_graphs=0))
        details = run_cases(data, protocol, write_event)
        for relative, pin in protocol["source_pins"].items():
            raw_source = (root / relative).read_bytes()
            assert len(raw_source) == pin["bytes"] and sha(raw_source) == pin["sha256"]
        result = dict(status="SYNTHETIC_DAG_EXACT_REFERENCE_PASSED", details=details,
                      case_count=len(details["cases"]), budget_case_count=len(details["budget_cases"]),
                      actual_checkpoint_calls=0, actual_world_graphs_read=0, cloud_requests=0,
                      scientific_random_draws=0, production_actions=0)
    except BaseException as exc:
        result = dict(status="FAILED", error=dict(type=type(exc).__name__, message=str(exc),
                                                 traceback=traceback.format_exc()))
    finally:
        signal.alarm(0)
    elapsed = time.monotonic() - start
    if elapsed > limits["wall_seconds"] and result["status"] != "FAILED":
        result = dict(status="FAILED", error=dict(type="WallBudget", message="final elapsed exceeds frozen limit"))
    result.update(protocol_sha256=args.protocol_sha, source_pins=protocol["source_pins"],
                  process_cpu_seconds_total=time.process_time(), main_wall_seconds=elapsed,
                  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  open_audit=events, runtime=dict(python=sys.version, executable=sys.executable,
                  nice=os.nice(0), affinity=sorted(os.sched_getaffinity(0)),
                  numpy_imported="numpy" in sys.modules, torch_imported="torch" in sys.modules,
                  uname=tuple(os.uname())))
    raw = (json.dumps(encode(result), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > limits["result_reserve_bytes"] or used_bytes + len(raw) > limits["total_output_bytes"]:
        raw = (json.dumps(dict(status="FAILED", error="FINAL_OUTPUT_BUDGET", original_result_bytes=len(raw),
                               case_log_bytes=used_bytes, protocol_sha256=args.protocol_sha), sort_keys=True) + "\n").encode()
        result["status"] = "FAILED"
    if output is not None:
        with (output / "RESULT.json").open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    print(json.dumps(dict(status=result["status"], protocol_sha256=args.protocol_sha,
                          result_bytes=len(raw), result_sha256=sha(raw), case_log_bytes=used_bytes,
                          process_cpu_seconds_total=time.process_time(), main_wall_seconds=time.monotonic()-start)), flush=True)
    return 0 if result["status"] == "SYNTHETIC_DAG_EXACT_REFERENCE_PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
