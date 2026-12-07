"""Qualify a Reset proof-to-artifact-to-reload-to-restore chain through MCP.

This is an isolated analytic fixture. The Agent orchestrator joins two
existing native components; no new production owner or guard is claimed.
"""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import time

from mcp_transport import Client, digest, encoded


RUNTIME_SHA = "a734f9a81bb2a3a3639f4a18b559c5231e0680423bd91dc06f72863abe8eaca8"
CHECKER_SHA = "3cfd6206506252d513530f6bd6c3822b121606212682bf63379bba08687887f6"
CERTIFICATE_SHA = "c1ceb52331b086d438691ebc7c02c70070424908a29819ae9b0fa5466c2b4a55"
CHECKER_SOURCE_SHA = "d6f25b3298f3871aaaa3bd2d83148d06e8a685a11f2e2ba574fda95fa9a52589"


def read_bound_file(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        assert (stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == os.getuid() and before.st_size <= maximum)
        data = bytearray()
        while len(data) <= maximum:
            chunk = os.read(fd, min(65536, maximum + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
        after = os.fstat(fd)
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid,
                           s.st_gid, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        assert stamp(before) == stamp(after) and len(data) == before.st_size
        return bytes(data)
    finally:
        os.close(fd)


def verify(checker, envelope, actual_word):
    request = copy.deepcopy(envelope)
    request["candidate_f32_le_hex"] = actual_word.hex()
    raw = encoded(request)
    start = time.perf_counter()
    result = subprocess.run([str(checker)], input=raw, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=35, check=False)
    return result, {"input_sha256": digest(raw), "exit_code": result.returncode,
                    "stdout_sha256": digest(result.stdout), "stderr": result.stderr.decode(),
                    "elapsed_seconds": time.perf_counter()-start}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--envelope", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    script_root = Path(__file__).resolve(strict=True).parent
    source_inputs = {name: read_bound_file(script_root/name, 65536)
                     for name in ("native_bridge.py", "mcp_transport.py")}
    runtime, checker = args.runtime.resolve(strict=True), args.checker.resolve(strict=True)
    assert digest(runtime.read_bytes()) == RUNTIME_SHA and digest(checker.read_bytes()) == CHECKER_SHA
    envelope_bytes = read_bound_file(args.envelope, 1024*1024)
    envelope = json.loads(envelope_bytes)
    assert envelope["expected_certificate_sha256"] == CERTIFICATE_SHA
    assert digest(envelope["certificate_json"].encode()) == CERTIFICATE_SHA
    assert envelope["expected_checker_source_sha256"] == CHECKER_SOURCE_SHA
    assert envelope["candidate_f32_le_hex"] == "3767bd3f" and envelope["baseline_f32_le_hex"] == "0000003f"
    output = args.output.absolute()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    fixtures, state = output/"fixtures", output/"state"
    fixtures.mkdir(mode=0o700); state.mkdir(mode=0o700)
    policy_value = {
        "state_dir": str(state), "controller_workspace_roots": [str(fixtures)],
        "hosts": {"disabled_fixture": {"ssh_target":"never-connect.invalid", "platform":"linux",
                   "remote_state_dir":str(output/"never-launch"),"allow_execute":False,
                   "allow_pty":False,"allow_write":False,"allow_job_network":False,
                   "allow_detached_fallback":False}}, "weight_workers": {},
    }
    policy = output/"runtime.json"
    policy.write_bytes(encoded(policy_value)); policy.chmod(0o600)
    header = encoded({"reset_r":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}})
    header += b" "*(-len(header)%8)
    prefix = struct.pack("<Q",len(header))+header
    original = prefix+bytes.fromhex("0000003f")
    source = fixtures/"declared-reset-baseline.safetensors"
    source.write_bytes(original);source.chmod(0o600)
    original_sha = digest(original)
    transcript, rows, client = [], [], None
    report = {
        "schema":"hepta.reset-native-artifact-bridge.v1", "status":"running",
        "runtime_sha256":RUNTIME_SHA,"runtime_source_commit":"f8fef63c51564386f16c7b07d9b0eda1829a8b04",
        "checker_sha256":CHECKER_SHA,"checker_source_sha256":CHECKER_SOURCE_SHA,
        "orchestrator_source_files":{name:{"bytes":len(raw),"sha256":digest(raw)}
                                     for name,raw in source_inputs.items()},
        "certificate_sha256":CERTIFICATE_SHA,"original_envelope_sha256":digest(envelope_bytes),
        "policy":policy_value,"policy_sha256":digest(policy.read_bytes()),
        "original_safetensors_sha256":original_sha,"original_bytes":len(original),
        "fixture_is_declared_analytic_not_actual_trained_model":True,
        "incumbent_pointer_modified":False,"existing_services_modified":False,
        "production_admission":False,"effect_authority":False,
        "joining_authority":"isolated qualification Agent orchestrator; Reset proof is not a registered MCP guard",
        "whole_bridge_crash_recovery_qualified":False,"cases":rows,
    }

    def read_artifact(receipt):
        path = Path(receipt["artifact_path"])
        path.relative_to(state)
        raw = read_bound_file(path,4096)
        assert digest(raw)==receipt["sha256"] and len(raw)==len(original) and raw[:-4]==prefix
        return raw

    try:
        client=Client(runtime,policy,fixtures,output,1,transcript)
        report["server_info"]=client.server.get("serverInfo")
        names={t["name"] for t in client.rpc("tools/list",{})["result"]["tools"]}
        assert {"weight_artifact_patch","weight_artifact_restore"}<=names
        assert "weight_open" not in names and "shell" not in names
        report["tool_count"]=len(names)
        preflight, preflight_record=verify(checker,envelope,bytes.fromhex("3767bd3f"))
        assert preflight.returncode==0
        report["proof_preflight"]=preflight_record
        report["proof_preflight_result"]=json.loads(preflight.stdout)
        scenarios=[("correct_proof_and_serialized_parameter",bytes.fromhex("3767bd3f"),False),
                   ("corrupt_global_gap_certificate",bytes.fromhex("3767bd3f"),True),
                   ("wrong_parameter_word_with_original_certificate",bytes.fromhex("00004040"),False)]
        for name, word, corrupt in scenarios:
            attempt={"name":name,"replacement_hex":word.hex(),"restoration":None}
            candidate=None
            try:
                candidate=client.call("weight_artifact_patch",{
                    "path":str(source),"expected_sha256":original_sha,"tensor_name":"reset_r",
                    "edits":[{"index":0,"expected_hex":"0000003f","replacement_hex":word.hex()}],
                })
                attempt["candidate_receipt"]=candidate
                actual=read_artifact(candidate)
                assert actual[-4:]==word and actual==prefix+word
                request=copy.deepcopy(envelope)
                if corrupt:
                    bad=json.loads(request["certificate_json"]);bad["global_gap_upper"]=["0","1"]
                    request["certificate_json"]=encoded(bad).decode()
                    request["expected_certificate_sha256"]=digest(request["certificate_json"].encode())
                verdict, evidence=verify(checker,request,actual[-4:])
                attempt["reloaded_word_hex"]=actual[-4:].hex();attempt["native_reload_verified"]=True
                attempt["checker"]=evidence
                if name=="correct_proof_and_serialized_parameter":
                    assert verdict.returncode==0
                    proof=json.loads(verdict.stdout)
                    assert proof["complete_original_domain_coverage"] and proof["production_admission"] is False
                    attempt["verdict"]="qualified_only_for_fixed_fixture"
                else:
                    expected="global gap upper differs" if corrupt else "certificate parameter differs"
                    assert verdict.returncode!=0 and expected in verdict.stderr.decode()
                    attempt["verdict"]="rejected_then_restored"
            finally:
                if candidate is not None:
                    restoration=client.call("weight_artifact_restore",{"artifact_id":candidate["artifact_id"]})
                    raw=read_artifact(restoration)
                    assert raw==original and restoration["sha256"]==original_sha
                    attempt["restoration"]=restoration
                    attempt["restored_original_sha256_and_all_bytes"]=True
                    attempt["restoration_trigger"]="verification_exit_path_always_restores_in_this_qualification"
                rows.append(attempt)
            assert read_bound_file(source,4096)==original
        assert digest(runtime.read_bytes())==RUNTIME_SHA and digest(checker.read_bytes())==CHECKER_SHA
        assert read_bound_file(args.envelope,1024*1024)==envelope_bytes
        assert all(read_bound_file(script_root/name,65536)==raw
                   for name,raw in source_inputs.items())
        client.close();client=None
        report.update(status="PASS",case_count=len(rows),rpc_count=len(transcript),
                      elapsed_seconds=time.perf_counter()-started,
                      source_and_binaries_unchanged=True,
                      scope="Declared scalar proof-to-native-immutable-artifact-to-byte-reload with orchestrated restoration; no production pointer change, deployment, physical kernel or end-to-end return guarantee.")
    except BaseException as exc:
        report.update(status="FAIL",error=repr(exc))
        raise
    finally:
        if client is not None:
            if client.process.poll() is None:
                client.process.terminate();client.process.wait(timeout=10)
            client.errors.close()
        (output/"rpc-transcript.json").write_text(json.dumps(transcript,indent=2)+"\n")
        report["rpc_transcript_sha256"]=digest((output/"rpc-transcript.json").read_bytes())
        (output/"RESULT.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"cases":len(rows),"rpc_count":len(transcript),
                      "result_sha256":digest((output/"RESULT.json").read_bytes())}))


if __name__=="__main__":
    main()
