"""Independent retained-artifact inspection; zero compiler or native execution."""
from pathlib import Path
import hashlib
import json
import struct
import tarfile

HERE = Path(__file__).resolve().parent
RAW = HERE/"retained/SUCCESS_V2"
QUAL = RAW/"RESULTS_V2_ATTEMPT2"
def read(p): return json.loads(p.read_text())
def sha(b): return hashlib.sha256(b).hexdigest()
def require_bytes(b, spec):
    assert len(b)==spec["bytes"] and sha(b)==spec["sha256"]

manifest = read(RAW/"SUCCESS_V2_FILE_MANIFEST.json")
assert manifest["file_count"]==1775
for spec in manifest["files"]:
    require_bytes((RAW/spec["path"]).read_bytes(),spec)
assert sum(x["bytes"] for x in manifest["files"])==manifest["total_bytes"]==85660239
source_start, source_end = read(QUAL/"SOURCE_AT_START.json"),read(QUAL/"SOURCE_AT_END.json")
assert source_start==source_end and len(source_start)==459
index = read(QUAL/"ARTIFACT_INDEX.json")
assert len(index)==180
for identifier,spec in index.items():
    b=(QUAL/spec["file"]).read_bytes()
    assert len(b)==spec["byte_length"] and sha(b)==spec["reference"]["sha256"]
    assert spec["reference"]["id"]==identifier
def artifact(ref):
    spec=index[ref["id"]]
    assert spec["reference"]==ref
    return (QUAL/spec["file"]).read_bytes()

frames=read(QUAL/"FRAMES.json")
by_label={f["label"]:f for f in frames}
assert len(frames)==len(by_label)==2549
assert sum(f["legal"] for f in frames)==2492
observations=0
batch_labels=[]
for i,size in enumerate((512,512,512,512,501)):
    workload=read(QUAL/f"workload-{i}-RESULT.json")
    labels=workload["case_labels"]
    assert len(labels)==size
    batch_labels.extend(labels)
    ev=workload["evaluation"]
    assert ev["outcome"]=="unchanged" and ev["termination_confirmed"] and ev["planned_workload_complete"]
    receipt=json.loads(artifact(ev["evaluation_receipt"]))
    assert not receipt["net_optimization_benefit_proved"] and receipt["report_complete"]
    measurement=json.loads(artifact(ev["measurements"]))
    assert measurement["improvement_ratio"]==0.0 and measurement["planned_workload_complete"]
    for arm in ("baseline","candidate"):
        run=measurement["native_runs"][arm]
        normal, report=run["normal"],run["normal"]["report"]
        assert not run["traps"] and normal["returncode"]==0 and normal["termination_confirmed"]
        assert report["complete"] and report["measured_calls"]==report["completed_cases"]==size
        assert report["planned_cases"]==size and report["warmup"]==0 and report["repetitions"]==1
        assert len(report["observations"])==len(normal["buffer_snapshots"])==size
        for n,(label,obs,snapshot) in enumerate(zip(labels,report["observations"],normal["buffer_snapshots"])):
            f=by_label[label]
            assert obs["status"]=="returned" and obs["values"]==[f["status"]] and not obs["mismatch"]
            assert snapshot["case"]==n and snapshot["buffers"]==obs["buffers"]
            expected=[bytes.fromhex(f[k]) for k in ("source","expected","workspace")]
            assert len(obs["buffers"])==3
            for j,(buf,b) in enumerate(zip(obs["buffers"],expected)):
                assert buf==dict(argument=j,byte_length=len(b),kind="readbuf" if j==0 else "mutbuf",sha256=sha(b))
            observations+=1
    adoption=workload["adoption"]
    assert adoption["current"]=={"epoch":"1","generation":"1"}
    assert adoption["previous"]=={"epoch":"0","generation":"0"} and adoption["future_calls_only"]
assert batch_labels==[f["label"] for f in frames] and observations==5098

lease_rows=read(QUAL/"LEASE_OUTPUTS.json")
lease_bytes=0
assert len(lease_rows)==10
for row in lease_rows:
    f=by_label[row["frozen_frame"]]
    e=json.loads(row["public_evidence_json"])
    lease,response=e["lease"],e["response"]
    assert response["termination_confirmed"] and response["status"]=="returned"
    assert lease["generation"]==response["generation"]=="1"
    assert lease["artifact"]==response["artifact"]
    artifact(response["artifact"])
    assert response["values"]==[row["core_status"]]==[f["status"]]
    assert row["source_hex"]==f["source"] and row["output"]==f["expected"]
    expected=[bytes.fromhex(f[k]) for k in ("source","expected","workspace")]
    for i,(buf,b) in enumerate(zip(response["buffers"],expected)):
        assert buf["argument"]==i and buf["byte_length"]==len(b) and buf["sha256"]==sha(b)
        assert artifact(buf["artifact"])==b
        lease_bytes+=len(b)
    if row["core_status"]==64:
        values=struct.unpack("<8Q",bytes.fromhex(row["output"]))
        assert row["numerators"]==list(values[2:5]) and row["denominator"]==values[5]
        assert row["mass"]==values[6]
        assert row["action"]==(values[1] if values[6] else None)
    else:
        assert row["action"] is None and row["output"]==f["output"]
assert lease_bytes==1840
assert len(read(QUAL/"BOUNDARIES.json"))==8
faults=read(QUAL/"RESPONSE_FAULTS.json")
assert len(faults)==6 and all(x["native_calls"]==0 and x["retained_response_fault_injection"] for x in faults)
slots=read(QUAL/"SLOTS_AFTER.json")
assert len(slots)==5 and all(s["in_flight_leases"]==0 for s in slots)
assert all(s["current"]=={"epoch":"1","generation":"1"} for s in slots)
result=read(QUAL/"RESULT.json")
assert result["status"]=="PASS" and result["total_observed_f0_calls"]==observations+len(lease_rows)==5108
assert not result["default_installation_changed"] and not result["original_h0_sources_changed"]
assert all(result[k]==0 for k in ("D","E","new_training","owner_mem_calls"))

first=HERE/"retained/TIMEOUT_V2_RAW_EVIDENCE.tar.gz"
assert first.stat().st_size==2240566 and sha(first.read_bytes())=="0700f09c3baf127077b0c868ce75f9d18dc0be8eb27d4284a716c854ce68cd1e"
with tarfile.open(first) as package:
    names=package.getnames()
    assert package.extractfile("RESULTS_V2/FRAMES.json").read()==(QUAL/"FRAMES.json").read_bytes()
    assert "RESULTS_V2/calls/00178-call.request.json" in names
    assert "RESULTS_V2/calls/00178-call.response.json" not in names
    assert "RESULTS_V2/RESULT.json" not in names

delivery=HERE.parent/"cell-latest/research/cell_system_audit_20261223/moment_h0_hia_consumer_v1"
outer=read(delivery/"EVIDENCE_MANIFEST.json")
require_bytes((delivery/"evidence.tar.gz").read_bytes(),outer["evidence"])
with tarfile.open(delivery/"evidence.tar.gz") as package:
    for spec in outer["members"]:
        require_bytes(package.extractfile(spec["path"]).read(),spec)
summary={"schema":"hepta.h0-consumer.root-retained-check.v1","status":"PASS",
         "original_success_files_verified":1775,"original_artifact_refs_verified":180,
         "source_guard_entries_unchanged":459,"batch_observations_checked":observations,
         "lease_invocations_checked":10,"lease_full_buffer_bytes":lease_bytes,
         "successful_attempt_f0_calls":5108,"first_attempt_confirmed_lower_bound":1024,
         "all_attempts_confirmed_lower_bound":6132,"all_attempts_exact_total":"unknown",
         "first_timeout_unanswered_request_preserved":True,
         "outer_member_files_verified":len(outer["members"]),"no_new_native_compiler_or_scientific_execution":True}
(HERE/"ROOT_RETAINED_CHECK.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps(summary,indent=2))
