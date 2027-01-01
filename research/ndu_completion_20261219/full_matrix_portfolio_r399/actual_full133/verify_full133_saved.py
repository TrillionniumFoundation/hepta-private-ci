"""Independent read-only arithmetic audit of the original full133 result."""
import base64
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import sys

CHECKS = []
COUNTS = {"reduce": 0, "evaluate": 0, "risk": 0, "difference": 0}
PACKET_PIN = (2744472, "c5c0e9b8ad6a57c78151261d9eca4a56c4fa2501135010ed4b73f6875d454e24")
RESULT_PIN = (1086974, "f67244eaafafac9b368fa26eedcf78cb4e42973d5640df61a699c45434be1230")
SOURCES = {
    "FIXED133_SPEC_ZH.md": (11482, "5e0cab74ea5f107494266acaf274e08f9d641c83e8e683a0fdd6f241c20f1c58"),
    "OUTPUT_RESOURCE_BOUND_ZH.md": (6489, "5495d6473cdb745c8a646df232e458c5b3be0b3a5ed3d95b515026cb859c4da7"),
    "RUN_ONCE.py": (9148, "2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777"),
    "RUN_OWNER.py": (13392, "0b68038dcb91cff4cf1e0fe751e729f4d9387e04dd486c1a54c843d61ac923a7"),
    "source/full_matrix_state.py": (21269, "c5ffdc2a4b23cab31b500fa166c708c531d950c1eaf3286adfdeb6874e566c3f"),
    "source/joint_moment_state.py": (11423, "1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db"),
    "source/qualify_full_portfolio.py": (30272, "3ade7fd274684bbe8d089cc86b7b0b1b7b2b9a42e69fc38a3a941f5132e9749b"),
    "source/risk_interval.py": (5720, "8c16833efb624445d4de6d06e19c53a2331981abd51022e554e72aa73476eacb"),
}


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def pin_dict(raw):
    size, digest = pin(raw)
    return {"bytes": size, "sha256": digest}


def need(condition, label):
    CHECKS.append({"label": label, "passed": bool(condition)})
    if not condition:
        raise AssertionError(label)


def read(path, expected):
    raw = Path(path).read_bytes()
    need(pin(raw) == expected, "whole input " + Path(path).name)
    return raw


def decode(value):
    if type(value) is list:
        return [decode(item) for item in value]
    if type(value) is dict:
        if set(value) == {"numerator_hex", "denominator_hex"}:
            n, d = int(value["numerator_hex"], 16), int(value["denominator_hex"], 16)
            if d <= 0 or math.gcd(n, d) != 1 or max(abs(n).bit_length(), d.bit_length()) > 1024:
                raise ValueError("noncanonical or oversized retained rational")
            return F(n, d)
        return {key: decode(item) for key, item in value.items()}
    return value


def payload(raw):
    wrapper = json.loads(raw)
    need(not wrapper.get("isError", False), "original MCP success envelope")
    rows = wrapper["content"]
    need(len(rows) == 1 and rows[0]["type"] == "text", "single original MCP payload")
    return json.loads(rows[0]["text"])


def fields(value, kind):
    need(value["type"] == kind, "declared result type " + kind)
    return value["fields"]


def atom_moments(atoms):
    atoms = [fields(item, "FullAtom") for item in atoms]
    total = sum(item["count"] for item in atoms)
    d = len(atoms[0]["exposure"])
    weighted = [(F(item["count"], total), item["exposure"], item["fee"]) for item in atoms]
    m = [sum((p * x[i] for p, x, c in weighted), F(0)) for i in range(d)]
    A = [[sum((p * x[i] * x[j] for p, x, c in weighted), F(0))
          for j in range(d)] for i in range(d)]
    b = [sum((p * x[i] * c for p, x, c in weighted), F(0)) for i in range(d)]
    c0 = sum((p * c for p, x, c in weighted), F(0))
    d0 = sum((p * c * c for p, x, c in weighted), F(0))
    return m, A, b, c0, d0, weighted


def matrix_values(moments, values):
    d = len(values)
    matrix = [[F(0)] * d for _ in range(d)]
    k = 0
    for i in range(d):
        for j in range(i, d):
            matrix[i][j] = matrix[j][i] = moments["A_upper"][k]
            k += 1
    mean = sum((x * v for x, v in zip(moments["m"], values)), F(0)) - moments["c0"]
    second = sum((matrix[i][j] * values[i] * values[j]
                  for i in range(d) for j in range(d)), F(0))
    second += moments["d0"] - 2 * sum((b * v for b, v in zip(moments["b"], values)), F(0))
    return mean, second, second - mean * mean


def audit(packet_path, result_path):
    packet_raw = read(packet_path, PACKET_PIN)
    raw = read(result_path, RESULT_PIN)
    packet, result = json.loads(packet_raw), decode(json.loads(raw))
    members = {}
    for item in packet["files"]:
        name = item["name"]
        need(name not in members, "unique original member " + name)
        content = item["content"].encode()
        need(pin(content) == (item["bytes"], item["sha256"]), "whole original member " + name)
        members[name] = content
    need(len(members) == 37, "complete 37 original members")
    need(members["actual_v1/RESULT.json"] == raw, "raw RESULT same as packet")
    request = json.loads(members["H_REQUEST.NORMAL.original.json"])
    start = payload(members["START.original.json"])
    status = payload(members["STATUS.original.json"])
    streams = payload(members["READ.original.json"])
    need(pin(members["H_REQUEST.NORMAL.original.json"]) ==
         (416, "5b37d031d85fe89994c356e8cf744d280f6cafd531c70dd86db3e94baf3ecaf5"), "frozen original request")
    need(start["job"]["id"] == status["job_id"] == streams["job_id"] == "1a2d3055156-5600-216f", "one original native job")
    need(start["reused"] is False and start["job"]["request_digest"] ==
         "9170d9815be1f4f3bc7872f0ef118957bdde2552653c551a2041ae8b33ce7ac6", "first native request identity")
    for key in ("host", "executable", "args", "cwd", "idempotency_key"):
        need(start["job"][key] == request[key], "executed exact " + key)
    need(status["state"] == "succeeded" and status["exit_code"] == 0 and
         status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"],
         "durable original H0")
    for channel, expected in (("stdout", members["H_STDOUT.original.json"]), ("stderr", b"")):
        item = streams[channel]
        need(item["offset"] == 0 and item["next_offset"] == item["size"] == len(expected) and
             item["eof"] and bytes.fromhex(item["bytes_hex"]) == item["text"].encode() == expected,
             "whole original " + channel)
    transport = json.loads(members["transport_v1/RESULT.json"])
    need(members["H_STDOUT.original.json"] == members["transport_v1/RESULT.json"], "whole transport equality")
    need(transport["exit_code"] == 0 and transport["terminal_known"] and
         transport["launch_attempted"] and transport["launch_returned"] and not transport["timed_out"] and
         transport["first_error"] is None and not transport["secondary_errors"] and not transport["io_errors"],
         "complete original child lifecycle")
    for channel in ("stdout", "stderr"):
        saved = members["transport_v1/" + channel.upper() + ".original"]
        need({key: transport[channel][key] for key in ("bytes", "sha256")} == pin_dict(saved)
             and transport[channel]["complete_after_terminal"], "child saved " + channel)
    summary = json.loads(members["transport_v1/STDOUT.original"])
    need(summary["status"] == "PASS" and summary["scientific_status"] == "PASS" and
         summary["result"] == pin_dict(raw) and summary["complete_result_retained"] and
         summary["first_error"] is summary["retention_error"] is None and not summary["secondary_errors"],
         "original successful child summary")
    freeze = json.loads(members["RUN_FREEZE.original.json"])
    need({key: (v["bytes"], v["sha256"]) for key, v in freeze["files"].items()} == SOURCES,
         "all eight reviewed source pins")
    for name in ("sources_before", "sources_used", "sources_after"):
        need(result[name] == freeze["files"], "whole source binding " + name)
    need(result["interpreter_before"] == result["interpreter_after"] == freeze["interpreter"]["pin"],
         "same whole interpreter")
    info = payload(members["RESULT_FILE_INFO.original.json"])
    cursor, chunks = 0, []
    for index in range(17):
        page = payload(members["pages/RESULT.%04d.raw.json" % index])
        part = base64.b64decode(page["data_base64"], validate=True)
        need(page["version"] == info["version"] and page["offset"] == cursor and
             page["next_offset"] == cursor + len(part) and page["chunk_sha256"] == pin(part)[1],
             "exact stable original page " + str(index))
        cursor += len(part)
        need(page["eof"] == (index == 16), "page EOF " + str(index))
        chunks.append(part)
    need(b"".join(chunks) == raw and cursor == RESULT_PIN[0], "all17 pages reconstruct exact RESULT")
    q = result["qualification"]
    need(result["status"] == q["status"] == "PASS" and result["first_error"] is None and
         not result["secondary_errors"] and q["first_error"] is None, "original scientific completion")
    need(len(q["calls"]) == q["calls_entered"] == 133 and q["calls_returned"] == 102 and
         q["expected_refusals"] == 31 and len(q["references"]) == 101, "fixed scientific counts")
    need(len(q["checks"]) == q["checks_attempted"] == q["checks_passed"] == 916, "all original assertion rows")
    for row in q["checks"]:
        label = row["label"]
        if "actual" in row:
            passed = row["actual"] == row["expected"]
        else:
            e = row["evidence"]
            if label.endswith(".sqrt_witness"):
                passed = e["floor"] ** 2 * e["denominator"] <= e["scaled"] < (e["floor"] + 1) ** 2 * e["denominator"]
            elif label.endswith(".width"):
                passed = 0 <= e[1] - e[0] <= e[2] * e[3] / e[4]
            elif label == "F04.missing_cross_factor_fails":
                passed = e[0] < e[1]
            elif label == "F05.component_bound_is_insufficient":
                passed = e[0] > e[1]
            elif label == "F07.law_dependent_nonconcavity":
                passed = e[1] < (e[0] + e[2]) / 2
            elif label == "F08.fixed_law_concavity":
                passed = e[1] >= (e[0] + e[2]) / 2
            elif label == "F09.strict_discrete_max":
                passed = e["selected_lower"] > max(r["upper"] for r in q["N32"]["rows"] if r["j"] != e["max_lower_j"])
            elif label == "F09.gap_bound":
                passed = e["maximum_upper"] - e["selected_lower"] + e["curvature_grid_bound"] <= e["epsilon_opt"]
            elif label == "F09.sqrt17_witness":
                passed = e["floor"] ** 2 <= e["scaled_radicand"] < (e["floor"] + 1) ** 2
            elif label == "F09.interior_optimum":
                passed = 0 < e["w_lower"] <= e["w_upper"] < 1
            elif label == "F09.independent_optimum_gap":
                passed = e["optimum_upper"] - q["N32"]["selection"]["selected_lower"] <= q["N32"]["selection"]["epsilon_opt"]
            elif label == "all_checks_passed":
                passed = e == [len(q["checks"]) - 1, len(q["checks"]) - 1]
            else:
                raise ValueError("unhandled original predicate " + label)
        need(row["passed"] and passed, "original independent check " + label)
    references = {row["id"]: row for row in q["references"]}
    planned = {row["id"]: row for row in q["planned_refusals"]}
    calls = {row["id"]: row for row in q["calls"]}
    need(len(calls) == 133 and len(references) == 101 and len(planned) == 31, "unique scientific identities")
    for call in q["calls"]:
        label, kind, inputs = call["id"], call["kind"], call["inputs"]
        need(call["entered"] is True, label + " entered")
        journal = call["journal"]
        for key in ("H_calls", "model_calls", "provider_calls", "budget_mutations"):
            need(journal[key] == 0, label + " zero " + key)
        if not call["returned"]:
            expected = {"type": "ValueError", "message": planned[label]["message"]}
            need(call["status"] == "EXPECTED_REFUSAL" and call["exception"] == journal["first_error"] == expected
                 and call["result"] is None and planned[label]["kind"] == kind, label + " exact preserved refusal")
            continue
        COUNTS[kind] += 1
        need(call["status"] == "RETURNED" and call["exception"] is None and journal["first_error"] is None,
             label + " complete return")
        if kind == "reduce":
            atoms, component, total, fee = inputs
            m, A, b, c0, d0, weighted = atom_moments(atoms)
            v = fields(call["result"], "FullMoments")
            need(v["m"] == m and v["A_upper"] == [A[i][j] for i in range(len(m)) for j in range(i, len(m))]
                 and v["b"] == b and (v["c0"], v["d0"]) == (c0, d0), label + " independent ordered moments")
            need((v["component_gamma"], v["total_gamma"], v["fee_max"]) == (component, total, fee), label + " support")
            ref = references[label]
            need(ref["A"] == A and ref["inputs"] == inputs and ref["result"] == [m, v["A_upper"], b, c0, d0],
                 label + " independent original reference")
        elif kind == "evaluate":
            moments, values = fields(inputs[0], "FullMoments"), inputs[1]
            expected = matrix_values(moments, values)
            v = fields(call["result"], "Evaluation")
            need((v["mean"], v["second"], v["variance"]) == expected and v["variance"] >= 0,
                 label + " independent matrix evaluation")
            ref = references[label]
            atoms, ref_values = ref["inputs"]
            m, A, b, c0, d0, weighted = atom_moments(atoms)
            need(values == ref_values and (moments["m"], moments["b"], moments["c0"], moments["d0"]) ==
                 (m, b, c0, d0) and moments["A_upper"] == [A[i][j] for i in range(len(m)) for j in range(i, len(m))],
                 label + " reference atoms actually match moments")
            payoffs = [(p, sum((xv * vv for xv, vv in zip(x, values)), F(0)) - c) for p, x, c in weighted]
            mean = sum((p * y for p, y in payoffs), F(0))
            direct = [mean, sum((p * y * y for p, y in payoffs), F(0)),
                      sum((p * (y - mean) ** 2 for p, y in payoffs), F(0))]
            need(tuple(direct) == expected and ref["result"] == direct, label + " independent direct centered variance")
        elif kind == "risk":
            e, beta, delta, precision = fields(inputs[0], "Evaluation"), *inputs[1:]
            v = fields(call["result"], "RiskInterval")
            radicand, scale = 1 + e["variance"] / delta, 1 << precision
            integer = math.isqrt((radicand.numerator * scale * scale) // radicand.denominator)
            lo = F(integer, scale)
            hi = lo if lo * lo == radicand else F(integer + 1, scale)
            lower, upper = e["mean"] - beta * delta * (hi - 1), e["mean"] - beta * delta * (lo - 1)
            need(lo * lo <= radicand <= hi * hi and (v["sqrt_lower"], v["sqrt_upper"]) == (lo, hi),
                 label + " independent integer square interval")
            need((v["value_lower"], v["value_upper"], v["width_upper_bound"]) ==
                 (lower, upper, beta * delta / scale), label + " independent risk enclosure")
            ref = references[label]
            need(ref["inputs"] == inputs and ref["floor"] == integer and ref["result"] == [lower, upper],
                 label + " exact original root reference integers")
        elif kind == "difference":
            left, right = fields(inputs[0], "FullMoments"), fields(inputs[1], "FullMoments")
            lo, hi = inputs[2]
            beta = inputs[3]
            gamma, fee = max(left["total_gamma"], right["total_gamma"]), max(left["fee_max"], right["fee_max"])
            L, U = min(F(0), gamma * lo) - fee, max(F(0), gamma * hi)
            center, B = (L + U) / 2, max(abs(lo), abs(hi))
            dm = [a - b for a, b in zip(left["m"], right["m"])]
            da = [a - b for a, b in zip(left["A_upper"], right["A_upper"])]
            db = [a - b for a, b in zip(left["b"], right["b"])]
            dc, dd = left["c0"] - right["c0"], left["d0"] - right["d0"]
            mean = B * sum(map(abs, dm), F(0)) + abs(dc)
            ordered, k = F(0), 0
            for i in range(len(dm)):
                for j in range(i, len(dm)):
                    ordered += (1 if i == j else 2) * abs(da[k])
                    k += 1
            second = B * B * ordered + 2 * B * sum((abs(b + center * m) for b, m in zip(db, dm)), F(0)) + abs(dd + 2 * center * dc)
            variance = second + (U - L) * mean
            v = fields(call["result"], "DifferenceBound")
            need(tuple(v[k] for k in ("payoff_lower", "payoff_upper", "mean_error", "centered_second_error", "variance_error", "risk_function_error")) ==
                 (L, U, mean, second, variance, mean + beta * variance / 2), label + " independent conditional moment error")
    need(COUNTS == {"reduce": 11, "evaluate": 46, "risk": 43, "difference": 2}, "all102 returns independently recomputed")
    grid, selected = q["N32"]["rows"], q["N32"]["selection"]
    need(len(grid) == 33, "all33 portfolio rows")
    for index, row in enumerate(grid):
        w = F(index, 32)
        need(row["j"] == index and row["w"] == w and row["mean"] == -F(11, 20) + w / 20 and row["variance"] == w * w / 4,
             "portfolio hand moments " + str(index))
        need((row["lower"], row["upper"]) == (row["value"]["fields"]["value_lower"], row["value"]["fields"]["value_upper"]),
             "portfolio row exact endpoints " + str(index))
    best_lower = max(range(33), key=lambda i: (grid[i]["lower"], -i))
    best_upper = max(range(33), key=lambda i: (grid[i]["upper"], -i))
    need(best_lower == best_upper == selected["max_lower_j"] == selected["max_upper_j"] == 16, "independent grid winners")
    optimum = references["F09.sqrt17"]
    root_floor = math.isqrt(17 << 128)
    root_lo, root_hi = F(root_floor, 1 << 64), F(root_floor + 1, 1 << 64)
    f_lo, f_hi = -(39 + root_hi) / 80, -(39 + root_lo) / 80
    need(optimum["floor"] == root_floor and optimum["lower_square"] == root_floor ** 2 and
         optimum["upper_square"] == (root_floor + 1) ** 2 and optimum["scaled_radicand"] == 17 << 128,
         "independent optimum exact integer witness")
    need((optimum["sqrt_lower"], optimum["sqrt_upper"], optimum["optimum_lower"], optimum["optimum_upper"]) ==
         (root_lo, root_hi, f_lo, f_hi), "independent closed form optimum enclosure")
    curvature, epsilon = F(1, 64 * 32 * 32), F(1, 64 * 32 * 32) + F(1, 16 * (1 << 32))
    gap_lo, gap_hi = f_lo - grid[16]["upper"], f_hi - grid[16]["lower"]
    need(selected["curvature_grid_bound"] == curvature and selected["epsilon_opt"] ==
         selected["optimization_gap_upper_bound"] == epsilon and gap_hi <= epsilon and gap_lo >= 0,
         "continuous optimum gap bound with numerical interval error")
    need(calls["N14"]["journal"]["evaluation_prefix"]["variance"] == -F(3, 40), "negative variance preserved without clamp")
    need(calls["N22"]["journal"]["checked_operations"] == 6 and calls["N22"]["journal"]["maximum_fraction_bits"] == 511,
         "first511bit refusal preserved")
    need(calls["N30"]["journal"]["checked_operations"] == 1 and calls["N30"]["journal"]["maximum_fraction_bits"] == 257,
         "first257bit square refusal preserved")
    return {"schema": "hepta.r399.full133.independent-root-arithmetic.v1", "status": "PASS",
            "original_packet_pin": pin_dict(packet_raw), "original_result_pin": pin_dict(raw),
            "whole_original_page_count": 17, "recomputed_returns": COUNTS,
            "original_refusals_checked": 31, "original_reference_rows": 101,
            "original_assertions": 916, "selected_grid_index": best_lower,
            "epsilon_opt_exact": str(epsilon), "actual_closed_form_gap_interval": [str(gap_lo), str(gap_hi)],
            "scope": "Independent saved-data arithmetic and original transport/source join; no candidate import/call or native replay.",
            "candidate_imports": 0, "candidate_calls": 0, "native_dispatches": 0,
            "original_real_encoder_calibrated": False, "original_physical_law_admitted": False,
            "checks": CHECKS, "check_count": len(CHECKS)}


if __name__ == "__main__":
    try:
        output = audit(sys.argv[1], sys.argv[2])
    except BaseException as error:
        output = {"schema": "hepta.r399.full133.independent-root-arithmetic.v1",
                  "status": "FAILED", "first_error": {"type": type(error).__name__, "message": str(error)},
                  "checks": CHECKS, "check_count": len(CHECKS), "candidate_imports": 0, "candidate_calls": 0}
    sys.stdout.write(json.dumps(output, sort_keys=True, separators=(",", ":")) + "\n")
    raise SystemExit(0 if output["status"] == "PASS" else 1)
