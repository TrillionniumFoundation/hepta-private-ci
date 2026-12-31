"""Complete retained local origin; streaming bytes, no producer or solver imports."""
import os
from pathlib import Path
import asr_exact as E
from q4_local_origin import KEY, verify_capture, verify_external
from q4_bounded_runtime import encoded, parsed, pin, read_file, need, token
from q4_read_suite import math_filenames
INPUT_SHA256 = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"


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
        need(len(names) <= 256 and len(dirs) <= 4, "Bounded complete retained namespace")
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
        need(total <= (512 << 20), "Retained producer total cap")
        snapshot[name] = {"pin": pin(raw), "token": state}
        if name in {"RECEIPT.json", "OUTPUT_MANIFEST.json", "PROCESS.json", "RESULT.json",
                    "REQUEST.json", "ROOT_REVIEW.original.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
                    "LOCAL_BEFORE.original.json", "LOCAL_AFTER.original.json"}:
            content[name] = raw
    need({"RECEIPT.json", "OUTPUT_MANIFEST.json", "PROCESS.json"} <= set(content), "Complete successful close")
    for file, field in (("RECEIPT.json", "receipt"), ("OUTPUT_MANIFEST.json", "output_manifest"),
                        ("PROCESS.json", "process")):
        need(E.same(snapshot[file]["pin"], obs[field]), "Observed final artifact exact bytes and pin types")
    receipt, manifest, process = (parsed(content[x]) for x in
                                 ("RECEIPT.json", "OUTPUT_MANIFEST.json", "PROCESS.json"))
    expected_receipt = {"schema": "ndu.q4.local-receipt.v1", "mode": "producer",
                        "passed": True, "source_manifest_sha256": runtime.source_sha,
                        "output_manifest": snapshot["OUTPUT_MANIFEST.json"]["pin"],
                        "process": snapshot["PROCESS.json"]["pin"], "result": snapshot["RESULT.json"]["pin"],
                        "external_exit_and_full_logs_required": True}
    need(E.same(receipt, expected_receipt) and
         set(manifest) == {"schema", "files", "total_bytes"} and
         manifest["schema"] == "ndu.q4.local-outputs.v1", "Complete close ABI")
    source_names = set(runtime.before)
    metadata = {"REQUEST.json", "ROOT_REVIEW.original.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
                "FIXED_INPUTS.original.json", "MUTATIONS.original.json", "MATH_INDEX.json", "NEGATIVE_INDEX.json", "RESULT.json", "PROCESS.json",
                "LOCAL_BEFORE.original.json", "LOCAL_AFTER.original.json"}
    math_names = set(math_filenames()) | {
        "N" + str(i).zfill(2) + ".json" for i in range(1, 17)}
    payload_names = metadata | math_names | {"source_originals/" + name for name in source_names}
    need(initial_names == payload_names | {"OUTPUT_MANIFEST.json", "RECEIPT.json"} and
         set(manifest["files"]) == payload_names, "Exact producer inventory, no omitted/extra failure prefix")
    for name in payload_names:
        need(E.same(manifest["files"][name], snapshot[name]["pin"]), "Full typed member pin")
    need(type(manifest["total_bytes"]) is int and
         manifest["total_bytes"] == sum(snapshot[n]["pin"]["bytes"] for n in payload_names),
         "Complete original byte sum")
    need(set(process) == {"schema", "mode", "status", "source_manifest_sha256", "elapsed_ns",
                          "preservation_errors", "new_parent_actual_inherited",
                          "local_identity", "local_before", "local_after"} and
         process["schema"] == "ndu.q4.local-process.v1" and process["mode"] == "producer" and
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
    need(E.same(before, after) and type(before) is dict and set(before) == source_names,
         "Complete strictly typed stable producer source snapshots")
    for name, row in before.items():
        need(type(row) is dict and set(row) == {"pin", "token"} and
             E.same(row["pin"], snapshot["source_originals/" + name]["pin"]) and
             E.same(row["pin"], runtime.before[name]["pin"]) and
             type(row["token"]) is list and len(row["token"]) == 6 and
             all(type(x) is int and x >= 0 for x in row["token"]) and
             row["token"][2] == row["pin"]["bytes"] and row["token"][5] == 1,
             "Every retained source body/snapshot/current admitted source")
    request = parsed(content["REQUEST.json"])
    need(set(request) == {"schema", "mode", "operation_key", "output", "source",
                         "source_manifest_sha256", "root_review", "root_review_sha256", "producer",
                         "local_identity", "local_before", "argv", "cwd", "interpreter"} and
         request["schema"] == "ndu.q4.local-request.v1" and request["mode"] == "producer" and
         request["operation_key"] == obs["operation_key"] and request["producer"] is None and
         request["source_manifest_sha256"] == runtime.source_sha and
         request["root_review_sha256"] == snapshot["ROOT_REVIEW.original.json"]["pin"]["sha256"],
         "Complete producer request and retained root review")
    need(E.same(request["local_before"], snapshot["LOCAL_BEFORE.original.json"]["pin"]),
         "REQUEST binds original process capture")
    approval = parsed(content["ROOT_REVIEW.original.json"])
    need(set(approval) == {"schema", "mode", "approved", "source_manifest_sha256", "input_sha256",
                           "producer_observation"} and approval["approved"] is True and
         approval["schema"] == "ndu.q4.local-root-review.v1" and approval["mode"] == "producer" and
         approval["source_manifest_sha256"] == runtime.source_sha and approval["input_sha256"] == INPUT_SHA256 and
         approval["producer_observation"] is None, "Original producer source/input approval")
    logs = {}
    for role in ("stdout", "stderr"):
        evidence = obs[role]
        need(type(evidence) is dict and set(evidence) == {"path", "pin"}, "Complete observed process log locator")
        raw, _ = read_file(evidence["path"], 1 << 20)
        need(E.same(pin(raw), evidence["pin"]), "Complete raw log bytes and strict pin types")
        runtime.emit("PRODUCER_" + role.upper() + ".original.txt", raw)
        logs[role] = raw
        if role == "stdout":
            need(E.same(parsed(raw), receipt),
                 "Compact actual stdout receipt equals retained receipt with exact JSON types")
        else:
            need(raw == b"", "Complete empty stderr")
    external_join = verify_external(obs, request, local_before, local_after,
                                    logs["stdout"], logs["stderr"], read_file, runtime.emit)
    runtime.emit("LOCAL_EXTERNAL_JOIN.json", encoded(external_join))
    return root, snapshot, content, initial_dirs

