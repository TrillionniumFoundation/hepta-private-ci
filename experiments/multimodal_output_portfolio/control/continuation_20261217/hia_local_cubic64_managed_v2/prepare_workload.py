#!/usr/bin/env python3
"""ROOT-only, stdlib, exact-data preparation; never imports or executes HIA."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import resource
import signal
import sys
import time

Q = 65536
EXPORT = "ndu_q16_cubic64"
WORK_CPU, WORK_WALL = 6.0, 10.0
PUB_CPU, PUB_WALL = 8.0, 15.0
READ_CAP, FILE_CAP, OUTPUT_CAP = 16 << 20, 2 << 20, 2 << 20
CHECK_CAP = 20000
EXPECTED_NAMES = (
    "CORE.json", "FIXED_MENU.json", "ACTUAL_LOCAL_MENU.json",
    "ASSESSMENT.json", "ROOT_RECEPTION.json", "PRODUCER_MANIFEST.json",
    "RECEIVER_INPUT.json", "WORKLOAD_SCHEMA.json",
)
STATS = {"checks": 0, "bytes_read": 0, "reference_cases": 0,
         "reference_comparisons": 0, "saved_local_records": 0,
         "new_Q80_searches": 0, "HIA_imports": 0, "Core_executions": 0,
         "native_calls": 0, "model_calls": 0}
W0 = C0 = None

def cpu():
    return resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime

def work_gate():
    if cpu() - C0 > WORK_CPU or time.monotonic() - W0 > WORK_WALL:
        raise RuntimeError("fixed preparation work budget exhausted")

def need(value, reason):
    work_gate()
    STATS["checks"] += 1
    if STATS["checks"] > CHECK_CAP:
        raise RuntimeError("fixed preparation check cap exhausted")
    if not value:
        raise ValueError(reason)

def unique_object(items):
    d = {}
    for key, value in items:
        if key in d:
            raise ValueError("duplicate JSON key: " + key)
        d[key] = value
    return d

def parse_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def encode_json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2,
                       allow_nan=False) + "\n").encode("ascii")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}

def read_bytes(path, cap=FILE_CAP):
    work_gate()
    with path.open("rb") as f:
        raw = f.read(cap + 1)
    need(len(raw) <= cap, "file byte cap: " + path.name)
    STATS["bytes_read"] += len(raw)
    need(STATS["bytes_read"] <= READ_CAP, "total read cap")
    return raw

def read_pinned(path, expected, cap=FILE_CAP):
    raw = read_bytes(path, cap)
    need(pin(raw) == expected, "full byte/SHA/Git identity: " + path.name)
    return raw

def rational(value, label):
    need(isinstance(value, list) and len(value) == 2, "rational pair " + label)
    need(all(type(x) is str and len(x) <= 2048 for x in value), "rational text " + label)
    need(re.fullmatch(r"-?(0|[1-9][0-9]*)", value[0]) is not None, "numerator " + label)
    need(re.fullmatch(r"[1-9][0-9]*", value[1]) is not None, "denominator " + label)
    n, d = int(value[0]), int(value[1])
    need(n.bit_length() <= 8192 and d.bit_length() <= 8192, "rational bit cap")
    result = Fraction(n, d)
    need([str(result.numerator), str(result.denominator)] == value, "canonical rational " + label)
    return result

def pair(value):
    return [str(value.numerator), str(value.denominator)]

def polynomial(value):
    return Fraction(9, 8) * value + value ** 3 / 64

def rne_nonnegative(value):
    need(value >= 0, "RNE domain")
    n, d = value.numerator, value.denominator
    whole, remainder = divmod(n, d)
    return whole + int(2 * remainder > d or (2 * remainder == d and whole % 2 == 1))

def reference_case(case_id, p, a, b):
    need(all(type(x) is int and 0 <= x <= Q for x in (p, a, b)), "u32 Q16 case domain")
    probability = Fraction(p, Q)
    left, right = Fraction(a, Q), Fraction(b, Q)
    mean = probability * left + (1 - probability) * right
    variance = probability * (1 - probability) * (left - right) ** 2
    rhs = mean - variance / 4
    need(0 <= rhs <= 1, "binary CE common domain")
    # A separate ordered-grid search; no Core quotient/remainder formula is used.
    lo, hi = 0, Q - 1
    for _ in range(16):
        need(lo <= hi, "ordered reference interval")
        mid = (lo + hi + 1) // 2
        STATS["reference_comparisons"] += 1
        if polynomial(Fraction(mid, Q)) <= rhs:
            lo = mid
        else:
            hi = mid - 1
    need(lo == hi, "sixteen comparisons isolate one grid point")
    lower = polynomial(Fraction(lo, Q))
    upper = polynomial(Fraction(lo + 1, Q))
    need(lower <= rhs < upper, "exact floor enclosure")
    STATS["reference_cases"] += 1
    return {"id": case_id, "arguments": [p, a, b], "mean": pair(mean),
            "variance": pair(variance), "rhs": pair(rhs), "reference_k": lo,
            "lower_polynomial": pair(lower), "upper_polynomial": pair(upper),
            "reference_comparisons": 16}

def validate_provenance(data, spec):
    menu = data["ACTUAL_LOCAL_MENU.json"]
    root = data["ROOT_RECEPTION.json"]
    received = data["RECEIVER_INPUT.json"]
    manifest = data["PRODUCER_MANIFEST.json"]
    need(root["normal"] is True and root["independent_actual_outcome_accepted"] is True,
         "historical ROOT reception")
    need(root["receiver_INPUT"] == spec["dependencies"]["RECEIVER_INPUT.json"]["git_blob"],
         "ROOT to receiver INPUT")
    need(root["original_producer_job"] == menu["original_job_id"] ==
         received["producer"]["original_job_id"], "original job chain")
    need(root["receiver_job"] == menu["normal_receiver_job_id"], "receiver job chain")
    need(root["selected_label"] == menu["label"] == "lambda_1_2", "historical partial label")
    need(root["selected_checkpoint_sha256"] == menu["checkpoint_sha256"], "partial checkpoint identity")
    need(root["thetaF"] is None and root["remaining_original_kappa_positions"] == 17,
         "historical partial remains non-feasible")
    selected = [r for r in root["candidates"] if r["label"] == menu["label"]]
    need(len(selected) == 1 and selected[0]["pass"] == 79, "original 79 of 96 kept")
    for key, filename in (("root_normal", "ROOT_RECEPTION.json"),
                          ("receiver_input", "RECEIVER_INPUT.json"),
                          ("producer_manifest", "PRODUCER_MANIFEST.json"),
                          ("assessment", "ASSESSMENT.json")):
        need(menu[key] == spec["dependencies"][filename], "fixed local source pin " + key)
    producer_manifest_pin = received["producer"]["manifest"]
    need({k: producer_manifest_pin[k] for k in ("bytes", "sha256", "git_blob")} ==
         spec["dependencies"]["PRODUCER_MANIFEST.json"], "receiver manifest identity")
    need(manifest["publication_complete"] is True and manifest["fixed_menu_completed"] is True,
         "complete original producer manifest")
    need(len(manifest["files"]) + 1 == received["producer"]["observed_file_count"] == 125,
         "original complete payload count plus manifest")
    rows = {r["name"]: r for r in manifest["files"]}
    need(len(rows) == len(manifest["files"]), "unique original manifest names")
    assessment_row = rows[menu["assessment_manifest_name"]]
    need(assessment_row["bytes"] == menu["assessment"]["bytes"] and
         assessment_row["sha256"] == menu["assessment"]["sha256"], "assessment original row")
    checkpoint_row = rows[menu["checkpoint_manifest_name"]]
    need(checkpoint_row["bytes"] == menu["checkpoint_bytes"] and
         checkpoint_row["sha256"] == menu["checkpoint_sha256"], "checkpoint original row")
    need(menu["laws"] == ["continuous_q", "fine64_q", "legacy_hamilton16"], "three fixed laws")
    need(menu["alpha"] == ["1", "4"] and menu["linear"] == ["9", "8"] and
         menu["cubic"] == ["1", "64"], "current mathematical profile")
    assessment = data["ASSESSMENT.json"]
    need(assessment["domain_failures"] == [] and assessment["incomplete_paths"] == [],
         "saved selected assessment was domain-complete")
    return menu, assessment

def actual_local_cases(data, spec):
    menu, assessment = validate_provenance(data, spec)
    reports = []
    for law in menu["laws"]:
        law_record = assessment["laws"][law]
        need(law_record["available"] is True, "saved law available " + law)
        profile = law_record["profiles"][menu["profile"]]
        need(profile["available"] is True and
             profile["terminal_source"] == menu["original_terminal_source"], "Q32 source")
        root_class = profile["root_public_classes"][menu["root_public_class_index"]]
        need(root_class["root_public_sha256"] == menu["root_public_sha256"] and
             root_class["contexts"] == menu["contexts"], "fixed root public class")
        group = root_class["groups"][menu["group_index"]]
        need(group["public_sha256"] == menu["group_public_sha256"] and
             group["members"] == menu["members"] and group["zero_reach"] is False,
             "fixed original complete child alias class")
        local = group["local"]
        need(len(local["values"]) == len(local["weights"]) == 18, "all eighteen members")
        values = [rational(x, "value") for x in local["values"]]
        weights = [rational(x, "weight") for x in local["weights"]]
        need(all(0 <= x <= 1 and (x * (1 << 32)).denominator == 1 for x in values),
             "saved Q32 leaf grid and domain")
        need(all(w >= 0 for w in weights), "nonnegative saved raw masses")
        mass = sum(weights, Fraction())
        need(mass > 0 and mass == rational(local["normalizer"], "normalizer"), "saved mass")
        mean = sum((w * x for w, x in zip(weights, values)), Fraction()) / mass
        variance = sum((w * (x - mean) ** 2 for w, x in zip(weights, values)), Fraction()) / mass
        rhs = mean - variance / 4
        need(mean == rational(local["mean"], "mean"), "independent conditional mean")
        need(variance == rational(local["variance"], "variance"), "independent conditional variance")
        need(rhs == rational(local["rhs"], "rhs") and 0 <= rhs <= 1, "independent current CE")
        lower = rational(local["value_interval"][0], "lower Q80")
        upper = rational(local["value_interval"][1], "upper Q80")
        width = upper - lower
        inverse = local["inverse"]
        need(inverse["grid_bits"] == 80 and inverse["comparisons"] == 80, "original inverse metadata")
        need(0 <= lower <= upper <= 1 and width <= Fraction(1, 1 << 80), "saved Q80 width")
        need((lower * (1 << 80)).denominator == (upper * (1 << 80)).denominator == 1,
             "saved endpoint Q80 grid")
        need(polynomial(lower) == rational(inverse["lower_polynomial"], "lower polynomial") and
             polynomial(upper) == rational(inverse["upper_polynomial"], "upper polynomial"),
             "saved endpoint polynomials")
        need(polynomial(lower) <= rhs <= polynomial(upper), "saved original real inverse enclosure")
        word = rne_nonnegative(rhs * Q)
        need(0 <= word <= Q and abs(Fraction(word, Q) - rhs) <= Fraction(1, 2 * Q),
             "host scalar Q16 RNE")
        reference = reference_case("actual_" + law, 0, word, word)
        output_value = Fraction(reference["reference_k"], Q)
        error_interval = [output_value - upper, output_value - lower]
        need(error_interval[0] > -Fraction(13, 9 * Q) - width and
             error_interval[1] <= Fraction(4, 9 * Q) + width, "signed local inverse error enclosure")
        reports.append({"law": law, "source_root_public_sha256": menu["root_public_sha256"],
                        "source_group_public_sha256": menu["group_public_sha256"],
                        "members": group["members"], "original_mean": pair(mean),
                        "original_variance": pair(variance), "original_rhs": pair(rhs),
                        "original_root_interval": [pair(lower), pair(upper)],
                        "host_Q16_word": word, "host_RNE_rhs_error": pair(Fraction(word, Q) - rhs),
                        "reference": reference, "output_minus_original_root_interval":
                        [pair(x) for x in error_interval],
                        "not_a_claim_of_lower_bound_for_original_root": True,
                        "fee_subtractions": 0, "new_Q80_searches": 0})
        STATS["saved_local_records"] += 1
    return reports

def cap_resource(which, soft, hard):
    current_soft, current_hard = resource.getrlimit(which)
    new_hard = hard if current_hard == resource.RLIM_INFINITY else min(hard, current_hard)
    new_soft = soft if current_soft == resource.RLIM_INFINITY else min(soft, current_soft)
    resource.setrlimit(which, (min(new_soft, new_hard), new_hard))

def alarm_handler(signum, frame):
    raise TimeoutError("fixed preparation total wall budget exhausted")

def publication_gate():
    if cpu() - C0 > PUB_CPU or time.monotonic() - W0 > PUB_WALL:
        raise RuntimeError("fixed preparation publication budget exhausted")

def publish(out, payloads):
    publication_gate()
    rows = []
    total = 0
    for name, value in payloads:
        publication_gate()
        raw = encode_json(value)
        total += len(raw)
        if len(raw) > OUTPUT_CAP or total > OUTPUT_CAP:
            raise RuntimeError("fixed preparation output cap")
        with (out / name).open("xb") as f:
            f.write(raw)
        rows.append({"name": name, **pin(raw)})
    manifest = {"schema": "hia-Q16-workload-preparation-manifest.v1",
                "publication_complete": True, "files": rows,
                "payload_bytes": total, "HIA_or_model_execution": False}
    raw = encode_json(manifest)
    if total + len(raw) > OUTPUT_CAP:
        raise RuntimeError("fixed preparation manifest cap")
    publication_gate()
    with (out / "MANIFEST.json").open("xb") as f:
        f.write(raw)
    return manifest

def main():
    global W0, C0
    W0, C0 = time.monotonic(), cpu()
    cap_resource(resource.RLIMIT_CPU, 9, 10)
    cap_resource(resource.RLIMIT_AS, 512 << 20, 512 << 20)
    cap_resource(resource.RLIMIT_FSIZE, 4 << 20, 4 << 20)
    cap_resource(resource.RLIMIT_CORE, 0, 0)
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, PUB_WALL)
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    input_path = Path(args.input).resolve()
    root = input_path.parent
    out = root / "work" / "reference_v1"
    normal = False
    output_owned = False
    phase = "admission"
    problem = None
    references = []
    local_reports = []
    observed = {}
    manifest = None
    try:
        need(input_path.name == "INPUT.json" and re.fullmatch(r"[0-9a-f]{64}", args.input_sha256),
             "fixed INPUT spelling and SHA")
        (root / "work").mkdir(exist_ok=True)
        out.mkdir(exist_ok=False)
        output_owned = True
        raw_input = read_bytes(input_path, 65536)
        need(hashlib.sha256(raw_input).hexdigest() == args.input_sha256, "INPUT complete SHA")
        observed["INPUT.json"] = pin(raw_input)
        spec = parse_json(raw_input)
        need(spec["schema"] == "hia-Q16-managed-reference-input.v1", "INPUT schema")
        need(spec["author_execution_count"] == 0, "static preparation provenance")
        need(spec["execution_authority"] == "ROOT-only-once-after-review", "ROOT authority")
        need(set(spec["dependencies"]) == set(EXPECTED_NAMES), "complete fixed dependency set")
        source_path = Path(__file__).resolve()
        need(source_path == root / "source" / "prepare_workload.py", "actual source placement")
        read_pinned(source_path, spec["source"], 131072)
        observed["prepare_workload.py"] = spec["source"]
        data = {}
        for name in EXPECTED_NAMES:
            raw = read_pinned(root / "inputs" / name, spec["dependencies"][name])
            data[name] = parse_json(raw)
            observed[name] = spec["dependencies"][name]
        core = data["CORE.json"]
        need(core["schema"] == "hepta.hia.program.v1" and
             core["module"] == "hia_ndu_q16_current_profile_v1", "current Core identity")
        need(len(core["functions"]) == 1 and core["functions"][0]["name"] == EXPORT,
             "single current scalar export")
        menu = data["FIXED_MENU.json"]
        need(menu["Q"] == Q and menu["alpha"] == "1/4" and menu["linear"] == "9/8" and
             menu["cubic"] == "1/64" and menu["case_count"] == len(menu["cases"]) == 15,
             "fixed binary menu")
        need(menu["reference_outputs"] is None and menu["native_outputs"] is None,
             "no prefilled numeric outputs")
        need(len({r["id"] for r in menu["cases"]}) == 15, "unique binary case IDs")
        schema = data["WORKLOAD_SCHEMA.json"]
        need(schema["properties"]["schema"]["const"] == "hepta.hia.agent.workload.v1" and
             schema["properties"]["cases"]["maxItems"] >= 18 and
             schema["properties"]["warmup_iterations"]["minimum"] == 0 and
             schema["properties"]["repetitions"]["minimum"] == 1, "current retained workload contract")
        phase = "exact-reference-and-saved-local-enclosures"
        for row in menu["cases"]:
            result = reference_case(row["id"], row["p"], row["a"], row["b"])
            if "analytic_expected_k" in row:
                need(result["reference_k"] == row["analytic_expected_k"], "analytic current half root")
            references.append(result)
        local_reports = actual_local_cases(data, spec)
        references.extend(r["reference"] for r in local_reports)
        need(len(references) == 18 and STATS["reference_cases"] == 18 and
             STATS["reference_comparisons"] == 288 and STATS["saved_local_records"] == 3,
             "complete fixed eighteen-case reference menu")
        workload = {"schema": "hepta.hia.agent.workload.v1",
                    "cases": [{"function": EXPORT, "arguments": r["arguments"],
                               "expected": {"status": "returned", "values": [r["reference_k"]]}}
                              for r in references],
                    "warmup_iterations": 0, "repetitions": 1}
        phase = "complete-input-postimage"
        read_pinned(input_path, observed["INPUT.json"], 65536)
        read_pinned(source_path, spec["source"], 131072)
        for name in EXPECTED_NAMES:
            read_pinned(root / "inputs" / name, spec["dependencies"][name])
        normal = True
    except BaseException as exc:
        problem = {"type": type(exc).__name__, "message": str(exc), "phase": phase}
    if not output_owned:
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps({"normal": False, "publication_complete": False,
                          "failure": problem, "output_owned": False}, sort_keys=True), file=sys.stderr)
        return 1
    try:
        publication_gate()
        runtime = {"cpu_seconds": cpu() - C0, "wall_seconds": time.monotonic() - W0,
                   "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "work_cpu_cap": WORK_CPU, "work_wall_cap": WORK_WALL,
                   "publication_cpu_cap": PUB_CPU, "publication_wall_cap": PUB_WALL,
                   "read_cap_bytes": READ_CAP, "counters": dict(STATS)}
        result = {"schema": "hia-Q16-managed-reference-result.v1", "normal": normal,
                  "status": "REFERENCE_READY_NOT_NATIVE_EXECUTED" if normal else "REFERENCE_FAILED",
                  "inputs": observed, "counters": dict(STATS), "failure": problem,
                  "thetaF": None, "historical_partial_quality_pass": 79,
                  "historical_partial_quality_total": 96,
                  "native_execution_qualified": False, "universal_refinement_claimed": False,
                  "prospective_managed_evaluation": {"VM_case_calls": 36, "native_case_calls": 36,
                                                     "warmup_iterations": 0, "repetitions": 1}}
        payloads = []
        if normal:
            payloads.extend([("WORKLOAD.json", workload),
                             ("RATIONAL_COMPARISON.json",
                              {"schema": "hia-Q16-current-profile-reference.v1",
                               "binary_and_deterministic_references": references,
                               "actual_local_inverse_records": local_reports,
                               "Q": Q, "alpha": ["1", "4"], "linear": ["9", "8"],
                               "cubic": ["1", "64"], "new_Q80_searches": 0,
                               "saved_local_checkpoint_role": "historical d082 partial, not thetaF"})])
        else:
            payloads.append(("FAILURE.json", {"normal": False, "failure": problem,
                                             "counters": dict(STATS), "inputs": observed,
                                             "completed_reference_prefix": references,
                                             "completed_local_prefix": local_reports}))
        payloads.extend([("RUNTIME.json", runtime), ("RESULT.json", result)])
        manifest = publish(out, payloads)
    except BaseException as exc:
        print(json.dumps({"normal": False, "publication_complete": False,
                          "work_failure": problem, "publication_failure":
                          {"type": type(exc).__name__, "message": str(exc)}},
                         sort_keys=True), file=sys.stderr)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"normal": normal, "publication_complete": manifest["publication_complete"],
                      "checks": STATS["checks"], "output": str(out)}, sort_keys=True))
    return 0 if normal else 1

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
