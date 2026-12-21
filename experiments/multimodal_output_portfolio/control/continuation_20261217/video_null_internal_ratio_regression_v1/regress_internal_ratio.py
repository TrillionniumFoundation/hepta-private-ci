#!/usr/bin/env python3
"""Fixed real-R4 ratio regression; standard-library data construction only.

ROOT alone executes this contract. Child definitions are loaded from complete
pinned bytes under private names. No child main/admit/runtime_admission,
solve_once, SciPy, NumPy, Torch, model, VJP, codec or candidate is executed.
"""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import types
from fractions import Fraction as F

SCHEMA = "video-null-internal-ratio-regression.v1"
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-video-null-internal-ratio-regression-v1")
CAPS = {"work_cpu_seconds": 6, "work_wall_seconds": 10,
        "publish_cpu_seconds": 8, "publish_wall_seconds": 12,
        "rlimit_cpu_soft": 8, "rlimit_cpu_hard": 9,
        "address_space_bytes": 536870912, "file_bytes": 1048576,
        "total_output_bytes": 4194304, "input_two_pass_bytes": 2097152,
        "wrapper_checks": 200000, "independent_exact_products": 20000}
NAMES = ("old_child", "fixed_child", "old_core", "fixed_core",
         "model", "child_input", "radius", "producer_manifest",
         "child_failure", "producer_result")
ROW_FIELDS = ("anchor_quality", "kappa", "signed_exact_target_deficit",
              "row_coefficient_linf_exact", "upward_representation_error")
BASIS_FIELDS = ("represented_basis_squared_norm", "nominal_L2_radius")
OLD_LINE = '    rho = fraction([str(p["radius"]["remaining_radius_numerator"]), "1024"])\n'
NEW_LINES = ('    rho_numerator = p["radius"]["remaining_radius_numerator"]\n'
             '    need(type(rho_numerator) is int and 1 <= rho_numerator <= 127, "bounded integer radius numerator")\n'
             '    rho = F(rho_numerator, 1024)\n')
OLD_CORE_LINE = '        "represented_basis_squared_norm":pair(norm2),"nominal_L2_radius":[str(rho_numerator),"1024"],\n'
NEW_CORE_LINE = '        "represented_basis_squared_norm":pair(norm2),"nominal_L2_radius":pair(F(rho_numerator,1024)),\n'


class Limited(RuntimeError):
    pass


def canon(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def reject_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def parse(raw):
    return json.loads(raw, parse_constant=reject_constant)


def alarm(signum, frame):
    raise Limited("fixed regression process limit")


class Run:
    def __init__(self):
        self.cpu0, self.wall0 = time.process_time(), time.monotonic()
        self.checks = self.input_bytes = self.output_bytes = self.products = 0
        self.entries, self.readset, self.modules, self.completed = [], [], [], []
        self.out, self.spec = None, None

    def check(self, condition, message, publishing=False):
        self.checks += 1
        if not publishing and self.checks > CAPS["wrapper_checks"]:
            raise Limited("wrapper check budget")
        if not condition:
            raise ValueError(message)

    def clock(self, publishing=False):
        cpu = time.process_time() - self.cpu0
        wall = time.monotonic() - self.wall0
        if cpu > CAPS["publish_cpu_seconds" if publishing else "work_cpu_seconds"]:
            raise Limited("regression CPU budget")
        if wall > CAPS["publish_wall_seconds" if publishing else "work_wall_seconds"]:
            raise Limited("regression wall budget")

    def read(self, path, pin, track=True):
        self.clock()
        self.check(path.is_file() and not path.is_symlink() and path.resolve() == path,
                   "canonical regular pinned input")
        self.check(path.stat().st_size == pin["bytes"] <= CAPS["file_bytes"], "input file size")
        raw = path.read_bytes()
        self.input_bytes += len(raw)
        self.check(self.input_bytes <= CAPS["input_two_pass_bytes"], "total input read budget")
        self.check(digest(raw) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")},
                   "whole input byte identity")
        if track:
            self.readset.append((path, dict(pin)))
        return raw

    def emit(self, name, value, publishing=False):
        self.clock(publishing)
        self.check(self.out is not None and Path(name).name == name, "flat wrapper output", publishing)
        raw = canon(value)
        self.check(len(raw) <= CAPS["file_bytes"], "wrapper single output cap", publishing)
        self.check(self.output_bytes + len(raw) <= CAPS["total_output_bytes"],
                   "wrapper output total cap", publishing)
        path = self.out / name
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        item = {"name": name, **digest(raw)}
        self.entries.append(item)
        self.output_bytes += len(raw)
        return item

    def module(self, raw, name):
        self.clock()
        module = types.ModuleType("_ratio_regression_" + name)
        source_name = "old_child.py" if name == "old_child" else "fixed_child.py"
        module.__file__ = str(ROOT / "inputs" / source_name)
        module.__dict__["__name__"] = module.__name__
        # Exactly the pinned standard-library child definitions, not __main__.
        exec(compile(raw.decode("utf-8"), module.__file__, "exec", dont_inherit=True),
             module.__dict__)
        self.check(module.OUTPUT is None and module.WORK["solver_calls"] == 0,
                   "fresh independent child module state")
        self.modules.append((name, module))
        self.check(not any(x in sys.modules for x in ("torch", "numpy", "scipy")),
                   "no numerical or neural library import")
        return module

    def product(self, a, b):
        self.products += 1
        self.check(self.products <= CAPS["independent_exact_products"], "independent product budget")
        return a * b

    def snapshot(self):
        return {"wrapper_checks": self.checks, "input_bytes": self.input_bytes,
                "wrapper_independent_exact_products": self.products,
                "modules": {name: dict(module.WORK) for name, module in self.modules},
                "cpu_seconds": time.process_time() - self.cpu0,
                "wall_seconds": time.monotonic() - self.wall0,
                "maxrss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


def expected_failure(run, module, data, cfg, site_fragment, expected_norm_terms):
    before = canon(data)
    try:
        module.original_model(data, cfg)
    except ValueError as exc:
        run.check(str(exc) == "canonical reduced rational", "same strict-parser failure")
        frames = traceback.extract_tb(exc.__traceback__)
        model_frames = [f for f in frames if f.name == "original_model"]
        run.check(len(model_frames) == 1, "one real original_model failure frame")
        source_lines = run.spec["_source_texts"][module.__name__].splitlines()
        line = source_lines[model_frames[0].lineno - 1]
        run.check(site_fragment in line, "expected exact original-model failure site")
        run.check(module.WORK["unique_A_words"] == 2304
                  and module.WORK["scientific_quality_rows"] == 96
                  and module.WORK["sparse_basis_norm_products"] == expected_norm_terms
                  and module.WORK["anchor_primal_products"] == 0
                  and module.WORK["scaled_matrix_entries_scanned"] == 0
                  and module.WORK["solver_calls"] == 0, "expected fixed failure prefix work")
        run.check(canon(data) == before, "failed admission did not mutate source data")
        return {"expected_failure_observed": True, "error_type": type(exc).__name__,
                "error": str(exc), "actual_source_line": model_frames[0].lineno,
                "source_line_text": line, "traceback": "".join(traceback.format_exception(exc)),
                "work": dict(module.WORK)}
    raise ValueError("expected real original_model rejection was not observed")


def bounded_internal_radius(value):
    # The exact newly frozen internal admission, isolated only for the fixed
    # integer/type boundary table. Main success uses real original_model.
    if not (type(value) is int and 1 <= value <= 127):
        raise ValueError("bounded integer radius numerator")
    return F(value, 1024)


def field_audit(run, data):
    table = []
    for kind, records, fields in (("scientific_quality_rows", data["scientific_quality_rows"], ROW_FIELDS),
                                  ("basis", data["basis"], BASIS_FIELDS)):
        for i, record in enumerate(records):
            for field in fields:
                run.clock()
                value = record[field]
                run.check(isinstance(value, list) and len(value) == 2
                          and all(isinstance(x, str) for x in value), "saved pair syntax")
                numerator, denominator = int(value[0]), int(value[1])
                run.check(denominator > 0 and max(abs(numerator).bit_length(), denominator.bit_length()) <= 8192,
                          "saved pair bounds")
                reduced = pair(F(numerator, denominator))
                table.append({"path": [kind, i, field], "original": value,
                              "canonical": reduced, "already_canonical": value == reduced})
    run.check(len(table) == 576, "all 576 externally parsed saved pairs")
    bad = [x for x in table if not x["already_canonical"]]
    run.check([x["path"] for x in bad] == [["basis", i, "nominal_L2_radius"] for i in range(48)],
              "exactly the 48 internal-producer nominal radius encodings")
    return table, bad


def boundary_cases(run, module):
    results = []
    values = list(range(128)) + [-1, 128, False, True, 120.0, "120", None]
    for index, value in enumerate(values):
        run.clock()
        valid = type(value) is int and 1 <= value <= 127
        try:
            rho = bounded_internal_radius(value)
        except ValueError as exc:
            run.check(not valid and str(exc) == "bounded integer radius numerator",
                      "invalid internal type/range rejected")
            results.append({"index": index, "type": type(value).__name__, "repr": repr(value),
                            "internal_admitted": False, "reason": str(exc)})
            continue
        run.check(valid and 0 < rho <= F(127, 1024), "all valid positive bounded integer ratios")
        encoded = pair(rho)
        run.check(module.fraction(encoded) == rho, "producer canonical encoding accepted by unchanged parser")
        old_encoded = [str(value), "1024"]
        accepted_old = False
        try:
            old_value = module.fraction(old_encoded)
            accepted_old = True
            run.check(old_value == rho, "old already-canonical ratio preserves value")
        except ValueError as exc:
            run.check(str(exc) == "canonical reduced rational", "strict old-encoding rejection")
        run.check(accepted_old == (math.gcd(value, 1024) == 1), "all denominator reducibility classes")
        results.append({"index": index, "type": "int", "repr": repr(value),
                        "internal_admitted": True, "canonical": encoded,
                        "old_encoding": old_encoded, "old_strict_parser_accepted": accepted_old})
    run.check(len(results) == 135, "fixed 128 integer plus seven edge cases")
    run.check(module.fraction(["0", "1"]) == F(0), "canonical zero is legal externally but no positive allowance")
    for value in (["0", "1024"], ["120", "1024"], ["15", "1280"], ["+15", "128"]):
        try:
            module.fraction(value)
        except ValueError as exc:
            run.check(str(exc) == "canonical reduced rational", "noncanonical external encoding remains rejected")
        else:
            raise ValueError("external parser was relaxed")
    return results


def verify_system(run, module, original, prepared):
    rows, rhs, divisors, gamma = prepared
    report = module.STATE["system"]
    run.check(len(rows) == len(rhs) == len(divisors) == 195
              and all(len(row) == 97 for row in rows), "complete actual prepare output")
    run.check(report["rows"] == 195 and report["variables"] == 97, "published full matrix shape")
    run.check(report["unique_A_f64_hex"] == run.spec["_model"]["unique_A_f64_hex"],
              "saved original A words preserved")
    run.check(report["exact_signed_d"] == [pair(x) for x in original["d"]]
              and report["upper_F64_d"] == [pair(x) for x in original["dbar"]],
              "all signed and upward deficit coordinates preserved")
    flat = [v for row in rows for v in row]
    run.check(struct.pack("<18915d", *flat).hex() == report["G_f64_hex"]
              and struct.pack("<195d", *rhs).hex() == report["h_f64_hex"],
              "complete serialized matrix and RHS byte agreement")
    tau0 = original["bar_t0"] / gamma
    small, summaries = [], []
    threshold = F.from_float(module.OPTIONS["small_matrix_value"])
    for i in range(195):
        run.clock()
        if i < 96:
            if original["zero"][i]:
                expected, expected_rhs = [F(0)] * 97, F(0)
            else:
                positive = [a / gamma for a in original["a"][i]]
                expected = positive + [-a for a in positive] + [F(1)]
                expected_rhs = original["dbar"][i] / gamma
        elif i < 192:
            expected = [F(int(j == i - 96)) for j in range(97)]
            expected_rhs = F(0)
        elif i == 192:
            expected, expected_rhs = [-F(1)] * 96 + [F(0)], -F(1)
        elif i == 193:
            expected, expected_rhs = [F(0)] * 96 + [F(1)], F(0)
        else:
            expected, expected_rhs = [F(0)] * 96 + [-F(1)], -tau0
        scale = divisors[i]
        run.check(scale > 0 and pair(scale) == report["row_descriptions"][i]["divisor"],
                  "positive unchanged row divisor")
        for j in range(97):
            entry = F.from_float(rows[i][j])
            run.check(run.product(entry, scale) == expected[j], "independent unscaled entry reconstruction")
            if entry != 0 and abs(entry) <= threshold:
                small.append([i, j])
        run.check(run.product(F.from_float(rhs[i]), scale) == expected_rhs,
                  "independent unscaled RHS reconstruction")
        slack = run.product(F.from_float(rows[i][96]), tau0) - F.from_float(rhs[i])
        run.check(slack >= 0, "all original zero-direction anchor rows feasible with elasticity")
        summaries.append({"ordinal": i, "anchor_slack": pair(slack), "divisor": pair(scale)})
    run.check(small == report["nonzero_scaled_entries_at_or_below_small_matrix_value"],
              "full 195 by 97 small-entry list includes tau column")
    expected_work = {"unique_A_words": 2304, "scientific_quality_rows": 96,
                     "sparse_basis_norm_products": 816, "anchor_primal_products": 4608,
                     "scaled_matrix_entries_scanned": 18915, "solver_calls": 0,
                     "rational_multiply_terms": 5424}
    run.check(all(module.WORK[k] == v for k, v in expected_work.items()),
              "real original_model and single prepare fixed work")
    run.check(len(module.ENTRIES) == 1 and module.ENTRIES[0]["name"] == "LP_SYSTEM.json",
              "unchanged child writer produced exactly one file")
    child_path = module.OUTPUT / "LP_SYSTEM.json"
    body = child_path.read_bytes()
    run.check(digest(body) == {k: module.ENTRIES[0][k] for k in ("bytes", "sha256", "git_blob")}
              and parse(body) == report, "complete original writer output readback")
    run.check(run.output_bytes + len(body) <= CAPS["total_output_bytes"], "aggregate includes original child writer")
    run.output_bytes += len(body)
    run.entries.append({"name": "prepared/LP_SYSTEM.json", **digest(body)})
    return {"all_18915_entries_and_195_RHS_exact": True, "rows": summaries,
            "complete_child_work": dict(module.WORK), "independent_exact_products": run.products,
            "small_entries": small, "solver_calls": 0,
            "zero_direction_is_only_an_elastic_model_anchor_not_a_neural_feasible_point": True}


def work(run, cfg, bodies):
    old_child, new_child = bodies["old_child"].decode("utf-8"), bodies["fixed_child"].decode("utf-8")
    old_core, new_core = bodies["old_core"].decode("utf-8"), bodies["fixed_core"].decode("utf-8")
    run.check(old_child.count(OLD_LINE) == 1 and old_child.replace(OLD_LINE, NEW_LINES) == new_child,
              "exact only child internal-ratio delta")
    run.check(old_core.count(OLD_CORE_LINE) == 1 and old_core.replace(OLD_CORE_LINE, NEW_CORE_LINE) == new_core,
              "exact only producer canonical-encoding delta")
    start, end = old_child.index("def fraction(value):"), old_child.index("\ndef word(value):")
    new_start, new_end = new_child.index("def fraction(value):"), new_child.index("\ndef word(value):")
    run.check(old_child[start:end] == new_child[new_start:new_end], "strict external parser unchanged byte for byte")
    model, child_cfg = parse(bodies["model"]), parse(bodies["child_input"])
    run.spec["_model"] = model
    radius, failure = parse(bodies["radius"]), parse(bodies["child_failure"])
    producer = parse(bodies["producer_result"])
    manifest = parse(bodies["producer_manifest"])
    files = {x["name"]: x for x in manifest["files"]}
    for key, name in (("model", "ANCHORED_MODEL.json"), ("child_input", "lp_request/INPUT.json"),
                      ("radius", "RADIUS_ALLOWANCE.json"), ("child_failure", "lp_child/FAILURE.json"),
                      ("producer_result", "RESULT.json")):
        run.check(files[name]["bytes"] == len(bodies[key])
                  and files[name]["sha256"] == hashlib.sha256(bodies[key]).hexdigest(),
                  "original complete manifest binds raw regression input")
    run.check(child_cfg["model"] == {**digest(bodies["model"]), "relative_path": "actual_one/ANCHORED_MODEL.json"}
              and child_cfg["source"] == digest(bodies["old_child"]), "actual original child INPUT admission")
    run.check(model["radius"] == radius and radius["remaining_radius_numerator"] == 120,
              "same actual R4 radius record")
    run.check(failure["error_type"] == "ValueError" and failure["error"] == "canonical reduced rational"
              and failure["work"]["solver_calls"] == 0 and "line 348, in original_model" in failure["traceback"],
              "original normal failed prefix retained")
    run.check(producer["status"] == "INCOMPLETE_FIXED_MENU" and producer["proposal_completed"] is False
              and producer["counters"]["actual_trees_entered"] == producer["counters"]["actual_trees_returned"] == 0,
              "original scientific failure has no candidate")
    table, bad = field_audit(run, model)
    run.emit("FIELD_AUDIT.json", {"schema": SCHEMA + ".fields", "fields": table,
                                "noncanonical_count": len(bad), "total_fields": len(table)})
    derived = copy.deepcopy(model)
    patches = []
    for item in bad:
        kind, i, field = item["path"]
        derived[kind][i][field] = item["canonical"]
        patches.append({"path": item["path"], "old": item["original"], "new": item["canonical"]})
    restored = copy.deepcopy(derived)
    for item in patches:
        kind, i, field = item["path"]
        restored[kind][i][field] = item["old"]
    run.check(restored == model and derived["unique_A_f64_hex"] == model["unique_A_f64_hex"]
              and derived["scientific_quality_rows"] == model["scientific_quality_rows"],
              "normalization view changes exactly 48 producer fields and restores every original field")
    run.emit("NORMALIZATION_VIEW.json", derived)
    run.emit("NORMALIZATION_PATCH.json", {
        "schema": SCHEMA + ".derived-view", "original_model": digest(bodies["model"]), "patches": patches,
        "reverse_structure_exact": True, "new_scientific_model": False,
        "provenance_pin_is_original_source_not_byte_identity_of_this_derived_view": True,
        "old_A_allowed_only_in_this_focused_data_regression_not_in_new_science": True})
    old = run.module(bodies["old_child"], "old_child")
    fixed_raw = run.module(bodies["fixed_child"], "fixed_child_raw")
    good = run.module(bodies["fixed_child"], "fixed_child_canonical")
    boundary = run.module(bodies["fixed_child"], "fixed_child_boundaries")
    run.spec["_source_texts"] = {old.__name__: old_child, fixed_raw.__name__: new_child}
    first = expected_failure(run, old, model, child_cfg, 'rho = fraction([str(p["radius"]', 0)
    second = expected_failure(run, fixed_raw, model, child_cfg, 'fraction(entry["nominal_L2_radius"])', 17)
    run.emit("EXPECTED_FAILURE_CONTROLS.json", {"schema": SCHEMA + ".expected-failures",
             "original_failure_pin": digest(bodies["child_failure"]),
             "old_child_old_model": first, "fixed_child_old_model": second,
             "these_expected_rejections_are_not_current_regression_failures": True})
    run.completed.append("two_real_original_model_failure_controls")
    original = good.original_model(derived, child_cfg)
    good.OUTPUT = run.out / "prepared"
    good.OUTPUT.mkdir()
    prepared = good.prepare_lp(original)
    recheck = verify_system(run, good, original, prepared)
    run.emit("LP_CONSTRUCTION_RECHECK.json", recheck)
    run.completed.append("one_complete_195_by_97_prepare_with_original_writer")
    cases = boundary_cases(run, boundary)
    run.emit("INTERNAL_RATIO_CASES.json", {"schema": SCHEMA + ".integer-boundaries", "cases": cases,
             "external_parser_not_relaxed": True, "zero_internal_allowance_rejected": True,
             "four_additional_noncanonical_external_pairs_rejected": True})
    run.check(all(module.WORK["solver_calls"] == 0 for _, module in run.modules), "all modules used zero solvers")
    run.check(not any(x in sys.modules for x in ("torch", "numpy", "scipy")), "zero numerical library imports")
    run.completed.append("complete_positive_allowance_and_type_boundary_menu")
    for path, pin in run.readset:
        run.read(path, pin, track=False)
    run.completed.append("complete_input_source_second_hash_pass")
    return {"schema": SCHEMA + ".result", "normal": True, "status": "COMPLETE_FIXED_REGRESSION_MENU",
            "original_science_status": producer["status"], "original_failure_preserved": True,
            "strict_external_parser_unchanged": True, "original_model_calls": 3, "prepare_lp_calls": 1,
            "saved_pairs": 576, "normalized_producer_pairs": 48, "integer_type_cases": 135,
            "matrix_rows": 195, "matrix_columns": 97, "solver_calls": 0,
            "neural_model_VJP_codec_candidate_calls": 0, "new_scientific_success_or_thetaF_claimed": False,
            "norm_basis_and_A_provenance_not_independently_reproved": True,
            "original_model": digest(bodies["model"]), "original_child_input": digest(bodies["child_input"]),
            "old_child": digest(bodies["old_child"]), "fixed_child": digest(bodies["fixed_child"]),
            "old_core": digest(bodies["old_core"]), "fixed_core": digest(bodies["fixed_core"]),
            "caps": CAPS, "work": run.snapshot(), "completed": list(run.completed)}


def main():
    run = Run()
    status = 1
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--input", required=True)
        parser.add_argument("--input-sha256", required=True)
        args = parser.parse_args()
        signal.signal(signal.SIGALRM, alarm)
        signal.signal(signal.SIGXCPU, alarm)
        resource.setrlimit(resource.RLIMIT_CPU, (CAPS["rlimit_cpu_soft"], CAPS["rlimit_cpu_hard"]))
        resource.setrlimit(resource.RLIMIT_AS, (CAPS["address_space_bytes"], CAPS["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (CAPS["file_bytes"], CAPS["file_bytes"]))
        signal.setitimer(signal.ITIMER_REAL, CAPS["publish_wall_seconds"])
        sys.dont_write_bytecode = True
        run.check(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 3)
                  and sys.byteorder == "little", "fixed standard-library data runtime")
        os.sched_setaffinity(0, {5})
        run.check(sorted(os.sched_getaffinity(0)) == [5] and os.getpriority(os.PRIO_PROCESS, 0) == 15,
                  "one fixed CPU5 and nice15")
        input_path = Path(args.input)
        run.check(input_path == ROOT / "INPUT.json" and input_path.resolve() == input_path
                  and not input_path.is_symlink(), "exclusive regression input namespace")
        raw = input_path.read_bytes()
        run.check(len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == args.input_sha256,
                  "complete outer INPUT binding")
        run.input_bytes += len(raw)
        cfg = parse(raw)
        run.spec = cfg
        run.check(cfg["schema"] == SCHEMA + ".input" and cfg["task_root"] == str(ROOT)
                  and cfg["caps"] == CAPS and list(cfg["inputs"]) == list(NAMES),
                  "frozen fixed regression contract")
        run.readset.append((input_path, digest(raw)))
        run.read(ROOT / "regress_internal_ratio.py", cfg["source"])
        bodies = {}
        for key in NAMES:
            entry = cfg["inputs"][key]
            run.check(Path(entry["name"]).name == entry["name"], "flat input filename")
            bodies[key] = run.read(ROOT / "inputs" / entry["name"], entry)
        run.out = ROOT / "actual_one"
        run.check(not run.out.exists() and not run.out.is_symlink(), "new exclusive regression output")
        run.out.mkdir()
        run.emit("ADMISSION.json", {"schema": SCHEMA + ".admission", "normal": True,
                 "source": cfg["source"], "input": digest(raw), "inputs": cfg["inputs"], "caps": CAPS,
                 "data_only": True, "Python": sys.version, "CPU_affinity": [5],
                 "actual_old_scipy_environment_metadata_not_replayed": True})
        run.completed.append("complete_input_admission")
        result = work(run, cfg, bodies)
        run.emit("RESULT.json", result, publishing=True)
        status = 0
    except BaseException as exc:
        failure = {"schema": SCHEMA + ".failure", "normal": False, "status": "INCOMPLETE_FIXED_REGRESSION_MENU",
                   "error_type": type(exc).__name__, "error": str(exc),
                   "traceback": traceback.format_exc(), "completed": list(run.completed),
                   "work": run.snapshot(), "old_failure_not_relabelled": True}
        if run.out is not None and run.out.is_dir():
            try:
                run.emit("FAILURE.json", failure, publishing=True)
            except BaseException as publication_error:
                print(json.dumps({"publication_error": repr(publication_error), "original_error": repr(exc)}),
                      file=sys.stderr, flush=True)
        else:
            print(json.dumps(failure, sort_keys=True), file=sys.stderr, flush=True)
    finally:
        if run.out is not None and run.out.is_dir():
            try:
                child_prefix = run.out / "prepared" / "LP_SYSTEM.json"
                if child_prefix.is_file() and not child_prefix.is_symlink() and not any(
                        item["name"] == "prepared/LP_SYSTEM.json" for item in run.entries):
                    run.clock(publishing=True)
                    run.check(child_prefix.stat().st_size <= CAPS["file_bytes"],
                              "failed child prefix file cap", publishing=True)
                    prefix_body = child_prefix.read_bytes()
                    run.check(run.output_bytes + len(prefix_body) <= CAPS["total_output_bytes"],
                              "failed child prefix total cap", publishing=True)
                    run.entries.append({"name": "prepared/LP_SYSTEM.json", **digest(prefix_body)})
                    run.output_bytes += len(prefix_body)
                run.emit("RUNTIME.json", {"schema": SCHEMA + ".runtime", "work": run.snapshot(),
                         "normal_regression": status == 0, "caps": CAPS}, publishing=True)
                # Manifest lists completed wrapper records plus the actual child writer output.
                run.emit("MANIFEST.json", {"schema": SCHEMA + ".manifest", "complete": status == 0,
                         "files": list(run.entries), "payload_bytes": run.output_bytes,
                         "original_science_status_unchanged": "INCOMPLETE_FIXED_MENU"}, publishing=True)
            except BaseException as publication_error:
                print(json.dumps({"publication_error": repr(publication_error)}), file=sys.stderr, flush=True)
                status = 1
        print(json.dumps({"schema": SCHEMA, "normal": status == 0,
                          "checks": run.checks, "solver_calls": 0,
                          "output": str(run.out) if run.out else None}), flush=True)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
