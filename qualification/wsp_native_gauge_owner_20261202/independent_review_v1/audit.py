"""Independent artifact-only native-owner audit; never invokes the binary."""
import time
_C0 = time.process_time()
_W0 = time.monotonic()
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import os
import stat
import struct
import sys
import traceback


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def words_equal(a, b, counts):
    assert type(a) is type(b), (type(a).__name__, type(b).__name__)
    if isinstance(a, float):
        assert math.isfinite(a) and math.isfinite(b)
        counts["f64_word_equalities"] += 1
        assert struct.pack("<d", a) == struct.pack("<d", b)
    elif isinstance(a, dict):
        assert set(a) == set(b)
        for key in a:
            words_equal(a[key], b[key], counts)
    elif isinstance(a, list):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            words_equal(x, y, counts)
    else:
        assert a == b


def payload(raw, name, n):
    length = struct.unpack("<Q", raw[:8])[0]
    assert length < 1048576
    header = json.loads(raw[8:8+length])
    assert header[name] == {"dtype": "F64", "shape": [n], "data_offsets": [0, 8*n]}
    data = raw[8+length:]
    assert len(data) == 8*n
    return data


def main(root):
    owner = root.parent
    old = owner.parent / "native_confidence_gauge_v1"
    out = owner / "execution_v1"
    cfg = json.loads((root / "PROTOCOL.json").read_bytes())
    reads, counts = [], {"f64_word_equalities": 0, "new_neural_forwards": 0,
                         "new_handler_calls": 0, "new_solver_calls": 0}
    report = None

    def read(path, expected=None, size=None):
        info = path.lstat()
        assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1
        raw = path.read_bytes()
        after = path.lstat()
        assert (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) == (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
        if expected is not None:
            assert sha(raw) == expected, str(path)
        if size is not None:
            assert len(raw) == size
        reads.append({"path": str(path), "bytes": len(raw), "sha256": sha(raw)})
        return raw

    def private(path, directory=False):
        info = path.lstat()
        assert info.st_uid == os.geteuid()
        assert stat.S_IMODE(info.st_mode) == (0o700 if directory else 0o600)
        assert stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
        return {"path": str(path), "mode": oct(stat.S_IMODE(info.st_mode)),
                "nlink": info.st_nlink, "uid": info.st_uid}

    try:
        for name, pin in json.loads((root/"SOURCE_SEAL.json").read_bytes())["files"].items():
            assert sha((root/name).read_bytes()) == pin
        proto = json.loads(read(owner/"PROTOCOL.json", cfg["owner_protocol_sha256"]))
        seal = json.loads(read(owner/"SOURCE_SEAL.json", cfg["owner_source_seal_sha256"]))
        result = json.loads(read(out/"RESULT.json", cfg["owner_result_sha256"]))
        attempts = json.loads(read(out/"ATTEMPTS.json", cfg["owner_attempts_sha256"]))
        manifest = json.loads(read(out/"MANIFEST.json", cfg["owner_manifest_sha256"]))
        for name, pin in manifest.items():
            path = out/name
            assert not Path(name).is_absolute() and ".." not in Path(name).parts
            read(path, pin["sha256"], pin["bytes"])
        for name, digest in seal["files"].items():
            assert Path(name).name == name
            read(owner/name, digest)
        assert result["status"] == "NATIVE_OWNER_AND_SINGLE_WORLD_ROUNDTRIP_QUALIFIED"
        assert result["source_commit"] == seal["commit"] == cfg["owner_driver_commit"]
        assert result["runtime_source_commit"] == proto["runtime_source_commit"] == cfg["runtime_source_commit"]
        assert result["actual_handler_calls"] == len(attempts) == 3
        assert [a["label"] for a in attempts] == ["CREATE", "CREATE_REUSE", "OWNED_ROUNDTRIP"]
        request_names = {"CREATE": "CREATE.request.json", "CREATE_REUSE": "CREATE.request.json",
                         "OWNED_ROUNDTRIP": "OWNED_GUARD.request.json"}
        native = {}
        for attempt in attempts:
            label = attempt["label"]
            assert attempt["returncode"] == 0 and attempt["error"] is None
            assert attempt["binary_sha256"] == proto["binary_sha256"]
            assert attempt["repeated_scientific_attempt"] is False
            assert attempt["intentional_creator_idempotence_probe"] == (label == "CREATE_REUSE")
            raw = read(out/"native"/(label+".json"), attempt["stdout_sha256"], attempt["stdout_bytes"])
            assert read(out/"native"/(label+".stderr"), attempt["stderr_sha256"], attempt["stderr_bytes"]) == b""
            read(out/"requests"/request_names[label], attempt["request_sha256"])
            archived_receipt = json.loads(read(out/"native"/(label+".RECEIPT.json")))
            words_equal(attempt, archived_receipt, counts)
            native[label] = json.loads(raw)
        old_request = json.loads(read(old/"inputs/ROUNDTRIP.request.json", proto["old_roundtrip_request_sha256"]))
        old_result = json.loads(read(old/"execution_v1/native/ROUNDTRIP.json", proto["old_roundtrip_result_sha256"]))
        old_params = old_request["params"]
        first, second, owned = (native[name] for name in ("CREATE", "CREATE_REUSE", "OWNED_ROUNDTRIP"))
        assert first["reused"] is False and second["reused"] is True
        assert first["model_forward_calls"] == second["model_forward_calls"] == 0
        assert first["native_construction"] is True
        words_equal({k:v for k,v in first.items() if k!="reused"},
                    {k:v for k,v in second.items() if k!="reused"}, counts)
        create_request = json.loads((out/"requests/CREATE.request.json").read_bytes())
        assert create_request["kind"] == "neutral_create"
        creator = create_request["params"]
        for name in ("base_path", "expected_base_sha256", "checkpoint_json", "expected_checkpoint_sha256"):
            assert creator[name] == old_params[name]
        assert creator["expected_implementation_sha256"] == proto["identities"]["--creator-implementation-sha256"]
        assert first["implementation_sha256"] == creator["expected_implementation_sha256"]
        identifier = first["neutral_artifact_id"]
        state = out/"runtime_state"
        directory = state/"weight-neutral-artifacts-v1"/identifier
        model_path = directory/"model.safetensors"
        assert Path(first["neutral_path"]) == model_path
        current_neutral = read(model_path, proto["neutral_sha256"])
        own_manifest = json.loads(read(directory/"manifest.json"))
        assert own_manifest["artifact_id"] == identifier
        body = {k:v for k,v in own_manifest.items() if k!="artifact_id"}
        encoding = json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
        assert "wgn1_"+sha(b"hepta.canonical-neutral-manifest-id.v1\0"+encoding) == identifier
        assert own_manifest["base_path"] == old_params["base_path"]
        assert own_manifest["base_sha256"] == old_params["expected_base_sha256"]
        assert own_manifest["checkpoint_sha256"] == old_params["expected_checkpoint_sha256"]
        assert own_manifest["creator_implementation_sha256"] == creator["expected_implementation_sha256"]
        assert own_manifest["neutral_sha256"] == proto["neutral_sha256"]
        assert sorted(p.name for p in directory.iterdir()) == ["manifest.json","model.safetensors"]
        assert len(list(directory.parent.iterdir())) == 1
        metadata = [private(directory.parent,True),private(directory,True),private(model_path),private(directory/"manifest.json")]
        old_neutral = read(Path(old_params["path"]), proto["neutral_sha256"])
        base = read(Path(old_params["base_path"]), old_params["expected_base_sha256"])
        old_candidate = read(Path(old_result["candidate"]["artifact_path"]),proto["candidate_sha256"])
        assert current_neutral == old_neutral
        inner = owned["result"]
        owned_request = json.loads((out/"requests/OWNED_GUARD.request.json").read_bytes())
        assert owned_request["kind"] == "owned_guard"
        params = owned_request["params"]
        assert "path" not in params and "expected_sha256" not in params
        for key,value in old_params.items():
            if key not in ("path","expected_sha256","profile","expected_implementation_sha256","worlds"):
                words_equal(params[key],value,counts)
        assert params["neutral_artifact_id"] == identifier and params["operation"] == "roundtrip"
        words_equal(params["worlds"],[old_params["worlds"][78]],counts)
        assert params["expected_implementation_sha256"] == proto["identities"]["--owned-implementation-sha256"]
        assert owned["implementation_sha256"] == params["expected_implementation_sha256"]
        assert owned["neutral_artifact_id"] == identifier and owned["native_neutral_owner_verified"]
        assert owned["mathematical_source_sha256"] == proto["mathematical_source_sha256"]
        assert owned["accepted"] and inner["accepted"] and inner["quality"]["accepted"]
        assert inner["restored_neutral_bytes"] and inner["original_base_preserved"]
        quality = inner["quality"]
        assert quality["worlds_checked"] == 1 and quality["states_enumerated"] == 345
        assert quality["complete_requested_cohort_evaluated"] and quality["all_state_gross_noninferiority"]
        before_quality_count = counts["f64_word_equalities"]
        words_equal(quality["worlds"][0],old_result["quality"]["worlds"][78],counts)
        quality_float_words = counts["f64_word_equalities"] - before_quality_count
        words_equal(quality,result["quality"],counts)
        artifacts = {}
        for name, expected, kind in (("candidate",old_candidate,"patch"),("restoration",old_neutral,"restore")):
            receipt = inner[name]
            path = Path(receipt["artifact_path"])
            assert path == state/"weight-artifacts-v1"/receipt["artifact_id"]/"model.safetensors"
            raw = read(path, receipt["sha256"],receipt["byte_length"])
            assert raw == expected and receipt["kind"] == kind
            assert receipt["source_modified"] is False and receipt["production_eligible"] is False
            artifacts[name] = {"sha256":sha(raw),"bytes":len(raw),"complete_bytes_equal_to_old08":True}
            metadata.extend((private(path.parent,True),private(path)))
        assert len(list((state/"weight-artifacts-v1").iterdir())) == 2
        base_payload = payload(base,"network.f64",4324)
        neutral_payload = payload(current_neutral,"network.gauge.f64",4373)
        candidate_payload = payload(old_candidate,"network.gauge.f64",4373)
        assert neutral_payload[:4324*8] == candidate_payload[:4324*8] == base_payload
        assert neutral_payload[4324*8:] == base_payload[4272*8:4320*8]+base_payload[4323*8:4324*8]
        changed, squared = 0,F(0)
        for i in range(4324*8,4373*8,8):
            x,y=neutral_payload[i:i+8],candidate_payload[i:i+8]
            changed += x!=y
            oldv,newv=struct.unpack("<d",x)[0],struct.unpack("<d",y)[0]
            assert math.isfinite(oldv) and math.isfinite(newv)
            squared += (F(newv)-F(oldv))**2
        assert changed == inner["derived_patch"]["changed_words"] == result["exact_changed_tail_words"] == 28
        assert squared == F(result["tail_squared_l2_exact"]) and squared <= F(1,4)
        assert read(Path(old_params["base_path"]),old_params["expected_base_sha256"]) == base
        assert read(model_path,proto["neutral_sha256"]) == old_neutral
        for name in ("production_rollback_qualified","process_crash_recovery_qualified",
                     "NDU_inference_cost_calibrated","all_state_net_noninferiority_claimed",
                     "owner_whole128_science_requalified"):
            assert result[name] is False
        report={"status":"INDEPENDENT_NATIVE_OWNER_ARTIFACT_AUDIT_PASS",
                "owner_result_sha256":cfg["owner_result_sha256"],"owner_manifest_sha256":cfg["owner_manifest_sha256"],
                "owner_driver_commit":cfg["owner_driver_commit"],"runtime_source_commit":cfg["runtime_source_commit"],
                "all_execution_manifest_members_verified":len(manifest),"all_three_raw_receipts_verified":True,
                "creator_complete_neutral_equal_to_old08":True,"native_creator_idempotence_receipts_match":True,
                "manifest_self_id_and_independent_derived_id_match":True,
                "single_world_ordinal":78,"single_world_states":345,
                "old08_quality_row_f64_words_equal":quality_float_words,"full_old08_quality_row_equal":True,
                "original4324_payload_unchanged":True,"neutral_tail49_is_oldB_copy":True,
                "actual_changed_tail_words":changed,"tail_squared_l2_exact":str(squared),
                "artifacts":artifacts,"private_metadata":metadata,"counts":counts,
                "scope":"Artifact-only audit of one completed owner qualification. No new native invocation, no whole128 requalification, no production or crash-recovery guarantee, no inference-cost calibration."}
    except BaseException:
        report={"status":"INDEPENDENT_NATIVE_OWNER_ARTIFACT_AUDIT_FAILED","error":traceback.format_exc(),"counts":counts}
    report["inputs"]=reads
    report["auditor_source_sha256"]=sha(Path(__file__).read_bytes())
    report["CPU_seconds"]=time.process_time()-_C0
    report["wall_seconds"]=time.monotonic()-_W0
    raw=(json.dumps(report,indent=2,allow_nan=False)+"\n").encode()
    with (root/"REVIEW.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({"status":report["status"],"report_sha256":sha(raw),"report_bytes":len(raw),
                      "CPU_seconds":report["CPU_seconds"],"wall_seconds":report["wall_seconds"],"counts":counts}),flush=True)
    return int(report["status"]!="INDEPENDENT_NATIVE_OWNER_ARTIFACT_AUDIT_PASS")


if __name__=="__main__":
    os.umask(0o077)
    raise SystemExit(main(Path(sys.argv[1])))
