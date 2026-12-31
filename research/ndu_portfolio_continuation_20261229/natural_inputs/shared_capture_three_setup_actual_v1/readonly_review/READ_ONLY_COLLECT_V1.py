import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

def encode(v):
    return (json.dumps(v, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def identity(path):
    p = Path(path)
    a = p.lstat()
    if not stat.S_ISREG(a.st_mode) or p.is_symlink():
        raise ValueError("regular original required: " + str(p))
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    z = p.lstat()
    if (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) != (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns):
        raise ValueError("original changed: " + str(p))
    return {"bytes": a.st_size, "sha256": h.hexdigest()}

def files(root):
    result = {}
    for current, dirs, names in os.walk(root, followlinks=False):
        for n in dirs:
            if (Path(current) / n).is_symlink():
                raise ValueError("symlink directory")
        for n in names:
            path = Path(current) / n
            result[path.relative_to(root).as_posix()] = identity(path)
    return result

def write(path, value, raw=False):
    data = value if raw else encode(value)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)
    return identity(path)

def shape(value, depth=0):
    if isinstance(value, dict):
        if depth >= 3:
            return {"object_keys": list(value)}
        return {k: shape(v, depth + 1) for k, v in value.items()}
    if isinstance(value, list):
        if len(value) <= 12 and depth < 3:
            return [shape(v, depth + 1) for v in value]
        return {"array_length": len(value), "first_item_keys": list(value[0]) if value and isinstance(value[0], dict) else None}
    return value

def main(cfg):
    began = time.monotonic()
    os.umask(0o077)
    actual, bundle, output = (Path(cfg[k]) for k in ("actual", "bundle", "output"))
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / "READ_ONLY_COLLECT_V1.py", cfg["audit_source"].encode(), True)
    write(output / "COLLECTION_BINDINGS_V1.json", {k:v for k,v in cfg.items() if k not in ("audit_source","stdout","stderr")})
    checks = []
    def check(name, ok, detail=None):
        checks.append({"name": name, "passed": bool(ok), "detail": detail})
        if not ok:
            raise AssertionError(name)
    try:
        hs = cfg["authoritative_status"]
        check("authoritative_success", hs["state"] == "succeeded" and hs["exit_code"] == 0 and hs["output_complete"] is True)
        for label, row in cfg["pins"].items():
            check("pin:" + label, identity(row["path"]) == {"bytes":row["bytes"],"sha256":row["sha256"]})
        run = json.loads((actual / "RUN_RECEIPT.json").read_bytes())
        q = json.loads((actual / "results/QUALIFICATION.json").read_bytes())
        supervision = json.loads((actual / "SUPERVISION_RECEIPT.json").read_bytes())
        frozen = json.loads((bundle / "RUN_FREEZE_V1.json").read_bytes())
        check("ECHILD_before_any_artifact_read", supervision["complete_tree_quiescent"] is True and supervision["cleanup"]["complete"] is True)
        check("supervisor_success", supervision["passed"] is True and supervision["scientific_exit_code"] == 0 and supervision["error"] is None)
        check("transport_science_success", run["scientific_passed"] is True and run["scientific_exit_code"] == 0 and run["scientific_started"] is True)
        check("source_input_gate", run["bundle_unchanged"] is True and run["sources_and_inputs_unchanged"] is True)
        check("qualification_success", q["passed"] is True and q["execution_complete"] is True)
        for phase in ("resources_before","resources_after"):
            r = run[phase]
            check(phase + ":own_aggregate", r["memory_max"] == "2147483648" and r["own_pid_present"] is True)
            check(phase + ":one_cpu", r["cpu_quota_exact_one_cpu"] is True and len(r["affinity"]) == 1)
            check(phase + ":AS_and_parent_FSIZE", r["per_process_as"] == [17179869184]*2 and r["per_file_fsize"] == [33554432]*2)
        for row in frozen["bundle_files"]:
            pin = {k:row[k] for k in ("bytes","sha256")}
            name = row["relative_path"]
            check("bundle:" + name, identity(bundle / name) == pin)
            check("executed_copy:" + name, identity(actual / name) == pin)
        manifest = json.loads((actual / "RETENTION_MANIFEST.json").read_bytes())
        check("retention_quiescence", manifest["complete_tree_quiescent"] is True and manifest["deleted_originals"] == [])
        public_expected = {}
        for row in manifest["source_rows"]:
            name = row["relative_path"]
            pin = {k:row[k] for k in ("bytes","sha256")}
            check("retained_original:" + name, identity(actual / name) == pin)
            if row["classification"] == "public":
                public_expected[name] = pin
                check("public_copy:" + name, identity(actual / "public_review" / name) == pin)
        public_observed = files(actual / "public_review")
        check("exact_public_tree", public_observed == public_expected and set(manifest["public_copies"]) == set(public_expected))
        capacity = json.loads((actual / "INCLUSIVE_CAPACITY.json").read_bytes())
        roots = {"actual": actual, "bundle": bundle}
        snapshot_rows = {(r["root"],r["relative_path"]):r["bytes"] for r in capacity["files_excluding_this_record"]}
        snapshot_rows[("actual",capacity["own_relative_path"])] = capacity["own_bytes"]
        all_rows = {}
        all_pins = {}
        for label, root in roots.items():
            observed = files(root)
            all_pins[label] = observed
            all_rows.update({(label,n):p["bytes"] for n,p in observed.items()})
        check("complete_inclusive_snapshot", all_rows == snapshot_rows)
        check("inclusive_count_and_bytes", len(all_rows) == capacity["files_including_this_record"] and sum(all_rows.values()) == capacity["bytes_including_this_record"])
        check("inclusive_caps", capacity["passed"] is True and len(all_rows) <= 4096 and sum(all_rows.values()) <= 536870912 and max(all_rows.values()) <= 33554432)
        outer = {n:write(output / n, cfg[k].encode(), True) for n,k in (("OUTER_STDOUT.log","stdout"),("OUTER_STDERR.log","stderr"))}
        for label, key in (("OUTER_STDOUT.log","stdout"),("OUTER_STDERR.log","stderr")):
            check("outer_log_size:" + label, outer[label]["bytes"] == hs["log_bytes"][key]["stored"] and hs["log_truncated"][key] is False)
        h_public_pin = write(output / "H_STATUS_PUBLIC_V1.json", hs)
        receipt = {"schema":"hepta.copy-three-readonly-runtime-receipt.v1",
            "job_id":cfg["job_id"],"authoritative_status":hs,"original_run":cfg["pins"]["run_receipt"],
            "qualification":cfg["pins"]["qualification"],"supervision":cfg["pins"]["supervision"],
            "outer_streams":outer,"original_immutable_roots":{k:str(v) for k,v in roots.items()},
            "scientific_executions":1,"scientific_reruns_by_collector":0,
            "private_payload_values_deserialized":False,"candidate_modules_imported":False,
            "original_bytes_plus_scientific_outer_streams":sum(all_rows.values())+sum(p["bytes"] for p in outer.values()),
            "reader_output_is_separate_metadata_and_not_backwritten_to_finished_capacity":True,
            "h_status_public_projection":h_public_pin}
        receipt_pin = write(output / "ROG_RUN_RECEIPT.json", receipt)
        overview = {"schema":"hepta.copy-three-original-result-overview.v1","qualification":shape(q),
            "run_scalar_fields":{k:v for k,v in run.items() if not isinstance(v,(dict,list))},
            "phase_seconds":run["phase_seconds"],"resources_before":run["resources_before"],
            "resources_after":run["resources_after"],"supervision":supervision,
            "result_json_paths":[{"relative_path":n,**p} for n,p in public_expected.items() if n.startswith("results/") and n.endswith(".json")]}
        overview_pin = write(output / "ORIGINAL_RESULT_OVERVIEW_V1.json", overview)
        for label, row in cfg["pins"].items():
            check("final_pin:" + label, identity(row["path"]) == {"bytes":row["bytes"],"sha256":row["sha256"]})
        review = {"schema":"hepta.copy-three-readonly-artifact-review.v1","passed":True,"checks":checks,
            "qualification_keys":list(q),"originals":all_pins,"public_exact_count":len(public_expected),
            "retention_manifest":identity(actual / "RETENTION_MANIFEST.json"),"inclusive_capacity":identity(actual / "INCLUSIVE_CAPACITY.json"),
            "source_and_input_values_unchanged":True,"science_executions_during_readback":0,
            "private_payload_values_deserialized":False,"no_models_native_or_root_solves":True,
            "elapsed_seconds":time.monotonic()-began}
        review_pin = write(output / "ARTIFACT_REVIEW_V1.json", review)
        summary = {"schema":"hepta.copy-three-actual-summary.v1","passed":True,"job_id":cfg["job_id"],
            "authoritative_state":hs["state"],"exit_code":hs["exit_code"],"qualification":cfg["pins"]["qualification"],
            "run_receipt":cfg["pins"]["run_receipt"],"supervision":cfg["pins"]["supervision"],
            "checks":len(checks),"bundle_files":len(frozen["bundle_files"]),"public_copies":len(public_expected),
            "original_files":len(all_rows),"original_bytes":sum(all_rows.values()),"outer_streams":outer,
            "inclusive_original_plus_outer_bytes":receipt["original_bytes_plus_scientific_outer_streams"],
            "resources_before":run["resources_before"],"resources_after":run["resources_after"],
            "phase_seconds":run["phase_seconds"],"gates":q.get("gates"),"qualification_keys":list(q),
            "artifact_review":review_pin,"runtime_receipt":receipt_pin,"overview":overview_pin,
            "readback_science_calls":0,"private_payload_values_deserialized":False}
        summary_pin = write(output / "RESULT_SUMMARY_V1.json", summary)
        print(json.dumps({"passed":True,"output":str(output),"summary":summary_pin,"review":review_pin,
            "runtime_receipt":receipt_pin,"overview":overview_pin,"checks_in_review":len(review["checks"]),
            "checks_final":len(checks),"public_copies":len(public_expected),"original_files":len(all_rows),
            "inclusive_original_plus_outer_bytes":summary["inclusive_original_plus_outer_bytes"],"qualification_keys":list(q)},sort_keys=True))
    except BaseException as error:
        write(output / "READ_ONLY_FAILURE_V1.json", {"type":type(error).__name__,"message":str(error),"checks":checks,"scientific_reruns":0})
        raise

if __name__ == "__main__":
    main(json.load(sys.stdin))
