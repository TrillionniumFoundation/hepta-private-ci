#!/usr/bin/env python3
"""Parse retained nextest logs; this module never runs Rust or a CI workflow."""

import ast
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "research/decentralized_cell_continual_20261229_b949/integration/external_mcp_observation_20261230"
EVIDENCE = P / "qualification_19c13aa/terminal/original"
FIX = P / "qualification_19c13aa/singular_count_fix"
SOURCE = "19c13aa380ad337943be7a5924effd766420032a"
RUN = "52915063172"
REQUEST = json.loads((P / "EXTERNAL_AGENTD_QUALIFICATION_REQUEST.json").read_text())
CASES = REQUEST["native"]["cases"]


def parser(path):
    """Compile only the unchanged function AST and its stdlib dependencies."""
    module = ast.parse(path.read_text(), filename=str(path))
    nodes = [node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == "named_cases"]
    if len(nodes) != 1:
        raise ValueError("one actual named_cases function is required")
    namespace = {"Fraction": Fraction, "hashlib": hashlib, "re": re}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
    return namespace["named_cases"]


OLD = parser(FIX / "original_helper_65518.py")
NEW = parser(ROOT / "scripts/hepta_cell_components_ubuntu_qualification.py")


def original(stage):
    record = json.loads((EVIDENCE / f"{stage}.json").read_text())
    return record, (EVIDENCE / record["log_file"]).read_bytes()


def observe(stage, function=NEW):
    record, _ = original(stage)
    expected = CASES[stage]
    return function(EVIDENCE, record, expected["binary"], expected["tests"])


def changed(stage, transform, expected=None, record_change=None):
    """Change a private negative-control copy, retaining every original file."""
    record, raw = original(stage)
    text = transform(raw.decode("utf-8"))
    if text == raw.decode("utf-8") and record_change is None and expected is None:
        raise AssertionError("negative control did not change its real source log")
    raw = text.encode("utf-8")
    record = copy.deepcopy(record)
    record.update(log_bytes=len(raw), log_sha256=hashlib.sha256(raw).hexdigest())
    if record_change:
        record_change(record)
    wanted = CASES[stage] if expected is None else expected
    with tempfile.TemporaryDirectory(prefix="hepta-count-noun-") as directory:
        output = Path(directory)
        name = original(stage)[0]["log_file"]
        (output / name).write_bytes(raw)
        return NEW(output, record, wanted["binary"], wanted["tests"])


def runner_line(text, prefix):
    rows = [line for line in text.splitlines() if re.match(rf"\s*{prefix}\b", line)]
    if len(rows) != 1:
        raise AssertionError((prefix, len(rows)))
    return rows[0]


class ActualNextestCountNounControls(unittest.TestCase):
    def refuse(self, stage, transform, **kwargs):
        result = changed(stage, transform, **kwargs)
        self.assertIs(result["passed"], False, result)

    def test_original_parser_retains_three_plural_passes_and_real_singular_rejection(self):
        for stage in CASES:
            with self.subTest(stage=stage):
                self.assertEqual(observe(stage, OLD)["passed"], stage != "06-native-model-only")

    def test_candidate_admits_all_four_original_invocations_and_27_exact_names(self):
        count = 0
        for stage, expected in CASES.items():
            result = observe(stage)
            self.assertIs(result["passed"], True, result)
            self.assertEqual(set(result["observed"]), set(expected["tests"]))
            count += len(result["observed"])
        self.assertEqual(count, 27)

    def test_only_named_cases_ast_changes_and_exact_diff_is_count_grammar(self):
        before = (FIX / "original_helper_65518.py").read_text()
        after = (ROOT / "scripts/hepta_cell_components_ubuntu_qualification.py").read_text()
        old_nodes = ast.parse(before).body
        new_nodes = ast.parse(after).body
        self.assertEqual(len(old_nodes), len(new_nodes))
        for left, right in zip(old_nodes, new_nodes):
            if isinstance(left, ast.FunctionDef) and left.name == "named_cases":
                continue
            self.assertEqual(ast.dump(left), ast.dump(right))
        expected = before.replace(
            '        if (re.fullmatch(r"\\s*Nextest run ID ',
            '        count_noun = "test" if len(expected) == 1 else "tests"\n'
            '        if (re.fullmatch(r"\\s*Nextest run ID ',
            1,
        ).replace("Starting {len(expected)} tests across", "Starting {len(expected)} {count_noun} across", 1)
        expected = expected.replace("{len(expected)} tests run:", "{len(expected)} {count_noun} run:", 1)
        self.assertEqual(after, expected)

    def test_single_case_rejects_plural_noun_at_either_actual_boundary(self):
        for old, new in [("Starting 1 test across", "Starting 1 tests across"), ("1 test run:", "1 tests run:")]:
            with self.subTest(boundary=old):
                self.refuse("06-native-model-only", lambda text: text.replace(old, new, 1))

    def test_plural_cases_reject_singular_noun_at_either_actual_boundary(self):
        for old, new in [("Starting 4 tests across", "Starting 4 test across"), ("4 tests run:", "4 test run:")]:
            with self.subTest(boundary=old):
                self.refuse("03-external-owner", lambda text: text.replace(old, new, 1))

    def test_wrong_counts_cannot_be_rescued_by_passing_names(self):
        for old, new in [("Starting 1 test across", "Starting 2 tests across"), ("1 test run: 1 passed", "2 tests run: 2 passed")]:
            with self.subTest(boundary=old):
                self.refuse("06-native-model-only", lambda text: text.replace(old, new, 1))

    def test_failure_retry_and_flaky_rows_are_not_admitted(self):
        for marker in ("FAIL", "TRY 2 PASS", "FLAKY", "TIMEOUT", "EXECFAIL"):
            with self.subTest(marker=marker):
                self.refuse("06-native-model-only", lambda text: re.sub(r"(?m)^(\s*)PASS ", rf"\g<1>{marker} ", text, count=1))

    def test_missing_run_start_summary_or_case_is_refused(self):
        for prefix in ("Nextest run ID", "Starting", "Summary", "PASS"):
            with self.subTest(prefix=prefix):
                self.refuse("06-native-model-only", lambda text: text.replace(runner_line(text, prefix) + "\n", "", 1))

    def test_duplicate_run_start_summary_or_case_is_refused(self):
        for prefix in ("Nextest run ID", "Starting", "Summary", "PASS"):
            with self.subTest(prefix=prefix):
                self.refuse("06-native-model-only", lambda text: text.replace(runner_line(text, prefix), runner_line(text, prefix) + "\n" + runner_line(text, prefix), 1))

    def test_unrelated_or_prefix_matching_case_is_refused(self):
        name = CASES["06-native-model-only"]["tests"][0]
        for other in ("unrelated_case", name + "_extra"):
            with self.subTest(name=other):
                self.refuse("06-native-model-only", lambda text: text.replace(name, other))

    def test_wrong_profile_or_multiple_binary_declaration_is_refused(self):
        for old, new in [("nextest profile: local", "nextest profile: ci"), ("across 1 binary", "across 2 binaries")]:
            with self.subTest(field=old):
                self.refuse("06-native-model-only", lambda text: text.replace(old, new, 1))

    def test_raw_digest_length_or_invocation_filename_mismatch_is_refused(self):
        changes = [lambda record: record.update(log_sha256="0" * 64),
                   lambda record: record.update(log_bytes=record["log_bytes"] + 1),
                   lambda record: record.update(log_file="../other.log")]
        for index, mutation in enumerate(changes):
            with self.subTest(mutation=index):
                self.refuse("06-native-model-only", lambda text: text, record_change=mutation)

    def test_absent_slow_events_cannot_be_invented_by_summary_or_retry_rows(self):
        for stage in CASES:
            actual = observe(stage)
            self.assertEqual((actual["slow_count"], actual["slow_progress_events"]), (0, 0))
        self.refuse("04-native-regression", lambda text: text.replace("18 passed,", "18 passed (1 slow),", 1))
        binary = CASES["06-native-model-only"]["binary"]
        name = CASES["06-native-model-only"]["tests"][0]
        self.refuse("06-native-model-only", lambda text: text.replace(
            runner_line(text, "PASS"),
            f"    TRY 2 SLOW [>60.000s] {binary} {name}\n" + runner_line(text, "PASS"), 1))

    def test_expected_binary_and_complete_case_set_remain_binding(self):
        wanted = copy.deepcopy(CASES["06-native-model-only"])
        wanted["binary"] += "_other"
        self.refuse("06-native-model-only", lambda text: text, expected=wanted)
        wanted = copy.deepcopy(CASES["03-external-owner"])
        wanted["tests"][0] += "_other"
        self.refuse("03-external-owner", lambda text: text, expected=wanted)


def posthoc():
    actual_run = json.loads((EVIDENCE.parent / "ACTUAL_RUN.json").read_text())
    if (actual_run["id"] != int(RUN) or actual_run["head_sha"] != SOURCE
            or actual_run["run_attempt"] != 1 or actual_run["status"] != "completed"
            or actual_run["conclusion"] != "failure"):
        raise ValueError("original workflow terminal identity differs")
    source_record = json.loads((EVIDENCE / "SOURCE.json").read_text())
    cli = json.loads((EVIDENCE / "CLI_BINARY.json").read_text())
    cli_build = json.loads((EVIDENCE / "02-same-source-cli-build.json").read_text())
    cli_log = (EVIDENCE / cli_build["log_file"]).read_bytes()
    if (cli["status"] != "admitted" or cli["source"] != source_record["source"]
            or cli["source"]["commit"] != SOURCE or cli["source"]["dirty"]
            or cli["cargo_lock"] != source_record["locks"]["codex-rs/Cargo.lock"]
            or cli_build["run_id"] != RUN or cli_build["source_sha"] != SOURCE
            or cli_build["before"] != cli["source"] or cli_build["after"] != cli["source"]
            or any(cli_build[key] != 0 for key in ("exit_code", "command_exit_code", "returncode"))
            or len(cli_log) != cli_build["log_bytes"]
            or hashlib.sha256(cli_log).hexdigest() != cli_build["log_sha256"]):
        raise ValueError("original same-source CLI build or retained identity differs")
    results = {}
    for stage, expected in CASES.items():
        record, raw = original(stage)
        if (record["run_id"] != RUN or record["run_attempt"] != "1"
                or record["source_sha"] != SOURCE or record["tested_sha"] != SOURCE
                or record["before"] != record["after"] or record["before"]["dirty"]
                or record["before"]["commit"] != SOURCE
                or any(record[key] != 0 for key in ("exit_code", "command_exit_code", "returncode"))
                or record["timed_out"] or record["output_limit_exceeded"]):
            raise ValueError(f"original execution identity differs: {stage}")
        result = observe(stage)
        if not result["passed"] or len(result["observed"]) != len(expected["tests"]):
            raise ValueError(f"original named cases not accepted: {stage}")
        cli_after = json.loads((EVIDENCE / f"CLI_AFTER_{stage}.json").read_text())
        if cli_after != {"binary": cli["binary"], "unchanged": True}:
            raise ValueError(f"original CLI changed after stage: {stage}")
        results[stage] = result
    summary = json.loads((EVIDENCE / "SUMMARY.json").read_text())
    original_rejection = json.loads((EVIDENCE / "06-native-model-only.cases.json").read_text())
    if summary["status"] != "failed_or_incomplete" or original_rejection["passed"]:
        raise ValueError("original workflow rejection was changed")
    if summary["locks_after"] != source_record["locks"]:
        raise ValueError("original dependency locks changed")
    if (EVIDENCE / "POSTPROCESS.patch").read_bytes() != b"" or not (EVIDENCE / "POSTPROCESS_NOT_STARTED.json").is_file():
        raise ValueError("unexpected original postprocessing")
    return {"schema": "hepta.nextest-singular-count-posthoc.v1", "source_sha": SOURCE,
            "run_id": RUN, "run_attempt": 1, "original_workflow_status": "failure",
            "same_source_cli": cli, "unchanged_locks": source_record["locks"],
            "original_case_rejection": original_rejection, "rust_tests_rerun": 0,
            "rust_tests_in_original_commands": sum(len(value["observed"]) for value in results.values()),
            "fix_fmt_started_in_original_job": False, "original_result_modified": False,
            "stages": results}


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ActualNextestCountNounControls))
    if result.wasSuccessful():
        report = posthoc()
        if len(sys.argv) == 3 and sys.argv[1] == "--report":
            Path(sys.argv[2]).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        else:
            print(json.dumps(report, sort_keys=True))
    sys.exit(0 if result.wasSuccessful() else 1)
