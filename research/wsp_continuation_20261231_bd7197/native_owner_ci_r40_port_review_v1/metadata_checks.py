"""R40-only source and provenance-gate metadata checks; no Rust or native execution."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "metadata_once"
START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
signal.setitimer(signal.ITIMER_REAL, 10)
OUT.mkdir(mode=0o700)
RECORDS = []
PROCESS_ATTEMPTS = 0


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(name, data):
    if len(data) > 1024 * 1024:
        raise ValueError("metadata file limit")
    fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(data)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise OSError("short metadata write")
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)


def dump(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def must(value, label):
    if not value:
        raise AssertionError(label)


class NoProcess:
    @staticmethod
    def check_output(*args, **kwargs):
        global PROCESS_ATTEMPTS
        PROCESS_ATTEMPTS += 1
        raise AssertionError("no subprocess permitted in metadata test")


def run():
    manifest_bytes = (ROOT / "SOURCE_BINDINGS.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    blobs = {}
    for row in manifest["files"]:
        path = ROOT / row["path"]
        must(path.is_file() and not path.is_symlink(), row["path"])
        data = path.read_bytes()
        must(len(data) == row["bytes"] and digest(data) == row["sha256"], row["path"])
        blobs[row["path"]] = data
    baseline = ROOT / "baseline"
    bp = "codex-rs/utils/hia-native/build.rs"
    tp = "hia/tests/test_target_provenance.py"
    old_build = blobs["baseline/" + bp].decode()
    new_build = blobs["patch/" + bp].decode()
    old_test = blobs["baseline/" + tp].decode()
    new_test = blobs["patch/" + tp].decode()
    original = '#[cfg(feature = "gaussian-pairwise-frame")]\nmod gaussian_owned {'
    replacement = ('// Keep the literal helper closure in dep-info in every feature mode.\n'
                   '// Native admission and link effects remain feature-gated at the call site.\n'
                   '#[allow(dead_code)]\nmod gaussian_owned {')
    must(old_build.count(original) == 1, "unique module attribute")
    must(old_build.replace(original, replacement, 1) == new_build, "one exact source hunk")
    old_main = old_build[old_build.index("fn main()"):]
    new_main = new_build[new_build.index("fn main()"):]
    must(old_main == new_main, "entire main unchanged")
    forecast = ('#[cfg(feature = "gaussian-pairwise-forecast")]\n'
                'mod gaussian_forecast_owned {\n'
                '    include!("../../../hia/cargo_owned_build.rs");\n}')
    must(forecast in old_build and forecast in new_build, "forecast declaration retained")
    for feature, module in (("frame", "gaussian_owned"), ("forecast", "gaussian_forecast_owned")):
        call = ('#[cfg(feature = "gaussian-pairwise-' + feature + '")]\n'
                '    ' + module + '::link_owned_native("gaussian_pairwise_' + feature + '");')
        must(call in new_main, "feature call " + feature)
    old_ast, new_ast = ast.parse(old_test), ast.parse(new_test)
    target_name = "test_current_v7_build_script_keeps_its_actual_new_include"
    old_methods = {node.name: node for node in ast.walk(old_ast)
                   if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}
    new_methods = {node.name: node for node in ast.walk(new_ast)
                   if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}
    must(set(old_methods) == set(new_methods) and len(old_methods) == 25, "25 original test identities")
    unchanged = []
    for name in old_methods:
        if name == target_name:
            continue
        must(ast.dump(old_methods[name], include_attributes=False) ==
             ast.dump(new_methods[name], include_attributes=False), "unchanged test " + name)
        unchanged.append(name)
    new_target = new_methods[target_name]
    old_target = old_methods[target_name]
    for node in ast.walk(new_ast):
        if isinstance(node, ast.ClassDef):
            node.body = [old_target if item is new_target else item for item in node.body]
    must(ast.dump(old_ast, include_attributes=False) ==
         ast.dump(new_ast, include_attributes=False), "only one test method changed")
    target_text = ast.get_source_segment(new_test, new_target)
    must('"hia/cargo_owned_build.rs", "hia/cargo_owned_object.rs"' in target_text,
         "both helper negative tests present")
    must('finally:\n                depinfo.write_text(original)' in target_text,
         "dep-info restored after each negative")
    must('lease.finish(True)' in target_text and
         'self.assertTrue((self.target / provenance.ACTIVE).is_file())' in target_text,
         "original v7 failure claim test retained")
    must('"--emit=dep-info,link"' in target_text, "future CI uses actual rustc dep-info")

    include_rx = re.compile(r'(?:include!\(\s*|#\[path\s*=\s*)"([^"]+)"')
    seen = set()

    def visit(name):
        if name in seen:
            return
        seen.add(name)
        raw = new_build if name == bp else blobs["baseline/" + name].decode()
        for rel in include_rx.findall(raw):
            path = (baseline / name).parent / rel
            normalized = path.resolve(strict=True)
            must(normalized.is_relative_to(baseline), "closure root")
            visit(str(normalized.relative_to(baseline)))

    visit(bp)
    must(sorted(seen) == manifest["literal_closure"] and len(seen) == 18, "actual 18-file literal closure")
    provenance = blobs["baseline/hia/target_provenance.py"].decode()
    parsed = ast.parse(provenance)
    selected_names = {"require", "digest", "file_record", "dep_paths", "build_script_inputs"}
    selected = [node for node in parsed.body
                if isinstance(node, ast.FunctionDef) and node.name in selected_names]
    must({node.name for node in selected} == selected_names, "five exact original gate functions")
    assignments = [node for node in parsed.body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and
                           target.id in {"CLIPPY_CONFIGURATION", "CLIPPY_DEP_ENV"}
                           for target in node.targets)]
    must(len(assignments) == 2, "two original constants")
    module = ast.Module(body=assignments + selected, type_ignores=[])
    namespace = {"Path": Path, "os": os, "re": re, "hashlib": hashlib,
                 "stat": stat, "subprocess": NoProcess}
    exec(compile(module, "R40:hia/target_provenance.py:selected-exact-functions", "exec"), namespace)
    expected = {bp: {baseline / name for name in seen}}
    spellings = {name: ("utils/hia-native/build.rs" if name == bp
                       else "utils/hia-native/../../../" + name) for name in sorted(seen)}
    words = list(spellings.values())

    def depinfo(items, suffix=""):
        return "build_script_build: " + " ".join(items) + "\n" + suffix

    clippy_pair = ["Cargo.toml", "clippy.toml"]
    captured = "\n".join(namespace["CLIPPY_DEP_ENV"]) + "\n"
    specs = [
        ("complete_18_file_closure", bp, words, "", True, None),
        ("missing_owned_build", bp, [v for k, v in spellings.items()
                                    if k != "hia/cargo_owned_build.rs"], "", False, "dependency closure differs"),
        ("missing_owned_object", bp, [v for k, v in spellings.items()
                                     if k != "hia/cargo_owned_object.rs"], "", False, "dependency closure differs"),
        ("missing_both_owned_helpers", bp, [v for k, v in spellings.items()
                                           if k not in {"hia/cargo_owned_build.rs", "hia/cargo_owned_object.rs"}],
         "", False, "dependency closure differs"),
        ("missing_original_v7_helper", bp, [v for k, v in spellings.items()
                                           if k != "hia/cargo_sqlite_owned_resource_v7.rs"],
         "", False, "dependency closure differs"),
        ("unexpected_extra_dependency", bp, words + ["../unauthorized.rs"], "", False, "dependency closure differs"),
        ("unknown_build_owner", "codex-rs/unknown/build.rs", words, "", False, "unknown compiled"),
        ("different_source_root", bp, ["/different-source/" + k for k in sorted(seen)],
         "", False, "dependency closure differs"),
        ("clippy_pair_without_capture", bp, words + clippy_pair, "", False, "actual dep-info provenance"),
        ("clippy_pair_without_compiler_identity", bp, words + clippy_pair, captured, False, "compiler identity"),
        ("single_clippy_extra", bp, words + clippy_pair[:1], "", False, "dependency closure differs"),
    ]
    record_fd = os.open(OUT / "GATE_RECORDS.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        for name, owner, values, suffix, wanted_return, expected_error in specs:
            supplied = depinfo(values, suffix)
            row = {"name": name, "synthetic_dep_info_sha256": digest(supplied.encode()),
                   "expected_return": wanted_return, "synthetic_dep_info": supplied}
            try:
                inputs, clippy = namespace["build_script_inputs"](
                    baseline, baseline, owner, supplied, expected, None)
                row.update(returned=True, inputs=inputs, clippy=clippy)
            except ValueError as error:
                row.update(returned=False, exception_type=type(error).__name__, error=str(error))
            passed = row["returned"] == wanted_return
            if wanted_return:
                passed = passed and set(row["inputs"]) == seen and row["clippy"] is None
            else:
                passed = passed and expected_error in row.get("error", "")
            row["pass"] = passed
            raw = (json.dumps(row, sort_keys=True) + "\n").encode()
            must(len(raw) < 65536, "record limit")
            view = memoryview(raw)
            while view:
                n = os.write(record_fd, view)
                if n <= 0:
                    raise OSError("short record write")
                view = view[n:]
            os.fsync(record_fd)
            RECORDS.append(row)
            must(passed, name)
    finally:
        os.close(record_fd)
    must(PROCESS_ATTEMPTS == 0, "no subprocess requests")
    for row in manifest["files"]:
        raw = (ROOT / row["path"]).read_bytes()
        must(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "after " + row["path"])
    diff = "".join(difflib.unified_diff(old_build.splitlines(True), new_build.splitlines(True),
                                      fromfile="a/" + bp, tofile="b/" + bp))
    diff += "".join(difflib.unified_diff(old_test.splitlines(True), new_test.splitlines(True),
                                       fromfile="a/" + tp, tofile="b/" + tp))
    write("R40_MINIMAL.patch", diff.encode())
    result = {
        "schema": "hepta.native-owner-ci.r40-source-metadata-check.v1",
        "status": "PASS",
        "baseline_commit": manifest["baseline_commit"],
        "source_binding_sha256": digest(manifest_bytes),
        "input_files": len(manifest["files"]),
        "literal_closure_files": len(seen),
        "source_checks": {
            "single_build_attribute_hunk": True,
            "entire_main_byte_identical": True,
            "forecast_declaration_retained": True,
            "frame_and_forecast_call_cfg_retained": True,
            "test_methods": 25,
            "unchanged_test_methods": unchanged,
            "only_one_test_method_changed": True,
            "original_v7_negative_retained": True,
            "both_owned_helper_negatives_present": True,
            "provenance_source_unchanged": True,
            "inputs_before_after_identical": True,
        },
        "gate_cases": len(RECORDS),
        "gate_returns": sum(r["returned"] for r in RECORDS),
        "gate_expected_rejections": sum(not r["returned"] for r in RECORDS),
        "gate_cases_passed": sum(r["pass"] for r in RECORDS),
        "gate_functions": sorted(selected_names),
        "compiler_calls": 0, "rustc_calls": 0, "cargo_calls": 0, "git_calls": 0,
        "native_calls": 0, "H_calls": 0, "subprocess_requests": PROCESS_ATTEMPTS,
        "full_25_case_rustc_regression_executed": False,
        "synthetic_dep_info_is_not_rustc_observation": True,
        "elapsed_prefix_before_result_write_s": time.monotonic() - START,
        "process_cpu_s": time.process_time(),
    }
    write("RESULT.json", dump(result))
    dirfd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(dirfd)
    finally:
        os.close(dirfd)
    print(json.dumps({"status": result["status"], "gate_cases": len(RECORDS),
                      "gate_returns": 1, "expected_rejections": 10,
                      "rustc_calls": 0, "native_calls": 0}, sort_keys=True), flush=True)


try:
    run()
except BaseException as error:
    write("FAILURE.json", dump({"status": "FAIL", "error_type": type(error).__name__,
                               "error": str(error), "traceback": traceback.format_exc(),
                               "completed_records": len(RECORDS)}))
    raise
