"""One exact graph-likelihood diagnostic; no policy, PMF, LP, DP value or model."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import gzip
import json
import math
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

HERE = Path(__file__).resolve().parent
EXACT = {}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def identity(q):
    a, b = abs(q.numerator), q.denominator
    left = a.to_bytes(max(1, (a.bit_length() + 7) // 8), "big")
    right = b.to_bytes(max(1, (b.bit_length() + 7) // 8), "big")
    return sha256(struct.pack(">BII", int(q < 0), len(left), len(right)) + left + right).hexdigest()


def record(q):
    need(type(q) is F and max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= 65536, "rational extent")
    key = identity(q)
    EXACT[key] = {"negative": q < 0, "numerator_hex": format(abs(q.numerator), "x"), "denominator_hex": format(q.denominator, "x")}
    n, d = q.numerator * (1 << 64), q.denominator
    return {"sha256": key, "Q64": [n // d, -((-n) // d)]}


def read_fraction(raw, offset):
    need(offset + 9 <= len(raw), "fraction header")
    sign, n, d = struct.unpack_from(">BII", raw, offset)
    offset += 9
    need(sign in (0, 1) and 1 <= n <= 8192 and 1 <= d <= 8192 and offset + n + d <= len(raw), "fraction widths")
    left, right = raw[offset:offset + n], raw[offset + n:offset + n + d]
    need((n == 1 or left[0] != 0) and right[0] != 0, "canonical integer")
    a, b = int.from_bytes(left, "big"), int.from_bytes(right, "big")
    need(math.gcd(a, b) == 1 and not (a == 0 and sign), "canonical fraction")
    return F(-a if sign else a, b), offset + n + d


def read_slots(raw):
    magic, first, count, width = struct.unpack_from("<8sIII", raw)
    need(magic == b"HPTGEV1\0" and width == 1 and count <= 209, "fixed closure slot header")
    rows, offset = [], 20
    for _ in range(count):
        value, offset = read_fraction(raw, offset)
        rows.append(value)
    need(offset == len(raw), "slot trailing bytes")
    return first, rows


def write(path, value):
    raw = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    need(len(raw) <= 32 * 1024**2, "output bound")
    with path.open("xb") as f:
        f.write(raw)
    return pin(raw)


def main(args):
    start, cpu = time.monotonic(), time.process_time()
    pr = args.protocol.read_bytes()
    protocol = json.loads(pr)
    need(pin(Path(__file__).read_bytes()) == protocol["source"], "source differs")
    need(pin((HERE / "POTENTIAL_PROOF.zh.md").read_bytes()) == protocol["proof"], "proof differs")
    signal.alarm(protocol["compute"]["wall_seconds"])
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["compute"]["CPU_soft_seconds"], protocol["compute"]["CPU_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["compute"]["address_space_bytes"], protocol["compute"]["address_space_bytes"]))
    need(not args.output.exists(), "output directory must be new")
    args.output.mkdir()
    archive = args.archive.read_bytes()
    need(pin(archive) == protocol["input_archive"], "archive differs")
    with zipfile.ZipFile(args.archive) as z:
        mr = z.read("MANIFEST.json")
        need(pin(mr) == protocol["input_manifest"], "manifest differs")
        manifest = json.loads(mr)
        need(len(z.namelist()) == len(set(z.namelist())), "duplicate archive member")
        need(set(z.namelist()) == set(manifest["files"]) | {"MANIFEST.json"}, "archive names")
        files = {}
        for name, expected in manifest["files"].items():
            raw = z.read(name)
            need(pin(raw) == expected, "archive member differs: " + name)
            files[name] = raw
    program = json.loads(files["PROGRAM.private.json"])
    layout = json.loads(files["CLOSURE_LAYOUT.private.json"])
    keys = json.loads(files["AUGMENTED_KEYS.private.json"])
    world = json.loads(gzip.decompress(files["world.json.gz"]))
    preconditions = json.loads(files["PRECONDITIONS.json"])
    need(preconditions["all_learned_continuation_probabilities_strictly_positive"], "inherited support fact missing")
    scalars = []
    for ordinal, part in enumerate(layout["parts"]):
        need(pin(files[part["file"]]) == {k: part[k] for k in ("bytes", "sha256")}, "closure part pin")
        first, rows = read_slots(files[part["file"]])
        need(first == 209 * ordinal == part["first_row"] and len(rows) == part["rows"], "closure indices")
        scalars.extend(rows)
    need(layout["all_parts_required"] and len(layout["parts"]) == 4 and len(scalars) == layout["scalar_count"] == 833, "closure extent")
    nodes = program["nodes"]
    need(len(nodes) == len(layout["nodes"]) == len(keys) == 396, "node extent")
    ids = {(row["state"], F(row["fee"])): i for i, row in enumerate(nodes)}
    need(len(ids) == 396, "state fee aliases")
    law1 = world["raw_laws"]["independent"]
    edges, used, terminal, blocks = [], [], [], {}
    correction = F(0)
    events, observation_ids = [], []
    for i, (node, fixed) in enumerate(zip(nodes, layout["nodes"])):
        state, fee = node["state"], F(node["fee"])
        need([state, fixed["fee"]] == keys[i], "augmented key")
        need(state == fixed["state"] and fee == F(fixed["fee"]), "node identity")
        need(node["tick"] == fixed["tick"] == world["states"][state]["tick"] and fixed["reachable"] is True, "node tick")
        need(0 <= node["tick"] <= 6 and fee >= 0, "node range")
        legal = sorted(fixed["legal"])
        need(set(legal) == {0, 4, 5} | {int(a) for a in node["branches"]}, "legal actions")
        need(node["legal_mask"] == sum(1 << a for a in legal), "legal mask")
        need(set(fixed["edges"]) == set(node["branches"]), "branch actions")
        observable = json.dumps(world["states"][state], sort_keys=True, separators=(",", ":"), allow_nan=False)
        observation_ids.append(sha256(observable.encode()).hexdigest())
        block = (observable, str(fee), node["tick"], node["legal_mask"])
        blocks.setdefault(block, []).append(i)
        p0_terminal = scalars[fixed["positive_index"]]
        p1_terminal = F(float(law1["posterior"][state]))
        used.append(fixed["positive_index"])
        need(0 <= p0_terminal <= 1 and 0 <= p1_terminal <= 1, "terminal posterior range")
        terminal.append({"node": i, "fee": record(fee), "positive_primary": record(p0_terminal),
                         "positive_secondary": record(p1_terminal), "equal": p0_terminal == p1_terminal,
                         "calls_if_terminal": node["tick"] + 1})
        for action_text in sorted(node["branches"], key=int):
            action = int(action_text)
            need(action in (1, 2, 3), "continuation action")
            declared = node["branches"][action_text]
            fixed_edges = fixed["edges"][action_text]
            secondary = law1["edges"][state][action - 1]
            need(len(declared) == len(fixed_edges) == len(secondary) and declared, "edge row extent")
            p1_raw = [F(float(row[0])) for row in secondary]
            total = sum(p1_raw, F(0))
            need(total > 0 and all(p >= 0 for p in p1_raw), "secondary stochastic input")
            correction = max(correction, abs(total - 1))
            aggregate = {}
            for ordinal, (declaration, fixed_edge, row, raw) in enumerate(zip(declared, fixed_edges, secondary, p1_raw)):
                child = declaration["child"]
                need(fixed_edge["child"] == child == ids[(row[1], fee + F(float(row[2])))], "same control child")
                need(i < child < len(nodes) and nodes[child]["tick"] == node["tick"] + 1 and F(nodes[child]["fee"]) >= fee, "DAG edge")
                p0, p1 = scalars[fixed_edge["probability_index"]], raw / total
                used.append(fixed_edge["probability_index"])
                need(0 <= p0 <= 1 and 0 <= p1 <= 1, "probability range")
                event = {"index": len(events), "parent": i, "action": action, "ordinal": ordinal,
                         "child": child, "emission_metadata_only": declaration["emission"],
                         "primary_slot": fixed_edge["probability_index"], "p0": p0, "p1": p1,
                         "support": ("positive" if p0 else "zero") + "_" + ("positive" if p1 else "zero")}
                events.append(event)
                group = aggregate.setdefault(child, {"p0": F(0), "p1": F(0), "events": []})
                group["p0"] += p0
                group["p1"] += p1
                group["events"].append(event["index"])
            need(sum(x["p0"] for x in aggregate.values()) == sum(x["p1"] for x in aggregate.values()) == 1, "stochastic row")
            for child, group in sorted(aggregate.items()):
                p0, p1 = group["p0"], group["p1"]
                edges.append({"index": len(edges), "parent": i, "action": action, "child": child,
                              "events": group["events"], "p0": p0, "p1": p1,
                              "support": ("positive" if p0 else "zero") + "_" + ("positive" if p1 else "zero")})
    need(sorted(used) == list(range(833)) and len(events) == 437, "complete closure use")
    need(nodes[0]["state"] == 0 and nodes[0]["tick"] == 0 and F(nodes[0]["fee"]) == 0, "root")
    incoming = [[] for _ in nodes]
    for edge in edges:
        incoming[edge["child"]].append(edge["index"])
    need(not incoming[0], "root has no incoming edge")
    paths, secondary_paths = [None] * len(nodes), [None] * len(nodes)
    mass0, mass1, rho = [None] * len(nodes), [None] * len(nodes), [None] * len(nodes)
    paths[0], secondary_paths[0] = (), ()
    mass0[0] = mass1[0] = rho[0] = F(1)
    for v in sorted(range(1, len(nodes)), key=lambda j: (nodes[j]["tick"], j)):
        candidates = []
        secondary_candidates = []
        for edge_id in incoming[v]:
            edge = edges[edge_id]
            u = edge["parent"]
            if paths[u] is not None and edge["p0"] > 0:
                candidates.append((paths[u] + (edge_id,), mass0[u] * edge["p0"], mass1[u] * edge["p1"]))
            if secondary_paths[u] is not None and edge["p1"] > 0:
                secondary_candidates.append(secondary_paths[u] + (edge_id,))
        if candidates:
            paths[v], mass0[v], mass1[v] = min(candidates)
            rho[v] = mass1[v] / mass0[v]
            need(len(paths[v]) == nodes[v]["tick"] and rho[v] >= 0, "canonical primary path")
        if secondary_candidates:
            secondary_paths[v] = min(secondary_candidates)
            need(len(secondary_paths[v]) == nodes[v]["tick"], "canonical secondary path")
    classes = ("positive_positive", "positive_zero", "zero_positive", "zero_zero")
    event_counts = Counter(e["support"] for e in events)
    aggregate_counts = Counter(e["support"] for e in edges)
    aliases = [ids for ids in blocks.values() if len(ids) > 1]
    precheck = {
        "schema": "hepta-two-law-potential-input-precheck-v1",
        "nodes": len(nodes), "original_event_edges": len(events), "aggregated_control_edges": len(edges),
        "all833_closure_scalars_consumed_once": True,
        "aggregation": "sum exact probabilities over (parent, action, child) before potential check",
        "event_support": {k: event_counts[k] for k in classes},
        "aggregated_support": {k: aggregate_counts[k] for k in classes},
        "primary_reachable": sum(x is not None for x in paths),
        "secondary_reachable": sum(x is not None for x in secondary_paths),
        "root_rho": record(rho[0]), "observable_state_fee_blocks": len(blocks),
        "observable_state_fee_aliases": aliases,
        "in_degree_histogram": dict(sorted(Counter(map(len, incoming)).items())),
        "merge_nodes": sum(len(x) > 1 for x in incoming),
        "normalization_correction_max_secondary": record(correction),
        "terminal_posterior_differences": sum(not row["equal"] for row in terminal),
        "terminal_distribution_inferred_from_control_potential": False,
        "no_policy_evaluation_or_optimization": True,
    }
    precheck_pin = write(args.output / "PRECHECK.json", precheck)
    need(all(path is not None for path in paths), "source not fully primary reachable; PRECHECK retained, no theorem claimed")
    need(all(e["p0"] > 0 for e in events), "actual support contradicts frozen inherited positive support fact")
    checks, failures = [], []
    for edge in edges:
        u, v = edge["parent"], edge["child"]
        residual = rho[v] * edge["p0"] - rho[u] * edge["p1"]
        checks.append({"edge": edge["index"], "parent": u, "action": edge["action"], "child": v,
                       "events": edge["events"], "support": edge["support"],
                       "primary_probability": record(edge["p0"]), "secondary_probability": record(edge["p1"]),
                       "parent_rho": record(rho[u]), "child_rho": record(rho[v]),
                       "residual": record(residual), "equal_exactly": residual == 0})
        if residual:
            failures.append(edge["index"])

    def walk(edge_ids):
        current, primary, secondary = 0, F(1), F(1)
        trace = []
        for edge_id in edge_ids:
            edge = edges[edge_id]
            need(edge["parent"] == current and ((1 << edge["action"]) & nodes[current]["legal_mask"]), "witness legal path")
            primary *= edge["p0"]
            secondary *= edge["p1"]
            current = edge["child"]
            trace.append({"edge": edge_id, "action": edge["action"], "node": current,
                          "state": nodes[current]["state"], "fee": nodes[current]["fee"],
                          "tick": nodes[current]["tick"], "observable_state_sha256": observation_ids[current]})
        need(len(edge_ids) == nodes[current]["tick"], "witness depth")
        return current, primary, secondary, trace

    witness = None
    if failures:
        first = min(failures, key=lambda k: (nodes[edges[k]["child"]]["tick"], edges[k]["child"], edges[k]["parent"], edges[k]["action"], k))
        edge = edges[first]
        u, v = edge["parent"], edge["child"]
        path_a, path_b = paths[v], paths[u] + (first,)
        end_a, a0, a1, trace_a = walk(path_a)
        end_b, b0, b1, trace_b = walk(path_b)
        cross = a1 * b0 - b1 * a0
        depth = nodes[v]["tick"]
        need(path_a != path_b and end_a == end_b == v and a0 > 0 and cross != 0, "independent confluence witness")
        need(all(check["equal_exactly"] for check in checks if nodes[check["child"]]["tick"] < depth), "shortest depth proof")
        witness = {
            "kind": "two_positive_primary_history_ratios" if b0 > 0 else "secondary_support_not_dominated",
            "shortest_depth": depth, "all_edges_to_smaller_depth_satisfy_equation": True,
            "node": v, "state": nodes[v]["state"], "fee": nodes[v]["fee"],
            "observable_state_sha256": observation_ids[v], "first_failing_edge": first,
            "path_a": trace_a, "path_b": trace_b,
            "path_a_primary_chance_product": record(a0), "path_a_secondary_chance_product": record(a1),
            "path_b_primary_chance_product": record(b0), "path_b_secondary_chance_product": record(b1),
            "path_a_ratio": record(a1 / a0), "path_b_ratio": record(b1 / b0) if b0 else None,
            "cross_product_nonzero": record(cross),
            "claim": "refutes this aggregate control-edge state potential; not all common Markov policies or all possible LP reductions",
        }
    potential_exists = not failures
    if potential_exists:
        need(all((rho[v] > 0) == (secondary_paths[v] is not None) for v in range(len(nodes))), "potential and secondary reachability")
    potentials = [{"node": v, "state": node["state"], "fee": node["fee"], "tick": node["tick"],
                   "observable_state_sha256": observation_ids[v],
                   "upstream_observable_state_sha256_metadata": node["observable_state_sha256"],
                   "primary_reachable": paths[v] is not None, "secondary_reachable": secondary_paths[v] is not None,
                   "canonical_primary_path": paths[v], "canonical_secondary_path": secondary_paths[v],
                   "canonical_path_primary_product": record(mass0[v]),
                   "canonical_path_secondary_product": record(mass1[v]), "rho": record(rho[v])}
                  for v, node in enumerate(nodes)]
    event_records = [{**{k: value for k, value in e.items() if k not in ("p0", "p1")},
                      "primary_probability": record(e["p0"]), "secondary_probability": record(e["p1"])} for e in events]
    fractions_pin = write(args.output / "FRACTIONS.private.json", {
        "schema": "hepta-canonical-fraction-dictionary-v1", "fraction_identity": "SHA256(sign:u8,numbytes:u32BE,denbytes:u32BE,numerator magnitude,denominator)",
        "fractions": EXACT})
    result = {
        "schema": "hepta-two-law-common-occupancy-potential-diagnostic-v1",
        "status": "completed_exact_diagnostic", "source": protocol["source"], "proof": protocol["proof"],
        "protocol": pin(pr), "input_archive": protocol["input_archive"], "input_manifest": protocol["input_manifest"],
        "precheck": precheck_pin, "fractions": fractions_pin,
        "nodewise_control_potential_exists": potential_exists,
        "outcome": "potential_exists" if potential_exists else "counterexample_found",
        "unconstrained_one_flow_LP_reduction_conditions_met": potential_exists and not aliases,
        "LP_or_policy_run_performed": False, "new_model_calls": 0, "new_value_DPs": 0,
        "new_policy_PMFS": 0, "new_LPs": 0, "new_candidates": 0, "new_native_calls": 0,
        "aggregate_residual_checks": len(checks), "aggregate_residual_failures": len(failures),
        "all_event_support_classes": precheck["event_support"], "all_aggregate_support_classes": precheck["aggregated_support"],
        "nodes": potentials, "original_events": event_records, "aggregate_edge_checks": checks,
        "shortest_witness": witness, "terminal_coefficients": terminal,
        "terminal_coefficient_contract": {
            "loss_STOP": "fee", "loss_SUBMIT0_or_SUBMIT1": "fee-1 or fee+1",
            "SUBMIT0_success_probability": "1-positive_law", "SUBMIT1_success_probability": "positive_law",
            "logical_calls_at_terminal": "tick+1", "per_visited_state_action_call_cost": 1,
            "law_specific_terminal_coefficients_required": True,
            "control_potential_implies_terminal_outcome_RN": False,
            "eta_pair_enumeration_performed": False,
        },
        "limitations": [
            "same fixed exposed first-development-world state+fee Markov graph only",
            "no law identity passed to a policy; full-history controller not introduced",
            "no claim of 159-parameter realizability, production adoption, or positive robust gain",
            "failure refutes this exact potential certificate, not every possible shared-policy formulation",
        ],
        "resource": {"wall_seconds_before_result_write": time.monotonic() - start,
                     "CPU_seconds_before_result_write": time.process_time() - cpu,
                     "max_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
    }
    result_pin = write(args.output / "RESULT.json", result)
    signal.alarm(0)
    print(json.dumps({"outcome": result["outcome"], "edges": len(checks), "failures": len(failures),
                      "shortest_depth": None if witness is None else witness["shortest_depth"], "result": result_pin}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, default=HERE / "inputs" / "SUPPORT_INPUT.private.zip")
    parser.add_argument("--protocol", type=Path, default=HERE / "POTENTIAL_PROTOCOL.json")
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
