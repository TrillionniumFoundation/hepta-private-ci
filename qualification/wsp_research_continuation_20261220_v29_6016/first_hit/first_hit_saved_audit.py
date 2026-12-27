"""One post-hoc mechanism audit of already exposed Fresh16 world 09.

Read saved actions and exact values only. No model, optimizer, RNG or value DP.
"""
import ast
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import struct
import sys
import time
import zipfile


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def packed(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display": float(value)}


def action_vector(data, n):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        need(len(archive.namelist()) == len(set(archive.namelist())) == 7,
             "original seven-field saved forward")
        raw = archive.read("actions.npy")
    need(raw[:6] == b"\x93NUMPY", "NPY magic")
    version = tuple(raw[6:8])
    need(version in ((1, 0), (2, 0), (3, 0)), "bounded NPY version")
    width = 2 if version == (1, 0) else 4
    size = int.from_bytes(raw[8:8+width], "little")
    need(size <= 4096, "header cap")
    offset = 8 + width + size
    header = ast.literal_eval(raw[8+width:offset].decode(
        "utf-8" if version == (3, 0) else "latin1"))
    need(header == {"descr": "<i8", "fortran_order": False, "shape": (n,)},
         "literal saved action vector")
    need(len(raw)-offset == n*8, "complete vector")
    return [x[0] for x in struct.iter_unpack("<q", raw[offset:])]


def stored(value):
    need(type(value) in (float, int) and math.isfinite(value), "finite stored scalar")
    if type(value) is int:
        need(int(float(value)) == value, "exact integer lift")
    return F(float(value))


def graph(raw, states, masks, count):
    n = len(states)
    need(set(raw) == {"posterior", "terminal_rewards", "edges",
                      "probability_sum_error_max"}, "complete original raw law")
    need(len(raw["posterior"]) == len(raw["terminal_rewards"]) == len(raw["edges"]) == n,
         "complete law rows")
    edges = []
    rewards = []
    for i in range(n):
        need(type(states[i]["tick"]) is int and 0 <= states[i]["tick"] <= 6,
             "original finite clock")
        need(len(masks[i]) == 6 and all(type(m) is bool for m in masks[i])
             and any(masks[i]), "literal legal mask")
        need(0 <= stored(raw["posterior"][i]) <= 1, "posterior domain")
        need(len(raw["terminal_rewards"][i]) == 6 and len(raw["edges"][i]) == 3,
             "complete action axes")
        rewards.append([stored(v) for v in raw["terminal_rewards"][i]])
        row = [None]*6
        for a in (1, 2, 3):
            source = raw["edges"][i][a-1]
            need(type(source) is list, "literal edge list")
            if not masks[i][a]:
                need(not source, "no illegal edges")
                continue
            need(0 < len(source) <= 64, "bounded legal row")
            converted = []
            for p, child, fee in source:
                need(type(child) is int and i < child < n and
                     states[child]["tick"] == states[i]["tick"]+1, "strict original DAG")
                p, fee = stored(p), stored(fee)
                need(p >= 0 and fee >= 0, "nonnegative probability and fee")
                converted.append((p, child, fee))
            total = sum((p for p, _, _ in converted), F(0))
            need(total > 0, "positive row mass")
            row[a] = [(p/total, child, fee) for p, child, fee in converted]
            count["raw_law_edges_checked"] += len(converted)
        edges.append(row)
    count["raw_laws_checked"] += 1
    return edges, rewards


def first_hit(start, changed, actions, edges, count):
    count["first_hit_passes"] += 1
    need(count["first_hit_passes"] <= 6, "six predeclared prefix passes")
    mass = [F(0)]*len(actions)
    mass[start] = F(1)
    hit = {d: F(0) for d in changed}
    terminal = F(0)
    prefix = []
    traversed = 0
    for i in range(start, len(actions)):
        if mass[i] == 0:
            continue
        prefix.append(i)
        count["positive_prefix_rows"] += 1
        if i in changed:
            hit[i] += mass[i]
        elif actions[i] in (0, 4, 5):
            terminal += mass[i]
        else:
            for p, child, fee in edges[i][actions[i]]:
                mass[child] += mass[i]*p
                traversed += 1
                count["prefix_edge_updates"] += 1
    need(terminal + sum(hit.values(), F(0)) == 1, "complete stopped probability mass")
    return {"hit": hit, "terminal_without_hit": terminal,
            "positive_prefix_indices": prefix, "traversed_edges": traversed}


def main():
    protocol_path, expected_protocol_sha, archive_path, output_path = sys.argv[1:]
    protocol_raw = Path(protocol_path).read_bytes()
    need(sha(protocol_raw) == expected_protocol_sha, "frozen diagnostic protocol")
    protocol = json.loads(protocol_raw)
    out = Path(output_path)
    out.mkdir(parents=True, exist_ok=False)
    (out/"CLAIM.json").write_text(json.dumps({"execution_key": protocol["execution_key"],
        "protocol_sha256": expected_protocol_sha, "automatic_retry": False})+"\n")
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024*1024, 256*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024*1024, 4*1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    start_cpu, start_wall = time.process_time(), time.monotonic()
    result = {"schema": "hepta.saved.first-hit-mechanism-audit.v1",
              "execution_key": protocol["execution_key"], "status": "FAILED",
              "analysis_is_post_hoc": True, "quality_admission": False,
              "candidate_selection_or_modification": False}
    count = {"Actor_calls": 0, "head_calls": 0, "DP_value_passes": 0,
             "optimizer_calls": 0, "RNG_calls": 0, "model_reads": 0,
             "raw_laws_checked": 0, "raw_law_edges_checked": 0,
             "first_hit_passes": 0, "positive_prefix_rows": 0,
             "prefix_edge_updates": 0, "local_saved_value_backups": 0}
    try:
        need(sha(Path(__file__).read_bytes()) == protocol["worker_sha256"], "worker identity")
        archive_raw = Path(archive_path).read_bytes()
        need(len(archive_raw) == protocol["archive"]["bytes"] and
             sha(archive_raw) == protocol["archive"]["sha256"], "original archive identity")
        content = {}
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
            need(len(archive.namelist()) == len(set(archive.namelist())) == 315,
                 "unchanged original archive extent")
            for member in protocol["members"]:
                b = archive.read(member["path"])
                need(len(b) == member["bytes"] and sha(b) == member["sha256"], member["path"])
                content[member["path"]] = b
        prefix = "event/run/private/world_09/"
        data = json.loads(gzip.decompress(content[prefix+"INPUTS.json.gz"]))
        need(set(data) == {"masks", "public", "raw_laws", "root", "states"}, "input schema")
        states, masks, root = data["states"], data["masks"], data["root"]
        n = len(states)
        need(n == 420 and root == 0 and len(masks) == n, "fixed exposed world")
        arms = ("r3", "accepted_lp")
        actions = {a: action_vector(content[prefix+a+"_ORIGINAL_FORWARD.npz"], n) for a in arms}
        for a in arms:
            need(all(0 <= x < 6 and masks[i][x] for i, x in enumerate(actions[a])), "saved legal actions")
        changed = [i for i in range(n) if actions[arms[0]][i] != actions[arms[1]][i]]
        need(len(changed) == 1, "previous audit's one action change")
        enc = json.loads(gzip.decompress(content[prefix+"ALL_EXACT_VALUES.json.gz"]))
        values = {}
        for law in ("learned", "independent"):
            values[law] = {}
            for a in arms:
                seq = enc["values"][law][a]
                need(len(seq) == n, "complete exact saved values")
                values[law][a] = []
                for numerator, denominator in seq:
                    nu, de = int(numerator, 16), int(denominator, 16)
                    need(de > 0, "positive exact denominator")
                    values[law][a].append(F(nu, de))
        law_results = {}
        for law in ("learned", "independent"):
            edges, rewards = graph(data["raw_laws"][law], states, masks, count)
            base, new = values[law][arms[0]], values[law][arms[1]]
            delta = [b-a for a, b in zip(base, new)]
            need([i for i, d in enumerate(delta) if d != 0] == [37, 96], "existing local differences")
            local = []
            for i in changed:
                backups = {}
                for a in arms:
                    action = actions[a][i]
                    v = values[law][a]
                    backed = rewards[i][action] if action in (0, 4, 5) else sum(
                        (p*(v[ch]-fee) for p, ch, fee in edges[i][action]), F(0))
                    count["local_saved_value_backups"] += 1
                    need(backed == v[i], "original local Bellman value")
                    backups[a] = {"action": action, "value": packed(v[i]),
                        "terminal": action in (0, 4, 5),
                        "edges": [] if action in (0, 4, 5) else [
                            {"probability": packed(p), "child": ch, "fee": packed(fee)}
                            for p, ch, fee in edges[i][action]]}
                local.append({"state": i, "delta": packed(delta[i]), "arms": backups})
            starts = []
            for state in (root, 37, 96):
                prefix_result = first_hit(state, changed, actions["r3"], edges, count)
                predicted = sum((prefix_result["hit"][d]*delta[d] for d in changed), F(0))
                need(predicted == delta[state], "exact stopped first-hit identity")
                starts.append({"state": state, "first_hit_probabilities": {
                    str(d): packed(p) for d, p in prefix_result["hit"].items()},
                    "terminal_without_hit": packed(prefix_result["terminal_without_hit"]),
                    "positive_prefix_indices": prefix_result["positive_prefix_indices"],
                    "traversed_edges": prefix_result["traversed_edges"],
                    "predicted_value_delta": packed(predicted), "saved_value_delta": packed(delta[state]),
                    "exact_identity": True})
            law_results[law] = {"local_changed_action_backups": local, "starts": starts}
        need(count["first_hit_passes"] == 6 and count["local_saved_value_backups"] == 4,
             "fixed small analysis extent")
        need(sha(Path(archive_path).read_bytes()) == protocol["archive"]["sha256"],
             "original archive unchanged")
        result.update(status="COMPLETE", states=n, root=root, changed_action_states=changed,
            changed_action_names=[{"state": i, "before": protocol["action_names"][actions["r3"][i]],
                "after": protocol["action_names"][actions["accepted_lp"][i]]} for i in changed],
            laws=law_results, exact_stopped_identities=6, original_archive_unchanged=True,
            proof_scope="Two fixed saved laws and two fixed policies; no generalization or optimality claim")
    except Exception as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        result.update(counters=count, CPU_seconds=time.process_time()-start_cpu,
                      wall_seconds=time.monotonic()-start_wall,
                      maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        (out/"RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
        print(json.dumps({"status": result["status"], "result_sha256": sha((out/"RESULT.json").read_bytes()),
                          "CPU_seconds": result["CPU_seconds"], "counters": count}))
    return 0 if result["status"] == "COMPLETE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
