"""Post hoc exact policy diagnostics for all 24 already captured candidates.

No forward, optimizer, parameter application, or policy-value solve is called.
Full stored values are checked by local Bellman identities and by separately
propagating root occupancy. Fixed-goal mismatch is separated from unsafe A0.
"""
import time
ENTRY = time.monotonic()
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import shutil
import stat
import struct
import sys
import traceback
import zipfile
from collections import deque
from fractions import Fraction as F

H = None
INPUTS = {}
WORK = {"new_NN": 0, "new_optimizer_or_QR": 0, "new_parameter_edits": 0,
        "new_policy_value_solves": 0, "baseline_Bellman_rows_checked": 0,
        "candidate_Bellman_rows_checked": 0, "exact_action_edge_terms": 0,
        "occupancy_propagations": 0, "occupancy_edge_terms": 0,
        "all_state_difference_identities": 0, "root_performance_identities": 0}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pinned(path, expected):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "unique ordinary input")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, k) == getattr(after, k) for k in fields), "unchanged input path metadata before and after complete-SHA read")
    pin = {"bytes": len(raw), "sha256": sha(raw)}
    need(pin == {k: expected[k] for k in pin} and len(raw) == before.st_size, "full exact input pin")
    old = INPUTS.setdefault(str(path), pin)
    need(old == pin, "one immutable input identity")
    return raw


def write(path, value, raw=False):
    data = value if raw else (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    need(path.read_bytes() == data, "complete own-output readback")
    return {"bytes": len(data), "sha256": sha(data)}


def exact_float(value):
    need(type(value) in (float, int) and math.isfinite(value), "finite original numeric value")
    return F.from_float(float(value))


def action_value(graph, state, action, values):
    need(type(action) is int and 0 <= action < 6 and graph["masks"][state][action], "legal selected action")
    if action in (0, 4, 5):
        return exact_float(graph["terminal"][state][action])
    total = F(0)
    for probability, successor, fee in graph["edges"][state][action - 1]:
        p = exact_float(probability)
        need(p >= 0 and type(successor) is int and 0 <= successor < len(values), "nonnegative bound transition")
        total += p * (values[successor] - exact_float(fee))
        WORK["exact_action_edge_terms"] += 1
    return total


def derive_family(graph, baseline_actions, baseline, score_bytes):
    n = len(baseline)
    scores = list(struct.iter_unpack("<6d", score_bytes))
    need(len(scores) == n and len(graph["masks"]) == n, "full source score extent")
    terminal, cover, safe, advantages = [], [], [], []
    for state in range(n):
        mask = graph["masks"][state]
        need(len(mask) == 6 and all(type(x) in (bool, int) and x in (0, 1) for x in mask), "complete binary legal mask")
        legal_terminal = [a for a in (0, 4, 5) if mask[a]]
        need(legal_terminal and all(math.isfinite(x) for x in scores[state]), "finite source score and terminal availability")
        winner = max(legal_terminal, key=lambda a: (scores[state][a], -a))
        terminal.append(winner)
        covered = {winner} | {a for a in (1, 2, 3) if mask[a]}
        cover.append(sum(1 << a for a in covered))
        row = [action_value(graph, state, a, baseline) - baseline[state] if a in covered else None for a in range(6)]
        advantages.append(row)
        safe.append(sum(1 << a for a in covered if row[a] >= 0))
        need(row[baseline_actions[state]] == 0, "exact original KEEP Bellman row")
        WORK["baseline_Bellman_rows_checked"] += 1
    initial = graph["initial"]
    queue, seen, predecessor = deque([initial]), {initial}, {}
    target = None
    while queue:
        state = queue.popleft()
        action = next((a for a, v in enumerate(advantages[state]) if v is not None and v > 0), None)
        if action is not None:
            target = (state, action)
            break
        for action in (1, 2, 3):
            if safe[state] & (1 << action):
                for edge_index, (p, successor, _) in enumerate(graph["edges"][state][action - 1]):
                    if p > 0 and successor not in seen:
                        seen.add(successor)
                        predecessor[successor] = (state, action, edge_index, exact_float(p))
                        queue.append(successor)
    need(target is not None, "original strict positive family exists")
    required = [None] * n
    cursor, action = target
    required[cursor] = action
    bound, path = advantages[cursor][action], []
    while cursor != initial:
        need(cursor in predecessor and len(path) < 6, "same bounded first predecessor path")
        state, action, edge_index, probability = predecessor[cursor]
        need(required[state] is None, "acyclic original goal path")
        required[state] = action
        path.append({"state": state, "action": action, "edge_index": edge_index, "successor": cursor, "probability": H.scalar(probability)})
        bound *= probability
        cursor = state
    path.reverse()
    return {"terminal_winners": terminal, "cover_masks": cover, "safe_masks": safe,
            "required_actions": required, "target": {"state": target[0], "action": target[1]},
            "path": path, "strict_root_lower_bound": H.scalar(bound),
            "advantages": [[None if x is None else H.scalar(x) for x in row] for row in advantages]}, advantages


def diagnose_point(graph, family, advantages, actions0, before, item, native, after, output):
    n, root = len(before), graph["initial"]
    gate = native["gate"]
    policy = gate["candidate_actions"]
    need(len(policy) == n and len(after) == n and gate["parent_actions"] == actions0, "complete native policy extent")
    delta = [b - a for a, b in zip(before, after)]
    need(H.unscalar(item["root_gain"]) == delta[root], "previous exact root gain")
    original_bound = H.unscalar(family["strict_root_lower_bound"])
    need(original_bound == H.unscalar(item["original_family_root_lower_bound"]), "original BFS bound reconstruction")
    outside_cover, unsafe, wrong_goal = [], [], []
    local, compensation = [], []
    for state, action in enumerate(policy):
        need(action_value(graph, state, action, after) == after[state], "stored candidate Bellman row identity")
        WORK["candidate_Bellman_rows_checked"] += 1
        advantage = action_value(graph, state, action, before) - before[state]
        future_gain = F(0)
        if action in (1, 2, 3):
            for probability, successor, _ in graph["edges"][state][action - 1]:
                future_gain += exact_float(probability) * delta[successor]
        need(delta[state] == advantage + future_gain, "exact all-state Bellman difference identity")
        WORK["all_state_difference_identities"] += 1
        local.append(advantage)
        compensation.append(future_gain)
        if not family["cover_masks"][state] & (1 << action):
            outside_cover.append(state)
        if advantage < 0:
            unsafe.append(state)
        required = family["required_actions"][state]
        if required is not None and action != required:
            wrong_goal.append(state)
    violations = sorted(set(outside_cover) | set(unsafe) | set(wrong_goal))
    need(violations == item["strict_family_membership_violations"], "exact partition of prior family violation")
    negative = [i for i, d in enumerate(delta) if d < 0]
    need(negative == item["negative_states"] and (delta[root] > 0 and not negative) == item["native_value_accepted"], "prior complete value decision")
    occupancy = [F(0)] * n
    occupancy[root] = F(1)
    for state in graph["order"]:
        action = policy[state]
        if action in (1, 2, 3):
            for probability, successor, _ in graph["edges"][state][action - 1]:
                occupancy[successor] += occupancy[state] * exact_float(probability)
                WORK["occupancy_edge_terms"] += 1
    WORK["occupancy_propagations"] += 1
    contributions = [p * a for p, a in zip(occupancy, local)]
    need(sum(contributions, F(0)) == delta[root], "exact complete root performance difference")
    WORK["root_performance_identities"] += 1
    rows = [{"state": i, "original_action": actions0[i], "candidate_action": policy[i],
             "original_local_advantage": H.scalar(local[i]), "successor_value_compensation": H.scalar(compensation[i]),
             "value_gain": H.scalar(delta[i]), "root_occupancy": H.scalar(occupancy[i]),
             "root_contribution": H.scalar(contributions[i])} for i in range(n)]
    complete = {"tag": item["tag"], "rows": rows}
    pin = write(output / "complete_states" / (item["tag"] + ".json"), complete)
    return {"tag": item["tag"], "world": item["world"], "algorithm": item["algorithm"], "step": item["step"],
            "original_P_pass": item["original_P_pass"], "value_accepted": item["native_value_accepted"],
            "strict_family_accept": item["strict_family_accept"], "outside_cover": outside_cover,
            "negative_local_advantage_states": unsafe,
            "negative_local_advantage_but_nondecreasing_value_states": [i for i in unsafe if delta[i] >= 0],
            "fixed_goal_mismatch_states": wrong_goal, "all_family_violations": violations,
            "negative_value_states": negative, "root_original_action": actions0[root],
            "root_candidate_action": policy[root], "root_required_action": family["required_actions"][root],
            "root_local_advantage": H.scalar(local[root]), "root_successor_value_compensation": H.scalar(compensation[root]),
            "root_gain": H.scalar(delta[root]), "root_gain_display": float(delta[root]),
            "root_covered_advantages": family["advantages"][root],
            "root_negative_contributions": [i for i, x in enumerate(contributions) if x < 0],
            "root_positive_contributions": [i for i, x in enumerate(contributions) if x > 0],
            "stored_delta_squared_norm": native["candidate_budget"]["head_anchor_squared_distance"],
            "candidate_sha256": item["candidate_sha256"], "all_states": pin}


def costs():
    return {"process_CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - ENTRY,
            "max_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}


def timeout(_signum, _frame):
    raise TimeoutError("fixed whole-owner wall watchdog")


def main():
    global H
    resource.setrlimit(resource.RLIMIT_CPU, (13, 15))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 30 - (time.monotonic() - ENTRY)))
    output, reserve, error = None, None, None
    result = {"schema": "hepta.all24.exact-policy-diagnosis.owner.v1", "complete": False,
              "scope": "post-hoc all already seen fixed points; no new policy-value solve, model edit or population inference"}
    try:
        need(len(sys.argv) == 3 and sys.flags.optimize == 0 and sys.flags.dont_write_bytecode and sys.version_info[:3] == (3, 14, 4), "fixed Python invocation")
        protocol_path = Path(sys.argv[1])
        protocol_raw = protocol_path.read_bytes()
        need(sha(protocol_raw) == sys.argv[2], "frozen protocol identity")
        protocol = json.loads(protocol_raw)
        need(protocol["status"] == "FROZEN_AFTER_STATIC_REVIEW" and protocol["scientific_execution_authorized"] is True, "authorized fixed diagnosis")
        root = protocol_path.parent
        need(str(root) == protocol["remote_root"] and Path(__file__).resolve() == root / "diagnose_once.py", "fixed owned root")
        child_path = Path(f"/proc/{os.getpid()}/task/{os.getpid()}/children")
        need(child_path.read_text().strip() == "", "no child processes in read-only single-process study")
        for name, pin in protocol["sources"].items():
            need(Path(name).name == name, "flat source name")
            read_pinned(root / name, pin)
        hp = root / "legacy_helpers_v1.py"
        spec = importlib.util.spec_from_file_location("qualified_dyadic_helpers", hp)
        H = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(H)
        need(sys.executable == protocol["python"]["path"], "bound executable spelling")
        read_pinned(sys.executable, protocol["python"])
        space = {"device": root.stat().st_dev, "free_bytes": shutil.disk_usage(root).free}
        need(space["device"] == 66306 and space["free_bytes"] >= 64 * (1 << 20), "fixed evidence volume and physical capacity")
        result["initial_storage"] = space
        output_path = root / "actual_v1"
        output_path.mkdir(mode=0o700)
        output = output_path
        reserve = output / "FAILURE_RECEIPT_RESERVE.bin"
        reserve_pin = write(reserve, hashlib.shake_256(b"hepta.all24.policy-diagnosis.reserve.v1").digest(1 << 20), raw=True)
        allocated = reserve.stat().st_blocks * 512
        need(allocated >= 1 << 20, "physical receipt reserve allocated")
        result["physical_reserve"] = {**reserve_pin, "allocated_bytes": allocated, "released_before_snapshot": False}
        write(output / "PROTOCOL_FROZEN.json", protocol_raw, raw=True)
        for name, pin in protocol["sources"].items():
            write(output / "source" / name, read_pinned(root / name, pin), raw=True)
        quality_root = Path(protocol["quality_root"])
        quality = H.parse(read_pinned(quality_root / "QUALITY_RESULT.json", protocol["quality_result"]))
        owner = H.parse(read_pinned(quality_root / "OWNER_RESULT.json", protocol["quality_owner"]))
        need(owner["complete"] is True and owner["quality"]["sha256"] == protocol["quality_result"]["sha256"], "prior full qualification complete")
        expected = [(w, a, k) for w in ("IID_000", "IID_001") for a in ("dual_pgd", "dual_fista", "dual_cyclic_coordinate") for k in (16, 256, 4096, 16384)]
        need([(r["world"], r["algorithm"], r["step"]) for r in quality["results"]] == expected, "all original 24 points without selection")
        world_cache, summaries = {}, []
        for item in quality["results"]:
            need(item["tag"] == item["world"] + "__" + item["algorithm"] + "__" + str(item["step"]), "fixed flat candidate tag")
            values = H.parse(read_pinned(quality_root / "checked_values" / (item["tag"] + ".json"), item["independent_values"]))
            before = [H.unscalar(v) for v in values["parent"]]
            after = [H.unscalar(v) for v in values["candidate"]]
            world = item["world"]
            if world not in world_cache:
                wp = protocol["worlds"][world]
                source = Path(protocol["original_inputs_root"]) / world
                graph = H.parse(read_pinned(source / "GRAPH.json", wp["GRAPH.json"]))
                n = len(graph["states"])
                need(n == wp["states"] and len(before) == n and len(graph["order"]) == n and sorted(graph["order"]) == list(range(n)), "complete fixed DAG extent")
                rank = {state: i for i, state in enumerate(graph["order"])}
                for state in range(n):
                    for edges in graph["edges"][state]:
                        for probability, successor, fee in edges:
                            need(type(successor) is int and successor in rank and rank[successor] > rank[state], "all graph edges follow fixed DAG")
                            need(exact_float(probability) >= 0, "nonnegative stored edge")
                            exact_float(fee)
                actions_raw = read_pinned(source / "ORIGINAL_KEEP_actions.i64le", wp["ORIGINAL_KEEP_actions.i64le"])
                need(len(actions_raw) == 8 * n, "complete parent actions")
                actions0 = list(struct.unpack("<" + "q" * n, actions_raw))
                score_raw = read_pinned(source / "ORIGINAL_KEEP_scores.f64le", wp["ORIGINAL_KEEP_scores.f64le"])
                family, advantages = derive_family(graph, actions0, before, score_raw)
                write(output / "families" / (world + ".json"), family)
                world_cache[world] = (graph, actions0, before, family, advantages)
            graph, actions0, first_before, family, advantages = world_cache[world]
            need(before == first_before, "one exact parent value vector per world")
            native = H.verify_raw_payload(read_pinned(quality_root / "logs" / (item["tag"] + ".stdout"), item["report"]))
            need(native["candidate_sha256"] == item["candidate_sha256"] and native["accepted"] == item["native_value_accepted"], "same previously captured native outcome")
            summaries.append(diagnose_point(graph, family, advantages, actions0, before, item, native, after, output))
        need(len(summaries) == 24 and WORK["occupancy_propagations"] == 24, "all fixed diagnostics complete")
        write(output / "SAFE_SUMMARY.json", {"status": "COMPLETE_ALL24_POSTHOC_POLICY_DIAGNOSIS", "results": summaries, "work": WORK})
        for path, pin in tuple(INPUTS.items()):
            read_pinned(path, pin)
        need(protocol_path.read_bytes() == protocol_raw and child_path.read_text().strip() == "", "same protocol and no children")
        result["all_diagnostics_and_inputs_verified"] = True
    except BaseException:
        error = traceback.format_exc()
        result["failure"] = error
        if reserve is not None and reserve.exists():
            reserve.unlink()
            result.setdefault("physical_reserve", {})["released_before_snapshot"] = True
        if output is not None:
            write(output / "FAILURE.json", {"failure": error, "cost_so_far": costs(), "work": WORK})
    try:
        archive_pin = None
        if output is not None:
            if reserve is not None and reserve.exists():
                reserve.unlink()
                result["physical_reserve"]["released_before_snapshot"] = True
            write(output / "PHYSICAL_RESERVE_RECEIPT.json", result.get("physical_reserve", {}))
            write(output / "INPUT_BINDINGS.json", INPUTS)
            members = sorted(f for f in output.rglob("*") if f.is_file())
            manifest = [{"path": str(f.relative_to(output)), "bytes": f.stat().st_size, "sha256": sha(f.read_bytes())} for f in members]
            write(output / "OUTPUT_MANIFEST.json", {"members": manifest})
            archive = output / "COMPLETE_OR_FAILED_PRIVATE.zip"
            with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for f in members + [output / "OUTPUT_MANIFEST.json"]:
                    z.write(f, str(f.relative_to(output)))
            with archive.open("rb") as handle:
                os.fsync(handle.fileno())
            directory_fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            with zipfile.ZipFile(archive) as z:
                need(z.testzip() is None, "complete archive readback")
                for member in z.namelist():
                    need(z.read(member) == (output / member).read_bytes(), "complete archived member equality")
            archive_raw = archive.read_bytes()
            archive_pin = {"bytes": len(archive_raw), "sha256": sha(archive_raw), "path": str(archive), "members": len(members) + 1}
        final = costs()
        complete = error is None and result.get("all_diagnostics_and_inputs_verified") is True and archive_pin is not None and result.get("physical_reserve", {}).get("released_before_snapshot") is True and final["process_CPU_seconds"] <= 12 and final["wall_seconds"] <= 25
        result.update(complete=complete, status="COMPLETE_EXACT_DIAGNOSIS" if complete else "FAILED_OR_INCOMPLETE_RETAINED",
                      complete_cost_through_bulk_archive_readback=final, work=WORK, archive=archive_pin,
                      excluded_tail="only final small owner receipt/readback/stdout and exit; no child work")
        if output is not None:
            write(output / "RESULT.json", result)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 0 if complete else 1
    except BaseException:
        print(json.dumps({"status": "FINAL_RECEIPT_FAILURE", "failure": traceback.format_exc(), "prior_result": result}, sort_keys=True))
        return 1


if __name__ == "__main__":
    sys.exit(main())
