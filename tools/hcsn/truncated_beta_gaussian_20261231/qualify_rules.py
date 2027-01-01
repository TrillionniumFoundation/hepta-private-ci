"""Frozen finite qualification driver for exact rule certificates; no actor calls."""
import sys
sys.dont_write_bytecode = True

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import time
from fractions import Fraction

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gaussian_rule import build_rule
from audit_rule import audit_record

RULES = (
    ("uniform_lower_n1", 1, 1, "lower", 1),
    ("uniform_upper_n1", 1, 1, "upper", 1),
    ("uniform_lower_n2", 1, 1, "lower", 2),
    ("uniform_upper_n2", 1, 1, "upper", 2),
    ("uniform_lower_n33", 1, 1, "lower", 33),
    ("uniform_upper_n33", 1, 1, "upper", 33),
    ("p21_upper_n33", 2, 1, "upper", 33),
    ("h13_lower_n33", 1, 3, "lower", 33),
    ("symmetric22_lower_n33", 2, 2, "lower", 33),
    ("symmetric22_upper_n33", 2, 2, "upper", 33),
)
MIRRORS = (
    ("uniform_lower_n1", "uniform_upper_n1"),
    ("uniform_lower_n2", "uniform_upper_n2"),
    ("uniform_lower_n33", "uniform_upper_n33"),
    ("symmetric22_lower_n33", "symmetric22_upper_n33"),
)
TOTALS = dict(independent_moments_checked=408, orthogonality_checks=3374,
              norm_checks=204, jacobi_scalar_checks=408, positive_beta_ratios=194,
              uniform_rodrigues_checks=78, isolated_roots=204,
              positive_weight_intervals=204, literal_projection_checks=408,
              exact_moment_enclosures_checked=408, projected_literal_moments_checked=408)
SOURCE_NAMES = ("gaussian_rule.py", "audit_rule.py", "qualify_rules.py")
OUTPUT_CAP = 64 * 1024 ** 2


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def q(value):
    return Fraction(int(value[0], 16), int(value[1], 16))


def qhex(value):
    return [format(value.numerator, "x"), format(value.denominator, "x")]


class Custody:
    def __init__(self, path):
        self.path = path
        self.started = time.monotonic()
        self.deadline = self.started + 500.0
        self.used = 0
        self.files = []

    def guard(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("whole qualification watchdog")

    def write(self, name, raw):
        self.guard()
        if type(raw) is not bytes or "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError("bounded local output member")
        if self.used + len(raw) > OUTPUT_CAP:
            raise ValueError("complete output cap")
        with (self.path / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.used += len(raw)
        self.files.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
        self.guard()


def source_identities(root):
    rows = []
    for name in SOURCE_NAMES:
        with (root / name).open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError("source size cap")
        rows.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    return rows


def rejected(name, function):
    try:
        function()
    except (ValueError, TypeError, ArithmeticError, OverflowError) as exc:
        return dict(name=name, rejected=True, error_class=type(exc).__name__, error=str(exc))
    raise AssertionError("rejection probe accepted: " + name)


def corruption_checks(raw, deadline):
    original = json.loads(raw)
    rows = []
    def mutated(name, edit):
        value = copy.deepcopy(original)
        edit(value)
        rows.append(rejected(name, lambda: audit_record(canonical(value), outer_deadline=deadline)))
    mutated("missing_node", lambda r: r["nodes"].pop())
    mutated("duplicate_node", lambda r: r["nodes"].__setitem__(1, copy.deepcopy(r["nodes"][0])))
    mutated("config_identity_mismatch", lambda r: r["config"].__setitem__("alpha", 2))
    mutated("nonmonic_polynomial", lambda r: r["monic_polynomials"][2].__setitem__(2, ["2", "1"]))
    mutated("wrong_norm", lambda r: r["norms"].__setitem__(0, ["2", "1"]))
    mutated("nonreduced_rational", lambda r: r["moments"].__setitem__(0, ["2", "2"]))
    mutated("negative_float_weight", lambda r: r["nodes"][0].__setitem__("f64_weight_hex", (-1.0).hex()))
    mutated("wrong_root_point", lambda r: r["nodes"][0].__setitem__("root", [["1", "4"], ["1", "4"]]))
    mutated("floating_root_bits", lambda r: r["config"].__setitem__("root_bits", 256.0))
    mutated("false_owner_claim", lambda r: r.__setitem__("authority_granted", True))
    mutated("retained_bits_over_cap", lambda r: r["moments"].__setitem__(0, ["1", "1" + "0"*65536]))
    rows.append(rejected("duplicate_json_key", lambda: audit_record(
        raw.replace(b'{\n', b'{\n  "authority_granted": false,\n', 1), outer_deadline=deadline)))
    rows.append(rejected("nonfinite_json_number", lambda: audit_record(
        raw.replace(b'"authority_granted": false', b'"authority_granted": NaN', 1),
        outer_deadline=deadline)))
    rows.append(rejected("oversize_record", lambda: audit_record(
        b" " * (8*1024**2 + 1), outer_deadline=deadline)))
    return rows


def mirror_checks(records):
    checks = []
    for lower_name, upper_name in MIRRORS:
        lower, upper = records[lower_name], records[upper_name]
        for ordinal, (a, b) in enumerate(zip(lower["nodes"], reversed(upper["nodes"])), 1):
            al, ah = map(q, a["root"])
            bl, bh = map(q, b["root"])
            awl, awh = map(q, a["weight"])
            bwl, bwh = map(q, b["weight"])
            xsum = Fraction.from_float(float.fromhex(a["f64_node_hex"])) + Fraction.from_float(float.fromhex(b["f64_node_hex"]))
            wdiff = Fraction.from_float(float.fromhex(a["f64_weight_hex"])) - Fraction.from_float(float.fromhex(b["f64_weight_hex"]))
            tests = (al+bl <= 1 <= ah+bh, max(awl, bwl) <= min(awh, bwh),
                     abs(xsum-1) <= q(a["node_error_bound"])+q(b["node_error_bound"]),
                     abs(wdiff) <= q(a["weight_error_bound"])+q(b["weight_error_bound"]))
            if not all(tests):
                raise AssertionError("exact reflection certificate mismatch")
            checks.append(dict(lower=lower_name, upper=upper_name, ordinal=ordinal, checks=4))
    if sum(row["checks"] for row in checks) != 276:
        raise AssertionError("complete reflection panel")
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source_root = Path(__file__).resolve().parent
    output = Path(args.output)
    if not output.is_absolute() or source_root == output or source_root in output.parents:
        raise ValueError("separate absolute create-only output directory required")
    with Path(args.protocol).open("rb") as stream:
        protocol_bytes = stream.read(65537)
    if len(protocol_bytes) > 65536:
        raise ValueError("protocol size cap")
    protocol = json.loads(protocol_bytes)
    before = source_identities(source_root)
    if (protocol["schema"] != "hepta.truncated-beta-gaussian.qualification.r0" or
            protocol["rules"] != [list(row) for row in RULES] or
            protocol["expected_totals"] != TOTALS or
            protocol["source_files"] != before):
        raise ValueError("fixed mathematical panel/source identity")
    if protocol["resources"]["main_wall_seconds"] != 500:
        raise ValueError("fixed main watchdog")
    output.mkdir()
    custody = Custody(output)
    custody.write("PROTOCOL.json", protocol_bytes)
    custody.write("SOURCES_BEFORE.json", canonical(before))
    rejections = [
        rejected("zero_node_count", lambda: build_rule(1, 1, "lower", 0)),
        rejected("node_count_over_cap", lambda: build_rule(1, 1, "lower", 34)),
        rejected("zero_shape", lambda: build_rule(0, 1, "lower")),
        rejected("shape_over_cap", lambda: build_rule(9, 1, "lower")),
        rejected("boolean_shape", lambda: build_rule(True, 1, "lower")),
        rejected("unknown_side", lambda: build_rule(1, 1, "whole")),
    ]
    custody.write("INPUT_REJECTIONS.json", canonical(rejections))
    reports, records = [], {}
    small_raw = None
    for name, alpha, beta, side, n in RULES:
        custody.guard()
        raw = build_rule(alpha, beta, side, n, outer_deadline=custody.deadline)
        custody.write("RULE_" + name + ".json", raw)
        readback = (output / ("RULE_" + name + ".json")).read_bytes()
        if raw != readback:
            raise AssertionError("canonical saved certificate differs")
        report = audit_record(readback, outer_deadline=custody.deadline)
        custody.write("AUDIT_" + name + ".json", canonical(report))
        reports.append(report)
        records[name] = json.loads(readback)
        if name == "uniform_lower_n2":
            small_raw = readback
    if small_raw is None:
        raise AssertionError("fixed corruption input unavailable")
    rejections.extend(corruption_checks(small_raw, custody.deadline))
    if len(rejections) != 20 or not all(row["rejected"] for row in rejections):
        raise AssertionError("complete rejection panel")
    custody.write("REJECTIONS.json", canonical(rejections))
    mirrors = mirror_checks(records)
    custody.write("MIRROR_CHECKS.json", canonical(mirrors))
    totals = {key: sum(report[key] for report in reports) for key in TOTALS}
    if totals != TOTALS or len(reports) != 10 or not all(r["accepted"] for r in reports):
        raise AssertionError("complete fixed qualification panel")
    after = source_identities(source_root)
    custody.write("SOURCES_AFTER.json", canonical(after))
    if before != after:
        raise AssertionError("frozen sources changed")
    maximum_error = max(q(report["maximum_projected_literal_moment_error"]) for report in reports)
    result = dict(
        schema="hepta.truncated-beta-gaussian.qualification-result.r0",
        accepted=True, rules_completed=len(reports), expected_rules=len(RULES),
        actual_totals=totals, reflection_scalar_checks=276,
        expected_rejections=20, actual_rejections=len(rejections),
        maximum_projected_literal_moment_error=qhex(maximum_error),
        projected_literal_moment_gate=qhex(Fraction(1, 1 << 40)),
        maximum_retained_constructor_bits=max(r["cost"]["maximum_retained_fraction_bits"] for r in records.values()),
        maximum_retained_auditor_bits=max(r["maximum_audit_retained_fraction_bits"] for r in reports),
        guarded_constructor_fraction_results=sum(r["cost"]["guarded_fraction_results"] for r in records.values()),
        guarded_auditor_fraction_results=sum(r["audit_guarded_fraction_results"] for r in reports),
        source_files_unchanged=True, certificate_save_readback_count=10,
        elapsed_before_result_custody_seconds=time.monotonic()-custody.started,
        candidate_model_forward_calls=0, random_observations=0,
        HIA_compile_calls=0, native_calls=0, owner_calls=0, adoption_calls=0,
        F64_filter_qualified=False, all_allowed_shapes_qualified=False,
        provider_identity_supplied_by_outer_receipt=True,
        guarded_result_counts_are_not_machine_operation_counts=True,
    )
    custody.write("RESULT.json", canonical(result))
    custody.write("MANIFEST.json", canonical(dict(
        schema="hepta.truncated-beta-gaussian.raw-manifest.r0",
        files=list(custody.files))))
    descriptor = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    custody.guard()
    print(json.dumps(dict(accepted=True, rules_completed=10,
                          mirror_checks=276, rejections=20), sort_keys=True), flush=True)
    custody.guard()


if __name__ == "__main__":
    main()
