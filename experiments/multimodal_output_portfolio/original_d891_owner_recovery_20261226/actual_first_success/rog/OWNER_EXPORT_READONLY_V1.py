"""Read-only original accepted owner export. Standard library; no model import."""
import ast, hashlib, io, json, math, os, stat, struct, sys, time, traceback, zipfile
from pathlib import Path
PLAN=json.loads("{\"schema\":\"natural400.original-owner-readonly-export.plan.v1\",\"root\":\"/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2\",\"output\":\"/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/owner_export_readonly_v1\",\"owner\":\"d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3\",\"result_commit\":\"e7106124bdf9aa75a50d07619d4819e454976270\",\"capture_name\":\"snapshot_001114_selected_complete_owner_after_cohort_gate\",\"first_pair_commit\":\"e685de02db9d23c5176fb324938e65aca83c4a48\",\"c0_commit\":\"6499e7e47052e0f1b1ea3f1eebc6dce7395df592\",\"c0_source_manifest\":\"59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551\",\"inputs\":{\"N2_INPUT_WORDS.npz\":{\"path\":\"/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/first_qualification_q1/science/N2_INPUT_WORDS.npz\",\"bytes\":6668430,\"sha256\":\"baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff\"},\"N2_INPUT_BINDING.json\":{\"path\":\"/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/first_qualification_q1/science/N2_INPUT_BINDING.json\",\"bytes\":1708666,\"sha256\":\"2c7f22109ae534fe1407e57e786e470995fbb4ca643889460927d65ea4fec2e1\"},\"FIRST_RECOVERY_ACTUAL_HANDOFF.json\":{\"path\":\"/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/FIRST_RECOVERY_ACTUAL_HANDOFF.json\",\"bytes\":7579,\"sha256\":\"ec9f99303cd224568146c8ce6887e805d24cf55a85c3cf784a3a6b272a58cdeb\"},\"ACCEPTED_TEXT_BINDING.json\":{\"path\":\"/home/qian-qi/work/ndu-natural400-accepted-text-pair-29c21622-20261226-v1/first_evaluation_v1/source/ACCEPTED_TEXT_BINDING.json\",\"bytes\":16066,\"sha256\":\"28b7ef8619e2237eb6fd2df53f9714cc8b5c790b9c1dbc56847340c958c41860\"},\"SELECTED_OWNER_RETURNED.json\":{\"path\":\"/home/qian-qi/work/ndu-natural400-accepted-text-pair-29c21622-20261226-v1/first_evaluation_v1/science/SELECTED_OWNER_RETURNED.json\",\"bytes\":4459,\"sha256\":\"5c9d6c1b083804c5f4cb0578c305320239cd4d3e987d268e9e62d64b6a68bfe6\"},\"SELECTED_INPUT_RETURNED.json\":{\"path\":\"/home/qian-qi/work/ndu-natural400-accepted-text-pair-29c21622-20261226-v1/first_evaluation_v1/science/SELECTED_INPUT_RETURNED.json\",\"bytes\":1139,\"sha256\":\"90493206fea1dfca2c494a6c370b807bab8d61076e6090546de72112f9befcd8\"},\"integration_compact.py\":{\"path\":\"/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/source/validation/integration_compact.py\",\"bytes\":2086,\"sha256\":\"07cf5d0638089f57653a2120952f344456d63ca9ac93c4f6c124edd1c0c77db9\"},\"integration_inputs.py\":{\"path\":\"/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/source/validation/integration_inputs.py\",\"bytes\":10612,\"sha256\":\"9a473f088f408703fe3acf6bfbc0ffcd981e4a1029d66176825369253f0e1064\"}},\"source_seal_reference\":{\"common\":{\"bytes\":1156,\"sha256\":\"93cfa8cc2da4a19aeeab2a8f9c4025a518aa79a8c5a5f62ce426c0ec10875e97\"},\"input\":{\"bytes\":4190,\"sha256\":\"ced51b28683a7510bbb725cb944d7845c04cd1e3abe2d4807762acf5bb848cff\"},\"heads\":{\"bytes\":4196,\"sha256\":\"5e38f2c8270d3a8a84257f40c154cfccca7f2d834f3814a295b1bcb80e52bdeb\"},\"core\":{\"bytes\":17327,\"sha256\":\"b9274cfb390e58426f4cb7bda9012594b5d14a2a401f7ce8abe72c250188a327\"}}}")
OUT=Path(PLAN["output"])
START=time.monotonic()
JOB=os.environ.get("HEPTA_RUNTIME_JOB_ID")
rows=[]
read_records=[]
errors=[]
CREATED=False
def need(test,message):
    if not test:raise ValueError(message)
def gate():
    if time.monotonic()-START>45:raise TimeoutError("Read-only export 45s work deadline")
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canon(value):return (json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError("Duplicate JSON key")
            result[k]=v
        return result
    def bad(value):raise ValueError("Nonfinite JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def put(name,raw):
    need(type(raw) is bytes and len(raw)<=32<<20,"Bounded complete write")
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        v=memoryview(raw)
        while v:
            n=os.write(fd,v)
            if n<=0:raise OSError("Short write without progress")
            v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if p.read_bytes()!=raw:raise OSError("Written original failed readback")
    return {"name":name,**identity(raw)}
def read_original(name,wanted):
    gate();p=Path(wanted["path"])
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    chunks=[]
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"Regular single-link input")
        need(0<=before.st_size<=16<<20,"Bounded input")
        while True:
            part=os.read(fd,65536)
            if not part:break
            chunks.append(part)
            if sum(map(len,chunks))>16<<20:raise ValueError("Input byte cap")
        after=os.fstat(fd)
        raw=b"".join(chunks)
        rec=put("originals/"+name,raw)
        read_records.append({"input":wanted,"saved":rec})
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
             "Input changed during read")
        need(identity(raw)=={k:wanted[k] for k in ("bytes","sha256")},"Fixed original identity differs: "+name)
        return raw
    except BaseException:
        if chunks and not (OUT/"originals"/name).exists():
            try:put("originals/"+name+".partial",b"".join(chunks))
            except BaseException as exc:errors.append({"stage":"preserve_read_partial","type":type(exc).__name__,"message":str(exc)})
        raise
    finally:os.close(fd)
def npy(raw):
    need(raw[:6]==b"\x93NUMPY","NPY magic")
    version=tuple(raw[6:8])
    if version==(1,0):hlen=struct.unpack("<H",raw[8:10])[0];start=10
    elif version==(2,0):hlen=struct.unpack("<I",raw[8:12])[0];start=12
    else:raise ValueError("Only original v1/v2 NPY")
    need(hlen<=4096 and start+hlen<=len(raw),"Bounded NPY header")
    header=ast.literal_eval(raw[start:start+hlen].decode("latin1"))
    need(type(header) is dict and set(header)=={"descr","fortran_order","shape"},"Exact NPY header fields")
    need(header["descr"]=="<f8" and header["fortran_order"] is False,"Original C-order little-endian F64")
    shape=header["shape"]
    need(type(shape) is tuple and 1<=len(shape)<=3 and all(type(n) is int and n>=0 for n in shape),"Finite dimension tuple")
    count=math.prod(shape)
    need(count<=2_000_000 and len(raw)==start+hlen+count*8,"Exact NPY byte length")
    return shape,raw[start+hlen:]
def seal(domain,items):
    h=hashlib.sha256(domain.encode("ascii")+b"\0")
    for name,shape,raw in items:
        h.update(name.encode("ascii")+b"\0"+repr(shape).encode("ascii")+b"\0");h.update(raw)
    return h.hexdigest()
def main():
    global CREATED
    OUT.mkdir(mode=0o700,exist_ok=False)
    CREATED=True
    put("PLAN.original.json",canon(PLAN))
    put("READONLY_SCRIPT.original.py",Path(__file__).read_bytes())
    put("ADMISSION.json",canon({"schema":"natural400.original-owner-readonly-export.admission.v1","job_id":JOB,
         "normal_work_seconds":60,"internal_work_seconds":45,"new_models":0,"new_targets":0,
         "source_modules_imported":False,"allowed_inputs":PLAN["inputs"]}))
    raw={name:read_original(name,wanted) for name,wanted in PLAN["inputs"].items()}
    n2=parse(raw["N2_INPUT_BINDING.json"]); prior=parse(raw["FIRST_RECOVERY_ACTUAL_HANDOFF.json"])
    accepted=parse(raw["ACCEPTED_TEXT_BINDING.json"]); returned=parse(raw["SELECTED_OWNER_RETURNED.json"])
    selected=parse(raw["SELECTED_INPUT_RETURNED.json"])
    need(prior["status"]=="PASSED" and prior["normal_job_id"]=="1a2b3a79631-d253-32b1a"
         and prior["commit"]==PLAN["c0_commit"] and prior["source_manifest_sha256"]==PLAN["c0_source_manifest"],
         "Original successful C0 source/normal gate")
    need(prior["normal"]["exit_code"]==0 and prior["normal"]["complete"] is True
         and prior["normal"]["durable"] is True and prior["normal"]["stderr_bytes"]==0
         and prior["normal"]["timed_out"] is False and prior["normal"]["truncated"] is False,
         "Original C0 normal success")
    compact=prior["summary"]["compact"]
    need(compact["npz"]==identity(raw["N2_INPUT_WORDS.npz"]) and compact["binding"]==identity(raw["N2_INPUT_BINDING.json"])
         and compact["members"]==63 and compact["parameter_words"]==825327,"Original successful compact pins")
    need(n2["schema"]=="ndu.native-c0.compact-N2-input.v1" and n2["npz"]==identity(raw["N2_INPUT_WORDS.npz"])
         and n2["owner_identity"]==PLAN["owner"] and n2["parameter_words"]==825327
         and n2["new_model_target_or_eval_calls"]==0,"Original exact N2 words binding")
    need(accepted["published_result_commit"]==PLAN["result_commit"] and accepted["selected_owner"]==PLAN["owner"]
         and accepted["selected_owner_capture"]==PLAN["capture_name"]
         and selected["selected_owner"]==PLAN["owner"] and returned["owner_identity"]==PLAN["owner"],
         "Original accepted and paired owner chain")
    frame=accepted["files"]["science/records/RETURNS.frames"]
    need(selected["frames"]==frame and selected["source_manifest"]==accepted["source_manifest"]
         and selected["source_commit"]==accepted["source_commit"],"Original source/capture aggregate chain")
    need(returned["all_parameter_words"]==accepted["selected_parameters"],"e710 and paired original block hashes agree")
    prov=n2["provenance"]
    need(prov["original_owner"]==PLAN["owner"] and prov["original_contexts"]==8
         and prov["selected_rows"]==[0,1] and prov["source_role_train_only"] is True
         and prov["new_old_model_or_C0_calls"]==0 and prov["targets_decoded"] is False
         and prov["eval_paths_opened"]==0,"Original N2 provenance scope")
    need(set(prov["captures"])=={"snapshot_000884_same_owner_dynamic_actual_tree",
         "snapshot_003659_same_owner_dynamic_actual_objective"},"Complete original paired capture names")
    ishapes={"stem_w":(4,4,768),"stem_b":(4,4),"fusion_w":(5,20),"fusion_b":(5,)}
    hshapes={n:s for m,d in enumerate((16448,3072,16000,12288))
             for n,s in (("head_w"+str(m),(d,16)),("head_b"+str(m),(d,)))}
    cshapes={"body":(76,),"adapter":(8,6),"driver_raw":(2,5),"actor_w":(15,3),"actor_b":(3,)}
    shapes={**ishapes,**hshapes,**cshapes}; names=tuple(shapes)
    need(n2["parameter_names"]==list(names),"Original parameter order")
    other=("kernel_weight","kernel_bias","embedding","missing")+tuple(n+"_%02d"%j for j in range(21) for n in ("gross","moment"))
    member_names={n+".npy" for n in names+other}
    values={};member_meta={}
    with zipfile.ZipFile(io.BytesIO(raw["N2_INPUT_WORDS.npz"])) as z:
        infos=z.infolist()
        need(len(infos)==63 and len({x.filename for x in infos})==63 and {x.filename for x in infos}==member_names,
             "Original exact 63 NPZ members")
        need(sum(x.file_size for x in infos)<=16<<20 and all(not(x.flag_bits&1) and not x.is_dir() for x in infos),
             "Original NPZ full expansion cap")
        for info in infos:
            gate();data=z.read(info);name=info.filename[:-4];shape,words=npy(data)
            meta=n2["arrays"][name]
            need(meta=={"dtype":"<f8","shape":list(shape),"bytes":len(words)},"Original array metadata agrees")
            member_meta[info.filename]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
                 "raw_bytes":len(words),"raw_F64_sha256":hashlib.sha256(words).hexdigest(),"shape":list(shape),"dtype":"<f8"}
            if name not in shapes:continue
            need(shape==shapes[name],"Original parameter shape")
            descriptor={"dtype":"<f8","shape":list(shape),"raw_bytes":len(words),"words":len(words)//8,
                        "c_order_sha256":hashlib.sha256(words).hexdigest()}
            need(descriptor==accepted["selected_parameters"][name],"Original e710 raw F64 hash differs: "+name)
            cap=16 if name in cshapes else 4
            for (v,) in struct.iter_unpack("<d",words):
                need(math.isfinite(v) and abs(v)<=cap,"Original finite parameter box")
            dest=("head"+name[-1]+"_"+("w" if "_w" in name else "b")) if name.startswith("head_") else name
            item=put("parameters/"+dest+".npy",data)
            rows.append({"parameter_id":dest,"dtype":"<f8","shape":list(shape),"file":item,
                 "source_npz_member":info.filename,"source_npz_member_sha256":member_meta[info.filename]["sha256"],
                 "raw_F64_sha256":descriptor["c_order_sha256"],"raw_bytes":len(words),"words":len(words)//8})
            values[name]=(shape,words)
    need(len(rows)==17 and sum(r["words"] for r in rows)==825327,"Complete seventeen blocks")
    # np.savez preserves its original dict order; export uses canonical declaration order regardless.
    byname={r["source_npz_member"][:-4]:r for r in rows}
    ordered=[byname[n] for n in names]
    input_id=seal("natural400.input.weights.v1",[(n,*values[n]) for n in ishapes])
    head_id=seal("natural400.head.owner.v1",[(label,*values[n]) for m in range(4)
                 for label,n in (("weight"+str(m),"head_w"+str(m)),("bias"+str(m),"head_b"+str(m)))])
    owner_id=seal("natural400.core.owner.v1:"+input_id+":"+head_id,[(n,*values[n]) for n in cshapes])
    need(input_id==n2["input_owner_identity"] and head_id==n2["head_owner_identity"] and owner_id==PLAN["owner"],
         "Exact standard-library owner seal reconstruction")
    chain={"original_accepted_result":{"commit":PLAN["result_commit"],"source_commit":accepted["source_commit"],
        "source_manifest":accepted["source_manifest"],"owner":PLAN["owner"],"capture_name":PLAN["capture_name"],
        "aggregate_frame":frame,"accepted_binding":identity(raw["ACCEPTED_TEXT_BINDING.json"]),
        "all_17_original_raw_hashes_matched":True},
        "paired372":{"result_commit":PLAN["first_pair_commit"],"selected_owner_returned":identity(raw["SELECTED_OWNER_RETURNED.json"]),
        "selected_input_returned":identity(raw["SELECTED_INPUT_RETURNED.json"]),"all_17_original_raw_hashes_matched":True,
        "tree_objective_and_aggregate_provenance":prov},
        "c0_compact":{"result_source_commit":PLAN["c0_commit"],"source_manifest":PLAN["c0_source_manifest"],
        "original_success_job":"1a2b3a79631-d253-32b1a","success_handoff":identity(raw["FIRST_RECOVERY_ACTUAL_HANDOFF.json"]),
        "npz":PLAN["inputs"]["N2_INPUT_WORDS.npz"],"binding":PLAN["inputs"]["N2_INPUT_BINDING.json"],
        "source_modules":{n:identity(raw[n]) for n in ("integration_compact.py","integration_inputs.py")},
        "all_63_members_CRC_SHA_checked":True,"all_17_members_copied_exactly":True,
        "full_parameter_words":825327,"original_two_rows_limit_is_not_a_parameter_subset":True},
        "export_scope":"No initializer, ndarray factory, old Tree construction, model, head, codec, C0, target or evaluation call. Seals and words only. Original result authorities inherited from root-reviewed successful source records."}
    manifest={"schema":"natural400.frozen-accepted-owner-export.v1","owner_identity":owner_id,
      "parameters":ordered,"origin":{"result_commit":PLAN["result_commit"],"capture_name":PLAN["capture_name"],
      "source_manifest_sha256":accepted["source_manifest"],"original_frame_sha256":frame["sha256"]},
      "original_F64_values_preserved":True,"NPY_headers_are_new_transport_not_claimed_old_file_bytes":False,
      "NPY_transport_header_origin":"Exact original C0 NPZ NPY member bytes. The e710 source was typed frames, not NPY files.",
      "initializer_or_model_replayed":False,"transport_provenance_chain":chain}
    mrec=put("OWNER_EXPORT_MANIFEST.json",canon(manifest))
    put("SOURCE_CHAIN.json",canon(chain));put("ALL_63_NPZ_MEMBER_IDENTITIES.json",canon(member_meta))
    authority={"owner_identity":owner_id,"result_commit":PLAN["result_commit"],"capture_name":PLAN["capture_name"],
       "original_frame_sha256":frame["sha256"],"all_original_parameters_verified":True}
    put("OWNER_INPUT_BINDING.proposed.json",canon({"root":str(OUT),"manifest":mrec,"root_capture_authority":authority}))
    report={"schema":"natural400.original-owner-readonly-export.result.v1","status":"PASSED","job_id":JOB,
      "owner_identity":owner_id,"input_owner_identity":input_id,"head_owner_identity":head_id,
      "owner_export_manifest":mrec,"parameter_blocks":17,"parameter_words":825327,"parameter_raw_bytes":6602616,
      "npz_members_verified":63,"npz_headers_copied_without_reencoding":True,"blocks":ordered,
      "source_chain_file":"SOURCE_CHAIN.json","root_original_capture_authority_required_before_actual_generation":True,
      "new_model_target_eval_or_initializer_calls":0,"third_party_imports":0,
      "all_original_F64_raw_hashes_equal_e710_and_paired372":True,"elapsed_seconds":time.monotonic()-START}
    put("RESULT.json",canon(report))
    return report

report=None
try:
    report=main()
except BaseException as exc:
    errors.append({"stage":"export","type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
    if CREATED:
        try:put("FAILURE.json",canon({"errors":errors,"read_records":read_records,"completed_blocks":rows,
             "elapsed_seconds":time.monotonic()-START,"new_model_calls":0}))
        except BaseException as failure:errors.append({"stage":"preserve_failure","type":type(failure).__name__,"message":str(failure)})
finally:
    if CREATED:
        try:put("PROCESS.json",canon({"status":"PASSED" if report is not None and not errors else "FAILED",
             "errors":errors,"complete_input_reads":read_records,"job_before":JOB,
             "job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"elapsed_seconds":time.monotonic()-START,
             "scope":"Read-only originals; no model/encoder/target operations"}))
        except BaseException as exc:errors.append({"stage":"process","type":type(exc).__name__,"message":str(exc)})
    archive_record=None
    if CREATED:
        try:
            ap=OUT.parent/"owner_export_readonly_v1.transport.zip"
            names=[p.relative_to(OUT).as_posix() for p in sorted(OUT.rglob("*")) if p.is_file()
                  and not p.relative_to(OUT).as_posix().startswith("originals/")]
            inventory={n:identity((OUT/n).read_bytes()) for n in names}
            put("TRANSPORT_MANIFEST.json",canon(inventory));names.append("TRANSPORT_MANIFEST.json")
            with zipfile.ZipFile(ap,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for n in names:z.write(OUT/n,n)
            fd=os.open(ap,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
            with zipfile.ZipFile(ap) as z:
                need(len(z.infolist())==len(names) and set(z.namelist())==set(names),"Transport member set")
                for n in names:
                    got=z.read(n)
                    expected=identity((OUT/n).read_bytes()) if n=="TRANSPORT_MANIFEST.json" else inventory[n]
                    need(identity(got)==expected,"Complete transport CRC/SHA readback")
            archive_record={"path":str(ap),**identity(ap.read_bytes()),"members":len(names),"all_member_CRC_SHA_checked":True}
        except BaseException as exc:errors.append({"stage":"transport_archive","type":type(exc).__name__,"message":str(exc)})
    receipt={"schema":"natural400.original-owner-readonly-export.receipt.v1",
       "status":"PASSED" if report is not None and not errors else "FAILED","errors":errors,
       "archive":archive_record,"output":str(OUT),"job_id":JOB,"new_model_calls":0,
       "manifest":None if report is None else report["owner_export_manifest"]}
    if CREATED:
        try:put("RECEIPT.json",canon(receipt))
        except BaseException as exc:errors.append({"stage":"receipt","type":type(exc).__name__,"message":str(exc)})
    print(json.dumps({"status":"PASSED" if report is not None and not errors else "FAILED",
       "output":str(OUT),"archive":archive_record,"errors":errors},sort_keys=True),flush=True)
    if errors:sys.stderr.write(json.dumps(errors,sort_keys=True)+"\n")
sys.exit(0 if report is not None and not errors else 1)
