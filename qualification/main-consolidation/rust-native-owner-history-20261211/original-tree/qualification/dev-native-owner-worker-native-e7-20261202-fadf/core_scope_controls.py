"""Pure eight-package report controls; no Rust, native, owner, or model execution."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "dev-native-owner-worker-native-e3-20261201-fadf/report.py"
if REPORT.is_symlink() or hashlib.sha256(REPORT.read_bytes()).hexdigest() != (
    "f74645cbb3570a61bb0af96332c4a59c5e5b436e80a9face42e6ca7cf0845f17"
):
    raise ValueError("original report helper differs")
NAME = "frozen_e3_core_scope_report"
if NAME in sys.modules:
    raise ValueError("report helper already loaded")
spec = importlib.util.spec_from_file_location(NAME, REPORT)
if spec is None or spec.loader is None:
    raise ValueError("report helper cannot load")
report = importlib.util.module_from_spec(spec)
sys.modules[NAME] = report
spec.loader.exec_module(report)
if sys.modules.get(NAME) is not report or Path(report.__file__).resolve() != REPORT.resolve():
    raise ValueError("report helper import identity differs")
require = report.require
raw_inputs = (HERE / "INPUTS.json").read_bytes()
inputs = json.loads(raw_inputs)
CORE = "codex-hepta-infer-core"
CORE_REQUIRED = "durable_control::native::tests::missing_terminal_usage_can_be_completed_without_changing_the_outcome"
CORE_IGNORED = "durable_control::history_tests::bounded_single_writer_history_emits_append_update_recovery_memory_and_disk_curve"
packages = {"codex-hepta-neuron", "codex-hepta-agentd", "codex-skills-extension", "codex-utils-pty",
            "codex-http-client", "codex-hepta-infer-worker-host", "codex-hepta-memory", CORE}
HISTORY_REQUIRED = [
    [
        "codex-hepta-infer-worker-host",
        "native_app_server::control::tests::persistent_history_separates_identity_without_changing_default_domains"
    ],
    [
        "codex-hepta-infer-worker-host",
        "native_app_server::control::tests::changing_history_mode_rejects_before_connecting_or_mutating_journal"
    ],
    [
        "codex-hepta-infer-worker-host",
        "native_app_server::tests::persistent_history_tests::persistent_history_reconciles_real_authorized_turn_without_redrive"
    ]
]
require(inputs["required"][-4:-1] == HISTORY_REQUIRED, "three exact new history identities differ")
require(set(inputs["packages"]) == packages and len(inputs["required"]) == 38 and
        inputs["required"][-1] == [CORE, CORE_REQUIRED], "frozen eighth-package requirement differs")
require(len(inputs["original_ignored"]) == 14 and inputs["original_ignored"][-1] == [CORE, CORE_IGNORED]
        and len(inputs["explicit_ignored"]) == 5, "frozen nineteen ignored identities differ")
report.check_explicit_parents(inputs["explicit_parents"])


def testcase(ignored):
    return dict(kind="test", ignored=ignored, **{"filter-match":
                dict(status="mismatch", reason="ignored") if ignored else dict(status="matches")})


suites = {name: {"package-name": name, "binary-id": name, "status": "listed",
                 "testcases": {"synthetic_scope_active": testcase(False)}} for name in packages}
for binary, name in inputs["required"] + inputs["original_ignored"] + inputs["explicit_ignored"]:
    suites.setdefault(binary, {"package-name": binary.split("::")[0], "binary-id": binary,
                               "status": "listed", "testcases": {}})
    ignored = [binary, name] in inputs["original_ignored"] + inputs["explicit_ignored"]
    suites[binary]["testcases"][name] = testcase(ignored)
for profile in inputs["explicit_parents"]:
    suites[profile["binary_id"]].update({"binary-name": profile["binary_name"], "kind": "test"})
inventory = {"rust-suites": suites, "test-count": sum(len(s["testcases"]) for s in suites.values())}
xml = ET.Element("testsuites")
node = ET.SubElement(xml, "testsuite")
for binary, suite in sorted(suites.items()):
    for name, case in sorted(suite["testcases"].items()):
        if not case["ignored"]:
            ET.SubElement(node, "testcase", classname=binary, name=name, time="0")
positive_xml = ET.tostring(xml)
active = len(list(xml.iter("testcase")))
summary = f"Summary [0.001s] {active} tests run: {active} passed, 19 skipped\n"
checks = 0


def rejects(operation):
    global checks
    try:
        operation()
    except ValueError:
        checks += 1
        return
    raise RuntimeError("required eight-package refusal absent")


with tempfile.TemporaryDirectory(prefix="dev-owner-core-scope-controls-") as temporary:
    root = Path(temporary)
    inv, junit = root / "inventory.json", root / "original.xml"
    inv.write_text(json.dumps(inventory))
    junit.write_bytes(positive_xml)
    actual = report.original_report(junit, summary, inv, inputs)
    require(actual["counts"] == dict(passed=active, failed=0, skipped=19), "positive eight-package result")
    checks += 1
    for mode in ["missing_core_package", "extra_package", "missing_core_requirement", "core_filter",
                 "missing_core_ignore", "substituted_core_ignore", "extra_core_ignore"]:
        changed = copy.deepcopy(inventory)
        core = changed["rust-suites"][CORE]["testcases"]
        if mode == "missing_core_package":
            del changed["rust-suites"][CORE]
        elif mode == "extra_package":
            changed["rust-suites"]["unrequested"] = {"package-name": "unrequested", "binary-id": "unrequested",
                "status": "listed", "testcases": {"synthetic_extra": testcase(False)}}
        elif mode == "missing_core_requirement":
            del core[CORE_REQUIRED]
        elif mode == "core_filter":
            core[CORE_REQUIRED]["filter-match"] = dict(status="mismatch", reason="ignored")
        elif mode == "missing_core_ignore":
            del core[CORE_IGNORED]
        elif mode == "substituted_core_ignore":
            core["synthetic_substituted_ignore"] = core.pop(CORE_IGNORED)
        else:
            core["synthetic_extra_ignore"] = testcase(True)
        changed["test-count"] = sum(len(s["testcases"]) for s in changed["rust-suites"].values())
        inv.write_text(json.dumps(changed))
        rejects(lambda: report.inventory_report(inv, inputs))
    inv.write_text(json.dumps(inventory))
    missing = ET.fromstring(positive_xml)
    suite = missing.find("testsuite")
    for case in list(suite):
        if case.attrib["classname"] == CORE:
            suite.remove(case)
    junit.write_bytes(ET.tostring(missing))
    rejects(lambda: report.original_report(junit, summary, inv, inputs))
    junit.write_bytes(positive_xml)
    wrong = summary.replace(f"{active} passed", f"{active - 1} passed")
    rejects(lambda: report.original_report(junit, wrong, inv, inputs))
    for _, history_case in HISTORY_REQUIRED:
        for mode in ("missing_history_case", "ignored_history_case"):
            changed = copy.deepcopy(inventory)
            cases = changed["rust-suites"]["codex-hepta-infer-worker-host"]["testcases"]
            if mode == "missing_history_case":
                del cases[history_case]
            else:
                cases[history_case] = testcase(True)
            changed["test-count"] = sum(len(row["testcases"]) for row in changed["rust-suites"].values())
            inv.write_text(json.dumps(changed))
            rejects(lambda: report.inventory_report(inv, inputs))
    changed = copy.deepcopy(inventory)
    cases = changed["rust-suites"]["codex-hepta-infer-worker-host"]["testcases"]
    cases["synthetic_same_count_history_substitution"] = cases.pop(HISTORY_REQUIRED[0][1])
    inv.write_text(json.dumps(changed))
    rejects(lambda: report.inventory_report(inv, inputs))
require(checks == 17, "expected ten original core controls plus seven history-identity refusals")
print(json.dumps(dict(status="PASS", pure_controls=checks, inputs_sha256=hashlib.sha256(raw_inputs).hexdigest(),
                     native_test_executions=0, owner_executions=0, model_executions=0, http_requests=0)))
