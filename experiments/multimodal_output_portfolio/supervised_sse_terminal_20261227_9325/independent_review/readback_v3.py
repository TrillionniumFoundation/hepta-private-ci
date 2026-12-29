"""Read saved v3 scalars/arrays; no terminal/model import or new evaluation."""
import hashlib,json,math,os,resource,time,traceback,zipfile
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
resource.setrlimit(resource.RLIMIT_CPU,(90,100))
import numpy as np
ROOT=Path("/home/qian-qi/work/ndu-supervised-sse-93254713-20261227-v3")
OUT=Path(__file__).resolve().parent
MANIFEST_SHA="721b0e8df85204d93b59f1a9e7343c2628780aa04f278c237e57be89a4f4cc90"
FILE_MANIFEST_SHA="e0d2470dde44eb61b31adbb06cfbd2acd85a83cd9ce4c51dc6a8f1c10780b598"
STEPS=(2.0**-13,2.0**-14)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def save(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (OUT/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    assert (OUT/name).read_bytes()==raw
def pin(path):
    raw=path.read_bytes()
    return {"bytes":len(raw),"sha256":sha(raw)}
def array_pin(arrays):
    h=hashlib.sha256()
    for x in arrays:h.update(repr((x.dtype.str,x.shape)).encode());h.update(x.tobytes())
    return h.hexdigest()
def joint_formula(q):
    z=[math.exp(32*(min(q)-x)) for x in q];total=math.fsum(z)
    return math.fsum(q)/8 + (min(q)-math.log(total/4)/32)/2, [0.125+0.5*x/total for x in z]
def readjson(path):return json.loads(path.read_bytes())
checks=[]
def need(value,label):
    checks.append({"label":label,"passed":bool(value)})
    if not value:raise AssertionError(label)
def main():
    started=time.monotonic();source=ROOT/"source";qdir=ROOT/"qualification_v1"
    need(sha((source/"SOURCE_MANIFEST.json").read_bytes())==MANIFEST_SHA,"source_manifest_bytes")
    manifest=readjson(source/"SOURCE_MANIFEST.json")
    need(sha((qdir/"FILE_MANIFEST.json").read_bytes())==FILE_MANIFEST_SHA,"file_manifest_bytes")
    fm=readjson(qdir/"FILE_MANIFEST.json")
    need(fm["original_sources"]==manifest,"nested_original_sources")
    for name,expected in manifest["files"].items():need(pin(source/name)==expected,"source:"+name)
    for name,expected in fm["files"].items():need(pin(qdir/name)==expected,"artifact:"+name)
    result=readjson(qdir/"RESULT.json");definition=readjson(qdir/"DEFINITION.json")
    need(sha(canonical(definition))==result["terminal_definition_identity"],"definition_identity")
    need(result["source_manifest_sha256"]==MANIFEST_SHA and result["passed"] is True,"result_admission")
    original_checks=readjson(qdir/"CHECKS.json")
    need(len(original_checks)==result["checks"]==1214 and all(c["passed"] is True for c in original_checks),"all_original_checks")
    for key in ("actual_target_reads","model_forwards","native_calls","optimizer_steps"):
        need(result["scope"][key]==0,"original_zero:"+key)
    need(result["scope"]["actual_alignment_qualified"] is False,"synthetic_only")
    need(result["calls"]=={"started":1563,"returned":1556,"rejected":7},"exact_evaluate_counts")
    need(result["additional_exact_endpoint_evaluation"]==1,"separate_direct_endpoint")
    with np.load(qdir/"SYNTHETIC_INPUTS.npz",allow_pickle=False) as f:
        need(set(f.files)=={"mode"+str(m) for m in range(4)},"input_keys")
        arrays=tuple(f["mode"+str(m)].copy() for m in range(4))
    with np.load(qdir/"CENTRE_GRADIENTS.npz",allow_pickle=False) as f:
        need(set(f.files)=={"mode"+str(m) for m in range(4)},"gradient_keys")
        bars=tuple(f["mode"+str(m)].copy() for m in range(4))

    for m in range(4):
        need(arrays[m].shape==bars[m].shape==tuple(definition["shapes"][m])
             and arrays[m].dtype==bars[m].dtype==np.dtype("<f8")
             and np.isfinite(arrays[m]).all() and np.isfinite(bars[m]).all(),"complete_array_"+str(m))
    b=definition["bindings"][0]
    coords=[(0,(p,c)) for p in b["text_positions"] for c in range(33,127)]
    coords += [(m,(p,)) for m in (1,2,3) for p in b["numeric_missing"][m-1]]
    expected={(m,c,h) for m,c in coords for h in STEPS}
    rows=readjson(qdir/"OUTPUT_COORDINATE_FD.json")
    need(len(coords)==388 and len(rows)==776,"fixed_output_counts")
    seen=set();maxerr=0.
    for i,row in enumerate(rows):
        m,c,h=row["mode"],tuple(row["coordinate"]),row["h"]
        key=(m,c,h);need(key in expected and key not in seen,"coordinate_"+str(i));seen.add(key)
        ad=float(bars[m][c]);need(ad!=0 and ad==row["analytic"],"saved_bar_"+str(i))
        fd=(row["plus"]-row["minus"])/(2*h);error=abs(fd-ad)
        tolerance=1e-8+1e-5*max(abs(fd),abs(ad))
        need(fd==row["finite_difference"] and error==row["absolute_error"]
             and tolerance==row["tolerance"] and error<=tolerance and row["passed"] is True,
             "saved_fd_"+str(i))
        for sign,name in ((1,"plus"),(-1,"minus")):
            changed=list(arrays);changed[m]=arrays[m].copy();changed[m][c]+=sign*h
            need(array_pin(changed)==row[name+"_output_identity"],name+"_input_"+str(i))
        maxerr=max(maxerr,error)
    need(seen==expected and maxerr==result["max_output_fd_error"],"all_output_FD_rederived")
    joint=readjson(qdir/"JOINT_FD.json");seen=set();joint_max=0.
    need(len(joint)==8,"fixed_joint_count")
    for i,row in enumerate(joint):
        c,h=row["coordinate"],row["h"];key=(c,h)
        need(c in range(4) and h in STEPS and key not in seen,"joint_coordinate_"+str(i));seen.add(key)
        q=row["base_qualities"];v,g=joint_formula(q)
        need(q==[.23,.45,.82,.63] and abs(g[c]-row["analytic"])<=2e-15,"joint_analytic_"+str(i))
        for sign,name in ((1,"plus"),(-1,"minus")):
            changed=list(q);changed[c]+=sign*h
            need(changed==row[name+"_qualities"],"joint_"+name+"_input_"+str(i))
            need(abs(joint_formula(changed)[0]-row[name])<=2e-15,"joint_"+name+"_formula_"+str(i))
        fd=(row["plus"]-row["minus"])/(2*h);error=abs(fd-row["analytic"])
        tolerance=1e-8+1e-5*max(abs(fd),abs(row["analytic"]))
        need(fd==row["finite_difference"] and error==row["absolute_error"]
             and tolerance==row["tolerance"] and error<=tolerance and row["passed"] is True,
             "saved_joint_fd_"+str(i))
        joint_max=max(joint_max,error)
    need(joint_max==result["max_joint_fd_error"],"all_joint_FD_rederived")

    local_bars=[np.zeros_like(a) for a in arrays];qualities=[];correct=[]
    for position,label in zip(b["text_positions"],b["text_labels"],strict=True):
        logits=arrays[0][position,33:127].tolist();pivot=max(logits)
        weights=[math.exp(v-pivot) for v in logits];total=math.fsum(weights)
        probabilities=[v/total for v in weights];p=probabilities[label-33];correct.append(p)
        for c,prob in enumerate(probabilities):
            local_bars[0][position,c+33]=p*((c+33==label)-prob)/4
    qualities.append(math.fsum(correct)/4)
    for k in range(3):
        a=definition["codec_scales"][k];offset=definition["codec_offsets"][k]
        d=definition["codec_denominators"][k];n=definition["full_numeric_lengths"][k]
        residuals=[]
        for position,target in zip(b["numeric_missing"][k],b["numeric_target_codes"][k],strict=True):
            residual=(a*float(arrays[k+1][position])+offset-target)/d;residuals.append(residual)
            local_bars[k+1][position]=-2*a*residual/(d*n)
        qualities.append(1-math.fsum(r*r for r in residuals)/n)
    value,qbar=joint_formula(qualities)
    need(max(abs(x-y) for x,y in zip(qualities,result["centre_qualities"],strict=True))<=2e-15,"centre_qualities_independent_formula")
    need(abs(value-result["centre_value"])<=2e-15,"centre_joint_independent_formula")
    need(max(abs(x-y) for x,y in zip(qbar,result["centre_quality_gradient"],strict=True))<=2e-15,"centre_quality_bars")
    gradient_errors=[]
    for m in range(4):
        expected_bar=local_bars[m]*qbar[m]
        err=float(np.max(np.abs(expected_bar-bars[m])));gradient_errors.append(err)
        need(err<=5e-16,"centre_complete_bar_formula_"+str(m))
        need(np.count_nonzero(bars[m][expected_bar==0])==0,"all_unselected_zero_"+str(m))
    for name,expected_pin in manifest["files"].items():need(pin(source/name)==expected_pin,"source_after:"+name)
    status=readjson(OUT/"ORIGINAL_STATUS.tool.json");logs=readjson(OUT/"ORIGINAL_LOGS.tool.json")
    need(status["job_id"]=="1a2b8a18ac8-49c7-676" and status["state"]=="succeeded"
         and status["exit_code"]==0 and status["output_complete"] is True
         and status["output_durable"] is True and status["log_bytes"]["stderr"]["seen"]==0,"authoritative_original_success")
    need(logs["stdout"]["eof"] is True and logs["stderr"]["eof"] is True
         and logs["stderr"]["size"]==0 and json.loads(logs["stdout"]["text"])==result,"original_stdout_matches_result")
    answer={"schema":"ndu.mm4.SSE-v3.saved-evidence-readback.v1","passed":True,
        "original_manifest_sha256":MANIFEST_SHA,"file_manifest_sha256":FILE_MANIFEST_SHA,
        "original_checks":len(original_checks),"reader_checks":len(checks),
        "rederived_output_FD":len(rows),"rederived_joint_FD":len(joint),
        "rederived_input_identity_pairs":len(rows),"max_output_error":maxerr,
        "max_joint_error":joint_max,"max_complete_gradient_formula_errors":gradient_errors,
        "centre_value":result["centre_value"],"terminal_identity":result["terminal_definition_identity"],
        "new_terminal_evaluator_calls":0,"model_calls":0,"native_calls":0,"optimizer_steps":0,
        "original_actual_alignment_qualified":False,"wall_seconds":time.monotonic()-started}
    save("RESULT.json",answer);save("CHECKS.json",checks)

    members={}
    for prefix,folder in (("source",source),("qualification_v1",qdir)):
        for path in sorted(folder.rglob("*")):
            if path.is_symlink():raise ValueError("No symlink input")
            if path.is_file():members[prefix+"/"+path.relative_to(folder).as_posix()]=path
    for path in sorted(OUT.iterdir()):
        if path.is_file() and path.name not in ("original_v3_with_readback.zip","ARCHIVE_REPORT.json"):
            members["independent_review/"+path.name]=path
    hashes={name:pin(path) for name,path in members.items()}
    archive=OUT/"original_v3_with_readback.zip"
    with archive.open("xb") as raw:
        with zipfile.ZipFile(raw,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,path in sorted(members.items()):z.write(path,name)
        raw.flush();os.fsync(raw.fileno())
    with zipfile.ZipFile(archive,"r") as z:
        need(set(z.namelist())==set(members),"archive_names")
        for name,expected_pin in hashes.items():
            raw=z.read(name)
            need({"bytes":len(raw),"sha256":sha(raw)}==expected_pin,"archive_member:"+name)
    report={"schema":"ndu.mm4.SSE-v3.complete-originals-and-readback.v1",
        "archive":str(archive),**pin(archive),"members":hashes,
        "complete_member_readback":True,"archive_checks":len(members)+1,
        "readback_result":pin(OUT/"RESULT.json"),
        "original_source_root":str(ROOT),"science_rerun":False}
    save("ARCHIVE_REPORT.json",report)
    print(json.dumps({"readback":answer,"archive":{k:v for k,v in report.items() if k!="members"}},sort_keys=True),flush=True)

if __name__=="__main__":
    try:main()
    except BaseException as error:
        save("FAILED.json",{"type":type(error).__name__,"message":str(error),
            "traceback":traceback.format_exc(),"checks":checks,"automatic_retry":False})
        raise
