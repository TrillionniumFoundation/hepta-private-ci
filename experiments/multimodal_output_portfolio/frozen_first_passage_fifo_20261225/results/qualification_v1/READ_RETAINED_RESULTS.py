"""Read retained originals, compare saved coordinates and package delivery. No model/solver execution."""
import sys,json,hashlib,zipfile,os
from pathlib import Path,PurePosixPath
from decimal import Decimal,localcontext
from fractions import Fraction

ROOT=Path(sys.argv[1]); CONTROL=Path(sys.argv[2]); OUT=Path(sys.argv[3])
SOURCE_SHA="6a3a23a194d9670d5710526b0251fdc4ea3c35718880c08e1f4ad8d2ba041eab"
SOURCE_COMMIT="bd714104183b16ba6d117dac911b0aaced50e9f1"
ORIGINAL_SHA="d6925b2e17d8398227289bc3e63fc781c9f6331cfc20a5b3555e182b8c57537e"
PUBLICATION_SHA="3ec1e9305319bb8ac61ef6781f5520d8666aa49fd844ae3705a969dfdf20d61f"
GIT_PREFIX="experiments/multimodal_output_portfolio/frozen_first_passage_fifo_20261225/results/qualification_v1/"
OUT.mkdir(exist_ok=False)
def sha(data):return hashlib.sha256(data).hexdigest()
def pin(data):return {"bytes":len(data),"sha256":sha(data)}
def default(value):
    if isinstance(value,Decimal):return str(value)
    raise TypeError(type(value).__name__)
def encode(value):return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False,default=default)+"\n").encode()
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def save(name,value):write(OUT/name,encode(value))
def need(ok,message):
    if not ok:raise ValueError(message)
def frac(value):
    return Fraction(value["numerator"],value["denominator"]) if isinstance(value,dict) else Fraction(value)
def scaled(a,b):
    a,b=Decimal(a),Decimal(b)
    return abs(a-b)/(1+abs(b))
source=sys.orig_argv[sys.orig_argv.index("-c")+1].encode()
write(OUT/"READ_RETAINED_RESULTS.py",source)
control_raw=CONTROL.read_bytes();control=json.loads(control_raw)
terminal=control["parsed_terminal"];logs=control["parsed_logs"];request=control["request"]
need(terminal["state"]=="succeeded" and terminal["exit_code"]==0 and
     terminal["output_complete"] and terminal["output_durable"] and
     not terminal["automatic_retry"] and not terminal["timed_out"] and not terminal["cancelled"],"authoritative terminal")
for stream in ("stdout","stderr"):
    row=logs[stream]
    data=bytes.fromhex(row["bytes_hex"])
    need(row["eof"] and data==row["text"].encode() and len(data)==row["size"]==row["next_offset"] and row["offset"]==0,"complete log bytes")
    need(terminal["log_bytes"][stream]["seen"]==terminal["log_bytes"][stream]["stored"]==len(data) and
         not terminal["log_truncated"][stream] and terminal["log_synced"][stream],"durable log terminal")
completion=json.loads(logs["stdout"]["text"])
outer_raw=(ROOT/"OUTER_RESULT.json").read_bytes();outer=json.loads(outer_raw)
need(outer["status"]==completion["status"]=="passed" and outer["source_commit"]==SOURCE_COMMIT and
     outer["source_manifest_sha256"]==SOURCE_SHA and not outer["automatic_retry"],"outer identity")
archive_path=ROOT/"first_qualification.original.private.zip";archive_bytes=archive_path.read_bytes()
need(sha(archive_bytes)==ORIGINAL_SHA==completion["archive"]["sha256"],"original archive identity")
items={}
with zipfile.ZipFile(archive_path) as z:
    names=z.namelist()
    need(len(names)==len(set(names)) and z.testzip() is None,"original ZIP uniqueness/CRC")
    amraw=z.read("ARCHIVE_MANIFEST.json");am=json.loads(amraw)
    expected={r["path"]:r for r in am["files"]}
    need(len(expected)==len(am["files"])==am["payload_files"]==541,"original payload count")
    need(set(names)==set(expected)|{"ARCHIVE_MANIFEST.json"},"original archive membership")
    for name,row in expected.items():
        p=PurePosixPath(name)
        need(not p.is_absolute() and ".." not in p.parts,"safe original member")
        data=z.read(name)
        need(pin(data)=={"bytes":row["bytes"],"sha256":row["sha256"]},"original payload hash")
        need((ROOT/name).read_bytes()==data,"retained root versus original archive")
        items[name]=data
need((ROOT/"ARCHIVE_MANIFEST.json").read_bytes()==amraw,"outer manifest bytes")
smraw=items["science/MANIFEST.json"];sm=json.loads(smraw)
science_names={name for name in items if name.startswith("science/")}
need(science_names=={"science/"+r["path"] for r in sm["files"]}|{"science/MANIFEST.json"},"complete science inventory")
for row in sm["files"]:
    need(pin(items["science/"+row["path"]])=={"bytes":row["bytes"],"sha256":row["sha256"]},"science manifest member")
source_manifest_raw=items["authority/source/SOURCE_MANIFEST.json"]
need(sha(source_manifest_raw)==SOURCE_SHA,"retained tested source manifest")
source_manifest=json.loads(source_manifest_raw)
for row in source_manifest["files"]:
    need(pin(items["authority/source/"+row["path"]])=={"bytes":row["bytes"],"sha256":row["sha256"]},"tested source member")
publication_raw=items["authority/PUBLICATION.original.json"]
need(sha(publication_raw)==PUBLICATION_SHA,"original actual publication")
publication=json.loads(publication_raw)
need(publication["publication_verified"] and publication["source_commit"]==SOURCE_COMMIT and len(publication["files"])==18,"actual publication source")
result=json.loads(items["science/RESULT.json"]);coverage=json.loads(items["science/COVERAGE.json"])
need(result==outer["science_result"] and result["status"]=="passed","same science result")
for key,wanted in coverage["expected"].items():
    need(result["actual_named_call_counts"][key]==coverage["actual_named_call_counts"][key]==wanted,"actual fixed coverage")
def records(prefix):
    return [(name,json.loads(raw)) for name,raw in sorted(items.items()) if name.startswith(prefix) and name.endswith(".json")]
cases=records("science/cases/");grids=records("science/grids/");fd=records("science/derivatives/");blocks=records("science/blocks/")
fifo=records("science/fifo/");operators=records("science/operators/")
rejects=[(name,row) for name,row in records("science/rejections/") if name.endswith(".result.json")]
need((len(cases),len(grids),len(fd),len(blocks),len(fifo),len(operators),len(rejects))==(240,48,144,3,4,16,11),"complete fixed files")
need(all(r["rejected"] for _,r in rejects),"rejection originals")
node_n=fd_n=0;max_node=Decimal(0);max_fd=Decimal(0);max_deposited=Decimal(0);max_block=Decimal(0)
max_root=Decimal(0);max_boundary=Decimal(0);max_thomas=Decimal(0);max_wait=Decimal(0)
knot_cases=0;by_r={};illustration=[];positive_bias=0
with localcontext() as ctx:
    ctx.prec=120
    for _,g in grids:
        for left,right in ((g["Thomas_H0"]["values"],g["mode"]["u0"]),(g["Thomas_HL"]["values"],g["mode"]["uL"])):
            need(len(left)==len(right),"node array dimensions")
            for a,b in zip(left,right,strict=True):node_n+=1;max_node=max(max_node,scaled(a,b))
        max_root=max(max_root,*(Decimal(v).copy_abs() for v in g["mode"]["root_residuals"].values()))
        max_boundary=max(max_boundary,*(Decimal(v).copy_abs() for v in g["mode"]["boundary_residuals"].values()))
        for key in ("Thomas_H0","Thomas_HL"):
            max_thomas=max(max_thomas,*(Decimal(v).copy_abs() for v in g[key]["residuals"]))
    for _,d in fd:
        for a,b in ((d["fd_H_b"],d["H_b"]),(d["fd_S_b"],d["S_b"])):
            fd_n+=1;max_fd=max(max_fd,scaled(a,b))
    for _,b in blocks:max_block=max(max_block,scaled(b["observed_S"],b["expected_renewal_S"]))
    fields=("H_error","H_b_error","HL_error","HL_b_error","S_error","S_b_error",
            "bad_S_error_to_correct","bad_S_error_to_zero_wait")
    for name,c in cases:
        r=c["r"];group=by_r.setdefault(r,{"r":r,"cases":0,"max_absolute_errors":{key:Decimal(0) for key in fields},
                "max_absolute_bad_minus_same_grid_correct":Decimal(0)})
        group["cases"]+=1
        for key in fields:group["max_absolute_errors"][key]=max(group["max_absolute_errors"][key],Decimal(c[key]).copy_abs())
        group["max_absolute_bad_minus_same_grid_correct"]=max(group["max_absolute_bad_minus_same_grid_correct"],abs(Decimal(c["bad_N8_S"])-Decimal(c["S_h"])))
        for a,b in (("H0_h","mode_H0_h"),("HL_h","mode_HL_h"),("H0_h_b","mode_H0_h_b"),("HL_h_b","mode_HL_h_b")):
            max_deposited=max(max_deposited,scaled(c[a],c[b]))
        max_wait=max(max_wait,scaled(c["q_to_N"],c["continuous"]["alpha"]))
        positive_bias+=Decimal(c["continuous"]["strict_bias"])>0
        if frac(c["b"]) in (Fraction(-1,4),Fraction(-19,80),Fraction(-17,80)):
            coordinate=(Fraction(1,5)-frac(c["b"]))/frac(c["delta"])-Fraction(1,2)
            knot_cases+=coordinate.denominator==1
        if (frac(c["nu"]),frac(c["s"]),frac(c["b"]))==(Fraction(-1,2),Fraction(1,2),Fraction(-1,4)):
            illustration.append({key:c[key] for key in ("r","J","N","h","actual_wait","bad_wait","H0_h","H0_h_b","S_h","S_h_b","bad_N8_S","H_error","H_b_error","S_error","S_b_error")}|{"continuous":c["continuous"]})
    need(node_n==14400 and fd_n==288 and positive_bias==240,"readback coordinate/positive-bias counts")
    need(max_node<=Decimal("1e-50") and max_deposited<=Decimal("1e-50") and max_wait<=Decimal("1e-50") and max_block<=Decimal("1e-50"),"retained coordinate identity tolerance")
    need(max_fd<=Decimal("1e-24"),"retained FD tolerance")
summary={"schema":"hepta-frozen-first-passage-first-result-summary-v1","status":"passed",
"source_commit":SOURCE_COMMIT,"source_manifest_sha256":SOURCE_SHA,"actual_publication_sha256":PUBLICATION_SHA,
"actual_coverage":{"main_rows":240,"grid_pairs":48,"node_pairs":7200,"saved_node_coordinates_recompared":node_n,
"derivative_cases":144,"derivative_coordinates_recompared":fd_n,"derivative_cases_at_exact_B3_knots":knot_cases,
"dense_full_FIFO_blocks":3,"FIFO_impulses":4,"positive_operators":16,"domain_rejections":11,"negative_algebra_checks":5},
"actual_named_call_counts":result["actual_named_call_counts"],
"saved_coordinate_readback":{"precision":120,"new_model_solver_exponential_calls":0,
"max_node_scaled_error":max_node,"max_deposited_scaled_error":max_deposited,"max_FD_scaled_error":max_fd,
"max_block_scaled_error":max_block,"max_wait_identity_scaled_error":max_wait,
"max_root_absolute_residual":max_root,"max_endpoint_absolute_residual":max_boundary,"max_Thomas_absolute_residual":max_thomas},
"max_errors_by_r":[by_r[r] for r in sorted(by_r)],
"fixed_dense_case_illustration":sorted(illustration,key=lambda x:x["r"]),
"cost":{"science_wall_ns":result["elapsed_ns"],"child":outer["terminal"],"outer_wall_ns_before_packaging":outer["outer_wall_ns_before_packaging"],
"transport_latency_not_counted_as_science":True,"metadata_preparation_costs_not_included_in_science_wall":True},
"bounds":["Decimal90 reference consistency; this is not an interval arithmetic certificate.",
"Frozen b and nu active transport and deterministic FIFO only; not moving-boundary/full400/NDU convergence.",
"Error ratios are diagnostics; no monotone fourfold ratio was introduced as an acceptance rule.",
"The fixed N=8 control changes physical waiting under refinement; r=1 has no waiting difference.",
"All originals retained; no source, threshold, candidate matrix, or scientific rerun was changed."]}
save("RESULT_SUMMARY.json",summary)
verification={"schema":"hepta-frozen-first-passage-retained-readback-v1","passed":True,
"original_archive":pin(archive_bytes),"original_archive_payload_files":541,"original_archive_total_members":542,
"original_archive_manifest_sha256":sha(amraw),"original_archive_members_all_SHA256_CRC_and_disk_bytes_verified":True,
"science_payload_files":sm["payload_files"],"science_total_files":len(science_names),
"tested_source_payload_files":len(source_manifest["files"]),"tested_source_total_files":len(source_manifest["files"])+1,
"actual_control_original_sha256":sha(control_raw),"readback_source":pin(source),
"recomputed_from_saved_arrays_only":{"node_coordinates":node_n,"FD_coordinates":fd_n,"deposited_coordinates":960,"block_values":3},
"no_candidate_module_imports":True,"new_model_solver_exponential_calls":0,
"private_original_archive_unchanged":True}
save("READBACK_VERIFICATION.json",verification)
public_terminal={k:terminal[k] for k in ("state","exit_code","automatic_retry","cancelled","timed_out","output_complete","output_durable","terminal_publication_confirmed","log_bytes","log_errors","log_synced","log_truncated")}
execution={"schema":"hepta-frozen-first-passage-actual-execution-public-v1","source_commit":SOURCE_COMMIT,
"source_manifest_sha256":SOURCE_SHA,"terminal_projection":public_terminal,
"projection_scope":"Original operator identifiers and transport request are omitted; complete raw control retained separately.",
"control_original_sha256":sha(control_raw),"operator_requested_limits":{k:request[k] for k in ("timeout_seconds","cpu_quota_percent","memory_max_bytes","nice")},
"actual_environment":outer["actual_environment"],"child_terminal":outer["terminal"],
"science_wall_ns":result["elapsed_ns"],"effective_cgroup_limits_separately_measured":False,
"automatic_retry":False,"new_HIA_native_model_calls":0}
save("ACTUAL_EXECUTION_PUBLIC.json",execution)
write(OUT/"RESULT.original.json",items["science/RESULT.json"])
write(OUT/"COVERAGE.original.json",items["science/COVERAGE.json"])
readme="""# 固定系数首达与 FIFO：首次资格原件

本包保留唯一首次资格的全部科学输出、冻结源码、实际 Git 发布绑定及逐成员清单。
科学源 bd714104183b16ba6d117dac911b0aaced50e9f1，清单 6a3a23a194d9670d5710526b0251fdc4ea3c35718880c08e1f4ad8d2ba041eab。
240 行、144 个导数案例、48 组离散系统、3 个完整 FIFO 块以及固定负控制均已完成。
所有保存的 14400 个节点坐标及 288 个导数比较已在只读核验中重新比较；没有重解算子或执行新模型。

数值主体是 Decimal90 参考一致性，不是严格区间证书。冻结的 b、nu 与等待时间属于自治子算子；
不能据此声称移动边界、全400模型或一般NDU已收敛。保存的误差比只是诊断，不要求每层恰好四倍。
固定队长8的错误细化在 r=1 等于正确队长，在 r>1 改变实际等待；原始各行完整保留。

publication/ROOT_ACTUAL_PUBLICATION.original.json 保持 root 的实际发布收据原字，包括该次执行授权定位。
operator RPC 的请求、宿主别名和传输记录不在此 Git 交付包；完整私有控制原件及原始私有 ZIP 保留在原目录。
原私有 ZIP 没有修改。Git 包是显式重新封装，科学与冻结源码成员逐字相同，manifest记录每个成员SHA。
"""
write(OUT/"README_ZH.md",readme.encode())
payload={}
for name,data in items.items():
    if name.startswith("science/"):payload[name]=data
    elif name.startswith("authority/source/"):payload["source/"+name[len("authority/source/"):]]=data
payload["publication/ROOT_ACTUAL_PUBLICATION.original.json"]=publication_raw
for old,new in (("stdout.original","execution/child_stdout.original"),("stderr.original","execution/child_stderr.original"),
                ("CHILD_TERMINAL.json","execution/CHILD_TERMINAL.original.json"),("OUTER_RESULT.json","execution/OUTER_RESULT.original.json")):
    payload[new]=items[old]
payload["provenance/PRIVATE_ARCHIVE_MANIFEST.original.json"]=amraw
public_names=["RESULT_SUMMARY.json","READBACK_VERIFICATION.json","ACTUAL_EXECUTION_PUBLIC.json","RESULT.original.json","COVERAGE.original.json","README_ZH.md","READ_RETAINED_RESULTS.py"]
for name in public_names:payload["readback/"+name]=(OUT/name).read_bytes()
delivery_manifest={"schema":"hepta-frozen-first-passage-git-delivery-manifest-v1",
"source_commit":SOURCE_COMMIT,"original_private_archive":pin(archive_bytes),
"payload_files":len(payload),"files":[{"path":name,**pin(data)} for name,data in sorted(payload.items())],
"science_and_source_bytes_unchanged":True,"operator_transport_omitted":True}
manifest_raw=encode(delivery_manifest)
delivery=OUT/"frozen_first_passage_fifo_first_qualification_git_v1.zip"
with zipfile.ZipFile(delivery,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,data in sorted(payload.items()):z.writestr(name,data)
    z.writestr("MANIFEST.json",manifest_raw)
with delivery.open("rb") as f:os.fsync(f.fileno())
with zipfile.ZipFile(delivery) as z:
    need(z.testzip() is None and len(z.namelist())==len(payload)+1 and set(z.namelist())==set(payload)|{"MANIFEST.json"},"delivery inventory/CRC")
    for name,data in payload.items():need(z.read(name)==data,"delivery exact original bytes")
    need(z.read("MANIFEST.json")==manifest_raw,"delivery manifest")
raw=delivery.read_bytes()
git_archive={"schema":"hepta-frozen-first-passage-git-archive-receipt-v1","filename":delivery.name,**pin(raw),
"git_blob_sha1":hashlib.sha1(b"blob "+str(len(raw)).encode()+bytes([0])+raw).hexdigest(),
"payload_files":len(payload),"total_members":len(payload)+1,"manifest_sha256":sha(manifest_raw),
"all_members_SHA256_CRC_and_original_bytes_verified":True,"private_original_archive":pin(archive_bytes),
"operator_transport_omitted":True,"actual_publication_original_retained":True,"new_scientific_runs":0}
save("GIT_ARCHIVE.json",git_archive);public_names.append("GIT_ARCHIVE.json")
groups=[];current=[]
for name in public_names:
    item={"path":GIT_PREFIX+name,"content":(OUT/name).read_text()}
    candidate={"files":[*current,item]}
    if len(encode(candidate))>55000:
        need(bool(current),"individual publication item exceeds cap");groups.append(current);current=[]
    current.append(item)
if current:groups.append(current)
public_groups=[]
for i,entries in enumerate(groups,1):
    name="PUBLICATION_GROUP_%02d.json"%i;raw=encode({"files":entries})
    need(len(raw)<=55000,"publication group cap");write(OUT/name,raw)
    public_groups.append({"filename":name,**pin(raw),"files":len(entries)})
handoff={"schema":"hepta-frozen-first-passage-first-result-handoff-v1","status":"original_qualification_and_readback_passed",
"source_commit":SOURCE_COMMIT,"source_manifest_sha256":SOURCE_SHA,
"git_archive":git_archive,"public_groups":public_groups,"public_files":public_names,
"original_private_archive_unchanged":True,"readonly_work":"file/ZIP hashes, saved-array comparisons and packaging; no model/solver/exp rerun",
"original_operator_completion_sha256":sha(control_raw)}
save("RESULT_HANDOFF.json",handoff)
print(json.dumps(handoff,sort_keys=True))
