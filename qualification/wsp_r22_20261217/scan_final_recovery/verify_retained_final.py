#!/usr/bin/env python3
"""Verify retained SCAN evidence using only stdlib reads. Never import a reader/model."""
from __future__ import annotations
import argparse
import ast
import difflib
import hashlib
import json
import math
from pathlib import Path
import re


def require(value, message):
    if not value:
        raise ValueError(message)


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def verify(root):
    checks = []
    def passed(name, value=True):
        require(value, name)
        checks.append(name)
    def raw(path):
        return (root / path).read_bytes()
    def doc(path):
        return strict_json(raw(path))
    def pin(path):
        b = raw(path)
        return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    def ast_dump(value):
        return ast.dump(value, include_attributes=False)

    expected = {
        "recovered/shared/F_started.json": "fa9e21029ba6dcd7efc9b1d4f6a129c3652ec060145182311d6770f431f8fd32",
        "recovered/execution_v1/EXECUTION_BINDING.json": "f23ce5a919302176531562fc1688ce5114eb761da9c817917e09cd9ee771e611",
        "recovered/source_v2/SOURCE_SEAL.json": "7402d0927961f686df7fd6edd18f22b5b7b94b43523a01e8196c5594f305ec0f",
        "recovered/source_v2/selection_64.json": "0428edde92b08778a655dc505c83fea8c1e412ec6a8235af779f84c5aa2997b5",
        "recovered/source_v2/read_final_original.py": "03712fa73fc7ddf3c344a26845f4ffd289335d06055ca1ab6036c79571f87dab",
        "recovered/source_v2/read_final_words.py": "2a7136eeed99374549d30ee5839fa5c2d80461a66af1af7f03ab178e571763a4",
        "recovered/attempt_v1/evidence/F_RESULT.json": "3f504e166aa5c749e1505c9e1b11b33479caa66a59e78c4af0e21760351d8aec",
        "recovered/attempt_v1/evidence/COMPLETE.json": "a3fe535e157468dbdecd7511b6f1d62dafb62f73ad61bf33e3cec6ac45ba25c5",
        "recovered/attempt_v1/OWNER_RECEIPT.json": "2f78ef84dc721b5f4c344c0e201071646fdeab915e47b9cfb4d32602d409cf99",
        "recovered/original_H_job/request.json": "f1992eac355059bb943a4bbe5598311219421a7e063ea7f7d2b0e0f88bf361a6",
        "recovered/original_H_job/stdout.log": "bab2ef7970a324abe2cd5bc3b97a54b6f254f54ef0319467c15f102aa3387874",
    }
    for path, sha in expected.items():
        passed("fixed SHA: " + path, pin(path)["sha256"] == sha)
    retrieved = doc("RETRIEVAL_MANIFEST.json")
    for entry in retrieved["entries"]:
        path = Path(entry["path"])
        require(not path.is_absolute() and ".." not in path.parts, "retrieval path escape")
        require(pin(path) == {k:entry[k] for k in ("bytes", "sha256")}, "retrieved bytes changed: " + str(path))
    passed("all recovered file bytes match recorded native/Git identities")
    passed("retrieval manifest declares zero scientific executions",
           retrieved["model_forward_calls_in_recovery"] == 0 and retrieved["scientific_evaluations_in_recovery"] == 0)

    pref = "recovered/"
    selection_path = pref + "source_v2/selection_64.json"
    s = doc(selection_path)
    c = doc(pref + "source_v2/CONTRACT.json")
    b = doc(pref + "execution_v1/EXECUTION_BINDING.json")
    seal_path = pref + "source_v2/SOURCE_SEAL.json"
    seal = doc(seal_path)
    complete = doc(pref + "attempt_v1/evidence/COMPLETE.json")
    owner_path = pref + "attempt_v1/OWNER_RECEIPT.json"
    owner = doc(owner_path)
    identity = doc(pref + "attempt_v1/evidence/MODEL_IDENTITIES.json")
    gate = doc(pref + "shared/F_started.json")
    baseline = doc("frozen/final64/input_manifest.json")
    passed("original eight archive descriptors retained exactly", c["archives"] == baseline["shards"])
    passed("selection is the original C-only 64-cell freeze",
           s["frozen"] is True and s["F_evaluated"] is False and s["candidates"] == 64 and
           pin(selection_path)["sha256"] == baseline["selection_sha256"])
    passed("selection commit retained", c["selection"]["commit"] == baseline["selection_commit"])
    passed("upstream/base/direct/program identities retained",
           c["source_commit"] == s["source_commit"] == baseline["official_source_commit"] and
           c["base_sha256"] == s["base"] == baseline["base_params_sha256"] and
           c["child_sha256"] == s["direct"] == baseline["direct_params_sha256"] and
           c["program_sha256"] == baseline["program_sha256"])
    for row in c["archives"]:
        item = next(v for v in b["input_files"] if v["role"] == "archive/" + str(row["shard"]))
        require(item["sha256"] == row["archive_sha256"] and item["bytes"] == row["bytes"], "archive binding")
        require(s["sources"][str(row["shard"])]["params_sha256"] == row["archive_sha256"], "C archive identity")
    for name, expected_pin in c["fixed_public_files"].items():
        item = next(v for v in b["input_files"] if v["role"] == "public/" + name)
        require({k:item[k] for k in ("bytes", "sha256")} == expected_pin, "public input binding")
    passed("all eight archives and nineteen public input identities bound")
    restored_sealed = []
    omitted_sealed = []
    for row in seal["files"]:
        path = pref + "source_v2/" + row["path"]
        if (root / path).is_file():
            require(pin(path) == {k:row[k] for k in ("bytes", "sha256")}, "source seal mismatch")
            restored_sealed.append(row["path"])
        else:
            omitted_sealed.append(row["path"])
    passed("all retrieved source files match the sealed source table")
    passed("source seal and binding agree", b["source_seal"] == complete["source_seal"] == pin(seal_path))
    for field, path in (
        ("plan", pref + "input_recovery_prepared_v1/PLAN.json"),
        ("admission", pref + "admission_v1/ADMISSION.json"),
        ("root_review", pref + "ROOT_REVIEW.actual.json"),
    ):
        passed(field + " byte chain", b[field] == pin(path))
    ad = doc(pref + "admission_v1/ADMISSION.json")
    for field in ("input_files", "numeric_profile", "old_gate_state", "upstream"):
        require(ad[field] == b[field], "admission differs: " + field)
    plan = doc(pref + "input_recovery_prepared_v1/PLAN.json")
    passed("management proof byte chain",
           plan["management_proof_sha256"] == pin(pref + "MANAGEMENT_PROOF.actual.json")["sha256"])
    passed("actual runtime profile recorded separately from historical replay",
           b["numeric_profile"]["new_profile_not_historical_replay_profile"] is True)

    original = raw(pref + "source_v2/read_final_original.py").decode()
    effective = raw(pref + "source_v2/read_final_words.py").decode()
    diff = "".join(difflib.unified_diff(original.splitlines(True), effective.splitlines(True),
                                       fromfile="read_final_original.py", tofile="read_final_words.py"))
    passed("retained reader patch is the exact unified diff",
           diff.encode() == raw(pref + "source_v2/reader_materialization.patch"))
    ta, tb = ast.parse(original), ast.parse(effective)
    ma = {n.name:n for n in ta.body if isinstance(n, ast.FunctionDef)}
    mb = {n.name:n for n in tb.body if isinstance(n, ast.FunctionDef)}
    passed("sha and manifest AST unchanged",
           all(ast_dump(ma[k]) == ast_dump(mb[k]) for k in ("sha", "manifest")))
    def tail(function):
        for index, node in enumerate(function.body):
            if isinstance(node, ast.Assert) and "CHILD_SHA256" in ast_dump(node):
                return ast_dump(ast.Module(body=function.body[index:], type_ignores=[]))
        raise ValueError("canonical child assertion absent")
    passed("entire scoring suffix AST unchanged", tail(ma["evaluate"]) == tail(mb["evaluate"]))
    passed("module-level code except documented docstring unchanged",
           [ast_dump(n) for n in ta.body[1:] if not isinstance(n, ast.FunctionDef)] ==
           [ast_dump(n) for n in tb.body[1:] if not isinstance(n, ast.FunctionDef)])
    mat = identity["materialization"]
    passed("retained public child canonical and exactly 257 words",
           mat["base_canonical_sha256"] == s["base"] and mat["child_canonical_sha256"] == s["direct"] and
           mat["changed_words"] == mat["changed_values"] == mat["saved_word_writes"] == 257 and
           mat["program_replays"] == 0 and mat["original_delta_archive_recovered"] is False)

    result_path = pref + "attempt_v1/evidence/F_RESULT.json"
    f = doc(result_path)
    passed("raw reader stdout equals retained F result", raw(result_path) == raw(pref + "attempt_v1/evidence/F_READER.stdout"))
    expected_labels = {"original":s["base"], "direct":s["direct"]}
    for group, roles in s["groups"].items():
        for role, choice in roles.items():
            expected_labels[group + "/" + role] = choice["params_sha256"]
    passed("all ten frozen labels and eight unique identities",
           f["labels"] == expected_labels == identity["labels"] and len(f["labels"]) == 10 and
           f["unique_models"] == 8 and set(f["results"]) == set(expected_labels.values()) == set(identity["identities"]))
    passed("F result uses the original freeze and batch",
           f["F_evaluated"] is True and f["batch"] == 64 and f["selection_sha256"] == pin(selection_path)["sha256"])
    direct_counts = {}
    original_counts = {}
    for side, n in (("new", 2568), ("old", 1000)):
        direct_counts[side] = round(f["results"][s["direct"]]["metrics"][side]["em_child"] * n)
        original_counts[side] = round(f["results"][s["base"]]["metrics"][side]["em_child"] * n)
    for row in f["results"].values():
        for side, n in (("new", 2568), ("old", 1000)):
            t = row["metrics"][side]
            pair = t["paired_vs_direct"]
            require(t["n"] == n and set(pair) == {"both", "direct_only", "other_only", "neither"}, "partition/pair schema")
            require(all(type(x) is int and x >= 0 for x in pair.values()) and sum(pair.values()) == n, "paired counts")
            count = pair["both"] + pair["other_only"]
            require(pair["both"] + pair["direct_only"] == direct_counts[side], "direct paired total")
            require(math.isclose(t["em_child"], count/n, abs_tol=1e-15, rel_tol=0), "EM count")
            require(math.isclose(t["em_base"], original_counts[side]/n, abs_tol=1e-15, rel_tol=0), "base EM")
            require(count == original_counts[side] + t["fixed"] - t["broken"], "repair/forget counts")
            require(math.isclose(t["delta"], t["em_child"] - t["em_base"], abs_tol=1e-15, rel_tol=0), "EM delta")
            require(re.fullmatch("[0-9a-f]{64}", row["prediction_sha256"][side]) is not None, "prediction digest")
    passed("all predetermined paired counts, EM, repairs and old-task regressions reconcile")

    passed("shared marker binds this execution and the original formal key",
           gate["execution_binding"] == pin(pref + "execution_v1/EXECUTION_BINDING.json") and
           gate["selection_sha256"] == pin(selection_path)["sha256"] and
           gate["original_formal_key"] == baseline["evaluation_idempotency_key"] and
           gate["amendment_key"] == c["new_key"])
    passed("scientific COMPLETE binds raw result and shared gate",
           complete["F_result"] == pin(result_path) and
           complete["execution_binding"] == gate["execution_binding"] and
           complete["shared_F_gate"]["sha256"] == pin(pref + "shared/F_started.json")["sha256"] and
           complete["status"] == "COMPLETE_FROZEN_PUBLIC_FINAL64_READOUT")
    passed("owner accepted timely exit with no forced cleanup",
           owner["accepted"] is True and owner["child_returncode"] == 0 and owner["child_reaped"] is True and
           owner["timely_return"] is True and owner["cleanup"]["all_children_reaped"] is True and
           owner["cleanup"]["signals"] == [] and owner["cleanup"]["errors"] == [])
    passed("owner/worker exact byte linkage",
           owner["complete"] == pin(pref + "attempt_v1/evidence/COMPLETE.json") and
           owner["F_result"] == pin(result_path) and
           owner["worker_stdout"] == pin(pref + "attempt_v1/worker.stdout") and
           owner["worker_stderr"] == pin(pref + "attempt_v1/worker.stderr") and
           owner["child_pid"] == gate["worker_pid"])
    h = doc(pref + "execution_v1/H_REQUEST.json")
    q = doc(pref + "original_H_job/request.json")
    for key in ("args", "executable", "cwd", "env", "cpu_quota_percent", "memory_max_bytes", "nice", "timeout_seconds"):
        require(h[key] == q[key], "original H request differs: " + key)
    passed("original H request matches retained execution request", h["idempotency_key"] == c["new_key"] and h["host"] == "rog")
    status_receipt = doc("evidence/original_F_status.json")
    status = strict_json(next(v["text"] for v in status_receipt["content"] if v["type"] == "text"))
    exit_record = doc(pref + "original_H_job/exit.json")
    require(all(status[k] == v for k, v in exit_record.items()), "native status/exit bytes disagree")
    passed("authoritative original H terminal success",
           status["job_id"] == q["job_id"] == "1a27e9673ac-10ced-20f68" and
           status["state"] == "succeeded" and status["exit_code"] == 0 and status["timed_out"] is False and
           status["terminal_publication_confirmed"] is True and status["output_complete"] is True and
           status["output_durable"] is True and status["launch_nonce"] == q["launch_nonce"])
    stdout = doc(pref + "original_H_job/stdout.log")
    passed("original H 199-byte stdout binds successful owner receipt",
           stdout["owner_receipt"] == pin(owner_path) and stdout["accepted"] is True and stdout["child_reaped"] is True and
           pin(pref + "original_H_job/stdout.log")["bytes"] == status["log_bytes"]["stdout"]["stored"] == 199 and
           pin(pref + "original_H_job/stderr.log")["bytes"] == status["log_bytes"]["stderr"]["stored"] == 0)
    passed("H owner and scientific worker PID linkage",
           doc(pref + "original_H_job/child.json")["pid"] == owner["pid"] and
           owner["child_identity"]["ppid"] == owner["pid"])

    cube = doc("frozen/selection_logic/scan_validation_cube.json")
    passed("C populations remain distinct from F",
           cube["arms"]["000"]["metrics"]["new"]["n"] == 2569 and
           cube["arms"]["000"]["metrics"]["old"]["n"] == 1000 and
           cube["arms"]["000"]["metrics"]["old"]["em_base"] == .997)
    table = []
    for label, model in expected_labels.items():
        item = f["results"][model]["metrics"]
        if label in ("original", "direct"):
            arm = cube["arms"]["000" if label == "original" else "111"]
            choice = {"key":label, "changed":arm["changed"]}
            C_new = round(arm["metrics"]["new"]["em_child"]*2569)
            C_old = round(arm["metrics"]["old"]["em_child"]*1000)
        else:
            group, role = label.rsplit("/", 1)
            choice = s["groups"][group][role]
            C_new, C_old = (0,997) if choice["key"] == "original" else (choice["new"], choice["old"])
        table.append({"label":label, "params_sha256":model, "frozen_choice":choice["key"],
                      "changed_parameters":choice.get("changed",0), "C_new_correct":C_new, "C_new_n":2569,
                      "C_old_correct":C_old, "C_old_n":1000,
                      "F_new_correct":round(item["new"]["em_child"]*2568), "F_new_n":2568,
                      "F_old_correct":round(item["old"]["em_child"]*1000), "F_old_n":1000,
                      "F_old_broken":item["old"]["broken"],
                      "paired_new_vs_direct":item["new"]["paired_vs_direct"],
                      "paired_old_vs_direct":item["old"]["paired_vs_direct"]})
    return {"schema":"hepta.scan.final64.retained_verification.v1", "verified":True,
            "scope":"Retained byte/identity/arithmetic audit; no model import, prediction or evaluator execution",
            "model_forward_calls_in_this_verifier":0, "new_F_evaluations":0,
            "original_F_job_id":q["job_id"], "original_request_digest":q["request_digest"],
            "original_idempotency_key":h["idempotency_key"], "F_result":pin(result_path),
            "checks":checks, "restored_sealed_source_files":restored_sealed,
            "sealed_source_files_not_materialized_in_this_bundle":omitted_sealed,
            "C_rule":{"old_EM_floor":.992, "old_EM_drop_allowance":.005,
                      "priority":["max C new EM","max C old EM","min steps","min learning rate"],
                      "original_fallback_included":True, "fixed_lr":.001,"fixed_steps":300},
            "costs":{"reader_wall_seconds":complete["reader_wall_seconds"],
                     "worker_CPU_seconds":complete["worker_CPU_seconds"],
                     "owner_elapsed_seconds":owner["owner_elapsed_seconds"],
                     "maxrss_KiB":complete["maxrss_KiB"], "configured_threads":2,
                     "runtime_threadpool_count_independently_queried":False,
                     "author_LLM_discovery_cost_included":False,
                     "gradient_training_total_cost_recomputed_here":False},
            "table":table, "fresh_independent_holdout":False,
            "F_rematerialization":"retained exact 257 final F32 words; missing delta archive not recovered"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    result = verify(args.root)
    raw = (json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(raw)
        print(json.dumps({"verified":True,"checks":len(result["checks"]),
                          "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}))
    else:
        print(raw.decode(),end="")


if __name__ == "__main__":
    main()
