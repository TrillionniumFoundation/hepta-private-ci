"""Replay one exposed-feedback edit through real head and SQLite Circuit paths.

The historical dataset supplies immutable inputs and previously observed outcomes.
This is not a new task episode, a fresh encoder call, or an adoption decision.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import time

Q = 1 << 24
DATASET_SHA256 = "f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1"
PROFILE_SHA256 = "d7b21f9fbdac55d6b9a389f57e014f9b96854a9536a80b870a1ea00a687e4f98"
TARGET_EPISODE = "router_select-sql_counts-01"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key}")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    raw = value if isinstance(value, bytes) else canonical(value).encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def regular(path, expected=None):
    path = Path(path).absolute()
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(f"not a regular file: {path}")
    digest = file_sha(path)
    after = path.lstat()
    version = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    if version(before) != version(after) or (expected and digest != expected):
        raise ValueError(f"file identity changed: {path}")
    return {"path": str(path), "sha256": digest, "bytes": before.st_size,
            "version": version(before)}


def read_input(path):
    evidence = regular(path)
    if evidence["bytes"] > 16 * 1024 * 1024:
        raise ValueError("input exceeds 16 MiB")
    raw = Path(path).read_bytes()
    if sha(raw) != evidence["sha256"]:
        raise ValueError("input changed while reading")
    return raw, decode(raw), evidence


def invoke(binary, args, root, label):
    before = regular(binary["path"], binary["sha256"])
    if before != binary:
        raise ValueError("executable version changed")
    started, times = time.perf_counter_ns(), os.times()
    receipt = {"command": [binary["path"], *map(str, args)], "exit": None,
               "timed_out": False, "binary_sha256": binary["sha256"]}
    try:
        with (root / f"{label}.stdout").open("xb") as out, (root / f"{label}.stderr").open("xb") as err:
            try:
                receipt["exit"] = subprocess.run(receipt["command"], stdout=out, stderr=err,
                                                  timeout=180, check=False).returncode
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
                raise
        if receipt["exit"] != 0:
            raise RuntimeError(f"native phase failed: {label}; original logs retained")
        if regular(binary["path"], binary["sha256"]) != binary:
            raise ValueError("executable changed during execution")
    finally:
        after = os.times()
        receipt.update(wall_ns=time.perf_counter_ns() - started,
                       children_cpu_seconds=after.children_user + after.children_system
                       - times.children_user - times.children_system)
        write_new(root / f"{label}.process.json", receipt)


def affine(head, features):
    """Independent exact-integer oracle; one signed truncation per output row."""
    width, actions = head["input_width"], head["action_width"]
    if len(features) != width:
        raise ValueError("feature width differs")
    outputs = []
    for row, bias in enumerate(head["bias_q24"]):
        total = bias * Q + sum(a * b for a, b in zip(
            head["weights_q24"][row * width:(row + 1) * width], features))
        outputs.append((1 if total >= 0 else -1) * (abs(total) // Q))
    if len(outputs) != actions + 2 or any(abs(x) > 8 * Q for x in outputs) or outputs[-1] < 0:
        raise ValueError("oracle output range")
    return {"action_logits_q24": outputs[:actions], "value_q24": outputs[-2],
            "uncertainty_q24": outputs[-1], "abstain": outputs[-1] > head["abstain_threshold_q24"]}


def verify_edit(request, candidate):
    old, new = request["parent"], candidate["head"]
    if (candidate["parent_head_digest"] != old["expected_head_digest"]
            or candidate["encoder_digest"] != request["encoder_digest"]
            or candidate["generation"] != request["generation"]
            or candidate["authority_claimed"] or candidate["fresh_encoder_forwards"] != 0):
        raise ValueError("candidate identity or scope changed")
    for key in ("cell_id", "input_width", "action_width", "abstain_threshold_q24"):
        if old[key] != new[key]:
            raise ValueError(f"immutable head identity changed: {key}")
    allowed_weights, allowed_bias = set(), set()
    for item in request["plan"]["mask"]:
        for action in range(old["action_width"]):
            if item["kind"] == "feature":
                allowed_weights.add(action * old["input_width"] + item["index"])
            elif item["kind"] == "bias":
                allowed_bias.add(action)
            else:
                raise ValueError("unknown mask coordinate")
    count = 0
    for key, allowed in (("weights_q24", allowed_weights), ("bias_q24", allowed_bias)):
        if len(old[key]) != len(new[key]):
            raise ValueError("head shape changed")
        for index, (left, right) in enumerate(zip(old[key], new[key])):
            if left != right:
                count += 1
                if index not in allowed:
                    raise ValueError("unmasked parameter changed")
    if count == 0 or count != candidate["changed_parameters"]:
        raise ValueError("false nonzero-change receipt")
    for action, updates in enumerate(request["plan"]["action_updates"]):
        for item, rational in zip(request["plan"]["mask"], updates):
            numerator, denominator = int(rational["numerator"]) * Q, int(rational["denominator"])
            if denominator <= 0:
                raise ValueError("invalid rational denominator")
            quotient, remainder = divmod(abs(numerator), denominator)
            if 2 * remainder > denominator or (2 * remainder == denominator and quotient % 2):
                quotient += 1
            increment = quotient if numerator >= 0 else -quotient
            key, index = (("weights_q24", action * old["input_width"] + item["index"])
                          if item["kind"] == "feature" else ("bias_q24", action))
            if new[key][index] != old[key][index] + increment:
                raise ValueError("materialized parameter differs from exact requested nearest-even update")
    return count


def action_contract(profile):
    if (profile["selection_rule"] != "first_maximum" or profile["minimum_margin_q24"] != 0
            or len(profile["branches"]) != 2 or profile["router"]["action_width"] != 2
            or any(x["head"]["action_width"] != 4 for x in profile["branches"])):
        raise ValueError("this exposed feedback experiment requires the fixed 2-route/4-action profile")
    return canonical({"schema": "hepta.native.cell-action-contract.v2",
        "ordered_actions": ["A", "B", "C", "D"],
        "native_route_rule": {"selection": "first_maximum", "minimum_margin_q24": 0,
                              "uncertainty": "native_router_U"},
        "semantic_action_rule": {"selection": "strict_unique_maximum",
                                 "uncertainty": "native_child_U"}}).rstrip("\n")


def run_circuit(binary, profile, root, label):
    profile_path = root / f"{label}.profile.json"
    write_new(profile_path, profile)
    native_root = root / f"{label}.native"
    for phase in ("prepare", "resume"):
        invoke(binary, [phase, profile_path, native_root], root, f"{label}.{phase}")
    prepared = [decode(x) for x in (native_root / "prepare.jsonl").read_bytes().splitlines()]
    resumed = [decode(x) for x in (native_root / "resume.jsonl").read_bytes().splitlines()]
    if len(prepared) != len(profile["cases"]) or len(resumed) != len(prepared):
        raise ValueError("Circuit completion count differs")
    rows = []
    for index, (case, first, last) in enumerate(zip(profile["cases"], prepared, resumed)):
        expected = affine(profile["router"], case["features_q24"])
        logits = expected["action_logits_q24"]
        route = None if expected["abstain"] else logits.index(max(logits))
        edge = profile["abstain_edge"] if route is None else profile["branches"][route]["edge_id"]
        if (first["case"] != index or last["case"] != index
                or first["request_id"] != case["request_id"]
                or first["profile_digest"] != sha(profile_path.read_bytes())
                or first["router_logits_q24"] != logits or first["selected_edge"] != edge
                or last["selected_edge"] != edge or not last["recovered_exact_decision"]
                or first["decision_digest"] != last.get("decision_digest", first["decision_digest"])
                or last["child_evaluations"] != int(route is not None)):
            raise ValueError("actual persisted Circuit route differs from bound oracle")
        action = None
        if route is not None:
            child = profile["branches"][route]["head"]
            child_expected = affine(child, case["features_q24"])
            scores = child_expected["action_logits_q24"]
            if (last["child_cell_id"] != child["cell_id"]
                    or last["child_head_digest"] != child["expected_head_digest"]
                    or last["child_logits_q24"] != scores
                    or last["child_abstain"] != child_expected["abstain"]):
                raise ValueError("actual selected child differs from bound full head")
            if not child_expected["abstain"] and scores.count(max(scores)) == 1:
                action = ["A", "B", "C", "D"][scores.index(max(scores))]
        rows.append({"request_id": case["request_id"], "route_index": route,
                     "route_edge": edge, "semantic_action": action, "router": expected})
    return rows


def experiment(args):
    if platform.system() != "Linux":
        raise ValueError("qualification is restricted to the explicit Linux runtime")
    root = Path(args.output).absolute()
    root.mkdir(parents=True, exist_ok=False)
    result = {"schema": "hepta.native.exposed-feedback-repair-result.v1", "status": "started",
              "new_task_episodes": 0, "fresh_encoder_forwards": 0, "authority_claimed": False,
              "generalization_claimed": False, "source_outcomes": "previously exposed development records"}
    try:
        materializer = regular(args.materializer_binary, args.materializer_sha256)
        circuit = regular(args.circuit_binary, args.circuit_sha256)
        raw, request, request_source = read_input(args.request)
        profile_raw, profile, profile_source = read_input(args.profile)
        data_raw, data, data_source = read_input(args.dataset)
        if sha(data_raw) != DATASET_SHA256 or sha(profile_raw) != PROFILE_SHA256:
            raise ValueError("historical source bytes differ from the archived frozen inputs")
        if (request["parent"] != profile["router"] or request["encoder_digest"] != profile["encoder_digest"]
                or request["generation"] != profile["generation"] or data["encoder_digest"] != profile["encoder_digest"]
                or data["expert_order"] != ["A", "B"]):
            raise ValueError("request/profile/historical dataset identity differs")
        cases = [{"request_id": x["request_id"], "features_q24": x["features_q24"]}
                 for x in request["guards"] + request["targets"]]
        ids = [x["request_id"] for x in cases]
        observed = {x["episode"]["episode_id"]: x for rows in data["splits"].values() for x in rows}
        if len(ids) != 16 or len(ids) != len(set(ids)) or set(ids) != set(observed):
            raise ValueError("experiment must bind each of the 16 existing episodes exactly once")
        if (len(request["guards"]) != 15 or len(request["targets"]) != 1
                or request["targets"][0]["request_id"] != TARGET_EPISODE
                or request["targets"][0]["action_index"] != 1
                or len(request["plan"]["mask"]) != 32):
            raise ValueError("feedback repair contract differs from the declared 15-guard/1-target/32-coordinate experiment")
        if any(x["features_q24"] != observed[x["request_id"]]["features_q24"] for x in cases):
            raise ValueError("features differ from exact archived observations")
        result.update(materializer=materializer, circuit=circuit,
                      request_source=request_source, profile_source=profile_source, dataset_source=data_source)
        write_new(root / "request.json", raw)
        write_new(root / "source.profile.json", profile_raw)
        write_new(root / "source.dataset.json", data_raw)
        invoke(materializer, ["materialize", root / "request.json", root / "candidate.json"], root, "materialize")
        candidate = decode((root / "candidate.json").read_bytes())
        if candidate["source_request_digest"] != sha(raw):
            raise ValueError("candidate refers to different request bytes")
        result["changed_parameters"] = verify_edit(request, candidate)
        write_new(root / "observations.json", {"schema": "hepta.native.masked-cell-head-replay.v1",
                  "expected_head_digest": candidate["head"]["expected_head_digest"], "observations": cases})
        invoke(materializer, ["replay", root / "candidate.json", root / "observations.json", root / "replay.json"], root, "replay")
        replay = decode((root / "replay.json").read_bytes())
        expected_outputs = candidate["guard_outputs"] + candidate["target_outputs"]
        if (replay["outputs"] != expected_outputs
                or replay["candidate_bytes_digest"] != sha((root / "candidate.json").read_bytes())
                or replay["observation_bytes_digest"] != sha((root / "observations.json").read_bytes())):
            raise ValueError("cold head reload changed actual output or source identity")
        profile["cases"] = cases
        profile["output_schema"] = action_contract(profile)
        parent = run_circuit(circuit, profile, root, "parent")
        edited_profile = copy.deepcopy(profile)
        edited_profile["router"] = candidate["head"]
        edited = run_circuit(circuit, edited_profile, root, "edited")
        comparisons = []
        for old, new, actual in zip(parent, edited, replay["outputs"]):
            if any(actual[key] != value for key, value in new["router"].items()):
                raise ValueError("head replay and Circuit router disagree")
            record = observed[old["request_id"]]
            success = lambda row: False if row["route_index"] is None else record["success"][row["route_index"]]
            comparisons.append({"request_id": old["request_id"], "parent": old, "candidate": new,
                                "historical_parent_outcome": success(old), "historical_candidate_outcome": success(new)})
        result.update(status="completed", comparisons=comparisons,
                      parent_head_digest=request["parent"]["expected_head_digest"],
                      candidate_head_digest=candidate["head"]["expected_head_digest"],
                      route_order=[x["edge_id"] for x in profile["branches"]],
                      child_action_order=["A", "B", "C", "D"],
                      new_output_schema=profile["output_schema"],
                      historical_parent_success=sum(x["historical_parent_outcome"] for x in comparisons),
                      historical_candidate_success=sum(x["historical_candidate_outcome"] for x in comparisons),
                      completed_native_processes=6,
                      native_head_evaluations_from_source_control_flow=143)
    except Exception as error:
        result.update(status="failed", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        write_new(root / "RESULT.json", result)
        files = [{"path": str(path.relative_to(root)), "bytes": path.stat().st_size,
                  "sha256": file_sha(path)}
                 for path in sorted(root.rglob("*")) if path.is_file()]
        write_new(root / "FILES.json", files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "profile", "dataset", "materializer-binary", "materializer-sha256",
                 "circuit-binary", "circuit-sha256", "output"):
        parser.add_argument(f"--{name}", required=True)
    experiment(parser.parse_args())
