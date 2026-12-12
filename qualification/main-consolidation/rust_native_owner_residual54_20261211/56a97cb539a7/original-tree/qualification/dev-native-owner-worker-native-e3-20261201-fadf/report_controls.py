"""Synthetic report controls only; no native tests, model, owner, or network."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

from report import (EXPECTED_EXPLICIT_PARENTS, NATIVE_PARENT, NATIVE_PROFILE, check_explicit_parents,
                    explicit_report, inventory_report, original_report, require)

PACKAGES = [
    "codex-hepta-neuron", "codex-hepta-agentd", "codex-hepta-infer-worker-host",
    "codex-hepta-memory", "codex-skills-extension", "codex-utils-pty", "codex-http-client",
]
required = [(package, "synthetic_active") for package in PACKAGES]
parent_binary = "codex-hepta-agentd::synthetic_parent"
profile = dict(binary_id=parent_binary, binary_name="synthetic_parent",
               package="codex-hepta-agentd", case="synthetic_parent",
               all_cases=["synthetic_parent", "synthetic_child"],
               scope="Pure synthetic reporter control, not a native result")
inputs = dict(packages={name: "unused" for name in PACKAGES}, required=required,
              original_ignored=[(PACKAGES[0], "synthetic_original_ignored")],
              explicit_ignored=[(parent_binary, name) for name in profile["all_cases"]],
              explicit_parents=[profile])


def testcase(ignored=False):
    return dict(kind="test", ignored=ignored, **{"filter-match":
                dict(status="mismatch", reason="ignored") if ignored else dict(status="matches")})


suites = {package: {"package-name": package, "binary-id": package, "status": "listed",
                   "testcases": {"synthetic_active": testcase()}}
          for package in PACKAGES}
suites[PACKAGES[0]]["testcases"]["synthetic_original_ignored"] = testcase(True)
suites[parent_binary] = {"package-name": "codex-hepta-agentd", "binary-id": parent_binary,
                        "binary-name": "synthetic_parent", "kind": "test", "status": "listed",
                        "testcases": {name: testcase(True) for name in profile["all_cases"]}}
inventory = {"test-count": 10, "rust-suites": suites}
summary = "Summary [0.001s] 7 tests run: 7 passed, 3 skipped\n"
positive_xml = ET.Element("testsuites")
suite_xml = ET.SubElement(positive_xml, "testsuite")
for package, name in required:
    ET.SubElement(suite_xml, "testcase", classname=package, name=name, time="0")
positive_xml_bytes = ET.tostring(positive_xml)
checks = 0


def rejects(call):
    global checks
    try:
        call()
    except ValueError:
        checks += 1
        return
    raise RuntimeError("required report refusal absent")


with tempfile.TemporaryDirectory(prefix="dev-owner-report-controls-") as temporary:
    root = Path(temporary)
    inv = root / "inventory.json"
    xml = root / "original.xml"

    def write_inventory(value):
        inv.write_text(json.dumps(value))

    def reset():
        write_inventory(inventory)
        xml.write_bytes(positive_xml_bytes)

    reset()
    cases, _ = inventory_report(inv, inputs)
    require(len(cases) == 10, "positive full synthetic inventory")
    result = original_report(xml, summary, inv, inputs)
    require(result["counts"] == dict(passed=7, failed=0, skipped=3), "positive synthetic summary")
    checks += 1

    for mode in ["wrong_package", "filtered_suite", "active_filter", "missing_active",
                 "replace_ignored", "extra_ignored"]:
        changed = copy.deepcopy(inventory)
        selected = changed["rust-suites"][PACKAGES[0]]
        if mode == "wrong_package":
            selected["package-name"] = "unrequested-package"
        elif mode == "filtered_suite":
            selected["status"] = "skipped"
        elif mode == "active_filter":
            selected["testcases"]["synthetic_active"]["filter-match"] = dict(status="mismatch", reason="ignored")
        elif mode == "missing_active":
            del selected["testcases"]["synthetic_active"]
            changed["test-count"] -= 1
        elif mode == "replace_ignored":
            selected["testcases"]["substituted_ignore"] = selected["testcases"].pop("synthetic_original_ignored")
        else:
            selected["testcases"]["extra_ignore"] = testcase(True)
            changed["test-count"] += 1
        write_inventory(changed)
        rejects(lambda: inventory_report(inv, inputs))
    reset()

    for mode in ["missing", "duplicate", "skipped", "failure", "error", "flaky"]:
        document = ET.fromstring(positive_xml_bytes)
        suite = document.find("testsuite")
        first = suite.find("testcase")
        if mode == "missing":
            suite.remove(first)
        elif mode == "duplicate":
            suite.append(copy.deepcopy(first))
        else:
            ET.SubElement(first, "flakyFailure" if mode == "flaky" else mode)
        xml.write_bytes(ET.tostring(document))
        rejects(lambda: original_report(xml, summary, inv, inputs))
    reset()
    for bad in [summary + summary, summary.replace("7 passed", "6 passed"),
                summary.replace("3 skipped", "2 skipped"), summary.rstrip() + ", 1 retried\n"]:
        rejects(lambda: original_report(xml, bad, inv, inputs))

    parent_log = ("test synthetic_parent ... ok\n"
                  "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out;\n")
    require(explicit_report(parent_log, profile)["passed"] == 1, "positive synthetic explicit parent")
    checks += 1
    for bad in [parent_log.replace("1 filtered", "0 filtered"),
                parent_log.replace("synthetic_parent ... ok", "different_parent ... ok"),
                parent_log + parent_log]:
        rejects(lambda: explicit_report(bad, profile))
parents = [dict(binary_id=binary_id, case=name)
           for binary_id, name in sorted(EXPECTED_EXPLICIT_PARENTS)]
check_explicit_parents(parents)
checks += 1
rejects(lambda: check_explicit_parents([parents[0], parents[0], parents[0], parents[0]]))
changed_parent = copy.deepcopy(parents)
changed_parent[0]["case"] = "another_ignored_case"
rejects(lambda: check_explicit_parents(changed_parent))
require(checks == 24, "all original 24 reporter controls must remain")
rejects(lambda: check_explicit_parents([parent for parent in parents
                                      if (parent["binary_id"], parent["case"]) != NATIVE_PARENT]))

# All following records are explicitly synthetic parser inputs. They are never
# native results, signed owner replies, or evidence that a model/owner ran.
native_profile = dict(binary_id=NATIVE_PARENT[0], binary_name="native_worker_dev_owner",
                      package="codex-hepta-agentd", case=NATIVE_PARENT[1],
                      all_cases=[NATIVE_PARENT[1]], scope="Pure synthetic parser control")
output = {"synthetic_control": "not an actual Worker output"}
record = {"profile": "hepta.native.observed-turn-memory.v1", "owner": "synthetic-agent",
          "generation": 1, "observation_digest": [7] * 32,
          "output_payload": list(json.dumps(output).encode())}
raw = json.dumps(record)
digest = hashlib.sha256(raw.encode()).hexdigest()
exported = {"profile": "hepta.native.observed-turn-export.v1", "path": "/synthetic/record.json",
            "bytes": len(raw.encode()), "record_sha256": digest,
            "observation_digest": bytes([7] * 32).hex()}
stored = {"profile": "hepta.native.dev-owner-stored-record-receipt.v1",
          "owner_agent_id": "synthetic-agent", "generation": 1,
          "observation_digest": exported["observation_digest"], "record_sha256": digest,
          "memory_id": "synthetic-memory", "memory_revision": 1,
          "mutation_receipt_sha256": "a" * 64, "reported_memory_state_sha256": "b" * 64}
cut = {"state_digest": "b" * 64}
fixture = {
    "profile": NATIVE_PROFILE, "provider_requests": 1, "worker_invocations": 2,
    "worker_exit_codes": [0, 1], "worker_stdout": json.dumps(output),
    "worker_metadata_stderr": json.dumps(exported) + "\n" + json.dumps(stored) + "\n",
    "exported_record_json": raw, "owner_uid": 0,
    "bootstrap_signed_head_checked": {"phase": "Ready", "revision": 3},
    "record_signed_head_checked": {"phase": "Ready", "revision": 5, "cut": cut,
                                  "last_ack": {"cut": cut, "mutation_receipt_digest": "a" * 64}},
    "cold_memory": {"id": {"memory_id": "synthetic-memory", "revision": 1},
                    "content": raw, "content_sha256": digest},
    "cold_cut": cut, "memory_revisions": 1, "cold_kg_nodes_and_edges": [0, 0],
    "fresh_records": 1, "confirmed_replay_refused": True, "live_worker_owner_combination": True,
    "external_user_trajectory": False, "verified_replay": False,
    "training_authority": False, "physical_cost_meter": False,
}
native_pass = ("test " + NATIVE_PARENT[1] + " ... ok\n"
               "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;\n")


def native_log(value):
    return json.dumps(value) + "\n" + native_pass


positive = explicit_report(native_log(fixture), native_profile)
require(positive["filtered_out"] == 0 and positive["native_fixture"] == fixture,
        "single-case native parser positive must retain the complete synthetic fixture")
checks += 1
rejects(lambda: explicit_report(native_log(fixture).replace("0 filtered", "1 filtered"), native_profile))
rejects(lambda: explicit_report(native_pass, native_profile))
rejects(lambda: explicit_report(json.dumps(fixture) + "\n" + native_log(fixture), native_profile))
rejects(lambda: explicit_report(native_log(fixture).replace(NATIVE_PARENT[1] + " ... ok",
                                                           "different_parent ... ok"), native_profile))
for mode in ("missing_field", "counter_bool", "scope", "extra_field", "record_hash",
             "cold_content", "ack_cut", "receipt_profile"):
    changed = copy.deepcopy(fixture)
    if mode == "missing_field":
        del changed["exported_record_json"]
    elif mode == "counter_bool":
        changed["provider_requests"] = True
    elif mode == "scope":
        changed["training_authority"] = True
    elif mode == "extra_field":
        changed["unreviewed_claim"] = True
    elif mode == "record_hash":
        changed["exported_record_json"] += " "
    elif mode == "cold_content":
        changed["cold_memory"]["content"] = "different bytes"
    elif mode == "ack_cut":
        changed["record_signed_head_checked"]["last_ack"]["cut"] = {"state_digest": "c" * 64}
    else:
        changed["worker_metadata_stderr"] = json.dumps(stored) + "\n" + json.dumps(exported) + "\n"
    rejects(lambda: explicit_report(native_log(changed), native_profile))
duplicate_key = json.dumps(fixture).replace('"provider_requests": 1',
                                            '"provider_requests": 1, "provider_requests": 1')
rejects(lambda: explicit_report(duplicate_key + "\n" + native_pass, native_profile))
require(checks == 39, "expected 24 original and 15 new pure report controls")
print(json.dumps({"status": "PASS", "pure_controls": checks, "native_test_executions": 0,
                  "owner_executions": 0, "model_executions": 0, "http_requests": 0}))
