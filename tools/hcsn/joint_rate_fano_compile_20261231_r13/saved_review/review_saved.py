"""Independent saved-byte arithmetic review. No original compiler/model is imported."""
from fractions import Fraction as Q
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import resource
import struct
import sys
import time
import traceback
import uuid

PINS = {
    "r11": (179016, "3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"),
    "parent": (597456, "38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d"),
    "r13": (37780, "5576011c9f705d2ffc8853da3b61955b5c0ec81b7eaebd849f62ac660786a13b"),
}
FIELD = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
ORIGINAL_COMPILER = "a9182c384bebf980fc2b79b5f621dd40123b1b9bd867ab2c61f17e6b73a76a68"
FIELD_PINS = {
    "F64": (16, "852d902b8605b7815e102d39e2f988ba906aea358bce8d2369a49d069d69083b"),
    "F32": (8, "fe67cce0e4d6433e7f2a183c46861b55c4e38fd933081d39a75cfcbec70b34c0"),
}
REQUEST = "hcsn-r13-independent-saved-review-20261231-v1"
DECIMAL_GRID = 10**30
EXPECTED_COUNTS = dict(input_read_attempts=2, inputs_read=2,
    postflight_input_hash_attempts=2, postflight_inputs_verified=2,
    format_attempts=2, formats_completed=2, mean_enclosures=2, observation_enclosures=2,
    clock_proposals_computed=2, clock_encoding_attempts=2, clock_encodings_completed=2,
    parameter_write_attempts=4, parameter_write_completions=4)

def need(value, message):
    if not value:
        raise ValueError(message)

def rational(value):
    need(type(value) in (str, int, Q), "Exact rational input required")
    return Q(value)

def interval(values):
    need(type(values) in (list, tuple) and len(values) == 2, "Two endpoints required")
    lo, hi = map(rational, values)
    need(lo <= hi, "Reversed interval")
    return lo, hi

def contains(outer, inner):
    return outer[0] <= inner[0] <= inner[1] <= outer[1]

def decimal_down(value):
    return Q((value.numerator*DECIMAL_GRID)//value.denominator, DECIMAL_GRID)

def decimal_up(value):
    return Q(-((-value.numerator*DECIMAL_GRID)//value.denominator), DECIMAL_GRID)

def display_interval(values):
    return [str(decimal_down(values[0])), str(decimal_up(values[1]))]

def unique_json(raw):
    def pairs(items):
        output = {}
        for key, value in items:
            need(key not in output, "Duplicate JSON key")
            output[key] = value
        return output
    def bad_constant(value):
        raise ValueError("Nonfinite JSON constant: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)

class Review:
    def __init__(self, args):
        self.args = args
        self.started = time.monotonic()
        self.output = Path(args.output).resolve()
        need(not self.output.exists(), "Output exists: recover the original review")
        need(self.output.parent.is_dir(), "Existing persistent output parent required")
        need(not self.output.with_suffix(".pending").exists(), "Pending review exists: recover it")
        self.inputs = []
        self.result = dict(schema="hepta.hcsn.r13.independent-saved-fraction-review.v1",
            request_id=REQUEST, execution_id=str(uuid.uuid4()), accepted=False, status="started", checks={},
            reads=[], rows=[], failures=[], counts=dict(read_attempts=0, reads_completed=0,
                postflight_attempts=0, postflight_completed=0, formats_started=0,
                formats_completed=0, exact_mean_intervals=0, exact_observation_intervals=0),
            new_ODE_solves=0, new_financial_calls=0, new_FIELD_evaluations=0,
            new_root_calls=0, new_Newton_proposals=0, new_clock_proposals=0,
            original_compiler_calls=0, parameter_files_written=0, runtime_adopted=False,
            arithmetic="Exact Fraction endpoints; decimal outward rounding only for display")
        self.source = Path(__file__).resolve()
        self.source_before = hashlib.sha256(self.source.read_bytes()).hexdigest()
        need(self.source_before == args.source_sha256, "Independent review source identity")
        self.result["source_sha256_before"] = self.source_before

    def save(self):
        raw = (json.dumps(self.result, indent=2, allow_nan=False)+"\n").encode()
        need(len(raw) <= 131072, "Review output limit")
        pending = self.output.with_suffix(".pending")
        with pending.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(pending, self.output)

    def budget(self):
        if time.monotonic()-self.started > 20:
            raise TimeoutError("Twenty-second saved-review budget")

    def mark(self, name, ok):
        self.result["checks"][name] = bool(ok)
        self.save()
        self.budget()
        need(ok, name)

    def read(self, path, label, pin):
        row = dict(label=label, path=str(path), status="attempted")
        self.result["reads"].append(row)
        self.result["counts"]["read_attempts"] += 1
        self.save()
        need(path.is_file() and not path.is_symlink(), "Regular frozen input required")
        with path.open("rb") as stream:
            raw = stream.read(pin[0]+1)
        need(len(raw) == pin[0] and hashlib.sha256(raw).hexdigest() == pin[1],
             "Frozen input identity: "+label)
        row.update(status="completed", bytes=len(raw), sha256=pin[1])
        self.result["counts"]["reads_completed"] += 1
        self.inputs.append((path, pin))
        self.save()
        return raw

    def run(self):
        limits = resource.getrlimit(resource.RLIMIT_AS)
        affinity = sorted(os.sched_getaffinity(0))
        need(len(affinity) == 1 and 0 < limits[0] <= 256*1024**2
             and 0 < limits[1] <= 256*1024**2, "Pre-enforced one CPU / 256 MiB required")
        self.result["resources"] = dict(affinity=affinity, address_space_limits=list(limits),
            inner_seconds=20, required_external_wall_seconds=25,
            external_termination_receipt_required=True)
        self.save()
        paths = {"r11": Path(self.args.r11).resolve(),
                 "parent": Path(self.args.parent).resolve(),
                 "r13": Path(self.args.r13).resolve()}
        docs = {key: unique_json(self.read(path, key, PINS[key]))
                for key, path in paths.items()}
        fields = {}
        field_root = Path(self.args.fields).resolve()
        for label in ("F64", "F32"):
            for kind in ("PROPOSED", "QUALIFIED"):
                name = kind+"_"+label+".bin"
                fields[name] = self.read(field_root/name, name, FIELD_PINS[label])
        self.mark("seven_pinned_input_files", self.result["counts"]["reads_completed"] == 7)
        base, parent, saved = docs["r11"], docs["parent"], docs["r13"]
        normal = parent["saved_newton"]
        all_gates = ((base["checks"], 12), (parent["domain"]["gates"], 10),
                     (normal["gates"], 6), (saved["checks"], 15))
        self.mark("original_12_16_15_gates", all(doc.get("accepted") is True
            for doc in (base, parent, saved, normal, parent["domain"]))
            and all(len(gates) == count and all(value is True for value in gates.values())
                    for gates, count in all_gates))
        zero_names = ("new_ODE_solves", "new_financial_calls", "new_field_builds",
            "new_root_calls", "new_Newton_proposals", "new_forward_calls",
            "backprop_calls", "gradient_descent_calls", "finite_difference_calls")
        self.mark("original_zero_online_calls_and_no_runtime_adoption",
            all(saved[key] == 0 for key in zero_names)
            and saved["runtime_adopted"] is False
            and saved["source_sha256_before"] == saved["source_sha256_after"] == ORIGINAL_COMPILER)
        query = base["financial"]["query"]
        c0 = rational(base["financial"]["c"])
        self.mark("same_ideal_field_and_reset",
            c0 == rational(normal["point_c"]) == rational(query["c"])
            and query["field"] == "financial" and rational(query["x"]) == Q(17, 20)
            and base["inputs"]["field_sha256"] == FIELD)
        rho = rational(normal["old_domain_radius"])
        beta = rational(normal["old_domain_beta"])
        m2 = 2*Q(17, 20)/beta**3
        self.mark("exact_old_box_curvature",
            rho > 0 and beta == -c0-rho and beta > 0
            and m2 == rational(normal["mean_cc_upper"]) and 0 < m2 < 22)
        m0 = interval(query["ideal_intervals"]["r"])
        mc0 = interval(query["ideal_intervals"]["z"])
        rt, ct, ft = map(rational, (normal["rate_target"], normal["normalized_target"],
                                    normal["fano_target"]))
        h = Q(1, 5)
        self.mark("unchanged_exact_target", rt == Q(21, 50) and ct > 0
            and ft == ct*(1-h*rt)**2
            and rational(saved["target"]["rate"]) == rt
            and rational(saved["target"]["normalized"]) == ct
            and rational(saved["target"]["fano"]) == ft)
        self.result["inherited_offline_evidence"] = dict(
            r11_execution_id=base["execution_id"], r11_solves=base["normal_solves_completed"],
            r11_queries=base["normal_queries_completed"],
            r11_scientific_seconds=base["scientific_seconds_through_final_checks"],
            parent_execution_id=parent["execution_id"],
            parent_seconds=parent["elapsed_seconds_before_write"],
            original_compile_execution_id=saved["execution_id"],
            original_compile_seconds=saved["seconds_before_final_write"],
            costs_are_not_added_as_new_review_science=True)
        self.save()
        need([row["format"] for row in normal["encoded_candidates"]] == ["F64", "F32"]
             and [row["format"] for row in saved["formats"]] == ["F64", "F32"],
             "Frozen two-format ordering")
        for index, label in enumerate(("F64", "F32")):
            self.review_format(label, index, normal, saved, fields, c0, rho, m0, mc0, rt, ct, ft, h)
        records = {row["name"]: row for row in saved["writes"]}
        self.mark("actual_four_writes_and_cost_identity",
            saved["counts"] == EXPECTED_COUNTS and saved["qualified_copies_written"] == 2
            and saved["parameter_fields_valid_for_use"] is True
            and len(records) == 4 and all(row["completed"] is True
                and row["eligible_for_use"] is True
                and row["sha256_expected"] == row["sha256_readback"] ==
                    hashlib.sha256(fields[name]).hexdigest()
                and row["bytes_readback"] == len(fields[name])
                for name, row in records.items()))
        self.result["status"] = "completed"

    def review_format(self, label, index, normal, saved, fields, c0, rho, m0, mc0, rt, ct, ft, h):
        prior = normal["encoded_candidates"][index]
        old = saved["formats"][index]
        row = dict(format=label, status="started", exact_arithmetic=True)
        self.result["rows"].append(row)
        self.result["counts"]["formats_started"] += 1
        self.save()
        proposed = fields["PROPOSED_"+label+".bin"]
        actual = fields["QUALIFIED_"+label+".bin"]
        width, format_code = (8, "<dd") if label == "F64" else (4, "<ff")
        c_native, s_native = struct.unpack(format_code, actual)
        need(math.isfinite(c_native) and math.isfinite(s_native), "Finite stored parameters")
        c, s = Q.from_float(c_native), Q.from_float(s_native)
        d = c-c0
        self.mark(label+"_actual_bytes_and_segment",
            proposed == actual and actual[:width].hex() == prior["bytes_hex"]
            and c == rational(prior["actual_c"]) == rational(old["actual_c"])
            and s == rational(old["actual_clock"]) and d == rational(prior["step"])
            and abs(d) < rho and prior["segment_inside_old_domain"] is True
            and old["actual_field_bytes_hex"] == actual.hex()
            and old["status"] == "completed" and old["eligible_for_use"] is True)
        eps = rational(prior["normalized_residual_upper"])
        delta = sorted((mc0[0]*d, mc0[1]*d))
        mean = (m0[0]+delta[0], m0[1]+delta[1]+11*d*d)
        normalized = (ct-eps, ct+eps)
        self.result["counts"]["exact_mean_intervals"] += 1
        row.update(stage="exact_mean_C_completed", actual_c=str(c), actual_clock=str(s),
            actual_bytes_hex=actual.hex(), mean_decimal_outer=display_interval(mean),
            C_decimal_outer=display_interval(normalized))
        self.save()
        self.mark(label+"_positive_physical_scope",
            eps >= 0 and mean[0] > 0 and normalized[0] > 0 and Q(1) <= s <= Q(3, 2))
        self.mark(label+"_independent_mean_C_inside_saved",
            contains(interval(old["mean_interval"]), mean)
            and contains(interval(old["normalized_interval"]), normalized)
            and eps <= rational(old["source_C_error_upper_q192"]))
        rate = (1/(h+s*mean[1]), 1/(h+s*mean[0]))
        active = (1-h*rate[1], 1-h*rate[0])
        need(0 < active[0] <= active[1] < 1, "Active fraction scope")
        fano = (normalized[0]*active[0]**2, normalized[1]*active[1]**2)
        er = max(abs(rate[0]-rt), abs(rate[1]-rt))
        ef = max(abs(fano[0]-ft), abs(fano[1]-ft))
        self.result["counts"]["exact_observation_intervals"] += 1
        row.update(stage="exact_observations_completed",
            rate_decimal_outer=display_interval(rate), fano_decimal_outer=display_interval(fano),
            exact_rate_error_decimal_upper=str(decimal_up(er)),
            exact_fano_error_decimal_upper=str(decimal_up(ef)),
            target_rate=str(rt), target_C_fraction_sha256=hashlib.sha256(str(ct).encode()).hexdigest(),
            target_F_fraction_sha256=hashlib.sha256(str(ft).encode()).hexdigest())
        self.save()
        self.mark(label+"_independent_observations_inside_saved",
            contains(interval(old["rate_interval"]), rate)
            and contains(interval(old["fano_interval"]), fano))
        tolerance = Q(1, 10**9 if label == "F64" else 10**7)
        self.mark(label+"_exact_stored_error_gate",
            er <= rational(old["rate_error_upper"]) <= tolerance
            and ef <= rational(old["fano_error_upper"]) <= tolerance
            and rational(old["tolerance"]) == tolerance)
        row.update(status="completed", tolerance=str(tolerance))
        self.result["counts"]["formats_completed"] += 1
        self.save()

    def finish(self):
        try:
            good = True
            for path, pin in self.inputs:
                self.result["counts"]["postflight_attempts"] += 1
                self.save()
                with path.open("rb") as stream:
                    raw = stream.read(pin[0]+1)
                need(len(raw) == pin[0] and hashlib.sha256(raw).hexdigest() == pin[1],
                     "Saved input changed during review")
                self.result["counts"]["postflight_completed"] += 1
            current = hashlib.sha256(self.source.read_bytes()).hexdigest()
            self.result["source_sha256_after"] = current
            expected = dict(read_attempts=7, reads_completed=7,
                postflight_attempts=7, postflight_completed=7,
                formats_started=2, formats_completed=2,
                exact_mean_intervals=2, exact_observation_intervals=2)
            good = (current == self.source_before == self.args.source_sha256
                    and self.result["counts"] == expected)
            self.result["checks"]["inputs_source_and_review_counts_unchanged"] = good
            need(good, "Postflight identity or exact review count")
        except BaseException as error:
            self.result["checks"]["inputs_source_and_review_counts_unchanged"] = False
            self.result["failures"].append(dict(stage="postflight",
                type=type(error).__name__, message=str(error)))
        elapsed = time.monotonic()-self.started
        self.result["seconds_before_final_write"] = elapsed
        usage = resource.getrusage(resource.RUSAGE_SELF)
        self.result["rusage"] = dict(user_seconds=usage.ru_utime,
            system_seconds=usage.ru_stime, maximum_rss_bytes=usage.ru_maxrss*1024)
        self.result["accepted"] = (self.result["status"] == "completed"
            and not self.result["failures"] and len(self.result["checks"]) == 18
            and all(self.result["checks"].values()) and elapsed <= 20)
        if not self.result["accepted"]:
            self.result["status"] = "failed"
        self.save()
        return 0 if self.result["accepted"] else 2

def main():
    sys.set_int_max_str_digits(200000)
    parser = argparse.ArgumentParser()
    for name in ("r11", "parent", "r13", "fields", "output", "source-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    review = Review(args)
    try:
        review.run()
    except BaseException as error:
        review.result["status"] = "failed"
        review.result["failures"].append(dict(stage="review",
            type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
        review.save()
    return review.finish()

if __name__ == "__main__":
    raise SystemExit(main())
