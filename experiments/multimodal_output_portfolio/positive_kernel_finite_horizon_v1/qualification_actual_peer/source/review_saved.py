"""Read saved originals only. Never imports/runs the candidate or enumerates policies."""
from collections import Counter, namedtuple
from fractions import Fraction
import argparse
import binascii
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import struct
import traceback
import zipfile

F = Fraction
Inert = namedtuple("Inert", "class_name fields")
CHECKS = []
GRAPH_STATS = {}


def need(name, condition):
    CHECKS.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)


def pin_bytes(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def pairs(rows):
    result = {}
    for key, value in rows:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def parse(data):
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def dump(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
    return pin_bytes(data)


def decode(raw, name):
    stats = Counter()
    allowed = {
        "error_bounds.Action": ("name", "epsilon", "sensitivity", "kernels", "stop"),
        "error_bounds.State": ("residual", "choice_defect", "chosen", "actions"),
    }

    def visit(value, depth):
        stats["nodes"] += 1
        stats["max_depth"] = max(stats["max_depth"], depth)
        if depth > 128 or stats["nodes"] > 200000:
            raise ValueError("Read-only graph budget")
        if value is None or type(value) in (str, int, bool):
            stats[type(value).__name__] += 1
            return value
        if type(value) is not dict or type(value.get("type")) is not str:
            raise TypeError("Expected an explicit retained type")
        tag = value["type"]
        stats[tag] += 1
        if tag == "Fraction":
            if set(value) != {"type", "numerator", "denominator"}:
                raise TypeError("Fraction schema")
            ns, ds = value["numerator"], value["denominator"]
            if type(ns) is not str or type(ds) is not str:
                raise TypeError("Fraction word strings")
            n, d = int(ns), int(ds)
            if str(n) != ns or str(d) != ds or d <= 0:
                raise ValueError("Canonical rational word strings")
            f = F(n, d)
            if (f.numerator, f.denominator) != (n, d):
                raise ValueError("Reduced rational required")
            return f
        if tag == "float":
            if set(value) != {"type", "hex", "ieee754_be"}:
                raise TypeError("Float schema")
            f = float.fromhex(value["hex"])
            if not math.isfinite(f) or f.hex() != value["hex"]:
                raise ValueError("Finite exact float hex")
            if struct.pack(">d", f).hex() != value["ieee754_be"]:
                raise ValueError("IEEE float word")
            return f
        if tag in ("tuple", "list"):
            if set(value) != {"type", "items"} or type(value["items"]) is not list:
                raise TypeError("Sequence schema")
            result = [visit(x, depth + 1) for x in value["items"]]
            return tuple(result) if tag == "tuple" else result
        if tag == "dict":
            if set(value) != {"type", "items"} or type(value["items"]) is not list:
                raise TypeError("Dictionary schema")
            result = {}
            for item in value["items"]:
                if type(item) is not list or len(item) != 2 or type(item[0]) is not str:
                    raise TypeError("Dictionary item schema")
                if item[0] in result:
                    raise ValueError("Duplicate retained dictionary key")
                result[item[0]] = visit(item[1], depth + 1)
            return result
        if tag == "dataclass":
            if set(value) != {"type", "class", "fields"} or value["class"] not in allowed:
                raise TypeError("Explicit inert registry only")
            fields = value["fields"]
            if type(fields) is not list or tuple(row[0] for row in fields) != allowed[value["class"]]:
                raise ValueError("Exact inert dataclass field order")
            if any(type(row) is not list or len(row) != 2 for row in fields):
                raise TypeError("Inert field shape")
            return Inert(value["class"], tuple((k, visit(v, depth + 1)) for k, v in fields))
        raise ValueError("No unknown retained type")

    result = visit(raw, 0)
    GRAPH_STATS[name] = dict(stats)
    return result


def signature(value):
    if type(value) is F:
        return ("Fraction", value.numerator, value.denominator)
    if type(value) is Inert:
        return ("dataclass", value.class_name, tuple((k, signature(v)) for k, v in value.fields))
    if type(value) is dict:
        return ("dict", tuple((k, signature(v)) for k, v in value.items()))
    if type(value) in (tuple, list):
        return (type(value).__name__, tuple(signature(v) for v in value))
    if type(value) is float:
        return ("float", struct.pack(">d", value).hex())
    return (type(value).__name__, value)


def equal(name, left, right):
    need(name, signature(left) == signature(right))


def fields(value, expected):
    if type(value) is not Inert or value.class_name != expected:
        raise TypeError("Inert dataclass class")
    return dict(value.fields)


def plain(value):
    if type(value) is F:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is Inert:
        return {"class": value.class_name, "fields": {k: plain(v) for k, v in value.fields}}
    if type(value) in (tuple, list):
        return [plain(v) for v in value]
    if type(value) is dict:
        return {k: plain(v) for k, v in value.items()}
    return value


def check_projection(original, projected, path):
    if type(original) is F:
        equal(path, projected, {"numerator": str(original.numerator),
                                "denominator": str(original.denominator)})
    elif type(original) in (tuple, list):
        need(path + ":list", type(projected) is list and len(projected) == len(original))
        for i, (a, b) in enumerate(zip(original, projected)):
            check_projection(a, b, path + ":" + str(i))
    elif type(original) is dict:
        need(path + ":keys", type(projected) is dict and set(projected) == set(original))
        for k in original:
            check_projection(original[k], projected[k], path + ":" + k)
    else:
        equal(path, original, projected)


def check_saved_call(request, row):
    """Only check algebra on saved args/returns; construct no new propagation output."""
    ordinal = request["ordinal"]
    name = "call:" + str(ordinal)
    args, kwargs, role = request["args"], request["kwargs"], request["role"]
    if row["status"] == "raised":
        need(name + ":saved_exception", row["error_type"] in ("TypeError", "ValueError")
             and type(row["message"]) is str and bool(row["traceback"]))
        return
    value = row["value"]
    if role == "same_table_defects":
        critic, table, chosen = args
        need(name + ":residual", value["residual"] == abs(critic - max(table)))
        need(name + ":choice_gap", value["choice_defect"] == max(table) - table[chosen])
    elif role == "action_error":
        score = sum((kwargs[k] for k in ("integral_error", "payoff_error",
                    "game_error", "true_root_residual")), F())
        lip = 1 / (1 + kwargs["h"] * kwargs["rho_lower"])
        need(name + ":score", value["score_error"] == score)
        need(name + ":lip", value["continuation_lipschitz"] == lip)
        need(name + ":pre", value["pre_fee_value_error"] == lip * score)
        need(name + ":post", value["post_fee_error"] == kwargs["post_fee_error"])
        need(name + ":total", value["total_value_error"] == lip * score + kwargs["post_fee_error"])
    elif role == "uniform_bounds":
        if kwargs:
            rs, gaps, errors, lips, terminal = (kwargs[k] for k in
                ("residuals", "choice_defects", "operator_errors", "sensitivities", "terminal_error"))
        else:
            rs, gaps, errors, lips, terminal = args
        weighted, prefix = F(), F(1)
        for r, gap, error, lip in zip(rs, gaps, errors, lips):
            weighted += prefix * (2 * r + gap + 2 * error)
            prefix *= lip
        weighted += 2 * prefix * terminal
        need(name + ":horizon", value["horizon"] == len(rs))
        need(name + ":prefix", value["terminal_sensitivity_product"] == prefix)
        need(name + ":symmetric", value["symmetric_policy_loss_bound"] == weighted)
        need(name + ":direct", value["direct_action_table_loss_bound"] ==
             (weighted - 2 * rs[0] if rs else F()))
        need(name + ":removed", value["initial_residual_removed"] == (2 * rs[0] if rs else F()))
    elif role == "backward":
        stages, terminal = args
        n = len(stages)
        need(name + ":horizon", value["horizon"] == n)
        for key in ("optimal_value_error", "policy_value_error", "policy_regret_symmetric",
                    "policy_regret_direct"):
            need(name + ":" + key + ":length", len(value[key]) == n + 1)
        equal(name + ":terminal_optimal", value["optimal_value_error"][-1], terminal)
        equal(name + ":terminal_policy", value["policy_value_error"][-1], terminal)
        equal(name + ":terminal_symmetric", value["policy_regret_symmetric"][-1],
              tuple(2 * e for e in terminal))
        equal(name + ":terminal_regret_zero", value["policy_regret_direct"][-1],
              tuple(F() for e in terminal))
        for t, layer in enumerate(stages):
            saved_opt_next = value["optimal_value_error"][t + 1]
            saved_pol_next = value["policy_value_error"][t + 1]
            for i, inert_row in enumerate(layer):
                state = fields(inert_row, "error_bounds.State")
                contributions = []
                selected_contribution = None
                for j, inert_action in enumerate(state["actions"]):
                    action = fields(inert_action, "error_bounds.Action")
                    if action["stop"]:
                        need(name + f":t{t}s{i}a{j}:Stop", action["sensitivity"] == 0 and action["kernels"] == ())
                        transported_opt = transported_pol = F()
                    else:
                        need(name + f":t{t}s{i}a{j}:lambda", 0 < action["sensitivity"] <= 1)
                        for kernel in action["kernels"]:
                            need(name + f":t{t}s{i}a{j}:kernel",
                                 len(kernel) == len(saved_opt_next) and
                                 sum(kernel, F()) == 1 and all(p >= 0 for p in kernel))
                        transported_opt = action["sensitivity"] * max(
                            sum((p * e for p, e in zip(k, saved_opt_next)), F())
                            for k in action["kernels"])
                        transported_pol = action["sensitivity"] * max(
                            sum((p * e for p, e in zip(k, saved_pol_next)), F())
                            for k in action["kernels"])
                    contributions.append(action["epsilon"] + transported_opt)
                    if j == state["chosen"]:
                        selected_contribution = action["epsilon"] + transported_pol
                best = max(contributions)
                need(name + f":t{t}s{i}:optimal_edge",
                     value["optimal_value_error"][t][i] == state["residual"] + best)
                need(name + f":t{t}s{i}:policy_edge",
                     value["policy_value_error"][t][i] ==
                     state["residual"] + state["choice_defect"] + selected_contribution)
                need(name + f":t{t}s{i}:symmetric_edge",
                     value["policy_regret_symmetric"][t][i] ==
                     value["optimal_value_error"][t][i] + value["policy_value_error"][t][i])
                need(name + f":t{t}s{i}:direct_edge",
                     value["policy_regret_direct"][t][i] ==
                     state["choice_defect"] + best + selected_contribution)
    elif role == "project_exact":
        check_projection(args[0], value, name + ":projection")
    else:
        raise ValueError("Unexpected saved API role")


def audit(root, output):
    archive_path = root / "ACTUAL.original.zip"
    archive_bytes = archive_path.read_bytes()
    need("archive:whole_pin", pin_bytes(archive_bytes) == {
        "bytes": 67690, "sha256": "f3607d0f2d884cff5c769a90b6de417724294eaaec427b93050f76727164226f"})
    report_bytes = (root / "ARCHIVE_REPORT.json").read_bytes()
    need("archive_report:pin", pin_bytes(report_bytes) == {
        "bytes": 18075, "sha256": "7b48ccc482ab076202010d84b3ccb4f8b84209dd35e4c6b641c139ea411d9b78"})
    report = parse(report_bytes)
    need("archive_report:whole", report["archive"] == pin_bytes(archive_bytes))
    cases = ["Q" + str(i).zfill(2) for i in range(1, 10)]
    returns = {"ADMITTED_PROTOCOL.original.json", "Q04.REFERENCE.original.json",
               "Q09.FIXTURE.original.json", "COUNTS.original.json", "FINAL_COUNT_CHECKS.original.json",
               "CHECKS.json", "RESULT.json"}
    returns.update(f"CALL_{i:03d}.{kind}.original.json" for i in range(1, 23)
                   for kind in ("REQUEST", "RETURN"))
    returns.update(f"{c}.{kind}.original.json" for c in cases for kind in ("INPUT", "RETURN", "CHECKS"))
    need("returns:78_planned_names", len(returns) == 78)
    expected = {"actual_v1/returns/" + name for name in returns}
    expected.update("actual_v1/" + name for name in
        ("REQUEST.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
         "STATUS.original.json", "STDOUT.original", "STDERR.original"))
    expected.update(("PROTOCOL.json", "SOURCE_MANIFEST.json",
                     "source/error_bounds.py", "source/experiment.py", "source/run_once.py"))
    raw = {}
    inventory = []
    with zipfile.ZipFile(archive_path) as archive:
        infos = archive.infolist()
        need("archive:89_exact_unique", len(infos) == len({i.filename for i in infos}) == 89
             and {i.filename for i in infos} == expected)
        reported = {r["name"]: r for r in report["members"]}
        need("archive_report:89_exact_unique", len(reported) == len(report["members"]) == 89
             and set(reported) == expected)
        for info in infos:
            path = PurePosixPath(info.filename)
            need("archive:safe:" + info.filename, not path.is_absolute() and ".." not in path.parts
                 and not info.is_dir())
            with archive.open(info, "r") as stream:
                data = stream.read()
                need("archive:EOF:" + info.filename, stream.read(1) == b"")
            need("archive:bytes_crc:" + info.filename,
                 len(data) == info.file_size and (binascii.crc32(data) & 0xffffffff) == info.CRC)
            need("archive:source_equal:" + info.filename, data == (root / info.filename).read_bytes())
            row = {"name": info.filename, **pin_bytes(data), "crc": info.CRC}
            need("archive:report_equal:" + info.filename, row == reported[info.filename])
            raw[info.filename] = data
            inventory.append(row)
    dump(output / "ARCHIVE_AND_MEMBER_READBACK.json",
         {"archive": pin_bytes(archive_bytes), "members": inventory, "full_members": 89})
    local_returns = {p.name for p in (root / "actual_v1/returns").iterdir() if p.is_file()}
    need("returns:local_exact_members", local_returns == returns)
    parsed = {name: parse(data) for name, data in raw.items() if name.endswith(".json")}
    pfx = "actual_v1/returns/"
    manifest = parsed["SOURCE_MANIFEST.json"]
    protocol = parsed["PROTOCOL.json"]
    need("manifest:pin", pin_bytes(raw["SOURCE_MANIFEST.json"]) == {
        "bytes": 531, "sha256": "f9535119aa6c2a5f74fe0ea17d96e516332373f5fcb1bc2151bf6fdc71f7a699"})
    need("protocol:pin", pin_bytes(raw["PROTOCOL.json"]) == {
        "bytes": 8522, "sha256": "8e35c980c08ebdfdab0e30c1e7633a5db09b6b4eae6e6b13d25492cbf6ed6fb3"})
    source_pins = {}
    for row in manifest["members"]:
        source_pins[row["name"]] = pin_bytes(raw["source/" + row["name"]])
        need("source:manifest:" + row["name"],
             source_pins[row["name"]] == {k: row[k] for k in ("bytes", "sha256")})
    need("source:before_after", parsed["actual_v1/SOURCE_BEFORE.json"] ==
         parsed["actual_v1/SOURCE_AFTER.json"] == source_pins)
    request = parsed["actual_v1/REQUEST.json"]
    status = parsed["actual_v1/STATUS.original.json"]
    need("request:bindings", request["protocol"] == pin_bytes(raw["PROTOCOL.json"]) and
         request["source_manifest"] == pin_bytes(raw["SOURCE_MANIFEST.json"]))
    need("request:args", request["argv"][1:] == ["-I", "-B", str(root / "source/experiment.py"),
         "--protocol", str(root / "PROTOCOL.json"), "--output", str(root / "actual_v1/returns")])
    need("request:resources", request["cpu_seconds"] == request["wall_seconds"] == 60
         and request["address_space_bytes"] == 268435456 and request["retries"] == 0
         and request["remote"] is False and request["cwd"] == str(root))
    need("status:child_success", status["passed"] is True and status["returncode"] == 0
         and status["error"] is None and status["actual_attempt_number"] == 1
         and status["automatic_retries"] == 0)
    need("status:after_flags", all(status[k] is True for k in
         ("source_before_after_equal", "protocol_after_equal", "manifest_after_equal")))
    need("streams:bytes", len(raw["actual_v1/STDOUT.original"]) == status["stdout_bytes"] == 66
         and len(raw["actual_v1/STDERR.original"]) == status["stderr_bytes"] == 0)
    need("streams:stdout", parse(raw["actual_v1/STDOUT.original"]) ==
         {"passed": True, "cases": 9, "calls": 22, "expected_refusals": 6})
    result = parsed[pfx + "RESULT.json"]
    need("result:pin", pin_bytes(raw[pfx + "RESULT.json"]) == status["result"] == {
        "bytes": 984, "sha256": "6e8c99af9985c62bbc79ab12708fccb98e6f99fb4d8e6915e40b9fe47de57254"})
    decoded = {}
    for name in sorted(returns):
        data = parsed[pfx + name]
        if type(data) is dict and data.get("type") == "dict":
            decoded[name] = decode(data, name)
    need("typed:65_complete_graphs", len(decoded) == 65)
    equal("typed:admitted_protocol", decoded["ADMITTED_PROTOCOL.original.json"], protocol)
    original_checks = []
    case_values = {}
    for case in cases:
        equal(case + ":input", decoded[case + ".INPUT.original.json"], protocol["cases"][case])
        case_values[case] = decoded[case + ".RETURN.original.json"]
        checks = parsed[pfx + case + ".CHECKS.original.json"]
        need(case + ":saved_checks", type(checks) is list and all(
            set(c) == {"name", "passed"} and c["passed"] is True and
            c["name"].startswith(case + ":") for c in checks))
        original_checks.extend(checks)
    final_checks = parsed[pfx + "FINAL_COUNT_CHECKS.original.json"]
    need("counts:five_final_predicates", len(final_checks) == 5 and all(
        c["passed"] is True and c["name"].startswith("counts:") for c in final_checks))
    original_checks.extend(final_checks)
    need("checks:75_exact_order_unique", original_checks == parsed[pfx + "CHECKS.json"]
         and len(original_checks) == len({c["name"] for c in original_checks}) ==
         result["internal_predicates"] == 75)
    expected_calls = [
        ("Q01:no_decision", "backward"), ("Q02:fee_after_inverse", "action_error"),
        ("Q03:same_table", "same_table_defects"), ("Q03:stop_regret", "backward"),
        ("Q04:defect:t0:s0", "same_table_defects"), ("Q04:defect:t1:s0", "same_table_defects"),
        ("Q04:defect:t1:s1", "same_table_defects"), ("Q04:pointwise", "backward"),
        ("Q04:uniform", "uniform_bounds"), ("Q05:shifted_same_table", "same_table_defects"),
        ("Q05:shifted_pointwise", "backward"), ("Q05:shifted_uniform", "uniform_bounds"),
        ("Q06:low", "uniform_bounds"), ("Q06:high", "uniform_bounds"),
        ("Q07:no_future_after_Stop", "backward"), ("Q08:float_error", "action_error"),
        ("Q08:unnormalized_kernel", "backward"), ("Q08:Stop_nonzero_sensitivity", "backward"),
        ("Q08:kernel_dimension", "backward"), ("Q08:uniform_length", "uniform_bounds"),
        ("Q08:lambda_above_one", "uniform_bounds"), ("Q09:explicit_projection", "project_exact")]
    call_rows, call_requests, counts = {}, {}, Counter()
    for i, (label, role) in enumerate(expected_calls, 1):
        req = decoded[f"CALL_{i:03d}.REQUEST.original.json"]
        row = decoded[f"CALL_{i:03d}.RETURN.original.json"]
        need(f"call:{i}:request", req["ordinal"] == i and req["label"] == label and
             req["role"] == role and req["module"] == "error_bounds" and
             type(req["args"]) is tuple and type(req["kwargs"]) is dict)
        need(f"call:{i}:return", row["ordinal"] == i and row["label"] == label and row["role"] == role)
        expected_status = "raised" if 16 <= i <= 21 else "returned"
        need(f"call:{i}:status", row["status"] == expected_status)
        if expected_status == "raised":
            need(f"call:{i}:error_type", row["error_type"] == ("TypeError" if i == 16 else "ValueError"))
        counts[role] += 1
        counts[row["status"]] += 1
        check_saved_call(req, row)
        call_rows[i], call_requests[i] = row, req
    need("counts:actual_roles", {role: counts[role] for role in
         ("action_error", "backward", "same_table_defects", "uniform_bounds", "project_exact")}
         == protocol["expected_calls"]["roles"])
    need("counts:16_and_6", counts["returned"] == 16 and counts["raised"] == 6)
    actual_counts = parsed[pfx + "COUNTS.original.json"]
    need("counts:result_equal", result["counts"] == actual_counts and actual_counts ==
         {"groups": 9, "call_attempts": 22, "returned": 16, "raised": 6,
          "roles": protocol["expected_calls"]["roles"], "independent_enumeration_runs": 1,
          "independent_deterministic_policies": 27})

    nested_ids = set()
    def visit_calls(value):
        if type(value) is dict:
            if {"ordinal", "label", "role", "status"} <= set(value):
                i = value["ordinal"]
                equal("nested_call:" + str(i), value, call_rows[i])
                nested_ids.add(i)
            for child in value.values():
                visit_calls(child)
        elif type(value) in (tuple, list):
            for child in value:
                visit_calls(child)
        elif type(value) is Inert:
            for key, child in value.fields:
                visit_calls(child)
    for value in case_values.values():
        visit_calls(value)
    need("calls:all22_referenced_by_cases", nested_ids == set(range(1, 23)))

    q4 = case_values["Q04"]
    equal("Q04:reference_original", decoded["Q04.REFERENCE.original.json"],
          {"world": q4["world"], "reference": q4["reference"]})
    ref, world = q4["reference"], q4["world"]
    expected_actions = (((F(3, 10), F(6, 25), F(689, 2000)),),
                        ((F(21, 100), F(7, 50), F(11, 50)),
                         (F(8, 25), F(81, 200), F(13, 50))))
    equal("Q04:true_action_words", ref["bellman_action_values"], expected_actions)
    equal("Q04:Bellman_words", ref["bellman_values"],
          ((F(689, 2000),), (F(11, 50), F(81, 200)), (F(3, 5), F(1, 5))))
    equal("Q04:approximate_words", ref["approximate_tables"],
          (((F(57, 200), F(13, 50), F(11, 40)),),
           ((F(43, 200), F(113, 800), F(409, 2000)),
            (F(8, 25), F(641, 1600), F(57, 200)))))
    equal("Q04:selection", ref["selected"], ((0,), (0, 1)))
    saved_policies = ref["enumerated_policies"]
    ids = {row["policy"] for row in saved_policies}
    need("Q04:27_saved_distinct_complete", len(saved_policies) == len(ids) == 27 and all(
        type(p) is tuple and len(p) == 3 and all(type(a) is int and 0 <= a < 3 for a in p)
        for p in ids))
    # Iterate only recorded rows. No product/range policy construction or candidate replay.
    for i, saved in enumerate(saved_policies):
        root_a, s0_a, s1_a = saved["policy"]
        expected_children = (ref["bellman_action_values"][1][0][s0_a],
                             ref["bellman_action_values"][1][1][s1_a])
        equal(f"Q04:saved_policy:{i}:child_words", saved["child_values"], expected_children)
        action = world["layers"][0][0][root_a]
        if action["kind"] == "stop":
            expected_root = action["value"]
        else:
            recorded_child = saved["child_values"]
            means = [sum((p * v for p, v in zip(kernel, recorded_child)), F())
                     for kernel in action["kernels"]]
            expected_root = action["lambda"] * (max(means) + action["payoff"]) - action["fee"]
        need(f"Q04:saved_policy:{i}:root_word", saved["root_value"] == expected_root)
    need("Q04:saved_maximum", max(row["root_value"] for row in saved_policies) ==
         ref["enumeration_maximum"] == F(689, 2000))
    need("Q04:selected_root", ref["policy_values"][0][0] == F(3, 10))
    need("Q04:regret", ref["bellman_values"][0][0] - ref["policy_values"][0][0] == F(89, 2000))
    point = q4["pointwise"]["value"]
    uniform = q4["uniform"]["value"]
    need("Q04:pointwise_direct", point["policy_regret_direct"][0][0] == F(337, 3200))
    need("Q04:uniform_direct", uniform["direct_action_table_loss_bound"] == F(1821, 8000))
    for t in range(3):
        for i, (optimal, selected, critic) in enumerate(zip(
                ref["bellman_values"][t], ref["policy_values"][t], world["critic"][t])):
            need(f"Q04:t{t}s{i}:value_envelopes",
                 abs(optimal - critic) <= point["optimal_value_error"][t][i] and
                 abs(selected - critic) <= point["policy_value_error"][t][i])
            need(f"Q04:t{t}s{i}:regret_envelope",
                 0 <= optimal - selected <= point["policy_regret_direct"][t][i] <=
                 point["policy_regret_symmetric"][t][i])
    q3 = case_values["Q03"]
    need("Q03:tight_2epsilon", q3["true_regret"] == max(q3["true_values"]) -
         q3["true_values"][q3["chosen"]] == q3["candidate"]["value"]["policy_regret_direct"][0][0] == F(1, 5))
    q5 = case_values["Q05"]
    need("Q05:delta100", q5["new_residual"] - q5["old_residual"] == 100)
    equal("Q05:direct_unchanged", q5["pointwise"]["value"]["policy_regret_direct"],
          q5["old_pointwise"]["policy_regret_direct"])
    need("Q05:symmetric_plus200",
         q5["pointwise"]["value"]["policy_regret_symmetric"][0][0] -
         q5["old_pointwise"]["policy_regret_symmetric"][0][0] == 200)
    need("Q05:reference_not_repeated", q5["independent_policy_enumeration_repeated"] is False)
    q6 = case_values["Q06"]
    need("Q06:future_residual_retained",
         [row["candidate"]["value"]["direct_action_table_loss_bound"] for row in q6["variants"]]
         == [F(1, 10), F(3, 10)])
    q7 = case_values["Q07"]["candidate"]["value"]
    need("Q07:Stop_future_zero", q7["optimal_value_error"][-1] == (F(1000),)
         and q7["policy_regret_direct"][0] == (F(1, 50),))
    q9 = case_values["Q09"]
    equal("Q09:separate_fixture", decoded["Q09.FIXTURE.original.json"],
          {"fixture": q9["fixture"], "layout": q9["layout"]})
    equal("Q09:type_roundtrip", q9["restored"], q9["fixture"])
    equal("Q09:JSON_text", parse(q9["json_text"]), q9["json_decoded"])
    need("Q09:sequence_kind_loss_explicit", type(q9["fixture"]["tuple_pair"]) is tuple
         and type(q9["fixture"]["list_pair"]) is list
         and type(q9["json_decoded"]["tuple_pair"]) is type(q9["json_decoded"]["list_pair"]) is list)
    need("result:scope", result["passed"] is True and result["completed_cases"] == cases
         and result["models_remote_integrals_roots_samples_targets"] == 0 and
         result["automatic_retuning_or_retries"] is False)
    dump(output / "TYPED_GRAPH_READBACK.json", {"complete_graphs": 65, "graphs": GRAPH_STATS})
    dump(output / "SAVED_CALL_INDEX.json", {"count": 22, "calls": [
        {"ordinal": i, "label": call_rows[i]["label"], "role": call_rows[i]["role"],
         "status": call_rows[i]["status"], "return_pin": pin_bytes(raw[pfx + f"CALL_{i:03d}.RETURN.original.json"])}
        for i in range(1, 23)]})
    dump(output / "Q04_SAVED_POLICY_WORDS.json", plain({
        "saved_policies": saved_policies, "bellman_values": ref["bellman_values"],
        "policy_values": ref["policy_values"], "approximate_tables": ref["approximate_tables"],
        "pointwise_envelopes": point, "uniform_envelopes": uniform,
        "new_policy_enumeration": False}))
    summary = {"schema": "hepta.fixed-nine.actual-readonly.v1", "passed": True,
        "archive": pin_bytes(archive_bytes), "source_manifest": pin_bytes(raw["SOURCE_MANIFEST.json"]),
        "protocol": pin_bytes(raw["PROTOCOL.json"]), "original_result": pin_bytes(raw[pfx + "RESULT.json"]),
        "archive_members": 89, "original_return_files": 78, "typed_graphs": 65,
        "original_cases": 9, "original_internal_predicates": 75,
        "original_calls": 22, "original_returns": 16, "original_expected_exceptions": 6,
        "saved_policy_rows": 27, "original_enumeration_runs_recorded": 1,
        "readonly_checks": len(CHECKS), "Q04": {"root_optimum": "689/2000",
            "selected_root": "3/10", "regret": "89/2000", "pointwise_direct": "337/3200",
            "uniform_direct": "1821/8000"},
        "original_child": status,
        "operations_here": {"candidate_imports": 0, "candidate_calls": 0,
            "policy_enumeration_runs": 0, "qualification_runs": 0,
            "model_native_codec_target_calls": 0},
        "scope": "Complete saved artifact and local Fraction arithmetic audit; no shared-NN global optimum claim.",
        "outer_exit_evidence": "Parent reported original outer exit 0; independently verified its full archive/report and saved child exit 0."}
    dump(output / "CHECKS.json", CHECKS)
    dump(output / "RESULT.json", summary)
    print(json.dumps({"passed": True, "checks": len(CHECKS), "cases": 9,
                      "original_internal_predicates": 75, "new_enumerations": 0}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    original = Path(args.original).resolve()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    try:
        audit(original, output)
    except BaseException as error:
        dump(output / "FAILED_PREFIX.json", {"passed": False, "checks": CHECKS,
            "error_type": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "graph_prefix": GRAPH_STATS,
            "automatic_retry": False})
        raise


if __name__ == "__main__":
    main()
