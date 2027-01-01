import ast,base64,hashlib,io,json,os,resource,signal,stat,struct,sys,time,zipfile
BASE="/home/qian-qi/.local/state/hepta-compute/jobs/8b2b7cc1cc9f99e738ed2a7dcee856e11199616c367c04746ff625070bdca0e9/outputs/artifacts/pft971240_joint76_retention64_v1/"
ARCHIVE=(26850365,"1c908c6393934978ee0b18d0d3be9ee722f6442444a39f8ca2afed814f1db4c8")
OP=(12988,"33aa1795d08f687c6b056c32c38ec416834d9148109ee60d9d7c1091c9fec3ce")
FREEZE=(3431,"8c3bf01919004ae859b3d190ecc7acc236f7d66163768ccd0586fc2e2b19e1fe")
BODY={"bytes":7776,"sha256":"61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744"}
CANDIDATE={"bytes":1536,"sha256":"3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"}
COUNT={"files_attempted":0,"files_returned":0,"file_bytes_returned":0,"hashes":0,"hash_bytes":0,"zip_members_read":0,"zip_payload_bytes":0,"npz_archives":0,"npy_headers":0,"hidden_words_checked_finite":0,"hidden_pair_bytes_compared":0,"hidden_pairs":0,"model_calls":0,"tokenizer_calls":0,"gate_calls":0,"NPZ_writes":0}
START=time.monotonic()
OUTPUT=0
def need(ok,code):
    if not ok: raise ValueError(code)
def pin(raw):
    COUNT["hashes"]+=1;COUNT["hash_bytes"]+=len(raw)
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def match(raw,want,label):
    if type(want) is tuple:want={"bytes":want[0],"sha256":want[1]}
    got=pin(raw);need(got==want,label);return got
def read_file(name,binding):
    COUNT["files_attempted"]+=1
    fd=os.open(BASE+name,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_size==binding[0],"FILE_SHAPE_"+name)
        with os.fdopen(fd,"rb") as f:
            fd=None;raw=f.read(binding[0]+1)
            COUNT["files_returned"]+=1;COUNT["file_bytes_returned"]+=len(raw)
            after=os.fstat(f.fileno())
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"FILE_CHANGED_"+name)
        match(raw,binding,"FILE_SHA_"+name);return raw
    finally:
        if fd is not None:os.close(fd)
def pairs(xs):
    d={}
    for k,v in xs:need(k not in d,"DUPLICATE_JSON_KEY");d[k]=v
    return d
def parse(raw):
    def bad(x):raise ValueError("NONFINITE_JSON")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=bad)
def emit(value):
    global OUTPUT
    raw=(json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n").encode("utf-8")
    need(OUTPUT+len(raw)<=2097152,"STDOUT_CAP")
    OUTPUT+=len(raw);sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
def roster(z,limit,stored):
    es=z.infolist();need(len(es)<=limit and len({e.filename for e in es})==len(es) and not z.comment,"ZIP_ROSTER")
    ans=[]
    for e in es:
        need(0<len(e.filename)<=128 and e.filename.isascii() and not e.filename.startswith("/") and ".." not in e.filename.split("/") and not e.is_dir(),"ZIP_NAME")
        need(not e.extra and not e.comment and e.flag_bits==0 and e.file_size>=0,"ZIP_FIELDS")
        if stored:need(e.compress_type==zipfile.ZIP_STORED and e.file_size==e.compress_size,"ZIP_STORED")
        else:need(e.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),"ZIP_METHOD")
        ans.append({"name":e.filename,"bytes":e.file_size,"compressed_bytes":e.compress_size,"crc32":e.CRC,"header_offset":e.header_offset})
    return ans
def member(z,name,cap,want=None):
    e=z.getinfo(name);need(e.file_size<=cap,"MEMBER_CAP_"+name)
    COUNT["zip_members_read"]+=1
    raw=z.read(e);COUNT["zip_payload_bytes"]+=len(raw)
    need(len(raw)==e.file_size,"MEMBER_SIZE")
    if want is not None:match(raw,want,"MEMBER_SHA_"+name)
    return raw
def npy(raw,shape,descr,label):
    COUNT["npy_headers"]+=1
    need(raw[:8]==b"\x93NUMPY\x01\x00" and len(raw)>=10,"NPY_MAGIC_"+label)
    n=struct.unpack("<H",raw[8:10])[0];need(10+n<=128 and 10+n<=len(raw),"NPY_HEADER_CAP")
    header=raw[10:10+n];value=ast.literal_eval(header.decode("ascii"))
    want={"descr":descr,"fortran_order":False,"shape":tuple(shape)}
    need(value==want and set(value)==set(want),"NPY_SCHEMA_"+label)
    canonical=repr(want).encode("ascii")
    canonical+=b" "*((-10-len(canonical)-1)%16)+b"\n"
    need(canonical==header,"NPY_CANONICAL")
    size=1
    for d in shape:size*=d
    need(len(raw)==10+n+size*(4 if descr=="<f4" else 8),"NPY_PAYLOAD")
    return raw[10+n:]
def perform():
    op_raw=read_file("OPERATOR_RESULT.json",OP);op=parse(op_raw)
    outer_raw=read_file("RESULTS_ARCHIVE.zip",ARCHIVE)
    outer_zip=zipfile.ZipFile(io.BytesIO(outer_raw),"r")
    outer_index=roster(outer_zip,8,True)
    transport_manifest_raw=member(outer_zip,"ARCHIVE_MANIFEST.json",65536)
    transport_manifest=parse(transport_manifest_raw)
    need(transport_manifest["schema"]=="pft.joint76.retention64.transport-archive.v1" and transport_manifest["all_outputs_complete"] is True and transport_manifest["native_raw_inventory_complete"] is True,"TRANSPORT_COMPLETE")
    need({e["name"] for e in outer_index}==set(transport_manifest["members"])|{"ARCHIVE_MANIFEST.json"},"TRANSPORT_MEMBERS")
    top={}
    for name,want in transport_manifest["members"].items():top[name]=member(outer_zip,name,30<<20,want)
    need(op["completed"] is True and op["scientific_completed"] is True and op["terminal_unknown"] is False,"OP_COMPLETED")
    need(op["retention_gate_passed"] is False,"EXPECTED_NEGATIVE_GATE")
    if "archive_entries" in op:need(op["archive_entries"]==transport_manifest["members"],"OP_TRANSPORT_MEMBERS")
    receipt_raw=top["native/OUTER_RECEIPT.json"];receipt=parse(receipt_raw)
    need(receipt["completed"] is True and receipt["scientific_completed"] is True and receipt["inventory_complete"] is True and receipt["terminal_unknown"] is False and receipt["child_exit_code"]==0,"NATIVE_OUTER_COMPLETED")
    need(receipt["retention_gate_passed"] is False and receipt["errors"]==[] and receipt["cleanup_errors"]==[],"NATIVE_NEGATIVE_NOT_FAILURE")
    if "native_receipt_identity" in op:match(receipt_raw,op["native_receipt_identity"],"OP_RECEIPT")
    native_raw=top["native/RESULTS_ARCHIVE.zip"];match(native_raw,receipt["archive_identity"],"NATIVE_ARCHIVE")
    native_zip=zipfile.ZipFile(io.BytesIO(native_raw),"r");native_index=roster(native_zip,32,True)
    manifest_raw=member(native_zip,"ARCHIVE_MANIFEST.json",65536,receipt["archive_manifest_identity"])
    manifest=parse(manifest_raw)
    need(manifest["raw_inventory_complete"] is True and manifest["complete_native_arrays_retained"] is True and manifest["all_observed_outputs_retained_including_gate_failures"] is True and manifest["partial_inventory_failures"]==[],"NATIVE_MANIFEST_COMPLETE")
    need({e["name"] for e in native_index}==set(manifest["members"])|{"ARCHIVE_MANIFEST.json"},"NATIVE_ROSTER")
    cache={}
    def get(name,cap):
        if name not in cache:cache[name]=member(native_zip,name,cap,manifest["members"][name])
        return cache[name]
    freeze_raw=get("SOURCE_FREEZE_V1.json",65536);match(freeze_raw,FREEZE,"FIXED_SOURCE_FREEZE")
    freeze=parse(freeze_raw)
    source_zip_raw=get("SOURCE_BUNDLE.zip",262144)
    source_zip=zipfile.ZipFile(io.BytesIO(source_zip_raw),"r");source_index=roster(source_zip,33,False)
    need({e["name"] for e in source_index}==set(freeze["files"])|{"SOURCE_FREEZE_V1.json"},"SOURCE_ROSTER")
    source_records={}
    for e in source_index:
        name=e["name"];want=freeze["files"].get(name,{"bytes":FREEZE[0],"sha256":FREEZE[1]})
        raw=member(source_zip,name,524288,want);source_records[name]=pin(raw)
    science_raw=get("science/RETENTION64_RESULTS.json",1048576);science=parse(science_raw)
    tokens_raw=get("science/RETENTION_INPUTS.json",65536);tokens=parse(tokens_raw)
    leakage_raw=get("science/LEAKAGE_REPORT.json",65536);leakage=parse(leakage_raw)
    need(science["status"]=="completed_negative" and science["completed"] is True and science["all_measurements_completed"] is True and science["retention_gate_passed"] is False,"SCIENCE_COMPLETE_NEGATIVE")
    need(science["parent_restored_bitwise"] is True and science["cleanup_errors"]==[] and science.get("failure") is None,"SCIENCE_CLEANUP")
    need(science["source_before"]==science["source_after"]==receipt["source_before"],"SOURCE_PREPOST")
    need(science["source_freeze_sha256"]==FREEZE[1]==receipt["source_freeze_sha256"],"SOURCE_FREEZE_CHAIN")
    need(science["input_before"]==science["input_after"],"ASSET_PREPOST")
    need(science["candidate_identity"]==CANDIDATE,"SAME_CANDIDATE")
    need(len(science["forward_records"])==128 and len(science["measurement_records"])==64 and len(science["captures"])==4,"FULL_RECORD_COUNTS")
    need(tokens["schema"]=="pft.joint76.retention64.token-inputs.v1" and len(tokens["prefixes"])==64 and tokens["candidate_outputs_used"] is False and tokens["model_forwards_before_freeze"]==0,"TOKEN_FREEZE")
    need(leakage["status"]=="passed" and leakage["conflicts"]==[],"LEAKAGE_GATE")
    count=science["forward_counts"];need(all(count[k]==128 for k in ("attempted","invoked","returned","native_schema_validated")),"FORWARD_COUNTS")
    need(all(count[k]==2*tokens["S"] for k in ("reserved_input_positions","invoked_input_positions","returned_input_positions","validated_input_positions")),"POSITION_COUNTS")
    metrics=science["measurement_records"];aggregate=science["aggregate"]
    need(sum(r["max_difference_at_most_1_over_5000"] for r in metrics)==aggregate["strict_1_over_5000_passes"]==0,"STRICT_NEGATIVE_COUNT")
    need(sum(r["argmax_unchanged"] for r in metrics)==aggregate["argmax_unchanged_count"]==63,"ARGMAX_COUNT")
    need(all(r["hidden_bitwise_equal"] is True for r in metrics),"RECORDED_HIDDEN_EQUAL")
    facts={"record_type":"facts","science_identity":pin(science_raw),"outer_identity":pin(receipt_raw),"operator_identity":{"bytes":OP[0],"sha256":OP[1]},"status":science["status"],"aggregate":aggregate,"forward_counts":count,"parent_restored_bitwise":science["parent_restored_bitwise"],"costs_from_original_outer":{k:receipt.get(k) for k in ("whole_child_tree_cpu_seconds","waited_process_peak_rss_kib","complete_child_cost_available","parent_cost_before_receipt")},"source_freeze_identity":{"bytes":FREEZE[0],"sha256":FREEZE[1]},"new_model_calls_in_this_reader":0,"array_extraction_not_yet_claimed":True}
    emit(facts)
    captures=[];parents=[];candidates=[]
    for capture in science["captures"]:
        spec=capture["spec"];name="science/"+spec["path"];tag=spec["legacy_tag"]
        art=capture["artifacts"][tag];npzraw=get(name,6456250)
        match(npzraw,{"bytes":art["bytes"],"sha256":art["sha256"]},"CAPTURE_NPZ")
        need(len(capture["records"])==32 and spec["count"]==32,"CAPTURE_ROWS")
        z=zipfile.ZipFile(io.BytesIO(npzraw),"r");index=roster(z,3,True)
        need([v["name"] for v in index]==["call_ids.npy","hidden.npy","logits.npy"],"NPZ_ORDER")
        COUNT["npz_archives"]+=1
        arrays={};rows={};npy_pins={};kept={}
        for key,shape,descr,dtype,rowbytes in (("call_ids",[32],"<i8","int64",8),("hidden",[32,128],"<f4","float32",512),("logits",[32,50304],"<f4","float32",201216)):
            raw=member(z,key+".npy",6456250);npy_pins[key]=pin(raw);payload=npy(raw,shape,descr,key)
            apin=pin(payload);need(art["arrays"][key]=={"shape":shape,"dtype":dtype,**apin},"ARRAY_BINDING_"+key)
            arrays[key]={"shape":shape,"dtype":dtype,**apin}
            rows[key]=[pin(payload[i*rowbytes:(i+1)*rowbytes])["sha256"] for i in range(32)]
            if key!="logits":kept[key]=payload
        call_ids=list(struct.unpack("<32q",kept["call_ids"]));need(call_ids==list(range(1,33)),"LOCAL_CALL_IDS")
        for i,record in enumerate(capture["records"]):
            global_index=spec["start"]+i
            prefix=tokens["prefixes"][global_index]
            need(record["call_id"]==i+1 and record["label"]==prefix["id"] and record["input_ids"]==prefix["input_ids"] and record["input_length"]==len(prefix["input_ids"]) and record["validated"] is True and record["returned"] is True,"CAPTURE_PREFIX_BINDING")
            need(record["hidden_sha256"]==rows["hidden"][i] and record["logits_sha256"]==rows["logits"][i],"CAPTURE_ROW_SHA")
            if spec["role"]=="candidate":need(record["hidden_bitwise_equal"] is True,"CANDIDATE_HIDDEN_GATE")
            for (word,) in struct.iter_unpack("<I",kept["hidden"][i*512:(i+1)*512]):
                need(word&0x7fffffff<0x7f800000,"NONFINITE_HIDDEN")
                COUNT["hidden_words_checked_finite"]+=1
        rec={"spec":spec,"npz_identity":pin(npzraw),"npz_crc32":native_zip.getinfo(name).CRC,"npy_identities":npy_pins,"array_identities":arrays,"row_payload_sha256":rows,"call_ids":call_ids}
        captures.append(rec)
        (parents if spec["role"]=="parent" else candidates).append((spec["start"],kept["hidden"]))
        del cache[name]
    parents.sort();candidates.sort()
    need([s for s,_ in parents]==[0,32]==[s for s,_ in candidates],"CAPTURE_ORDER")
    parent_hidden=b"".join(raw for _,raw in parents)
    candidate_hidden=b"".join(raw for _,raw in candidates)
    need(len(parent_hidden)==len(candidate_hidden)==32768,"HIDDEN64_BYTES")
    for i in range(64):
        p=parent_hidden[i*512:(i+1)*512];q=candidate_hidden[i*512:(i+1)*512]
        COUNT["hidden_pair_bytes_compared"]+=512
        need(p==q,"PARENT_CANDIDATE_HIDDEN_BYTES");COUNT["hidden_pairs"]+=1
        pr=science["forward_records"][i];cr=science["forward_records"][64+i];m=metrics[i];t=tokens["prefixes"][i]
        need(pr["global_call_id"]==i+1 and cr["global_call_id"]==65+i and pr["input_ids"]==cr["input_ids"]==m["input_ids"]==t["input_ids"] and pr["label"]==cr["label"]==m["id"]==t["id"],"GLOBAL_PREFIX_ORDER")
        need(pr["hidden_sha256"]==cr["hidden_sha256"]==pin(p)["sha256"],"GLOBAL_HIDDEN_HASH")
        need(pr["logits_sha256"]==m["parent_logits_sha256"] and cr["logits_sha256"]==m["candidate_logits_sha256"],"METRIC_LOGIT_BINDING")
    verified_native_members={"ARCHIVE_MANIFEST.json":pin(manifest_raw)}
    for name,want in manifest["members"].items():
        if name.endswith(".npz"):verified_native_members[name]=want;continue
        raw=get(name,1048576 if not name.endswith("SOURCE_BUNDLE.zip") else 262144)
        verified_native_members[name]=pin(raw)
    capsule={"schema":"pft.retention64.fixed-gate-replay-input.v1","scope":"exact existing new64 hidden and original measured metrics; now exposed; not new independent probability sample",
        "gate_rule_commit":"6b3a5c9a147a8da05e23883e0dad0291989ae8a4","gate_body_identity":BODY,
        "rule_changed":False,"candidate_changed":False,"source_outer_archive":{"bytes":ARCHIVE[0],"sha256":ARCHIVE[1]},
        "source_results":pin(science_raw),"source_operator":{"bytes":OP[0],"sha256":OP[1]},"source_outer_receipt":pin(receipt_raw),
        "source_freeze":{"bytes":FREEZE[0],"sha256":FREEZE[1]},"candidate_rows":CANDIDATE,
        "hidden_dtype":"<f4","hidden_shape":[64,128],"hidden_order":"tokens.prefixes; parent_a32 then parent_b32",
        "parent_hidden_identity":pin(parent_hidden),"parent_hidden_base64":base64.b64encode(parent_hidden).decode("ascii"),
        "parent_hidden_row_sha256":[pin(parent_hidden[i*512:(i+1)*512])["sha256"] for i in range(64)],
        "candidate_hidden_identity":pin(candidate_hidden),"parent_candidate_hidden_bitwise_equal":True,
        "captures":captures,"prefixes":tokens["prefixes"],"original_measurements":metrics,"original_aggregate":aggregate,
        "metrics_recomputed":False,"logits_float_values_decoded":False,"new64_gate_replay_executed":False,"model_calls":0}
    emit({"record_type":"capsule","capsule":capsule})
    emit({"record_type":"metadata_originals","raw_utf8":{"OPERATOR_RESULT.json":op_raw.decode("utf-8"),"OUTER_RECEIPT.json":receipt_raw.decode("utf-8"),"RETENTION64_RESULTS.json":science_raw.decode("utf-8"),"RETENTION_INPUTS.json":tokens_raw.decode("utf-8"),"LEAKAGE_REPORT.json":leakage_raw.decode("utf-8"),"SOURCE_FREEZE_V1.json":freeze_raw.decode("utf-8")},"outer_zip_index":outer_index,"native_zip_index":native_index,"source_member_identities":source_records,"native_member_identities":verified_native_members,"transport_manifest":transport_manifest,"native_manifest":manifest})
    need(time.monotonic()-START<55,"LATE_READONLY_TERMINAL")
    return capsule["parent_hidden_identity"]
accepted=False;error=None;hidden=None
try:
    resource.setrlimit(resource.RLIMIT_CPU,(25,30));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.signal(signal.SIGALRM,lambda a,b:(_ for _ in ()).throw(TimeoutError("READONLY_55S")))
    signal.alarm(55)
    hidden=perform();accepted=True
except BaseException as e:error={"type":type(e).__name__,"message":str(e)[:1024]}
finally:
    signal.alarm(0);u=resource.getrusage(resource.RUSAGE_SELF)
    emit({"record_type":"terminal","accepted":accepted,"error":error,"hidden_identity":hidden,"counts":COUNT,"cost_before_terminal":{"wall_seconds":time.monotonic()-START,"user_seconds":u.ru_utime,"system_seconds":u.ru_stime,"max_rss_KiB":u.ru_maxrss},"scope":"one read-only archive/capsule extraction; source/JSON/NPY/hash/byte comparisons only; costs exclude final terminal serialization and process exit","stdout_bytes_before_terminal":OUTPUT})
sys.exit(0 if accepted else 1)
