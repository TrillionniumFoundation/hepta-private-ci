"""Read-only independent review of collected native credit, without model replay."""
from pathlib import Path, PurePosixPath
import ast, base64, gzip, hashlib, json, math, time
ROOT=Path("/home/qian-qi/hepta-cell-hia-r2-f8053/credit_v1")
ARTIFACT=Path("/home/qian-qi/.local/state/hepta-compute/jobs/7ba356b285d211e00d4bc6388086536bcc087a0cbbfa7fa25dbf751e63c63166/outputs/artifacts/native_credit_f8053_result.json")
DEST=Path("/home/qian-qi/hepta-cell-hia-r2-f8053/root-cloud-credit-v2-review")
EXPECTED="c32b81837c753d7f8e901ae7aedc345668a9f3c5774a12dcd7c22ff3e63379d2"
ORIGINAL_SUMMARY="287ad4ec5394fe726abd16f070548360b17fd1f6029237f7eaf16e8f85063693"
TIMING_KEYS={"native_wall_ns","native_cpu_ns","harness_wall_ns"}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def lines(raw):return [json.loads(x) for x in raw.decode().splitlines() if x]
def assignments(path):
    result={}
    for item in ast.parse(path.read_text()).body:
        if isinstance(item,ast.Assign) and len(item.targets)==1 and isinstance(item.targets[0],ast.Name):
            name=item.targets[0].id
            if name in ("BUNDLE","EXPECTED"):result[name]=ast.literal_eval(item.value)
    return result
def differences(a,b,path=""):
    if isinstance(a,dict) and isinstance(b,dict):
        result=[]
        for key in sorted(set(a)|set(b)):
            if key in TIMING_KEYS:continue
            if key not in a or key not in b:result.append({"path":path+"/"+key,"old":a.get(key),"new":b.get(key)})
            else:result+=differences(a[key],b[key],path+"/"+key)
        return result
    if isinstance(a,list) and isinstance(b,list):
        if len(a)!=len(b):return [{"path":path,"old_length":len(a),"new_length":len(b)}]
        return sum((differences(x,y,path+"/"+str(i)) for i,(x,y) in enumerate(zip(a,b))),[])
    return [] if a==b else [{"path":path,"old":a,"new":b}]

def main():
    start=time.perf_counter_ns()
    raw=ARTIFACT.read_bytes();assert sha(raw)==EXPECTED
    artifact=json.loads(raw)
    assert artifact["schema"]=="hepta.native-temporal-credit-portable-result.v1"
    assert artifact["ok"] and artifact["returncode"]==0
    packed=gzip.decompress(base64.b64decode(artifact["archive_gzip_base64"],validate=True))
    assert sha(packed)==artifact["archive_sha256"]
    encoded=json.loads(packed);assert set(encoded)==set(artifact["files"])
    contents={}
    for name,value in encoded.items():
        part=PurePosixPath(name)
        assert not part.is_absolute() and ".." not in part.parts and part.as_posix()==name
        content=base64.b64decode(value,validate=True);declared=artifact["files"][name]
        assert len(content)==declared["bytes"] and sha(content)==declared["sha256"]
        contents[name]=content
    v1=assignments(ROOT/"cloud_native_credit_v1.py")
    v2=assignments(ROOT/"cloud_native_credit_v2.py")
    assert v1==v2 and v1["EXPECTED"]==artifact["payload_bundle_sha256"]
    frozen=gzip.decompress(base64.b64decode(v1["BUNDLE"],validate=True))
    assert sha(frozen)==v1["EXPECTED"];original_payload=json.loads(frozen)
    for name,value in original_payload.items():
        assert base64.b64decode(value,validate=True)==contents[name],name
    assert sha(contents["event_credit.so"])=="fba10bd25277b695a8df9a8092e48a540ebdc8d137d56736daa0196c6cb66d80"
    local=ROOT/"runs/qualify_0001"
    assert sha((local/"summary.json").read_bytes())==ORIGINAL_SUMMARY
    binary=[]
    for name,content in sorted(contents.items()):
        if name.startswith("qualification/") and name.endswith(".bin"):
            previous=(local/PurePosixPath(name).name).read_bytes()
            assert content==previous,name
            binary.append({"name":name,"bytes":len(content),"sha256":sha(content)})
    assert len(binary)==18
    assert contents["qualification/finite_difference_design.json"]==(local/"finite_difference_design.json").read_bytes()
    summary=json.loads(contents["qualification/summary.json"]);assert summary==artifact["summary"]
    assert summary["ok"] and summary["cases"]==21 and summary["native_calls"]==14
    assert summary["finite_difference_comparisons"]==480 and summary["bitexact_scalar_checks"]==420549
    assert not summary["failed"] and summary["failed_finite_differences"]==0
    cases=lines(contents["qualification/cases.jsonl"]);fd=lines(contents["qualification/finite_differences.jsonl"])
    assert len(cases)==21 and all(x["ok"] for x in cases)
    assert sum(x.get("bitexact_scalar_checks",0) for x in cases)==420549
    design=json.loads(contents["qualification/finite_difference_design.json"]);expected_keys=set()
    for episode in design["episodes"]:
        for item in design["coordinates"]+design["directions"]:
            for step in design["steps"]:
                expected_keys.add((episode,item["kind"],item.get("index",item.get("number")),step))
    observed_keys=set()
    for row in fd:
        key=(row["episode"],row["kind"],row.get("index",row.get("number")),row["step"])
        assert key not in observed_keys;observed_keys.add(key)
        value=(row["upper_objective"]-row["lower_objective"])/(2*row["step"])
        reference=row["continuous_derivative"];native=row["native_derivative"]
        tolerance=(2e-9 if row["step"]==1e-4 else 2e-6)+2e-4*abs(reference)
        assert value==row["finite_difference"]
        assert abs(reference-value)==row["analytic_absolute_error"]
        assert abs(native-value)==row["native_absolute_error"]
        assert tolerance==row["tolerance"]
        assert row["ok"] and math.isfinite(value)
        assert abs(reference-value)<=tolerance and abs(native-value)<=tolerance
    assert len(fd)==480 and observed_keys==expected_keys and len(expected_keys)==480
    changed_cases=differences(lines((local/"cases.jsonl").read_bytes()),cases)
    changed_fd=differences(lines((local/"finite_differences.jsonl").read_bytes()),fd)
    DEST.mkdir(parents=True,exist_ok=False)
    for name,content in contents.items():
        path=DEST/"unpacked"/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
    report={"schema":"hepta.native-credit.cloud-independent-review.v1","passed":True,
        "artifact_sha256":EXPECTED,"artifact_bytes":len(raw),"archive_sha256":sha(packed),
        "archive_files_checked":len(contents),"frozen_payload_files_identical":len(original_payload),
        "v1_v2_inner_bundle_identical":True,"original_local_qualification":str(local),
        "original_local_summary_sha256":ORIGINAL_SUMMARY,"exact_binary_files":binary,
        "exact_binary_total_bytes":sum(x["bytes"] for x in binary),
        "finite_difference_design_identical":True,"finite_difference_grid_cells_checked":len(fd),
        "cloud_summary":summary,"local_summary":json.loads((local/"summary.json").read_text()),
        "non_timing_case_differences":changed_cases,"non_timing_finite_difference_differences":changed_fd,
        "explicitly_excluded_timing_fields":sorted(TIMING_KEYS),"wall_ns":time.perf_counter_ns()-start,
        "model_replays_by_this_checker":0,
        "scope":"Same frozen model and inputs reproduced on Colab CPU; no additional task family, generalization, production adoption, or RSI result."}
    (DEST/"INDEPENDENT_REVIEW.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:report[k] for k in ("schema","passed","archive_files_checked","frozen_payload_files_identical",
        "exact_binary_total_bytes","finite_difference_grid_cells_checked","cloud_summary","model_replays_by_this_checker")}))
    print(json.dumps({"non_timing_case_differences":len(changed_cases),"non_timing_fd_differences":len(changed_fd),
                      "report":str(DEST/"INDEPENDENT_REVIEW.json")}))
if __name__=="__main__":main()
