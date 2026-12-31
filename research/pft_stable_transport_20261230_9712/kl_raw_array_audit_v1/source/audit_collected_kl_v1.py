"""Single collected-result, stdlib-only read-only audit; no model or old NPZ."""
import ast, base64, binascii, encodings.cp437, hashlib, io, json, math, os
import resource, signal, stat, struct, sys, time, types, zipfile
from fractions import Fraction
START = time.monotonic()
LIMIT = 98304
WRITTEN = 0
COUNTS = {"f32_logit_words_inspected":0,"paired_logit_coordinates_inspected":0,
          "stored_write_coordinates_inspected":0,"hidden_words_inspected":0}
REPORT = {"schema":"pft.kl.collected-array-audit.v1","status":"entered","errors":[]}
BASE = "/home/qian-qi/.local/state/hepta-compute/jobs/bd95d300dffa2712bcade378198e206ef8a33547738087be44db2a610be4ae78/outputs/artifacts/pft971240_pythia_kl_compare_v1/"
PINS = {
 "RESULTS_ARCHIVE.zip":(31448929,"5ccc579ee8c3f1600025108fe8cd1739d1971b5d7203a48047c1420b42f6ed2b"),
 "OPERATOR_RESULT.json":(37824,"d04f93e91cb406d2e3b3a8b13682062b22816d863129624a6346ef13b3c86def")}
RESULT_PIN = (509760,"6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e")
SOURCE_FREEZE = "641a4ae2712e0d3ee15cebd33ea4c63a2ee7dfa8c9a97a741444b8ae5203cbf1"
ROWS = (0,2502,4797)
STAGES = {"parent_new32":32,"v3_new32":32,"kl_teacher":12,
          "kl_protect":32,"kl_free":12,"kl_new32":32}
GOALS = ((2502,4797,0),(4797,2502,0),(2502,2502,0),(4797,4797,0))
FD_OWNED = set()
READ_NAMES = set()
NPY_MEMBER_IDENTITIES = {}

def need(value, code):
    if not value:
        raise ValueError(code)

def inc(name, amount=1):
    COUNTS[name] = COUNTS.get(name,0)+amount

def checkpoint(stage):
    REPORT["stage"] = stage
    need(time.monotonic()-START < 59, "WALL_BUDGET")

def emit(value):
    global WRITTEN
    raw = (json.dumps(value,sort_keys=True,separators=(",",":"),
                      ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
    need(WRITTEN+len(raw)<=LIMIT,"STDOUT_TOTAL_CAP")
    n=sys.stdout.buffer.write(raw)
    WRITTEN += n
    need(n==len(raw),"STDOUT_SHORT_WRITE")
    sys.stdout.buffer.flush()

def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def check_pin(raw, pin, code):
    need(ident(raw)=={"bytes":pin[0],"sha256":pin[1]},code)

def pairs(items):
    result={}
    for k,v in items:
        need(type(k) is str and k not in result,"JSON_DUPLICATE_KEY")
        result[k]=v
    return result

def strict_json(raw):
    if isinstance(raw,memoryview):raw=raw.tobytes()
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError("JSON_NONFINITE")))

def deadline(signum, frame):
    raise TimeoutError("PROCESS_DEADLINE_OR_CPU_SOFT")

def guard(event,args):
    if event=="open":
        path,mode,flags=args
        need(not (flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)),
             "WRITE_OPEN_FORBIDDEN")
        need((type(path) is str and path in {BASE+k for k in PINS}) or
             (type(path) is int and path in FD_OWNED),"READ_ROSTER")
        inc("allowed_open_audit_events")
    if event in ("subprocess.Popen","os.system","os.fork","os.forkpty","os.exec",
                 "os.posix_spawn","os.posix_spawnp") or event.startswith("socket."):
        raise ValueError("PROCESS_OR_NETWORK_FORBIDDEN")

def read_once(name):
    checkpoint("read:"+name)
    need(name in PINS and name not in READ_NAMES,"FILE_READ_ONCE")
    READ_NAMES.add(name)
    pin=PINS[name];path=BASE+name
    inc("file_opens_attempted")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    inc("file_opens_returned")
    try:
        FD_OWNED.add(fd)
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size==pin[0],"INPUT_REGULAR_SIZE")
        chunks=[];total=0
        while total<=pin[0]:
            inc("file_read_calls_attempted")
            chunk=os.read(fd,min(1048576,pin[0]+1-total))
            inc("file_read_calls_returned");inc("file_bytes_returned",len(chunk))
            if not chunk:break
            chunks.append(chunk);total+=len(chunk)
        raw=b"".join(chunks)
        after=os.fstat(fd)
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
             "INPUT_CHANGED")
        check_pin(raw,pin,"INPUT_SHA_OR_LENGTH");inc("files_identity_validated")
        return raw
    finally:
        os.close(fd);FD_OWNED.discard(fd);inc("files_closed")


def stored_zip(raw, names, label):
    checkpoint("zip:"+label);inc("zip_containers_attempted")
    need(len(raw)>=22 and len(raw)<=32*1024**2,"ZIP_EXTENT")
    end=struct.unpack_from("<4s4H2IH",raw,len(raw)-22)
    need(end[0]==b"PK\x05\x06" and end[1:3]==(0,0) and
         end[3]==end[4]==len(names) and end[7]==0,"ZIP_EOCD")
    cdsize,cdoff=end[5:7]
    need(cdoff+cdsize==len(raw)-22,"ZIP_DIRECTORY_EXTENT")
    cursor=0;directory=cdoff;members={};records={}
    need(len(names)==len(set(names)) and len(names)<=26,"ZIP_NAMES")
    for name in names:
        inc("zip_members_attempted")
        need(type(name) is str and not name.startswith("/") and
             ".." not in name.split("/") and "\\" not in name,"ZIP_NAME")
        encoded=name.encode("ascii")
        c=struct.unpack_from("<4s6H3I5H2I",raw,directory)
        need(c[0]==b"PK\x01\x02" and c[2]==20 and c[3]==c[4]==0 and
             c[8]==c[9] and c[10]==len(encoded) and c[11]==c[12]==c[13]==0,
             "ZIP_CENTRAL_STORED")
        need(bytes(raw[directory+46:directory+46+c[10]])==encoded and c[16]==cursor,
             "ZIP_CENTRAL_NAME_OFFSET")
        l=struct.unpack_from("<4s5H3I2H",raw,cursor)
        need(l[0]==b"PK\x03\x04" and l[1:9]==
             (c[2],c[3],c[4],c[5],c[6],c[7],c[8],c[9]) and
             l[9]==len(encoded) and l[10]==0,"ZIP_LOCAL_CENTRAL")
        start=cursor+30+l[9]
        need(bytes(raw[cursor+30:start])==encoded and start+c[9]<=cdoff,
             "ZIP_LOCAL_NAME_EXTENT")
        payload=memoryview(raw)[start:start+c[9]]
        inc("zip_crc_attempted")
        crc=binascii.crc32(payload)&0xffffffff
        inc("zip_crc_returned")
        need(crc==c[7],"ZIP_CRC");inc("zip_crc_validated")
        inc("member_hash_attempted");rec=ident(payload);inc("member_hash_returned")
        members[name]=payload;records[name]=rec
        cursor=start+c[9];directory+=46+c[10];inc("zip_members_validated")
    need(cursor==cdoff and directory==cdoff+cdsize,"ZIP_NO_GAPS_OR_TRAILING")
    inc("zip_containers_validated")
    return members,records

def load_npz(raw, meta, kind):
    inc("npz_archives_attempted")
    keys=("call_ids","hidden","logits") if kind=="stage" else ("row_ids","rows","original_rows")
    need(set(meta["arrays"])==set(keys) and meta["compression"]=="ZIP_STORED","NPZ_ROSTER")
    check_pin(raw,(meta["bytes"],meta["sha256"]),"NPZ_IDENTITY")
    members,records=stored_zip(raw,[k+".npy" for k in keys],meta["path"])
    result={}
    for name in keys:
        inc("npy_members_attempted")
        data=bytes(members[name+".npy"])
        need(data[:8]==b"\x93NUMPY\x01\x00","NPY_PRODUCER_VERSION")
        value=NPY.npy(data,meta["arrays"][name])
        inc("npy_decoder_returned")
        header=repr({"descr":value.descr,"fortran_order":False,"shape":value.shape}).encode("ascii")
        header+=b" "*((-10-len(header)-1)%16)+b"\n"
        need(data[:10+len(header)]==b"\x93NUMPY\x01\x00"+struct.pack("<H",len(header))+header,
             "NPY_CANONICAL_HEADER")
        NPY_MEMBER_IDENTITIES[meta["path"]+"/"+name+".npy"]=records[name+".npy"]
        result[name]=value;inc("npy_members_validated")
    inc("npz_archives_validated")
    emit({"event":"npz_validated","name":meta["path"],"npz":COUNTS["npz_archives_validated"],
          "npy":COUNTS["npy_members_validated"]})
    return result

def outside(raw):
    start=0;parts=[]
    for row in ROWS:
        parts.append(raw[4*start:4*row]);start=row+1
    parts.append(raw[4*start:])
    return b"".join(parts)

def rational(record):
    need(type(record) is dict and set(record)=={"numerator","denominator"},"RATIONAL_RECORD")
    need(all(type(record[k]) is str and len(record[k])<=1000 for k in record),"RATIONAL_SIZE")
    q=Fraction(int(record["numerator"]),int(record["denominator"]))
    need(F32.qrecord(q.numerator,q.denominator)==record,"RATIONAL_CANONICAL")
    return q

def compare_retention(computed, recorded, before_argmax, after_argmax):
    for left,right in (("max_abs_difference_exact","max_abs_difference_exact"),
                       ("parent_to_candidate_kl_upper_bound_exact","parent_to_candidate_kl_upper_exact")):
        need(computed[left]==recorded[right],"NEW32_EXACT_METRIC")
    need([computed["edited_signed_differences_exact"][str(j)] for j in ROWS]==
         recorded["edited_differences_exact"],"NEW32_EDITED_DELTAS")
    need(computed["changed_logit_bit_patterns"]==recorded["changed_edited_logit_bit_patterns"] and
         computed["max_difference_at_most_1_over_5000"]==recorded["max_difference_at_most_1_over_5000"] and
         recorded["after_argmax"]==after_argmax and
         recorded["argmax_unchanged"]==(before_argmax==after_argmax),"NEW32_FLAGS")
    passed=computed["max_difference_at_most_1_over_5000"] and before_argmax==after_argmax
    need(recorded["passed"] is passed,"NEW32_RETAIN_NEGATIVE_RESULT")

def historical_summary(row, record, argmax):
    # This checks new bytes and internal consistency of a pinned historical summary.
    # It never reconstructs or claims to reread the historical parent array.
    need(hashlib.sha256(outside(row)).hexdigest()==record["outside_sha256"],"HISTORICAL_OUTSIDE_SHA")
    need(record["after_argmax"]==argmax,"HISTORICAL_CURRENT_ARGMAX")
    values=[rational(x) for x in record["edited_differences_exact"]]
    need(len(values)==3,"HISTORICAL_THREE_CHANGES")
    maximum=max(map(abs,values));span=max([Fraction(0)]+values)-min([Fraction(0)]+values)
    need(rational(record["max_abs_difference_exact"])==maximum and
         rational(record["parent_to_candidate_kl_upper_exact"])==span*span/8 and
         record["max_difference_at_most_1_over_5000"]==(maximum<=Fraction(1,5000)),
         "HISTORICAL_REPORTED_METRIC_CONSISTENCY")
    return maximum


def collect_and_bind():
    checkpoint("operator")
    op=strict_json(read_once("OPERATOR_RESULT.json"))
    need(op["schema"]=="pft.kl-public-supervisor.v1" and op["status"]=="completed_passed" and
         op["scientific_completed"] is True and op["scientific_gates_passed"] is True and
         not op["errors"] and not op["artifact_errors"],"OP_TERMINAL")
    need(op["complete_evidence_archive"] is True and op["archive_format"]["compression"]=="ZIP_STORED" and
         op["archive_format"]["members"]==26 and op["artifact_npz_bytes"]==30670854,
         "OP_COMPLETE_ARCHIVE_BUDGET")
    need(op["source_before"]==op["source_after"] and len(op["source_before"])==22 and
         op["source_freeze"]["sha256"]==SOURCE_FREEZE,"OP_SOURCE_RECORD")
    need(op["results_archive"]==dict(zip(("bytes","sha256"),PINS["RESULTS_ARCHIVE.zip"])),
         "OP_ARCHIVE_PIN")
    inv=op["artifact_inventory"]
    need(len(inv)==25 and all(x["included"] is True for x in inv),"OP_INVENTORY")
    names=[x["name"] for x in inv]+["ARCHIVE_CONTENTS.json"]
    raw=read_once("RESULTS_ARCHIVE.zip")
    members,records=stored_zip(raw,names,"outer")
    for item in inv:
        need(records[item["name"]]==item["identity"] and
             item["observed_bytes"]==item["identity"]["bytes"],"OUTER_MEMBER_SHA")
        inc("outer_member_identity_validated")
    REPORT["archive_members"]=records
    REPORT["outer_member_crc_count"]=26
    prefix="science/science/"
    rraw=members[prefix+"RESULTS.json"]
    check_pin(rraw,RESULT_PIN,"RESULTS_PIN")
    r=strict_json(rraw)
    need(r["schema"]=="pft.pythia-kl-comparison-result.v1" and
         r["status"]=="completed_passed" and r["completed"] is True and
         r["source_freeze_sha256"]==SOURCE_FREEZE and
         r["source_before"]==r["source_after"] and len(r["source_before"])==21,
         "RESULTS_STATUS_SOURCE")
    need(all(op["source_before"][k]==v for k,v in r["source_before"].items()) and
         op["science_result_identity"]==ident(rraw),"RESULTS_OP_SOURCE_LINK")
    manifest=strict_json(members[prefix+"OUTPUT_MANIFEST.json"])
    need(manifest["schema"]=="pft.pythia-kl-outputs.v1" and manifest["completed"] is True and
         manifest["scientific_gates_passed"] is True and
         manifest["source_freeze_sha256"]==SOURCE_FREEZE,"OUTPUT_MANIFEST_SCHEMA")
    expected={k[len(prefix):]:v for k,v in records.items()
              if k.startswith(prefix) and k!=prefix+"OUTPUT_MANIFEST.json"}
    listed=manifest["files"]
    need(len(listed)==len(expected) and [x["path"] for x in listed]==sorted(expected),
         "OUTPUT_MANIFEST_ROSTER")
    for x in listed:
        need(set(x)=={"path","bytes","sha256"} and
             {k:x[k] for k in ("bytes","sha256")}==expected[x["path"]],"OUTPUT_MANIFEST_ID")
    token=strict_json(members[prefix+"RETENTION_INPUTS.json"])
    need(token["schema"]=="pft.pythia-kl-new-retention-inputs.v1" and
         len(token["prefixes"])==32 and token["candidate_feedback_used"] is False and
         token["original_prefix_count"]==44 and token["eos_id"]==0 and
         token["model_instances_before_freeze"]==token["forwards_before_freeze"]==0,
         "NEW_INPUT_FREEZE")
    need(r["new_inputs_before_model"]["identity"]["path"]=="RETENTION_INPUTS.json" and
         r["new_inputs_before_model"]["S"]==230 and
         r["new_inputs_before_model"]["position_cap"]==1140,"TOKEN_INPUT_METADATA")
    check_pin(members[prefix+"RETENTION_INPUTS.json"],
              (r["new_inputs_before_model"]["identity"]["bytes"],
               r["new_inputs_before_model"]["identity"]["sha256"]),"TOKEN_INPUT_PIN")
    need(token["S"]==sum(len(x["input_ids"]) for x in token["prefixes"])==230 and
         token["exact_forward_position_upper_bound"]==1140,"TOKEN_POSITION_BUDGET")
    need(set(r["native_stage_artifacts"])==set(STAGES) and
         r["new_patch"]["path"]=="KL_PATCH.npz","SEVEN_NPZ_ROSTER")
    captures={}
    for stage,n in STAGES.items():
        meta=r["native_stage_artifacts"][stage]
        need(meta["path"]==stage.upper()+".npz","STAGE_FILENAME")
        a=load_npz(members[prefix+meta["path"]],meta,"stage")
        need(a["call_ids"].shape==(n,) and a["call_ids"].descr=="<i8" and
             a["hidden"].shape==(n,128) and a["hidden"].descr=="<f4" and
             a["logits"].shape==(n,50304) and a["logits"].descr=="<f4","STAGE_SHAPES")
        captures[stage]=a
    patch=load_npz(members[prefix+"KL_PATCH.npz"],r["new_patch"],"patch")
    need(patch["row_ids"].int64()==list(ROWS) and
         all(patch[k].shape==(3,128) and patch[k].descr=="<f4"
             for k in ("rows","original_rows")),"PATCH_LAYOUT")
    need(r["new_patch_manifest"]["path"]=="KL_PATCH_MANIFEST.json" and
         r["head_parameter_key"]=="lm_head.weight","PATCH_MANIFEST_PATH")
    check_pin(members[prefix+"KL_PATCH_MANIFEST.json"],
              (r["new_patch_manifest"]["bytes"],r["new_patch_manifest"]["sha256"]),
              "PATCH_MANIFEST_PIN")
    pm=strict_json(members[prefix+"KL_PATCH_MANIFEST.json"])
    need(pm["schema"]=="pft.pythia-kl-patch.v1" and pm["patch"]==r["new_patch"] and
         pm["source_freeze_sha256"]==SOURCE_FREEZE and pm["new32_outputs_seen_at_freeze"]==0 and
         pm["capsule_pin"]==op["source_before"]["data/CAPSULE.json"],"PATCH_MANIFEST")
    need(r["checkpoint_file_identity_before"]==r["checkpoint_file_identity_after"] and
         pm["model_sha256"]==r["checkpoint_file_identity_before"]["sha256"] and
         pm["parent_head_sha256"]==r["parent_parameter_state"]["lm_head.weight"]["sha256"],
         "PATCH_PARENT_CHECKPOINT_METADATA")
    need(r["new_patch"]["arrays"]==r["construction"]["stored_arrays"] and
         r["new_patch"]["arrays"]["original_rows"]["sha256"]==
         "c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab","PATCH_PARENT_ROWS_PIN")
    need(sum(r["native_stage_artifacts"][s]["bytes"] for s in STAGES)+r["new_patch"]["bytes"]==
         op["artifact_npz_bytes"],"NPZ_TOTAL_BYTES")
    norm=F32.norm_squared(patch["original_rows"].payload,patch["rows"].payload,COUNTS)
    need(norm["coordinates"]==384 and norm["squared_norm_exact"]==
         r["construction"]["stored_update_squared_exact"],"PATCH_EXACT_NORM")
    q=rational(norm["squared_norm_exact"])
    scaled=q*(1<<298);need(scaled.denominator==1,"NORM_SCALE")
    inc("integer_isqrt_attempted");root=math.isqrt(scaled.numerator)
    inc("integer_isqrt_returned")
    need(root*root<=scaled.numerator<(root+1)*(root+1),"ISQRT_ROOT_CHECK")
    norm["norm_interval"]=[F32.qrecord(root),F32.qrecord(root+(root*root!=scaled.numerator))]
    REPORT["patch_exact"]=norm
    stderr=bytes(members["science/STDERR.private.txt"])
    need(len(stderr)==85,"SCIENCE_STDERR_EXTENT")
    REPORT["science_stderr"]={"identity":records["science/STDERR.private.txt"],
                              "text":stderr.decode("utf-8"),"scope":"literal text only, never executed"}
    return op,r,token,captures,patch


def scan_stages(op,r,token,captures):
    records=r["forward_records"]
    need(len(records)==152 and [x["call_id"] for x in records]==list(range(1,153)),
         "FORWARD_COMPLETE_ORDER")
    need(r["forward_counts"]==op["science_forward_counts"] and
         all(r["forward_counts"][k]==152 for k in
             ("attempted","model_invocations","returned_before_validation","validated")) and
         r["forward_counts"]["processed_token_positions"]==
         sum(len(x["input_ids"]) for x in records)==1140,"FORWARD_COUNTS")
    current={};REPORT["stages"]={}
    for stage,n in STAGES.items():
        checkpoint("scan:"+stage)
        recs=[x for x in records if x["stage"]==stage]
        a=captures[stage]
        first={"parent_new32":1,"v3_new32":33,"kl_teacher":65,"kl_protect":77,
               "kl_free":109,"kl_new32":121}[stage]
        need(len(recs)==n and [x["call_id"] for x in recs]==list(range(first,first+n)) and
             a["call_ids"].int64()==[x["call_id"] for x in recs] and
             all(r["forward_counts"]["by_stage"][stage][k]==n
                 for k in ("attempted","invocations","returned","validated")),"STAGE_CALL_ID_COVER")
        current[stage]=[]
        for i,rec in enumerate(recs):
            checkpoint("row:"+str(rec["call_id"]))
            ids=rec["input_ids"]
            need(type(ids) is list and 1<=len(ids)<=64 and len(ids)==rec["input_length"] and
                 all(type(x) is int and 0<x<50304 for x in ids),"INPUT_IDS")
            need(all(rec[k] is True for k in ("returned","validated","invocation_attempted","finite")) and
                 rec["nonnull_cache_fields"]=={"cache":False,"past_key_values":False},"FORWARD_FLAGS")
            expected=stage!="parent_new32"
            need(rec["expected_hidden_compared"] is expected and
                 (not expected or rec["hidden_bitwise_equal"] is True),"HIDDEN_COMPARISON_RECORD")
            hidden=a["hidden"].row(i);row=a["logits"].row(i)
            F32.finite_vector(hidden,COUNTS)
            need(hashlib.sha256(hidden).hexdigest()==rec["hidden_sha256"] and
                 hashlib.sha256(row).hexdigest()==rec["logits_sha256"],"FORWARD_ROW_SHA")
            target=rec["metrics"]["target"] if stage in ("kl_teacher","kl_free") else None
            metrics=F32.scan(row,target,ROWS,COUNTS)
            if target is not None:need(metrics==rec["metrics"],"NATIVE_FULL_MARGIN_RECORD")
            current[stage].append({"record":rec,"row":row,"hidden":hidden,"metrics":metrics})
            inc("forward_rows_validated")
        REPORT["stages"][stage]={"rows":n,"first_call":recs[0]["call_id"],
                                 "last_call":recs[-1]["call_id"],"all_finite":True}
        emit({"event":"stage_scanned","stage":stage,"validated_rows":COUNTS["forward_rows_validated"]})
    old={tuple(x["input_ids"]) for x in records if x["stage"] in ("kl_teacher","kl_protect")}
    new=token["prefixes"]
    need(len(old)==44 and len({tuple(x["input_ids"]) for x in new})==32 and
         not (old & {tuple(x["input_ids"]) for x in new}),"NEW_PREFIX_DISJOINTNESS")
    for i,t in enumerate(new):
        need(t["id"]=="new%02d"%(i+1),"NEW_PREFIX_ID_ORDER")
        for stage in ("parent_new32","v3_new32","kl_new32"):
            rec=current[stage][i]["record"]
            need(rec["label"]==t["id"] and rec["input_ids"]==t["input_ids"],"NEW_PREFIX_TOKEN_BINDING")
    return current

def target_and_protection(r,current):
    teacher=current["kl_teacher"];free=current["kl_free"]
    need(len(r["kl_teacher"])==12 and len(r["kl_free"])==4 and len(r["kl_protect"])==32,
         "RESULT_TASK_ROSTERS")
    margins=[]
    for group,goal in enumerate(GOALS):
        named="target_%02d"%(group+1)
        record=r["kl_free"][group]
        need(record["id"]==named and record["target_ids"]==list(goal) and
             record["generated_ids"]==list(goal) and record["generation_cap"]==3 and
             record["forward_calls"]==len(record["steps"])==3 and
             record["stopped_on_eos"] is True and record["exact_sequence_including_eos"] is True and
             record["other_early_stop_conditions_used"] is False,"FREE_SEQUENCE_RECORD")
        prompt=teacher[3*group]["record"]["input_ids"]
        need(0 not in prompt and 0 not in goal[:-1] and goal[-1]==0,"EOS_CONTRACT")
        generated=[]
        for step,target in enumerate(goal):
            a,b=teacher[3*group+step],free[3*group+step]
            named_step=named+"_step_"+str(step)
            label=r["kl_teacher"][3*group+step]
            need(label["id"]==named_step and label["call_id"]==a["record"]["call_id"] and
                 label["native_margin"]==a["metrics"],"TEACHER_REPORT_BINDING")
            for x in (a,b):
                need(x["record"]["label"]==named_step and
                     x["record"]["input_ids"]==prompt+generated and
                     x["metrics"]["target"]==x["metrics"]["argmax"]==target and
                     x["metrics"]["margin_at_least_one"] is True,"ACTUAL_GREEDY_MARGIN")
            need(a["hidden"]==b["hidden"] and a["row"]==b["row"],"TEACHER_FREE_SAME_INPUT_BYTES")
            stated=record["steps"][step]
            need(stated["call_id"]==b["record"]["call_id"] and stated["step"]==step and
                 stated["matched_target_prefix_before_step"] is True and
                 stated["input_length"]==len(prompt)+step and
                 all(stated[k]==v for k,v in b["metrics"].items()),"FREE_STEP_BINDING")
            historical_summary(a["row"],label["target_logits_change"],a["metrics"]["argmax"])
            margins.append(a["metrics"]["margin_exact"]);generated.append(b["metrics"]["argmax"])
        need(generated==list(goal),"FREE_GENERATED_IDS")
    maxima=[]
    for i,x in enumerate(current["kl_protect"]):
        old=r["kl_protect"][i]
        need(old["id"]==x["record"]["label"]=="protect_%02d"%(i+1) and
             old["call_id"]==x["record"]["call_id"] and old["passed"] is True and
             old["argmax_unchanged"] is True and
             old["max_difference_at_most_1_over_5000"] is True,"PROTECT_REPORTED_ID_FLAGS")
        maxima.append(historical_summary(x["row"],old,x["metrics"]["argmax"]))
    minimum=min(map(rational,margins))
    REPORT["teacher_free"]={"native_teacher_margins_recomputed":12,"native_free_steps_recomputed":12,
        "exact_four_sequences_with_eos":True,"minimum_teacher_margin_exact":
            F32.qrecord(minimum.numerator,minimum.denominator)}
    maximum=max(maxima)
    REPORT["historical_protection"]={"new_rows_scanned":32,"referenced_summary_consistent":32,
        "reported_max_difference_exact":F32.qrecord(maximum.numerator,maximum.denominator),
        "baseline_arrays_read":0,"parent_differences_independently_recomputed":False,
        "old_cached_hidden_equality":"producer assertion; historical hidden payload not read",
        "scope":"new outside SHA/current argmax checked; historical deltas and old argmax are pinned summaries only"}


def new32_checks(r,current):
    REPORT["new32"]={}
    comparisons=(("parent_to_v3","parent_new32","v3_new32","v3_new32"),
                 ("parent_to_kl","parent_new32","kl_new32","kl_new32"))
    computed_counts={}
    for name,left,right,key in comparisons:
        checkpoint("compare:"+name)
        need(len(r[key])==32,"NEW32_RESULT_COUNT")
        maxima=[];bounds=[];threshold=unchanged=passed=0;witness=hashlib.sha256()
        for i,(a,b) in enumerate(zip(current[left],current[right])):
            checkpoint("compare:"+name+":"+str(i))
            record=r[key][i];label="new%02d"%(i+1)
            need(record["id"]==label and record["parent_call_id"]==a["record"]["call_id"] and
                 record["call_id"]==b["record"]["call_id"],"NEW32_RESULT_CALL_BINDING")
            need(a["hidden"]==b["hidden"],"NEW32_HIDDEN_RAW_EQUAL")
            delta=F32.difference(a["row"],b["row"],ROWS,COUNTS)
            need(delta["unedited_logit_bit_patterns_changed"]==0,"NEW32_OUTSIDE_BITS")
            aa,ab=a["metrics"]["argmax"],b["metrics"]["argmax"]
            compare_retention(delta,record,aa,ab)
            approx=record["approximate_KL"]
            need(approx["is_scientific_acceptance_gate"] is False and
                 approx["real_softmax_error_enclosure"] is None,"APPROXIMATE_KL_SCOPE")
            maximum=rational(delta["max_abs_difference_exact"])
            bound=rational(delta["parent_to_candidate_kl_upper_bound_exact"])
            maxima.append((maximum,label));bounds.append((bound,label))
            threshold+=delta["max_difference_at_most_1_over_5000"]
            unchanged+=aa==ab
            passed+=delta["max_difference_at_most_1_over_5000"] and aa==ab
            item={"id":label,"parent_call_id":a["record"]["call_id"],
                  "candidate_call_id":b["record"]["call_id"],
                  "parent_argmax":aa,"candidate_argmax":ab,"exact":delta}
            witness.update((json.dumps(item,sort_keys=True,separators=(",",":"),
                            ensure_ascii=True,allow_nan=False)+"\n").encode("ascii"))
            inc("new32_pairs_validated")
        maximum,mid=max(maxima);bound,bid=max(bounds)
        REPORT["new32"][name]={"prefixes":32,"outside_bits_equal":32,"hidden_bytes_equal":32,
            "max_difference_at_most_1_over_5000":threshold,
            "argmax_unchanged":unchanged,"both_threshold_and_argmax":passed,
            "maximum_absolute_change":{"id":mid,"exact":F32.qrecord(maximum.numerator,maximum.denominator)},
            "largest_pointwise_kl_bound":{"id":bid,"exact":F32.qrecord(bound.numerator,bound.denominator)},
            "recomputed_record_stream_sha256":witness.hexdigest(),
            "record_stream_format":"32 canonical JSON lines, id/call IDs/argmax/exact difference() result",
            "scope":"exact softmax of each stored finite native-logit vector; pointwise, not population",
            "approximate_kl":"source approximate numbers not independently recomputed or used as a gate"}
        computed_counts[key]=threshold
        emit({"event":"new32_comparison_validated","pair":name,"prefixes":32,
              "threshold_passes":threshold,"argmax_unchanged":unchanged})
    stated=r["new32_comparison"]
    need(stated["count"]==32 and stated["v3_threshold_count"]==computed_counts["v3_new32"] and
         stated["kl_threshold_count"]==computed_counts["kl_new32"] and
         all(stated[k] is False for k in
             ("adaptive_selection","is_candidate_acceptance_gate","general_knowledge_or_iid_claim")),
         "NEW32_NEGATIVE_RESULT_SCOPE")


def export_capsule(r,captures,patch):
    checkpoint("export-existing-raw-capsule")
    sources=(("teacher_hidden","KL_TEACHER.npz","hidden",captures["kl_teacher"]["hidden"],6144),
             ("protect_hidden","KL_PROTECT.npz","hidden",captures["kl_protect"]["hidden"],16384),
             ("original_rows","KL_PATCH.npz","original_rows",patch["original_rows"],1536),
             ("rows","KL_PATCH.npz","rows",patch["rows"],1536),
             ("row_ids","KL_PATCH.npz","row_ids",patch["row_ids"],24),
             ("parent_new32_hidden","PARENT_NEW32.npz","hidden",captures["parent_new32"]["hidden"],16384))
    chunks=[];segments=[];offset=0
    for name,npz,key,value,size in sources:
        need(len(value.payload)==size,"CAPSULE_SEGMENT_SIZE")
        raw=bytes(value.payload);record=value.record()
        rows=[hashlib.sha256(value.row(i)).hexdigest() for i in range(value.shape[0])] \
             if len(value.shape)==2 else [hashlib.sha256(raw).hexdigest()]
        segments.append({"name":name,"offset":offset,"bytes":size,"array":record,
                         "npz":npz,"npy":key+".npy",
                         "npy_file_identity":NPY_MEMBER_IDENTITIES[npz+"/"+key+".npy"],
                         "row_payload_sha256":rows})
        chunks.append(raw);offset+=size;inc("capsule_segments")
    data=b"".join(chunks);need(offset==len(data)==42008,"CAPSULE_TOTAL_BYTES")
    inc("capsule_raw_bytes_exported",len(data));inc("capsule_base64_encodings_attempted")
    encoded=base64.b64encode(data).decode("ascii")
    inc("capsule_base64_encodings_returned")
    REPORT["existing_raw_capsule"]={"schema":"pft.kl.exact-lift-reuse-capsule.v1",
        "source_archive":dict(zip(("bytes","sha256"),PINS["RESULTS_ARCHIVE.zip"])),
        "source_results":dict(zip(("bytes","sha256"),RESULT_PIN)),
        "segments":segments,"data_identity":ident(data),"data_base64":encoded,
        "teacher_call_ids":list(range(65,77)),"protect_call_ids":list(range(77,109)),
        "parent_new32_call_ids":list(range(1,33)),
        "parent_new32_role":"already exposed development/calibration features; never a fresh holdout",
        "row_ids":list(ROWS),"f64_desired_rhs_reference":"pinned RESULTS.json /construction/wanted_delta_f64",
        "scope":"existing decoded raw bytes only; no additional archive read/NPY decode/solve/model"}


def tighten(which, soft, hard):
    old_soft,old_hard=resource.getrlimit(which)
    nh=hard if old_hard==resource.RLIM_INFINITY else min(hard,old_hard)
    ns=min(soft,nh) if old_soft==resource.RLIM_INFINITY else min(soft,nh,old_soft)
    resource.setrlimit(which,(ns,nh))
    return list(resource.getrlimit(which))

def configure():
    need(sys.platform.startswith("linux") and sys.byteorder=="little","LINUX_LITTLE_ENDIAN_REQUIRED")
    signal.signal(signal.SIGALRM,deadline)
    signal.signal(signal.SIGXCPU,deadline)
    signal.setitimer(signal.ITIMER_REAL,max(0.001,60-(time.monotonic()-START)))
    limits={"cpu_seconds":tighten(resource.RLIMIT_CPU,29,30),
            "address_space_bytes":tighten(resource.RLIMIT_AS,512*1024**2,512*1024**2),
            "core_bytes":tighten(resource.RLIMIT_CORE,0,0),
            "open_fds":tighten(resource.RLIMIT_NOFILE,32,32)}
    allowed=os.sched_getaffinity(0);need(allowed,"CPU_AFFINITY_EMPTY")
    os.sched_setaffinity(0,{min(allowed)})
    need(len(os.sched_getaffinity(0))==1,"ONE_CPU_AFFINITY")
    REPORT["installed_limits"]=limits
    REPORT["python_runtime"]={"version":sys.version,"executable":sys.executable,
                              "platform":sys.platform,"byteorder":sys.byteorder}
    REPORT["cpu_affinity"]=sorted(os.sched_getaffinity(0))
    REPORT["wall_limit_seconds"]=60

def load_decoders():
    global F32,NPY
    fraw=F32_SOURCE.encode("utf-8");nraw=NPY_SOURCE.encode("utf-8")
    check_pin(fraw,(5863,"0ddf729de6acf7ff4dad8db5c977c39a7c6ffabaa736a21cfdc1e525a9783d04"),"F32_SOURCE_PIN")
    check_pin(nraw,(4732,"2c19d6244ecd6d1b9970b4deb052053c4270004727cdf501724c131a96da04d2"),"NPY_SOURCE_PIN")
    need("f32_exact" not in sys.modules,"REUSED_MODULE_NAME_ALREADY_PRESENT")
    F32=types.ModuleType("f32_exact")
    exec(compile(F32_SOURCE,"<original-f32-exact>","exec"),F32.__dict__)
    sys.modules["f32_exact"]=F32
    NPY=types.ModuleType("qualified_npy_reader")
    exec(compile(NPY_SOURCE,"<original-npz-reader>","exec"),NPY.__dict__)
    REPORT["reused_sources"]={"f32_exact":ident(fraw),"npz_reader":ident(nraw),
        "scope":"original npy() and finite-F32 helpers; original npz()/outer_zip() unused"}

def run():
    configure()
    metadata=sys.stdin.buffer.read(2049);inc("stdin_bytes_returned",len(metadata))
    need(len(metadata)<=2048,"STDIN_METADATA_CAP")
    dispatch=strict_json(metadata)
    need(type(dispatch) is dict and set(dispatch)==
         {"schema","audit_source_sha256","archive_sha256","operator_sha256"} and
         dispatch["schema"]=="pft.kl.collected-array-audit-dispatch.v1" and
         dispatch["archive_sha256"]==PINS["RESULTS_ARCHIVE.zip"][1] and
         dispatch["operator_sha256"]==PINS["OPERATOR_RESULT.json"][1] and
         type(dispatch["audit_source_sha256"]) is str and
         len(dispatch["audit_source_sha256"])==64 and
         all(c in "0123456789abcdef" for c in dispatch["audit_source_sha256"]),
         "DISPATCH_METADATA")
    REPORT["dispatch_source_sha256"]=dispatch["audit_source_sha256"]
    REPORT["dispatch_identity_scope"]="declared by owning dispatcher; -c source hash checked outside this script"
    load_decoders()
    sys.addaudithook(guard)
    emit({"event":"entered","schema":REPORT["schema"],"limits":REPORT["installed_limits"]})
    op,result,token,captures,patch=collect_and_bind()
    current=scan_stages(op,result,token,captures)
    target_and_protection(result,current)
    new32_checks(result,current)
    export_capsule(result,captures,patch)
    need(COUNTS["file_opens_attempted"]==COUNTS["file_opens_returned"]==
         COUNTS["files_identity_validated"]==COUNTS["files_closed"]==2 and
         not FD_OWNED and COUNTS["file_bytes_returned"]==31486753 and
         COUNTS["allowed_open_audit_events"]==2,"TWO_READ_INPUTS")
    need(COUNTS["zip_containers_attempted"]==COUNTS["zip_containers_validated"]==8 and
         COUNTS["zip_members_attempted"]==COUNTS["zip_members_validated"]==47 and
         COUNTS["zip_crc_attempted"]==COUNTS["zip_crc_returned"]==
         COUNTS["zip_crc_validated"]==47,"ZIP_COMPLETE_COUNTS")
    need(COUNTS["npz_archives_attempted"]==COUNTS["npz_archives_validated"]==7 and
         COUNTS["npy_members_attempted"]==COUNTS["npy_decoder_returned"]==
         COUNTS["npy_members_validated"]==21 and COUNTS["forward_rows_validated"]==152 and
         COUNTS["new32_pairs_validated"]==64,"SINGLE_ARRAY_DECODE_COUNTS")
    need(COUNTS["f32_logit_words_inspected"]==152*50304 and
         COUNTS["paired_logit_coordinates_inspected"]==64*50304 and
         COUNTS["hidden_words_inspected"]==152*128 and
         COUNTS["stored_write_coordinates_inspected"]==384 and
         COUNTS["capsule_segments"]==6 and COUNTS["capsule_raw_bytes_exported"]==42008,
         "EXACT_ARRAY_WORK_COUNTS")
    REPORT["scope"]={"new_npz_decodes":7,"new_npy_decodes":21,"forward_records_validated":152,
        "model_forwards":0,"new_candidates":0,"optimizer_calls":0,"old_npz_decodes":0,
        "checkpoint_reads":0,"old_capsule_payload_reads":0,"model_code_imports":0,
        "old_parent_protection_differences_recomputed":False,
        "approximate_kl_recomputed":False,"population_or_iid_claim":False,
        "scientific_source_hashes":"pinned producer records, not current source-file rereads",
        "security":"trusted serial Python; read-roster guard is not a hostile-code sandbox"}
    checkpoint("validated")
    REPORT["status"]="passed"

# Exact previously qualified source bytes; embedded for zero script-file writes.
F32_SOURCE = "\"\"\"Read finite IEEE binary32 evidence using integer units of 2**-149.\nNo numerical libraries or model code. Trusted Python, not a hostile-code sandbox.\n\"\"\"\nfrom fractions import Fraction\nimport sys\n\nSCALE = 1 << 149\n\n\ndef require(value, code):\n    if not value:\n        raise ValueError(code)\n\n\ndef qrecord(numerator, denominator=SCALE):\n    value = Fraction(numerator, denominator)\n    return {\"numerator\": str(value.numerator), \"denominator\": str(value.denominator)}\n\n\ndef units(word):\n    require(type(word) is int and 0 <= word < 2**32, \"f32_word_range\")\n    exponent, fraction = (word >> 23) & 255, word & 0x7fffff\n    require(exponent != 255, \"nonfinite_f32_word\")\n    value = fraction if exponent == 0 else (0x800000 | fraction) << (exponent - 1)\n    return -value if word >> 31 else value\n\n\ndef order(word):\n    magnitude = word & 0x7fffffff\n    return -magnitude if word >> 31 else magnitude\n\n\ndef words(raw):\n    require(sys.byteorder == \"little\" and len(raw) % 4 == 0, \"f32_storage_endian_or_length\")\n    return memoryview(raw).cast(\"I\")\n\n\ndef scan(raw, target, edited, trace):\n    scores = words(raw)\n    require(len(scores) >= 2, \"logit_width\")\n    require(target is None or type(target) is int and 0 <= target < len(scores), \"logit_target\")\n    require(len(set(edited)) == len(edited) and all(type(j) is int and 0 <= j < len(scores) for j in edited), \"edited_set\")\n    require(target is None or target in edited, \"target_not_edited\")\n    selected = competitor = outside = None\n    selected_order = competitor_order = outside_order = None\n    edited_set, inspected = set(edited), 0\n    try:\n        for index, word in enumerate(scores):\n            inspected += 1\n            require((word & 0x7f800000) != 0x7f800000, \"nonfinite_logit\")\n            key = order(word)\n            if selected is None or key > selected_order:\n                selected, selected_order = index, key\n            if index != target and (competitor is None or key > competitor_order):\n                competitor, competitor_order = index, key\n            if index not in edited_set and (outside is None or key > outside_order):\n                outside, outside_order = index, key\n    finally:\n        trace[\"f32_logit_words_inspected\"] += inspected\n    result = {\"argmax\": selected}\n    if target is not None:\n        candidates = ([outside] if outside is not None else []) + [j for j in edited if j != target]\n        require(candidates, \"empty_compressed_competitor\")\n        compressed = max(units(scores[j]) for j in candidates)\n        gap = units(scores[target]) - units(scores[competitor])\n        require(compressed == units(scores[competitor]), \"compressed_full_competitor_mismatch\")\n        result.update(target=target, competitor=competitor, margin_exact=qrecord(gap),\n                      margin_at_least_one=gap >= SCALE,\n                      compressed_margin_exactly_matches=True)\n    return result\n\n\ndef difference(before, after, edited, trace):\n    require(len(before) == len(after), \"pair_payload_length\")\n    a, b = words(before), words(after)\n    require(len(set(edited)) == len(edited) and len(edited) < len(a)\n            and all(type(j) is int and 0 <= j < len(a) for j in edited), \"outside_edited_set_required\")\n    edited_set, maximum, changed, unedited, inspected = set(edited), 0, 0, 0, 0\n    lower = upper = None\n    signed_edits = {}\n    try:\n        for index, (left, right) in enumerate(zip(a, b)):\n            inspected += 1\n            require((left & 0x7f800000) != 0x7f800000 and (right & 0x7f800000) != 0x7f800000, \"nonfinite_logit_pair\")\n            if left != right:\n                changed += 1\n                unedited += index not in edited_set\n                delta = units(right) - units(left)\n                maximum = max(maximum, abs(delta))\n                lower = delta if lower is None else min(lower, delta)\n                upper = delta if upper is None else max(upper, delta)\n                if index in edited_set:\n                    signed_edits[str(index)] = qrecord(delta)\n    finally:\n        trace[\"paired_logit_coordinates_inspected\"] += inspected\n    if changed < len(a) or lower is None:\n        lower = 0 if lower is None else min(lower, 0)\n        upper = 0 if upper is None else max(upper, 0)\n    for index in edited:\n        signed_edits.setdefault(str(index), qrecord(0))\n    return {\"changed_logit_bit_patterns\": changed,\n            \"unedited_logit_bit_patterns_changed\": unedited,\n            \"max_abs_difference_exact\": qrecord(maximum),\n            \"max_difference_at_most_1_over_5000\": maximum * 5000 <= SCALE,\n            \"edited_signed_differences_exact\": signed_edits,\n            \"difference_min_exact\": qrecord(lower), \"difference_max_exact\": qrecord(upper),\n            \"oscillation_exact_if_unedited_unchanged\": qrecord(upper - lower),\n            \"parent_to_candidate_kl_upper_bound_exact\": qrecord((upper - lower)**2, 8*SCALE*SCALE),\n            \"kl_scope\": \"exact softmax of stored finite logits; Hoeffding oscillation bound, not empirical float KL\"}\n\n\ndef norm_squared(before, after, trace):\n    require(len(before) == len(after), \"norm_pair_payload_length\")\n    total, changed, inspected = 0, 0, 0\n    try:\n        for left, right in zip(words(before), words(after)):\n            inspected += 1\n            delta = units(right) - units(left)\n            total += delta * delta\n            changed += left != right\n    finally:\n        trace[\"stored_write_coordinates_inspected\"] += inspected\n    return {\"squared_norm_exact\": qrecord(total, SCALE*SCALE),\n            \"coordinates\": inspected, \"changed_bit_patterns\": changed}\n\n\ndef finite_vector(raw, trace):\n    inspected = 0\n    try:\n        for word in words(raw):\n            inspected += 1\n            require((word & 0x7f800000) != 0x7f800000, \"nonfinite_hidden\")\n    finally:\n        trace[\"hidden_words_inspected\"] += inspected\n"
NPY_SOURCE = "\"\"\"Bounded ZIP/NPY parsing; never imports NumPy or executes an NPY object.\"\"\"\nimport ast\nimport hashlib\nimport io\nimport math\nimport struct\nimport zipfile\nfrom f32_exact import require\n\nMAX_FILE = 32 * 1024**2\n\n\ndef digest(raw):\n    return hashlib.sha256(raw).hexdigest()\n\n\ndef identity(raw):\n    return {\"bytes\": len(raw), \"sha256\": digest(raw)}\n\n\nclass Npy:\n    def __init__(self, shape, descr, payload):\n        self.shape, self.descr, self.payload = shape, descr, payload\n\n    def record(self):\n        return {\"shape\": list(self.shape), \"dtype\": {\"<f4\": \"float32\", \"<i8\": \"int64\"}[self.descr],\n                \"bytes\": len(self.payload), \"sha256\": digest(self.payload)}\n\n    def row(self, index):\n        require(len(self.shape) == 2 and 0 <= index < self.shape[0], \"row_index\")\n        width = self.shape[1] * (4 if self.descr == \"<f4\" else 8)\n        return self.payload[index*width:(index+1)*width]\n\n    def int64(self):\n        require(self.descr == \"<i8\" and len(self.shape) == 1, \"int64_array_contract\")\n        return list(struct.unpack(\"<\" + str(self.shape[0]) + \"q\", self.payload))\n\n\ndef npy(raw, expected):\n    require(raw[:6] == b\"\\x93NUMPY\" and len(raw) >= 10, \"npy_magic\")\n    version = tuple(raw[6:8])\n    require(version in ((1, 0), (2, 0)), \"npy_version\")\n    offset = 10 if version == (1, 0) else 12\n    size = int.from_bytes(raw[8:offset], \"little\")\n    require(1 <= size <= 4096 and offset + size <= len(raw), \"npy_header_cap\")\n    header = raw[offset:offset+size].decode(\"ascii\")\n    require(header.endswith(\"\\n\"), \"npy_header_newline\")\n    tree = ast.parse(header.strip(), mode=\"eval\")\n    require(isinstance(tree.body, ast.Dict), \"npy_header_dict\")\n    keys = [ast.literal_eval(k) for k in tree.body.keys]\n    require(len(keys) == 3 and set(keys) == {\"descr\", \"fortran_order\", \"shape\"}, \"npy_header_keys\")\n    value = ast.literal_eval(tree)\n    shape, descr = value[\"shape\"], value[\"descr\"]\n    require(value[\"fortran_order\"] is False and descr in (\"<f4\", \"<i8\"), \"npy_layout_dtype\")\n    require(type(shape) is tuple and 1 <= len(shape) <= 2 and all(type(n) is int and 1 <= n <= 50304 for n in shape), \"npy_shape\")\n    payload = memoryview(raw)[offset+size:]\n    require(len(payload) == math.prod(shape) * (4 if descr == \"<f4\" else 8), \"npy_payload_length\")\n    result = Npy(shape, descr, payload)\n    require(result.record() == expected, \"npy_array_identity\")\n    return result\n\n\ndef npz(raw, expected, trace):\n    trace[\"npz_archives_attempted\"] += 1\n    require(len(raw) <= 8*1024**2 and len(expected) == 3, \"npz_budget_or_roster\")\n    result = {}\n    with zipfile.ZipFile(io.BytesIO(raw)) as archive:\n        entries = archive.infolist()\n        require(len(entries) == 3 and {x.filename for x in entries} == {k+\".npy\" for k in expected}, \"npz_member_roster\")\n        require(sum(x.file_size for x in entries) <= 8*1024**2, \"npz_expanded_cap\")\n        for entry in entries:\n            require(not entry.is_dir() and entry.flag_bits & 1 == 0 and entry.compress_type in (0, 8), \"npz_member_format\")\n            trace[\"npy_members_attempted\"] += 1\n            data = archive.read(entry)\n            trace[\"npy_member_bytes_read\"] += len(data)\n            name = entry.filename[:-4]\n            result[name] = npy(data, expected[name])\n            trace[\"npy_members_completed\"] += 1\n    trace[\"npz_archives_completed\"] += 1\n    return result\n\n\ndef outer_zip(raw, inventory, trace):\n    trace[\"outer_archives_attempted\"] += 1\n    require(len(raw) <= MAX_FILE and len(inventory) == 22, \"outer_budget_or_inventory\")\n    expected = {x[\"name\"]: x for x in inventory}\n    require(len(expected) == len(inventory), \"outer_inventory_duplicates\")\n    result = {}\n    with zipfile.ZipFile(io.BytesIO(raw)) as archive:\n        entries = archive.infolist()\n        require(len(entries) == len(expected) and {x.filename for x in entries} == set(expected), \"outer_member_roster\")\n        require(sum(x.file_size for x in entries) <= MAX_FILE, \"outer_expanded_cap\")\n        for entry in entries:\n            name = entry.filename\n            require(not name.startswith(\"/\") and \"..\" not in name.split(\"/\") and \"\\\\\" not in name and not entry.is_dir(), \"outer_member_path\")\n            require(entry.flag_bits & 1 == 0 and entry.compress_type in (0, 8) and 0 <= entry.file_size <= MAX_FILE, \"outer_member_format\")\n            trace[\"outer_members_attempted\"] += 1\n            data = archive.read(entry)\n            trace[\"outer_member_bytes_read\"] += len(data)\n            require(identity(data) == {k: expected[name][k] for k in (\"bytes\", \"sha256\")}, \"outer_member_identity\")\n            result[name] = data\n            trace[\"outer_members_completed\"] += 1\n    trace[\"outer_archives_completed\"] += 1\n    return result\n"


def main():
    code=1
    try:
        run();code=0
    except BaseException as error:
        REPORT["status"]="failed"
        REPORT["errors"].append({"type":type(error).__name__,"message":str(error)[:240]})
    try:
        usage=resource.getrusage(resource.RUSAGE_SELF)
        cost={"wall_since_post_import_start_seconds":time.monotonic()-START,
              "self_user_cpu_seconds":usage.ru_utime,"self_system_cpu_seconds":usage.ru_stime,
              "self_peak_rss_kib":usage.ru_maxrss,
              "scope":"one process through this checkpoint; dispatcher must report full lifetime/exit"}
        REPORT["observed_cost_before_final_serialization"]=cost
        REPORT["work"]=COUNTS
        REPORT["stdout_limit_bytes"]=LIMIT
        REPORT["stdout_bytes_before_final"]=WRITTEN
        raw=(json.dumps(REPORT,sort_keys=True,separators=(",",":"),
                        ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
        if WRITTEN+len(raw)>LIMIT:
            code=1
            REPORT.clear()
            REPORT.update(schema="pft.kl.collected-array-audit.v1",status="failed",
                errors=[{"type":"OutputCap","message":"FINAL_REPORT_EXCEEDS_REMAINING_CAP"}],
                work=COUNTS,observed_cost_before_final_serialization=cost,
                stdout_limit_bytes=LIMIT,stdout_bytes_before_final=WRITTEN)
        emit(REPORT)
    except BaseException:
        # A failed or partial stdout write is not retried or converted to success.
        code=1
    return code

if __name__=="__main__":
    raise SystemExit(main())
