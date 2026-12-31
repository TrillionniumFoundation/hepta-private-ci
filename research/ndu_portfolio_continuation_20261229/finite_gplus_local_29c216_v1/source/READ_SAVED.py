"""Fresh saved reader. No producer import, root construction or model execution."""
import argparse
import copy
import os
from pathlib import Path

import asr_exact as E
from case_input import read_fixed, IDS, POLICIES, INPUT_SHA256
from verify_control import verify_case
from local_origin import KEY, verify_capture, verify_external
from bounded_runtime import dispatch, encoded, parsed, pin, read_file, need, token

MUTATIONS_SHA256 = "9a28d14b9e4172272da62b22cda5373308707227d9e3690f39c8bbb078e87883"


def complete_files(root):
    need(root.is_absolute() and str(root) == str(root.resolve()) and root.is_dir(),
         "Canonical retained producer directory")
    names, dirs = set(), {}
    for current, directories, files in os.walk(root, followlinks=False):
        here = Path(current)
        need(not here.is_symlink(), "No symlink directory")
        dirs[str(here.relative_to(root))] = token(os.stat(here, follow_symlinks=False))
        for name in directories:
            need(not (here / name).is_symlink(), "No symlink directory entry")
        for name in files:
            names.add(str((here / name).relative_to(root)))
        need(len(names) <= 128 and len(dirs) <= 4, "Bounded complete retained namespace")
    return names, dirs


def read_origin(runtime):
    root = runtime.producer
    need(root is not None, "Explicit producer originals")
    obs = runtime.review["producer_observation"]
    required = {"runtime_kind", "execution_id", "exit_code", "complete", "durable", "operation_key",
                "receipt", "output_manifest", "process", "stdout", "stderr", "local_identity", "exec_originals"}
    need(set(obs) == required and obs["runtime_kind"] == "root_local_process" and
         type(obs["execution_id"]) is str and 1 <= len(obs["execution_id"]) <= 160 and
         type(obs["exit_code"]) is int and obs["exit_code"] == 0 and
         obs["complete"] is True and obs["durable"] is True and
         obs["operation_key"] == KEY + "-producer",
         "Root-observed actual local exit/full logs; never a CI/H/Colab identity")
    initial_names, initial_dirs = complete_files(root)
    snapshot, content = {}, {}
    total = 0
    for name in sorted(initial_names):
        runtime.clock.work()
        raw, state = read_file(root / name)
        total += len(raw)
        need(total <= (80 << 20), "Retained producer total cap")
        snapshot[name] = {"pin": pin(raw), "token": state}
        if not name.startswith("source_originals/"):
            content[name] = raw
    need({"RECEIPT.json", "OUTPUT_MANIFEST.json", "PROCESS.json"} <= set(content), "Complete successful close")
    for file, field in (("RECEIPT.json", "receipt"), ("OUTPUT_MANIFEST.json", "output_manifest"),
                        ("PROCESS.json", "process")):
        need(snapshot[file]["pin"] == obs[field], "Observed final artifact exact bytes")
    receipt, manifest, process = (parsed(content[x]) for x in
                                 ("RECEIPT.json", "OUTPUT_MANIFEST.json", "PROCESS.json"))
    expected_receipt = {"schema": "ndu.gplus.finite-control.local-receipt.v1", "mode": "producer",
                        "passed": True, "source_manifest_sha256": runtime.source_sha,
                        "output_manifest": snapshot["OUTPUT_MANIFEST.json"]["pin"],
                        "process": snapshot["PROCESS.json"]["pin"], "result": snapshot["RESULT.json"]["pin"],
                        "external_exit_and_full_logs_required": True}
    need(E.same(receipt, expected_receipt) and
         set(manifest) == {"schema", "files", "total_bytes"} and
         manifest["schema"] == "ndu.gplus.finite-control.local-outputs.v1", "Complete close ABI")
    source_names = set(runtime.before)
    metadata = {"REQUEST.json", "ROOT_REVIEW.original.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
                "INPUT.original.json", "MUTATIONS.original.json", "CASE_INDEX.json", "RESULT.json", "PROCESS.json",
                "LOCAL_BEFORE.original.json", "LOCAL_AFTER.original.json"}
    math_names = {"CASE" + str(i).zfill(2) + ".json" for i in range(1, 9)} | {
        "N" + str(i).zfill(2) + ".json" for i in range(1, 17)}
    payload_names = metadata | math_names | {"source_originals/" + name for name in source_names}
    need(initial_names == payload_names | {"OUTPUT_MANIFEST.json", "RECEIPT.json"} and
         set(manifest["files"]) == payload_names, "Exact producer inventory, no omitted/extra failure prefix")
    for name in payload_names:
        need(manifest["files"][name] == snapshot[name]["pin"], "Full member pin")
    need(type(manifest["total_bytes"]) is int and
         manifest["total_bytes"] == sum(snapshot[n]["pin"]["bytes"] for n in payload_names),
         "Complete original byte sum")
    need(set(process) == {"schema", "mode", "status", "source_manifest_sha256", "elapsed_ns",
                          "preservation_errors", "new_parent_actual_inherited",
                          "local_identity", "local_before", "local_after"} and
         process["schema"] == "ndu.gplus.finite-control.local-process.v1" and process["mode"] == "producer" and
         process["status"] == "COMPLETE" and process["source_manifest_sha256"] == runtime.source_sha and
         type(process["elapsed_ns"]) is int and 0 <= process["elapsed_ns"] <= 180000000000 and
         process["preservation_errors"] == [] and process["new_parent_actual_inherited"] is False,
         "Actual producer close state and exact source identity")
    local_before = parsed(content["LOCAL_BEFORE.original.json"])
    local_after = parsed(content["LOCAL_AFTER.original.json"])
    need(E.same(process["local_identity"], verify_capture(local_before)) and
         E.same(process["local_identity"], verify_capture(local_after)) and
         E.same(process["local_before"], snapshot["LOCAL_BEFORE.original.json"]["pin"]) and
         E.same(process["local_after"], snapshot["LOCAL_AFTER.original.json"]["pin"]),
         "Process bound to complete raw local before/after observations")
    before, after = parsed(content["SOURCE_BEFORE.json"]), parsed(content["SOURCE_AFTER.json"])
    need(before == after and set(before) == source_names, "Complete stable producer source snapshots")
    for name, row in before.items():
        need(type(row) is dict and set(row) == {"pin", "token"} and
             row["pin"] == snapshot["source_originals/" + name]["pin"] == runtime.before[name]["pin"] and
             type(row["token"]) is list and len(row["token"]) == 6 and
             all(type(x) is int and x >= 0 for x in row["token"]) and
             row["token"][2] == row["pin"]["bytes"] and row["token"][5] == 1,
             "Every retained source body/snapshot/current admitted source")
    request = parsed(content["REQUEST.json"])
    need(set(request) == {"schema", "mode", "operation_key", "output", "source",
                         "source_manifest_sha256", "root_review", "root_review_sha256", "producer",
                         "local_identity", "local_before", "argv", "cwd", "interpreter"} and
         request["schema"] == "ndu.gplus.finite-control.local-request.v1" and request["mode"] == "producer" and
         request["operation_key"] == obs["operation_key"] and request["producer"] is None and
         request["source_manifest_sha256"] == runtime.source_sha and
         request["root_review_sha256"] == snapshot["ROOT_REVIEW.original.json"]["pin"]["sha256"],
         "Complete producer request and retained root review")
    need(E.same(request["local_before"], snapshot["LOCAL_BEFORE.original.json"]["pin"]),
         "REQUEST binds original process capture")
    approval = parsed(content["ROOT_REVIEW.original.json"])
    need(set(approval) == {"schema", "mode", "approved", "source_manifest_sha256", "input_sha256",
                           "producer_observation"} and approval["approved"] is True and
         approval["schema"] == "ndu.gplus.finite-control.local-root-review.v1" and approval["mode"] == "producer" and
         approval["source_manifest_sha256"] == runtime.source_sha and approval["input_sha256"] == INPUT_SHA256 and
         approval["producer_observation"] is None, "Original producer source/input approval")
    logs = {}
    for role in ("stdout", "stderr"):
        evidence = obs[role]
        need(type(evidence) is dict and set(evidence) == {"path", "pin"}, "Complete observed process log locator")
        raw, _ = read_file(evidence["path"], 1 << 20)
        need(pin(raw) == evidence["pin"], "Complete raw log bytes")
        runtime.emit("PRODUCER_" + role.upper() + ".original.txt", raw)
        logs[role] = raw
        if role == "stdout":
            need(parsed(raw) == receipt, "Compact actual stdout receipt equals pretty retained receipt semantically")
        else:
            need(raw == b"", "Complete empty stderr")
    external_join = verify_external(obs, request, local_before, local_after,
                                    logs["stdout"], logs["stderr"], read_file, runtime.emit)
    runtime.emit("LOCAL_EXTERNAL_JOIN.json", encoded(external_join))
    return root, snapshot, content, initial_dirs


def rebuild_mutation(base, operation):
    # Reader path: rebuild a fresh JSON object and navigate every retained
    # component. No producer mutation helper is imported.
    answer = parsed(encoded(base))
    route = operation["path"]
    need(type(route) is list and len(route) > 0, "Complete finite mutation path")
    if "copy_from" in operation:
        need(set(operation) == {"path", "copy_from"}, "One registered copy mutation")
        replacement = base
        for step in operation["copy_from"]:
            replacement = replacement[step]
        replacement = parsed(encoded(replacement))
    else:
        need(set(operation) == {"path", "value"}, "One registered literal mutation")
        replacement = parsed(encoded(operation["value"]))
    cursor = answer
    for step in route[:-1]:
        cursor = cursor[step]
    old = cursor[route[-1]]
    need(not E.same(old, replacement), "Every negative is independently proved non-no-op")
    cursor[route[-1]] = replacement
    need(not E.same(answer, base), "Complete reconstructed negative differs")
    return answer


def body(runtime):
    source_raw, _ = read_file(runtime.source / "INPUT.json", 65536)
    original, cases, tolerance = read_fixed(source_raw)
    registry_raw, _ = read_file(runtime.source / "MUTATIONS.json", 65536)
    need(pin(registry_raw)["sha256"] == MUTATIONS_SHA256, "Fixed negative registry original")
    registry = parsed(registry_raw)
    root, snapshot, content, original_dirs = read_origin(runtime)
    need(content["INPUT.original.json"] == source_raw and
         content["MUTATIONS.original.json"] == registry_raw, "Source/producer complete original inputs")
    index = parsed(content["CASE_INDEX.json"])
    need(set(index) == {"schema", "cases", "negatives"} and
         index["schema"] == "ndu.gplus.finite-control.case-index.v1" and
         type(index["cases"]) is list and len(index["cases"]) == 8 and
         type(index["negatives"]) is list and len(index["negatives"]) == 16,
         "Complete positive and negative index")
    reports, bases = [], {}
    for number, (case, raw_case, kept) in enumerate(zip(cases, original["cases"], index["cases"]), 1):
        runtime.clock.work()
        filename = "CASE" + str(number).zfill(2) + ".json"
        result = E.parse(content[filename], 3 << 20)
        expected = {"case_id": case["id"], "file": filename, "pin": snapshot[filename]["pin"],
                    "policy_count": POLICIES[number - 1], "status": result["status"]}
        need(E.same(kept, expected), "Complete registered case index")
        reports.append(verify_case(result, case, raw_case, tolerance))
        bases[case["id"]] = (filename, result, case, raw_case)
    negative_reports = []
    need(registry["negative_count"] == 16 and len(registry["cases"]) == 16, "Sixteen complete negative registrations")
    for number, (spec, kept) in enumerate(zip(registry["cases"], index["negatives"]), 1):
        runtime.clock.work()
        need(spec["id"] == "N" + str(number).zfill(2), "Exact negative order")
        filename = spec["id"] + ".json"
        need(E.same(kept, {"id": spec["id"], "file": filename, "pin": snapshot[filename]["pin"]}),
             "Negative original complete pin")
        record = E.parse(content[filename], 3 << 20)
        E.fields(record, ("schema", "registration", "base_file", "base_pin", "mutated"), spec["id"])
        base_file, base, case, raw_case = bases[spec["case_id"]]
        need(record["schema"] == "ndu.gplus.finite-control.negative.v1" and
             E.same(record["registration"], spec) and record["base_file"] == base_file and
             E.same(record["base_pin"], snapshot[base_file]["pin"]), "Exact registered positive base")
        expected = rebuild_mutation(base, spec["operation"])
        need(E.same(record["mutated"], expected), "Complete base-to-mutation relation, no hidden additional edits")
        try:
            verify_case(record["mutated"], case, raw_case, tolerance)
        except E.Rejected as error:
            need(error.code == spec["expected_code"], "Negative fails its specific original predicate")
            negative_reports.append({"id": spec["id"], "rejected": True,
                                     "code": error.code, "path": error.path, "non_no_op": True})
        else:
            raise ValueError("Registered negative unexpectedly accepted")
    actual_summary = parsed(content["RESULT.json"])
    expected_summary = {"schema": "ndu.gplus.finite-control.producer-result.v1", "passed": True,
        "meaning": "Complete producer output; independent saved verification still required",
        "cases": index["cases"], "negative_count": 16, "negative_status": "CREATED_NOT_VERIFIED",
        "complete_policy_count": 81, "actual_admission": None, "gradients_or_564_graph_claimed": False}
    need(E.same(actual_summary, expected_summary), "Complete original producer summary")
    after_names, after_dirs = complete_files(root)
    need(after_names == set(snapshot) and after_dirs == original_dirs, "Complete original namespace unchanged")
    for name in sorted(after_names):
        runtime.clock.work()
        raw, state = read_file(root / name)
        need(snapshot[name] == {"pin": pin(raw), "token": state}, "All original bytes/identity stable through verification")
    runtime.emit("PRODUCER_READBACK.json", encoded({"files": snapshot, "directories": original_dirs,
                                                 "complete_second_read": True}))
    return {"schema": "ndu.gplus.finite-control.saved-result.v1", "passed": True,
            "cases": reports, "negatives": negative_reports,
            "complete_case_count": 8, "complete_policy_count": 81,
            "root_constructions": 0, "producer_imports": 0,
            "source_input_sha256": INPUT_SHA256, "actual_admission": None,
            "scope": "Saved finite table control only; no 564 graph, shared actor or gradient claim"}


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "source-sha", "review", "review-sha", "producer"):
        parser.add_argument("--" + name, required=True)
    return dispatch("reader", parser.parse_args(), body)


if __name__ == "__main__":
    raise SystemExit(main())
