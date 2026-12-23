import hashlib,io,json,lzma,os,stat,sys,zipfile
from fractions import Fraction as Q
from pathlib import Path
os.umask(0o077)
spec=json.load(sys.stdin);B=Path(spec["base"]);A=B/"heldout_fixed_pair_independent_audit_first_v1";F=B/"heldout_fixed_pair_eval_v1";seen={}
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def stamp(s):return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))
def read(p,cap=67108864):
    p=Path(p);s=p.lstat();assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and 0<=s.st_size<=cap
    with p.open("rb") as f:
        assert stamp(os.fstat(f.fileno()))==stamp(s);b=f.read(cap+1);assert stamp(os.fstat(f.fileno()))==stamp(s)
    assert len(b)==s.st_size and stamp(p.lstat())==stamp(s);seen[str(p)]={**ident(b),"stat":stamp(s)};return b
def pinread(p,pin):
    b=read(p);assert ident(b)=={k:pin[k] for k in ("bytes","sha256")},str(p);return b
def doc(p):return json.loads(read(p))
def paths(root):
    result=set()
    for parent,dirs,files in os.walk(root,followlinks=False):
        for n in dirs:assert stat.S_ISDIR((Path(parent)/n).lstat().st_mode)
        for n in files:result.add((Path(parent)/n).relative_to(root).as_posix())
    return result
def zipcheck(raw,count,total):
    z=zipfile.ZipFile(io.BytesIO(raw));names=z.namelist()
    assert len(names)==len(set(names))==count and sum(x.file_size for x in z.infolist())==total
    assert all(not n.startswith("/") and all(x not in ("",".","..") for x in n.split("/")) for n in names)
    assert z.testzip() is None
    data={n:z.read(n) for n in names};z.close();return data
pack=pinread(B/"heldout_fixed_pair_independent_audit_first_v1.complete_originals.private.zip",spec["audit_pack"])
packed=zipcheck(pack,101,18229836);index_raw=packed["PACK_INDEX.private.json"];assert ident(index_raw)==spec["audit_index"]
index=json.loads(index_raw);assert len(index["files"])==100 and set(packed)==set(index["files"])|{"PACK_INDEX.private.json"}
for n,item in index["files"].items():assert ident(packed[n])==item["identity"] and pinread(item["source"],item["identity"])==packed[n]
audit_names={n.removeprefix("audit/") for n in packed if n.startswith("audit/")}
assert len(audit_names)==84 and sum(len(packed["audit/"+n]) for n in audit_names)==18134777 and paths(A)==audit_names
manifest=doc(A/"OUTPUT_MANIFEST.json")
assert len(manifest["files"])==82 and manifest["actual_files"]==82 and manifest["actual_bytes"]==18107872
assert audit_names==set(manifest["files"])|{"OUTPUT_MANIFEST.json","TERMINAL.private.json"}
for n,p in manifest["files"].items():pinread(A/n,p);assert p["write_status"]=="complete"
terminal=doc(A/"TERMINAL.private.json");result=doc(A/"RESULT.private.json")
assert terminal["passed"] and terminal["source_manifest_sha256"]==spec["reader_manifest"]
assert result["passed"] is False and result["completion_state"]=="pending_finalization" and result["numerical_checks_passed"] is True and result["errors"]==[]
assert len(result["checks"])==11 and all(x["passed"] for x in result["checks"].values())
for prefix in ("SOURCE","INPUTS"):
    before=doc(A/(prefix+"_BEFORE.json"));after=doc(A/(prefix+"_AFTER.json"));assert after["complete"] and before==after["observations"]
reader_before=doc(A/"SOURCE_BEFORE.json")
assert len(reader_before)==39
for n,p in reader_before.items():pinread(Path(spec["reader_root"])/n,p)
for n,p in spec["runtime_sources"].items():pinread(Path(spec["runtime_root"])/n,p)
assert len(spec["runtime_sources"])==35
native=doc(F/"originals/precollect/native_status_local.stdout.original.json")
native_manifest=doc(F/"originals/precollect/native_artifact_manifest.original.json")
assert native["state"]=="succeeded" and native["submit_attempts"]==1 and native["cloud_execution_stopped"] is True
nr=native["cloud_receipt"];assert nr["exit_code"]==0 and nr["cloud_process_group_alive"] is False
assert nr["artifact_manifest_sha256"]==ident(read(F/"originals/precollect/native_artifact_manifest.original.json"))["sha256"]
assert native_manifest["errors"]==[] and len(native_manifest["entries"])==30 and native_manifest["job_id"]==native["job_id"]
collection=doc(F/"originals/precollect/COLLECTION_COMPLETE.private.json")
for rootname in ("precollect","retention_mirror"):
    root=F/"originals"/rootname
    assert doc(root/"COLLECTION_COMPLETE.private.json")==collection
    assert paths(root/"files")==set(native_manifest["entries"])
    for n,p in native_manifest["entries"].items():pinread(root/"files"/n,{"bytes":p["size"],"sha256":p["sha256"]})
    raw=pinread(root/"fixed_pair_eval_results.original.zip",spec["science_zip"])
    assert raw==b"".join(read(root/"files"/("natural-result-%02d.zip.part"%j)) for j in range(24))
    xr=pinread(root/"fixed_pair_eval_results.original.zip.xz",spec["science_xz"])
    dec=lzma.LZMADecompressor(memlimit=67108864);decoded=dec.decompress(xr,max_length=spec["science_zip"]["bytes"]+1)
    assert dec.eof and dec.unused_data==b"" and decoded==raw
    assert pinread(root/"ARTIFACT_GATE.stdout.original.json",spec["transport_gate"])==read(F/"originals/precollect/ARTIFACT_GATE.stdout.original.json")
science=zipcheck(raw,388,14137541)
assert pinread(A/"originals/scientific.zip",spec["science_zip"])==raw
for x in native["private_inputs"]["files"]:pinread(Path(spec["private_input_root"])/x["name"],x)
assert len(native["private_inputs"]["files"])==6
operator=pinread(F/"collection_operator_complete_v2.originals.private.zip",spec["operator_zip"])
assert pinread(F/"collection_operator_retention_mirror_v2/ORIGINALS.private.zip",spec["operator_zip"])==operator
operator_members=zipcheck(operator,123,1378858)
collect_raw=pinread(F/"collection_operator_complete_v2/collect/stdout.original.txt",spec["collect_stdout"])
assert collect_raw==bytes.fromhex(spec["collect_stdout_hex"])
collect=json.loads(collect_raw);assert collect["ok"] is True
c=collect["result"];release=c["receipts"]["release"]
assert c["state"]=="COLLECTED" and release["phase"]=="released" and release["owned_kernel"] and release["owned_runtime"]
assert release["release_submit_attempts"]==release["kernel_submit_attempts"]==release["runtime_submit_attempts"]==1
ordinary={x["name"]:{k:x[k] for k in ("bytes","sha256")} for x in c["outputs"]["files"]}
for n,v in c["outputs"]["logs"].items():ordinary[n]={k:v[k] for k in ("bytes","sha256")}
assert ordinary==collection["original_artifacts"]
assert not c["outputs"]["missing_expected_artifacts"]
for label in ("audit","gate","collect"):
    ns=spec["native_status"][label]
    assert ns["state"]=="succeeded" and ns["exit_code"]==0 and ns["output_complete"] and ns["output_durable"] and not ns["timed_out"]
    for stream in ("stdout","stderr"):
        value=bytes.fromhex(spec["native_logs"][label][stream])
        assert ns["log_bytes"][stream]["stored"]==ns["log_bytes"][stream]["seen"]==len(value)
        assert ns["log_synced"][stream] and not ns["log_truncated"][stream] and ns["log_errors"][stream] is None
        assert stream!="stderr" or value==b""
    if label!="collect":
        assert packed["operator/"+label.upper()+"_NATIVE_STDOUT.original.txt"]==bytes.fromhex(spec["native_logs"][label]["stdout"])
        assert json.loads(bytes.fromhex(spec["native_logs"][label]["stdout"]))["passed"] is True
def ratio(v):return Q(int(v[0]),int(v[1])) if type(v) is list else Q(int(v["numerator"]),int(v["denominator"]))
def pair(q):return [str(q.numerator),str(q.denominator)]
summaries={};tables={}
for label in ("initial","head8"):
    summaries[label]=doc(A/"checks"/(label+".json"))["summary"]["pooled"]
    tables[label]=doc(A/"pairing"/label/"MATRICES.json")["tables"]
    for metric,t in tables[label].items():
        mat=[[ratio(v) for v in row] for row in t["matrix"]];assert len(mat)==8 and all(len(row)==8 for row in mat)
        d=sum(mat[i][i] for i in range(8))/8;b=sum(mat[i][j] for i in range(8) for j in range(8) if i!=j)/56
        assert d==ratio(t["D"]) and b==ratio(t["B"]) and d-b==ratio(t["Delta"])
        assert (d+7*b)/8==ratio(t["uniform_permutation_mean"]) and 7*(d-b)/8==ratio(t["diagonal_minus_uniform"])
        expected=summaries[label]["exact_expectations"]["G"] if metric=="G" else summaries[label]["exact_modal_quality"][("text","image","audio","video").index(metric)]
        assert d==ratio(expected)
paired=doc(A/"checks/paired.json");delta=paired["pooled"]
for k,v in delta["exact_expectation_changes"].items():
    assert ratio(v)==ratio(summaries["head8"]["exact_expectations"][k])-ratio(summaries["initial"]["exact_expectations"][k])
a=summaries["initial"]["ce_interval"];b=summaries["head8"]["ce_interval"]
bounds=[ratio(b["lower"])-ratio(a["upper"]),ratio(b["upper"])-ratio(a["lower"])]
assert list(map(ratio,delta["CE_difference"]["quantized_interval"]))==bounds
assert list(map(ratio,delta["CE_difference"]["unquantized_interval"]))==[bounds[0]-Q(1,2**32),bounds[1]+Q(1,2**32)]
assert ratio(tables["head8"]["text"]["Delta"])==Q(46046691,13243310080)
assert paired["optimizer_updates"]==0 and paired["candidate_selected"] is False and paired["controls"]["passed"]
snapshot=dict(seen)
for p,value in snapshot.items():read(p);assert seen[p]==value
assert paths(A)==audit_names
report={"previous_root_review_attempt":spec["previous_attempt"],"schema":"fixed-pair-eval-root-complete-original-review-v1","passed":True,
 "audit_archive":spec["audit_pack"],"audit_members":101,"audit_files":84,"audit_raw_bytes":18134777,
 "science_archive":spec["science_zip"],"science_members":388,"science_member_bytes":14137541,
 "operator_archive":spec["operator_zip"],"operator_members":123,"operator_raw_bytes":1378858,
 "both_native30_and_ZIP_and_XZ_copies_fully_read":True,"all_audit_members_match_original_current_bytes":True,
 "all_archive_CRC_and_namespace_checked":True,"current_reader_sources":39,"current_runtime_sources":35,"unchanged_private_inputs":6,
 "all_observed_input_bytes_and_stat_unchanged":True,"native_audit_gate_and_collect_exit0_directly_observed":True,
 "native_science_stopped_exit0":True,"science_submit_attempts":1,"router_state":"COLLECTED","owned_resources_released":True,
 "all10_tables_640_cells_exact_aggregate_arithmetic_recomputed":True,"paired_exact_differences_and_Q32_bounds_recomputed":True,
 "text_pairing_Delta":pair(ratio(tables["head8"]["text"]["Delta"])),"CE_unquantized_difference":[pair(x) for x in map(ratio,delta["CE_difference"]["unquantized_interval"])],
 "model_codec_encoder_actor_audit_or_qualification_rerun":False,"provider_calls":0,"files_fully_read":len(seen)}
out=Path(spec["output"]);assert out.resolve()==out and not out.exists();out.mkdir(mode=0o700)
members={"audit":{k:ident(v) for k,v in packed.items()},"science":{k:ident(v) for k,v in science.items()},"operator":{k:ident(v) for k,v in operator_members.items()}}
files={"ROOT_COLLECTION.json":(json.dumps(report,sort_keys=True,indent=2)+"\n").encode(),"ROOT_COLLECTION_SOURCE.py":spec["source"].encode(),"REQUEST.private.json":(json.dumps(spec,sort_keys=True,indent=2)+"\n").encode(),"ALL_MEMBER_IDENTITIES.private.json":(json.dumps(members,sort_keys=True,indent=2)+"\n").encode()}
files["FIRST_ROOT_REVIEW_FAILURE.private.json"]=(json.dumps(spec["previous_attempt_originals"],sort_keys=True,indent=2)+"\n").encode()
ids={}
for name,value in files.items():
    with (out/name).open("xb") as f:assert f.write(value)==len(value);f.flush();os.fsync(f.fileno())
    assert (out/name).read_bytes()==value;ids[name]={**ident(value),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(value)).encode()+b"\0"+value).hexdigest()}
fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps({"passed":True,"files":ids,"native30_copies":2,"audit_members":101,"science_members":388,"operator_members":123,"files_fully_read":len(seen)},sort_keys=True))
