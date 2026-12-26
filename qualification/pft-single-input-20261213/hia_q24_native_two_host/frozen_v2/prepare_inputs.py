"""Prepare frozen inputs from saved receipts. No native load or Python MAC."""
from pathlib import Path
import argparse
import ast
import gzip
import hashlib
import io
import struct
import tarfile
from bindings import (ASSIGNMENTS, BOUND, FILES, NAMES, NATIVE_SHA, PRIOR_REQUEST,
                      REQUEST, SOURCE_COMMIT, canonical, context, ivec, new_bytes,
                      new_json, require, sha, slice_binding, strict_json, unseal)

COMMON = ["bindings.py", "native_bridge.py", "collector.py", "run_phase.py", "plan.json", "native.so"]


def bytes_hash(values, left, right):
    return sha(bytes([left])*16 + struct.pack("<" + "q"*len(values), *values)
               + bytes([right])*16)


def file_spec(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_sha1": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def package(root, names, target):
    memory = io.BytesIO()
    with tarfile.open(fileobj=memory, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name in sorted(names):
            raw = (root/name).read_bytes()
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            info.mode = 0o600
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            archive.addfile(info, io.BytesIO(raw))
    raw = gzip.compress(memory.getvalue(), compresslevel=9, mtime=0)
    new_bytes(target, raw)
    return {"file": str(target), **file_spec(raw), "entries": len(names)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    for path in root.glob("*.py"):
        ast.parse(path.read_text(), filename=path.name)
    require(sha((root/"native.so").read_bytes()) == NATIVE_SHA, "PRIOR_ELF_IDENTITY")
    old_source_sha = sha((root/"prior/qualify.py").read_bytes())
    old = {}
    for side, (host, begin, end) in ASSIGNMENTS.items():
        old[side] = unseal(strict_json((root/"prior"/("receipt_"+side+".json")).read_bytes()))
        b = old[side]
        require(b["work_request_id"] == PRIOR_REQUEST and b["source_commit"] == SOURCE_COMMIT,
                "PRIOR_CONTEXT")
        require(b["side"] == side and b["configured_host"] == host
                and b["columns"] == [begin, end], "PRIOR_ASSIGNMENT")
        require(b["worker_source_sha256"] == old_source_sha and len(b["cases"]) == 20,
                "PRIOR_SOURCE_OR_COUNT")
    archived = strict_json((root/"prior/archived_cases.json").read_bytes())
    indexed = {(r["fixture"],r["case_index"],r["row"]):r for r in archived}
    require(len(archived) == len(indexed) == 300, "PRIOR_ARCHIVE_COUNT")
    old_aggregate = strict_json((root/"prior/aggregate.json").read_bytes())
    require(old_aggregate["work_request_id"] == PRIOR_REQUEST, "PRIOR_AGGREGATE_REQUEST")
    inputs = {s: {"schema":"pft-native-partial-input-v1","work_request_id":REQUEST,
                  "side":s,"configured_host":h,"columns":[b,e],"heads":[]}
              for s,(h,b,e) in ASSIGNMENTS.items()}
    coordinator = {"schema":"pft-native-coordinator-input-v1","work_request_id":REQUEST,
                   "source_commit":SOURCE_COMMIT,"saved_raw_sources":{},"cases":[]}
    position = 0
    for name in NAMES:
        raw = (root/"fixtures"/(name+".json")).read_bytes()
        require(sha(raw) == FILES[name], "FIXTURE_IDENTITY")
        data = strict_json(raw)
        n, rows = data["cols"], data["actions"]+2
        require(n == 512 and len(data["cases"]) == 4
                and len(data["weights"]) == rows*(n+1), "FIXTURE_SHAPE")
        require(all(type(v) is int and abs(v) <= BOUND for v in data["weights"]),
                "FIXTURE_WEIGHT_DOMAIN")
        require(sha(b"".join(struct.pack(">q",v) for v in data["weights"])) == data["sha"],
                "FIXTURE_PARAMETER_PAYLOAD")
        bias = data["weights"][rows*n:]
        heads = {s: {"name":name,
                     "weights":[data["weights"][r*n+b:r*n+e] for r in range(rows)],"cases":[]}
                 for s,(_,b,e) in ASSIGNMENTS.items()}
        for ci, case in enumerate(data["cases"]):
            x = case["features"]
            require(len(x) == 512 and all(type(v) is int and abs(v) <= BOUND for v in x),
                    "FIXTURE_FEATURES")
            ctx = context(name,data,ci)
            scores = [str(v) for v in case["expected"]]+["0","0"]
            require(len(scores) == rows, "FIXTURE_SCORE_COUNT")
            expected = {"context":ctx,"bias":bias.copy(),"slices":{},"expected_raw":{},
                        "expected_scores":scores,"buffer_sha256":{}}
            for side,(_,begin,end) in ASSIGNMENTS.items():
                xs, ws = x[begin:end], heads[side]["weights"]
                binding = slice_binding(ws,xs,begin,end)
                original = old[side]["cases"][position]
                require(original["context"] == context(name,data,ci,PRIOR_REQUEST),
                        "PRIOR_NATIVE_CONTEXT")
                require(original["slice"] == binding and len(original["raw_sums"]) == rows,
                        "PRIOR_SLICE_OR_COUNT")
                heads[side]["cases"].append({"case_index":ci,"features":xs,
                                             "context":ctx,"slice":binding})
                expected["slices"][side] = binding
                expected["expected_raw"][side] = original["raw_sums"]
                expected["buffer_sha256"][side] = {
                    "x":bytes_hash(xs,0x51,0x52),
                    "w":[bytes_hash(w,0x61,0x62) for w in ws]}
            for row in range(rows):
                saved = indexed[(name,ci,row)]
                require(saved["raw_partials"] == [expected["expected_raw"]["left"][row],
                        expected["expected_raw"]["right"][row]], "PRIOR_RAW_CROSSCHECK")
                require(saved["bias"] == bias[row] and str(saved["score"]) == scores[row],
                        "PRIOR_SCORE_CROSSCHECK")
            prior = old_aggregate["arithmetic"]["records"][position]
            require(prior["fixture"] == name and prior["case_index"] == ci
                    and [str(v) for v in prior["scores"]] == scores,
                    "PRIOR_AGGREGATE_CROSSCHECK")
            coordinator["cases"].append(expected)
            position += 1
        for side in ASSIGNMENTS:
            inputs[side]["heads"].append(heads[side])
    require(position == 20, "PREPARED_CASE_COUNT")
    from worker import validate_input
    for side, data in inputs.items():
        validate_input(data,side)
        new_json(root/("input_"+side+".json"),data)
        coordinator["saved_raw_sources"][side] = {
            "receipt_file_sha256":sha((root/"prior"/("receipt_"+side+".json")).read_bytes()),
            "receipt_body_sha256":sha(canonical(old[side]))}
    new_json(root/"coordinator.json",coordinator)
    preflight = strict_json((root/"preflight_records.json").read_bytes())
    hosts = {}
    for host in ("rog","ai395"):
        record = preflight[host]["runtime"]
        actual = strict_json(record["stdout"])
        require(record["status"]["state"] == "succeeded" and record["status"]["exit_code"] == 0,
                "PREFLIGHT_TERMINAL")
        require(actual["candidate_loaded"] is False and actual["native_calls"] == 0,
                "PREFLIGHT_SCOPE")
        probe = actual["storage_probes"][0]
        require(probe["base"] == "/run/user/1000" and probe["readback_equal"] is True
                and probe["written_bytes"] == 4096 and probe["noexec"] is False,
                "PREFLIGHT_STORAGE")
        hosts[host] = {
            "system":actual["system"],"machine_arch":actual["machine"],
            "byteorder":actual["byteorder"],"machine_id_sha256":actual["machine_id_sha256"],
            "hostname_sha256":actual["hostname_sha256"],
            "python_executable_sha256":actual["python_executable_sha256"],
            "python_version":actual["python_version"],"libc":actual["libc"],
            "pointer_bits":actual["pointer_bits"],"size_t_bits":actual["size_t_bits"],
            "runtime_base":probe["base"],"storage_preflight_job_id":record["job_id"]}
        require(hosts[host]["system"] == "Linux" and hosts[host]["machine_arch"] == "x86_64"
                and hosts[host]["byteorder"] == "little"
                and hosts[host]["pointer_bits"] == hosts[host]["size_t_bits"] == 64,
                "PREFLIGHT_PLATFORM")
    require(hosts["rog"]["machine_id_sha256"] != hosts["ai395"]["machine_id_sha256"],
            "PREFLIGHT_DISTINCT_IDENTITIES")
    plan = {
        "schema":"pft-hia-native-twohost-plan-v1","work_request_id":REQUEST,
        "source_commit":SOURCE_COMMIT,
        "prior_native_source_commit":"728d7600971bf1f726c33960dbe7e243834218d9",
        "prior_native_result_commit":"31d84c564d700a3fdf2957966e4b345c6a2b314e",
        "prior_native_freeze_sha256":"222ed8310b7c122be6ff79391c143750c6d6179e59a2d27e649a01f2ea3a54f8",
        "native_sha256":NATIVE_SHA,"native_bytes":(root/"native.so").stat().st_size,
        "native_dependencies":{"elf_class":64,"machine":"x86_64",
                               "needed":["libc.so.6"],"version":"GLIBC_2.2.5"},
        "hosts":hosts,"assignments":{s:{"host":h,"columns":[b,e]}
                                   for s,(h,b,e) in ASSIGNMENTS.items()},
        "aggregation_host":"rog","cases":20,"rows_per_side":300,
        "expected_worker_native_calls":600,"expected_finalize_native_calls":300,
        "expected_total_native_calls":900,"expected_scalar_products":153600,
        "action_scores":260,"auxiliary_scores":40,"logical_negative_controls_expected":13,
        "child_timeout_seconds":60,
        "operator_idempotency_key_template":
            "pft-hia-native-twohost-{freeze_first12}-{phase}-20261214-91d79-v1",
        "deployment_directory_template":
            "/run/user/1000/pft-hia-native-twohost-{freeze_first12}-91d79-{phase}",
        "native_compilation_in_this_experiment":False,"new_model_forward":False,
        "independent_operators":False,"oracle_access_isolation_claim":False,
        "production_owner_mutation":False,"complete_training_claim":False,
        "speedup_acceptance_threshold":None}
    new_json(root/"plan.json",plan)
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            require(not path.is_symlink(),"PREPARATION_SYMLINK")
            name = path.relative_to(root).as_posix()
            require(name != "freeze.json","FREEZE_ALREADY_EXISTS")
            files[name] = file_spec(path.read_bytes())
    phase_files = {side:COMMON+["worker.py","input_"+side+".json"] for side in ASSIGNMENTS}
    phase_files["aggregate"] = COMMON+["aggregate.py","coordinator.json"]
    freeze = {"schema":"pft-hia-native-twohost-freeze-v1","work_request_id":REQUEST,
              "files":files,"phase_files":phase_files,"scientific_execution_started":False,
              "fixture_preparation_uses_saved_raw_oracles":True,
              "new_python_mac_calculations":0,"native_calls_during_preparation":0}
    new_json(root/"freeze.json",freeze)
    digest = sha((root/"freeze.json").read_bytes())
    packages = {phase:package(root,names+["freeze.json"],
                root.parent/("twohost_"+digest[:12]+"_"+phase+".tar.gz"))
                for phase,names in phase_files.items()}
    full = package(root,list(files)+["freeze.json"],
                   root.parent/("twohost_"+digest[:12]+"_full_source.tar.gz"))
    descriptor = {
        "schema":"pft-native-twohost-preparation-output-v1","root":str(root),
        "freeze_sha256":digest,"frozen_files":len(files),"files_including_freeze":len(files)+1,
        "native_calls":0,"package_descriptors":packages,"full_source_package":full,
        "files":{**files,"freeze.json":file_spec((root/"freeze.json").read_bytes())}}
    target = root.parent/("twohost_"+digest[:12]+"_descriptor.json")
    new_json(target,descriptor)
    print(canonical({"phase":"prepared_only","descriptor":str(target),
                     "freeze_sha256":digest,"files":len(files)+1,
                     "native_calls":0,"new_python_mac_calculations":0,
                     "packages":packages}).decode(),flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
