#!/usr/bin/env python3
"""Run only the new exact-scope review tests, with a bounded local process."""
import os
import resource
import signal
import sys
import time

START = time.monotonic()
CPU_START = time.process_time()
ROOT = "/dev/shm/bd719729_wsp/ci_postmerge_remediation_v1"
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def deadline(signum, frame):
    os.write(2, b"LOCAL_TEST_DEADLINE\n")
    os._exit(124)


signal.signal(signal.SIGALRM, deadline)
signal.signal(signal.SIGXCPU, deadline)
signal.setitimer(signal.ITIMER_REAL, 10)
import ast
import hashlib
import json
from pathlib import Path
import unittest

root = Path(ROOT)
actual = root / "actual_once"
actual.mkdir(exist_ok=False)


def save(name, value):
    data = (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")
    fd = os.open(
        actual / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600
    )
    try:
        offset = 0
        while offset < len(data):
            offset += os.write(fd, data[offset:])
        os.fsync(fd)
    finally:
        os.close(fd)


manifest = json.loads((root / "TEST_INPUT_MANIFEST.json").read_bytes())
before = {}
for item in manifest["files"]:
    data = (root / item["path"]).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != item["bytes"] or digest != item["sha256"]:
        raise RuntimeError("SOURCE_IDENTITY_BEFORE")
    before[item["path"]] = digest
save("INTENT.json", {
    "schema": "hepta.codespell-postmerge.test-intent.v1",
    "test_class": "PostmergeReviewTests",
    "expected_test_methods": 9,
    "source_hashes": before,
    "limits": manifest["limits"],
    "old_suite_repeated": False,
    "actual_codespell": False,
    "actual_ruff": False,
    "target_or_H_calls": 0,
    "python": sys.version,
    "python_executable": sys.executable,
})
scanner = "scripts/check_codespell_evidence.py"
tests = "scripts/test_codespell_evidence.py"
old_scanner_text = (root / "basis" / scanner).read_text()
new_scanner_text = (root / scanner).read_text()
old_tests_text = (root / "basis" / tests).read_text()
new_tests_text = (root / tests).read_text()
old_scanner = ast.parse(old_scanner_text, type_comments=True)
new_scanner = ast.parse(new_scanner_text, type_comments=True)
old_tests = ast.parse(old_tests_text, type_comments=True)
new_tests = ast.parse(new_tests_text, type_comments=True)


def definitions(tree):
    return {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef))
    }


old_defs = definitions(old_scanner)
new_defs = definitions(new_scanner)
if set(new_defs) - set(old_defs) != {"load_postmerge_review"}:
    raise RuntimeError("ADDED_FUNCTION_SCOPE")
if set(old_defs) - set(new_defs):
    raise RuntimeError("REMOVED_FUNCTION")
for name in old_defs:
    if name == "main":
        continue
    if ast.dump(old_defs[name]) != ast.dump(new_defs[name]):
        raise RuntimeError("EXISTING_FUNCTION_AST_CHANGED:" + name)
    if ast.get_source_segment(old_scanner_text, old_defs[name]) != (
        ast.get_source_segment(new_scanner_text, new_defs[name])
    ):
        raise RuntimeError("EXISTING_FUNCTION_TEXT_CHANGED:" + name)
old_test_defs = definitions(old_tests)
new_test_defs = definitions(new_tests)
if set(new_test_defs) - set(old_test_defs) != {"PostmergeReviewTests"}:
    raise RuntimeError("ADDED_TEST_SCOPE")
for name, node in old_test_defs.items():
    if ast.dump(node) != ast.dump(new_test_defs[name]):
        raise RuntimeError("EXISTING_TEST_AST_CHANGED:" + name)
    if ast.get_source_segment(old_tests_text, node) != (
        ast.get_source_segment(new_tests_text, new_test_defs[name])
    ):
        raise RuntimeError("EXISTING_TEST_TEXT_CHANGED:" + name)


def assignments(tree):
    result = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                result[target.id] = ast.dump(node.value)
    return result


old_values = assignments(old_scanner)
new_values = assignments(new_scanner)
if any(new_values.get(name) != value for name, value in old_values.items()):
    raise RuntimeError("EXISTING_CONSTANT_CHANGED")
new_methods = sorted(
    node.name for node in new_test_defs["PostmergeReviewTests"].body
    if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
)
if len(new_methods) != 9:
    raise RuntimeError("EXPECTED_NINE_TESTS")
save("STATIC_DELTA.json", {
    "schema": "hepta.codespell-postmerge.static-delta.v1",
    "parsed_sources": 4,
    "old_scanner_functions_unchanged_except_main": sorted(
        name for name in old_defs if name != "main"
    ),
    "added_function": "load_postmerge_review",
    "all_old_top_level_constants_unchanged": True,
    "old_test_definitions_byte_identical": sorted(old_test_defs),
    "new_test_methods": new_methods,
    "skips_or_configuration_changes": False,
})
sys.path.insert(0, str(root / "scripts"))
import test_codespell_evidence
suite = unittest.defaultTestLoader.loadTestsFromTestCase(
    test_codespell_evidence.PostmergeReviewTests
)
if suite.countTestCases() != 9:
    raise RuntimeError("LOADED_TEST_SCOPE")
log_path = actual / "unittest.stderr.txt"
with log_path.open("x", encoding="utf-8") as stream:
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    stream.flush()
    os.fsync(stream.fileno())
after = {}
for item in manifest["files"]:
    data = (root / item["path"]).read_bytes()
    after[item["path"]] = hashlib.sha256(data).hexdigest()
    if len(data) != item["bytes"] or after[item["path"]] != before[item["path"]]:
        raise RuntimeError("SOURCE_IDENTITY_AFTER")
report = {
    "schema": "hepta.codespell-postmerge.test-result.v1",
    "passed": result.wasSuccessful(),
    "tests_run": result.testsRun,
    "errors": len(result.errors),
    "failures": len(result.failures),
    "skipped": len(result.skipped),
    "source_before_after_equal": before == after,
    "source_files": len(before),
    "previous_71_tests_repeated": False,
    "codespell_scan_executed": False,
    "ruff_executed": False,
    "research_target_calls": 0,
    "H_calls": 0,
    "wall_prefix_seconds": time.monotonic() - START,
    "cpu_since_entry_seconds": time.process_time() - CPU_START,
}
save("RESULT.json", report)
dir_fd = os.open(actual, os.O_RDONLY | os.O_DIRECTORY)
try:
    os.fsync(dir_fd)
finally:
    os.close(dir_fd)
print(json.dumps(report, sort_keys=True))
raise SystemExit(0 if report["passed"] else 1)
