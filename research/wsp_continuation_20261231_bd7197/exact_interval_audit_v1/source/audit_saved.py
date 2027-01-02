#!/usr/bin/env python3
"""Independent saved-only checks. Does not import or execute producer code."""
import os, sys, signal, resource, time, json, hashlib, stat, io, zipfile, gzip, math, struct, traceback
from pathlib import Path, PurePosixPath
from fractions import Fraction

BOOT=time.monotonic()
CPU_BOOT=time.process_time()
BASE=Path("/dev/shm/bd719729_wsp/exact_interval_saved_independent_audit_v1")
OUT=BASE/"actual_once"
INPUT_SHA="a707eff6e33fb080da55ca6d0289724a27dd1f180f0bb9eb061ce833e8c53442"
PRODUCER_SHA="1750cf408d4b1147a792eefe2e6596e76e1ee28071a0674308dac72c3743bce4"
ARMS=("ORIGINAL_JOINT","ORIGINAL_INDEPENDENT","GAUSSIAN_MARGINAL_ONLY","GAUSSIAN_INDEPENDENT","GAUSSIAN_JOINT_PUSHFORWARD")
FAMILIES=("markov_iid","markov_high_hazard")
NEW=("hcsn_kkt_l1","hcsn_kkt_l2")
OLD=("hcsn_parent","hcsn_nonnegative_residual","hcsn_mixed_sign_control")
METHODS=OLD+NEW
PAIRS=tuple((n,b) for n in NEW for b in OLD)+((NEW[1],NEW[0]),)
COUNTS={"assertions":0,"saved_interval_checks":0,"saved_cached_actions":0,
        "protection_checks":0,"row_records":0,"method_summaries":0,
        "contrast_summaries":0,"rational_values_read":0,"max_rational_bits":0,
        "bytes_read":0,"zip_members_crc_read":0,"original_target_imports":0,
        "dot_replays":0,"new_design_generation":0,"field_decode_or_RNE":0,
        "new_scores":0,"optimizer_calls":0,"RNG_calls":0}
JOURNAL=None
READ={}

def guard():
    need(time.monotonic()-BOOT<25,"AUDIT_WORK_DEADLINE")

def need(ok,code):
    COUNTS["assertions"]+=1
    if not ok: raise AssertionError(code)

def identity(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def match(b,d,code):
    need(identity(b)=={k:d[k] for k in ("bytes","sha256")},code)

def read_file(path,cap=4<<20):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and 0<=st.st_size<=cap,"REGULAR_READ_BOUND")
        chunks=[];remaining=st.st_size
        while remaining:
            b=os.read(fd,min(65536,remaining));need(bool(b),"READ_PROGRESS")
            chunks.append(b);remaining-=len(b)
        need(os.read(fd,1)==b"","NO_READ_GROWTH")
        final=os.fstat(fd)
        need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==
             (final.st_dev,final.st_ino,final.st_size,final.st_mtime_ns,final.st_ctime_ns),"READ_STABLE_IDENTITY")
        data=b"".join(chunks);COUNTS["bytes_read"]+=len(data);return data
    finally:os.close(fd)

def unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,"DUPLICATE_JSON_KEY");d[k]=v
    return d

def loads(b):
    return json.loads(b,object_pairs_hook=unique,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("NONFINITE_JSON")))

def wire(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def write_new(name,v):
    b=wire(v);need(len(b)<=2<<20,"SINGLE_OUTPUT_CAP")
    fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        off=0
        while off<len(b):
            n=os.write(fd,b[off:]);need(n>0,"WRITE_PROGRESS");off+=n
        os.fsync(fd)
    finally:os.close(fd)
    return {"path":name,**identity(b)}

def journal(v):
    b=wire(v);need(len(b)<=8192,"AUDIT_RECORD_CAP")
    need(COUNTS["row_records"]<1024,"AUDIT_RECORD_COUNT")
    off=0
    while off<len(b):
        n=os.write(JOURNAL,b[off:]);need(n>0,"JOURNAL_WRITE_PROGRESS");off+=n
    os.fsync(JOURNAL);COUNTS["row_records"]+=1

def bounded(v):
    need(type(v) is Fraction,"FRACTION_TYPE")
    bits=max(v.numerator.bit_length(),v.denominator.bit_length())
    need(bits<=4096,"RATIONAL_4096BIT_BOUND")
    COUNTS["max_rational_bits"]=max(COUNTS["max_rational_bits"],bits)
    return v

def qread(v):
    need(type(v) is dict and set(v)=={"numerator","denominator"},"RATIONAL_OBJECT")
    ns,ds=v["numerator"],v["denominator"]
    need(type(ns) is str and type(ds) is str and len(ns)<=1235 and len(ds)<=1234,"DECIMAL_LENGTH_BOUND")
    n,d=int(ns),int(ds)
    need(str(n)==ns and str(d)==ds and d>0 and math.gcd(n,d)==1,"CANONICAL_REDUCED_RATIONAL")
    COUNTS["rational_values_read"]+=1
    return bounded(Fraction(n,d))

def qwrite(v):
    return {"numerator":str(v.numerator),"denominator":str(v.denominator)}

def ratio(n,d):
    return qwrite(Fraction(n,d))

def rows(b,n):
    lines=b.splitlines(keepends=True)
    need(len(lines)==n and all(x.endswith(b"\n") and 0<len(x)<=65536 for x in lines),"FIXED_JSONL_SHAPE")
    return [loads(x) for x in lines],lines

def archive(raw,n,total):
    need(len(raw)<=4<<20,"ARCHIVE_COMPRESSED_BOUND")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        need(len(infos)==n and len({x.filename for x in infos})==n,"ARCHIVE_MEMBERS")
        need(sum(x.file_size for x in infos)<=total,"ARCHIVE_EXPANSION_BOUND")
        out={}
        for info in infos:
            p=PurePosixPath(info.filename)
            need(not info.is_dir() and not p.is_absolute() and ".." not in p.parts and not info.flag_bits&1,"ARCHIVE_PATH")
            need((info.external_attr>>16)&0o170000 in (0,0o100000) and info.file_size<=4<<20,"ARCHIVE_MEMBER_TYPE_SIZE")
            out[info.filename]=z.read(info)
            need(len(out[info.filename])==info.file_size,"COMPLETE_CRC_MEMBER")
            COUNTS["zip_members_crc_read"]+=1
        return out

def cached_action(v):
    need(type(v) is dict and set(v)=={"score_hex","score_F64_le_hex","action"},"CACHE_SCORE_SCHEMA")
    text=v["score_hex"];bits=v["score_F64_le_hex"]
    need(type(text) is str and len(text)<=64 and type(bits) is str and len(bits)==16,"CACHE_WORD_TEXT")
    x=float.fromhex(text)
    need(math.isfinite(x) and x.hex()==text and struct.pack("<d",x).hex()==bits,"CACHE_CANONICAL_BITS")
    expected=1 if x>0 else -1
    need(type(v["action"]) is int and v["action"]==expected,"CACHE_ACTION_SEMANTICS")
    COUNTS["saved_cached_actions"]+=1
    return expected

def check_interval(v):
    S=qread(v["exact_score"]);A=qread(v["absolute_product_scale"])
    need(A>=0 and abs(S)<=A,"SAVED_TRIANGLE_NECESSARY_CHECK")
    need((v["minimum_nonzero_product_grid_power"] is None)==(A==0),"SAVED_ZERO_GRID_CONSISTENCY")
    k=v["minimum_nonzero_product_grid_power"]
    need(k is None or type(k) is int and -1223<=k<=1151,"SAVED_GRID_WORD_DOMAIN")
    range_ok=A<=1<<900
    grid_ok=k is None or k>=-1022
    need(v["range_sufficient_bound_2pow900"] is range_ok and
         v["grid_minimum_normal_sufficient_condition"] is grid_ok,"SAVED_DOMAIN_FLAGS")
    if not range_ok:
        need(v["rounding_scope"]=="UNSUPPORTED_OVERFLOW_DOMAIN" and
             all(v[x] is None for x in ("radius","low","high","certified_action")),"UNSUPPORTED_UNKNOWN")
        action=None;slack=None
    else:
        if grid_ok:
            radius=bounded(Fraction(99,(1<<52)-99)*A)
            scope="ALL_FOUR_STANDARD_ROUNDING_MODES_CONDITIONAL"
        else:
            radius=bounded(Fraction(99,(1<<53)-99)*A+Fraction(196,1<<1074))
            scope="RNE_ONLY_WITH_GRADUAL_UNDERFLOW_CONDITIONAL"
        saved_radius=qread(v["radius"]);low=qread(v["low"]);high=qread(v["high"])
        need(v["rounding_scope"]==scope and saved_radius==radius,"EXACT_SAVED_RADIUS")
        need(low==bounded(S-radius) and high==bounded(S+radius),"EXACT_SAVED_ENDPOINTS")
        action=1 if low>0 else -1 if high<0 else None
        need(v["certified_action"] is None if action is None else
             type(v["certified_action"]) is int and v["certified_action"]==action,"STRICT_SIGN_UNKNOWN_RULE")
        slack=low if action==1 else -high if action==-1 else Fraction(0)
    need(v["actual_numpy_score_observed"] is False and
         v["zero_policy"]=="Any interval containing zero is unknown, including [0,0].","CONDITIONAL_ONLY")
    COUNTS["saved_interval_checks"]+=1
    return action,slack

def method_summary(table,name):
    known=sum(r["actions"][name] is not None for r in table)
    correct=sum(r["actions"][name]==r["label"] for r in table)
    unknown=len(table)-known
    COUNTS["method_summaries"]+=1
    return {"rows":len(table),"certified_or_observed":known,"unknown":unknown,
        "correct_lower":correct,"correct_upper":correct+unknown,
        "accuracy_lower":ratio(correct,len(table)),"accuracy_upper":ratio(correct+unknown,len(table)),
        "actual_new_numpy_score":False,"interval_contract_conditional":True}

def contrast_summary(table,a,b,paired):
    bounds=[]
    for r in table:
        av=(-1,1) if r["actions"][a] is None else (r["actions"][a],)
        bv=(-1,1) if r["actions"][b] is None else (r["actions"][b],)
        trials=[(int(x==r["label"])-int(y==r["label"]),
                 int(x==r["label"] and y!=r["label"]),
                 int(x!=r["label"] and y==r["label"]),int(x!=y)) for x in av for y in bv]
        bounds.append([(min(t[j] for t in trials),max(t[j] for t in trials)) for j in range(4)])
    sums=[(sum(r[j][0] for r in bounds),sum(r[j][1] for r in bounds)) for j in range(4)]
    out={"rows":len(table),"correct_delta_lower":sums[0][0],"correct_delta_upper":sums[0][1],
        "mean_delta_lower":ratio(sums[0][0],len(table)),"mean_delta_upper":ratio(sums[0][1],len(table)),
        "unknowns_not_imputed":True,"confidence_intervals_computed":False}
    for j,n in enumerate(("repairs","regressions","changes"),1):
        out[n+"_lower"]=sums[j][0];out[n+"_upper"]=sums[j][1]
    if paired:
        need(len(table)==32,"EXACT_PAIR_GROUP")
        out.update(independent_pairs=16,dependent_flows=32,pair_denominator=2,
            pair_lower_numerators=[bounds[2*i][0][0]+bounds[2*i+1][0][0] for i in range(16)],
            pair_upper_numerators=[bounds[2*i][0][1]+bounds[2*i+1][0][1] for i in range(16)])
    COUNTS["contrast_summaries"]+=1
    return out

def main():
    global JOURNAL,READ
    need(len(sys.argv)==2,"SOURCE_FREEZE_SHA_ARGUMENT")
    fb=read_file(BASE/"SOURCE_FREEZE.json",65536)
    need(identity(fb)["sha256"]==sys.argv[1],"AUDITOR_FREEZE_IDENTITY")
    source_freeze=loads(fb)
    own_before={}
    for d in source_freeze["files"]:
        b=read_file(BASE/d["path"],1<<20);match(b,d,"AUDITOR_SOURCE_BINDING")
        own_before[d["path"]]=identity(b)
    ib=read_file(BASE/"INPUT_BINDINGS.json",65536)
    need(identity(ib)["sha256"]==INPUT_SHA,"SAVED_INPUT_FREEZE")
    inputs=loads(ib);need(len(inputs["files"])==57,"FIXED_57_FILES")
    OUT.mkdir(mode=0o700)
    JOURNAL=os.open(OUT/"ROW_CHECKS.private.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    write_new("INTENT.json",{"schema":"hepta.exact-interval.saved-audit-intent.v1",
        "input_binding":identity(ib),"source_freeze":identity(fb),"single_attempt":True,
        "expected_saved_predictions":704,"expected_intervals":1408,"saved_actions":2112,
        "dot_replays":0,"target_imports":0,"work_wall_s":25,"direct_exit_s":30,
        "audit_environment":{"python_executable":sys.executable,"python_real_path":os.path.realpath(sys.executable),
            "python_version":list(sys.version_info[:3]),"full_runtime_closure_bound":False,
            "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0)},
        "external_timeout_s":35,"cpu_soft_hard_s":[20,21],"address_space_bytes":512<<20})
    before=[]
    for d in inputs["files"]:
        guard();b=read_file(Path(d["path"]));match(b,d,"FIXED_FILE_"+d["role"])
        READ[d["role"]]=b;before.append({"role":d["role"],**identity(b)})
    write_new("INPUTS_BEFORE.json",before)
    def p(rel):return READ["producer/"+rel]
    def j(rel):return loads(p(rel))
    result=j("actual_once/RESULT.json")
    need(identity(p("actual_once/RESULT.json"))["sha256"]==PRODUCER_SHA and result["status"]=="completed","PRODUCER_RESULT_IDENTITY_STATUS")
    sf=j("SOURCE_FREEZE.json")
    need(identity(p("SOURCE_FREEZE.json"))["sha256"]==inputs["producer_source_freeze_sha256"] and len(sf["files"])==16,"PRODUCER_FREEZE")
    for d in sf["files"]:match(p(d["path"]),d,"PRODUCER_FROZEN_FILE")
    cfg=j("CONFIG.json");req=j("INPUT_REQUIREMENTS.json")
    for role,d in cfg["inputs"].items():
        match(READ["input/"+role],d,"PRODUCER_INPUT_CONFIG")
        match(READ["input/"+role],req["files"][role],"PRODUCER_INPUT_REQUIREMENT")
    em=j("actual_once/EVIDENCE_MANIFEST.json")
    need(em["excludes"]==["EVIDENCE_MANIFEST.json","OWNER_TERMINAL.json"] and len(em["files"])==12,"ORIGINAL_MANIFEST_SCOPE")
    actual_roles={x[len("producer/actual_once/"):] for x in READ if x.startswith("producer/actual_once/")}
    need(actual_roles=={x["path"] for x in em["files"]}|set(em["excludes"]),"COMPLETE_ORIGINAL_ACTUAL_SET")
    for d in em["files"]:match(p("actual_once/"+d["path"]),d,"ACTUAL_MANIFEST_MEMBER")
    for name,rel in (("prediction_table","PREDICTION_ROWS.jsonl"),("evaluation_table","EVALUATION_ROWS.jsonl"),("event_table","EVENTS.jsonl"),("prediction_seal","PREDICTION_SEAL.json")):
        match(p("actual_once/"+rel),result[name],"RESULT_TABLE_IDENTITY")
    terminal=j("actual_once/OWNER_TERMINAL.json");match(p("actual_once/RESULT.json"),terminal["result"],"TERMINAL_RESULT")
    need(terminal["status"]=="completed" and terminal["exit_code_intent"]==0 and terminal["external_exit_required"] is True,"PRODUCER_TERMINAL")
    external=j("science_external_once/EXTERNAL_RECEIPT.json")
    need(external["status"]=="PROCESS_EXITED" and external["exit_code"]==0 and external["complete"] is True and external["timeout_seconds"]==40,"SAVED_EXTERNAL_EXIT")
    need(0<external["elapsed_seconds"]<40,"SAVED_EXTERNAL_WALL")
    for k,n in (("stdout","STDOUT.txt"),("stderr","STDERR.txt")):
        match(p("science_external_once/"+n),external[k],"EXTERNAL_LOG_DIGEST")
    need(p("science_external_once/STDERR.txt")==b"" and p("science_external_once/STDOUT.txt")==b"","ORIGINAL_EMPTY_LOGS")
    rootobs=j("ROOT_TOOL_OBSERVATIONS.json")
    need(rootobs["full_original_terminal_tool_object_retained"] is False and
         rootobs["complete_child_process_stdout_stderr_and_external_receipt_retained"] is True,"HONEST_TERMINAL_CARRIER_SCOPE")
    intent=j("actual_once/SCIENCE_INTENT.json");admission=j("ROOT_ADMISSION.json")
    match(p("ROOT_ADMISSION.json"),intent["admission"],"ADMISSION_BYTES")
    match(p("ROOT_SOURCE_REVIEW.json"),intent["independent_source_review"],"ROOT_SOURCE_REVIEW_BYTES")
    match(p("metadata_once/RESULT.json"),intent["metadata_result"],"METADATA_RESULT_BYTES")
    need(j("metadata_once/RESULT.json")["bindings"]==intent["bindings"],"SAVED_METADATA_BINDINGS")
    need(p("actual_once/RUNTIME_BEFORE.json")==p("actual_once/RUNTIME_AFTER.json")==p("metadata_once/RUNTIME_AFTER.json"),"SAVED_RUNTIME_DOCUMENT_EQUALITY")
    need(j("actual_once/CLOSURE_DIFF.json")==result["closure"]=={"source_equal":True,"input_equal":True,"runtime_equal":True},"ORIGINAL_CLOSURE_FLAGS")
    need(j("actual_once/INPUTS_AFTER.json")==cfg["inputs"],"SAVED_INPUT_AFTER_DESCRIPTORS")
    need(j("actual_once/SOURCE_AFTER.json")==sf["files"],"SAVED_SOURCE_AFTER_DESCRIPTORS")
    seal=j("actual_once/PREDICTION_SEAL.json")
    need(seal["source_freeze_sha256"]==inputs["producer_source_freeze_sha256"] and
         seal["labels_decoded"] is False and seal["old_scores_decoded"] is False and
         seal["evaluation_started"] is False and seal["actual_numpy_observation"] is False,"PREDICTION_SEAL_SCOPE")
    match(p("actual_once/PREDICTION_ROWS.jsonl"),seal["prediction_table"],"SEALED_PREDICTION_BYTES")
    need(seal["input_identities"]==cfg["inputs"],"SEALED_INPUT_IDENTITIES")
    predictions,pred_raw=rows(p("actual_once/PREDICTION_ROWS.jsonl"),704)
    evaluations,eval_raw=rows(p("actual_once/EVALUATION_ROWS.jsonl"),704)
    events,_=rows(p("actual_once/EVENTS.jsonl"),5)
    need([x["event"] for x in events]==["BEFORE_TARGET_MODULE_IMPORT","PREDICTION_START","PREDICTION_SEALED","EVALUATION_COMPLETED","CLOSURE_VERIFIED"],"SAVED_EVENT_ORDER")
    need([x["elapsed"] for x in events]==sorted(x["elapsed"] for x in events),"SAVED_EVENT_TIME_ORDER")
    need(events[2]["seal"]==result["prediction_seal"] and events[3]["rows"]==704,"EVENT_SEAL_IDENTITY")

    stage=archive(READ["input/stage_a"],30,8<<20)
    exposed=archive(READ["input/exposed64"],151,12<<20)
    cache=archive(READ["input/baseline_cache"],8,8<<20)
    br=j("BASELINE_REQUIREMENTS.json")
    need(set(cache)==set(br["members"]),"CACHE_EXACT_MEMBER_SET")
    for n,d in br["members"].items():match(cache[n],d,"CACHE_MEMBER")
    desc=loads(stage["inputs/INPUT_DESCRIPTORS.json"])["data"]
    need(len(desc)==9,"NINE_STAGE_INPUTS")
    for n,d in desc.items():match(stage["inputs/"+n],d,"STAGE_DATA_MEMBER")
    with gzip.GzipFile(fileobj=io.BytesIO(stage["inputs/TRAIN_EPISODES.jsonl.gz"])) as gz:
        train_bytes=gz.read((4<<20)+1)
    need(len(train_bytes)<=4<<20,"TRAIN_EXPANSION_BOUND")
    train,_=rows(train_bytes,384)
    bt,_=rows(cache["TRAIN_PREDICTIONS.jsonl"],384)
    bte,_=rows(cache["TRAIN_EVALUATION.jsonl"],384)
    bx,_=rows(cache["EXPOSED_PREDICTIONS.jsonl"],64)
    bxe,_=rows(cache["EXPOSED_EVALUATION.jsonl"],64)
    ev_raw=exposed["package/actual_once/science/EVALUATION_ROWS.jsonl"]
    match(ev_raw,{"bytes":156110,"sha256":"986a8179366f62120daca9d0e15cd834a03f5bb299e36a41fbb7bd0b2f881f0a"},"ORIGINAL_EXPOSED_LABEL_MEMBER")
    evs,_=rows(ev_raw,64)
    old_seal=loads(cache["PREDICTION_SEAL.json"])
    need(old_seal["schema"]=="hepta.fixed-field-consumer.prediction-seal.v1" and
         old_seal["evaluation_started"] is False and old_seal["original_C_score_calls"]==5632,"OLD_SEAL_SCOPE")
    for k,n,count in (("train_predictions","TRAIN_PREDICTIONS.jsonl",384),("exposed_predictions","EXPOSED_PREDICTIONS.jsonl",64)):
        match(cache[n],old_seal[k],"OLD_SEALED_TABLE")
        need(old_seal[k]["rows"]==count,"OLD_SEALED_ROWS")
    original=loads(stage["inputs/ORIGINAL_CONSTRAINTS.json"])["probes"]["hcsn"]
    fit=loads(stage["inputs/POSTERIOR_FIT_RESULT.json"])["probes"]["hcsn"]
    for a,b in (("constraint_row_indices","old_constraint_row_indices"),("constraint_row_ids","old_constraint_row_ids"),
                ("constraint_signs","constraint_signs"),("constraint_roles","constraint_roles"),("required_margins","required_margins")):
        need(type(original[a]) is list and len(original[a])==354 and original[a]==fit[b],"ORIGINAL_PROTECTION_METADATA")
    ids=original["constraint_row_indices"];rids=original["constraint_row_ids"]
    need(len(set(ids))==len(set(rids))==354 and all(type(i) is int and 0<=i<384 for i in ids),"PROTECTED_IDENTITIES")
    protection={}
    for i,rid,sgn,role in zip(ids,rids,original["constraint_signs"],original["constraint_roles"]):
        need(train[i]["row_id"]==rid and type(sgn) is int and sgn in (-1,1) and type(role) is str,"PROTECTION_ROW_BINDING")
        protection[i]={"row_id":rid,"sign":sgn,"role":role}
    known={n:0 for n in NEW};positive={n:0 for n in NEW};negative={n:0 for n in NEW}
    same_current={n:0 for n in NEW};protect_match={n:0 for n in NEW}
    minimum_slack={n:None for n in NEW};mode_counts={}
    seal_desc={"path":"PREDICTION_SEAL.json",**identity(p("actual_once/PREDICTION_SEAL.json"))}
    truth_by_flow={}
    for sequence,(pred,ev) in enumerate(zip(predictions,evaluations)):
        guard()
        need(type(pred["sequence"]) is int and pred["sequence"]==ev["sequence"]==sequence,"ROW_SEQUENCE")
        need(pred["schema"]=="hepta.exact-interval-consumer.prediction-row.v1" and
             ev["schema"]=="hepta.exact-interval-consumer.evaluation-row.v1","ROW_SCHEMA")
        need(pred["design"]==ev["design"] and pred["label_access"] is False and
             pred["old_score_access"] is False and pred["no_new_field_rounding"] is True,"ROW_DESIGN_SEAL_SCOPE")
        need(ev["prediction_seal"]==seal_desc and ev["fresh_holdout"] is False and
             ev["interval_unknowns_are_not_imputed"] is True and ev["new_numpy_score_observations"]==0,"EVAL_SEAL_SCOPE")
        need(set(pred["certificates"])==set(NEW) and set(ev["actions"])==set(METHODS),"EXACT_METHOD_SET")
        meta=pred["design"];actions={}
        for n in NEW:
            action,slack=check_interval(pred["certificates"][n]);actions[n]=action
            need(ev["actions"][n]==action and (action is None or type(ev["actions"][n]) is int),"ROW_ACTION_MATCH")
            known[n]+=int(action is not None);positive[n]+=int(action==1);negative[n]+=int(action==-1)
            mode=pred["certificates"][n]["rounding_scope"];mode_counts[mode]=mode_counts.get(mode,0)+1
            if action is not None:
                minimum_slack[n]=slack if minimum_slack[n] is None else min(minimum_slack[n],slack)
        if sequence<384:
            i=sequence;tr=train[i]
            need(meta=={"kind":"train","index":i,"row_id":tr["row_id"],"split":"train","design_sha256":bt[i]["design_sha256"]["hcsn"]},"TRAIN_DESIGN_IDENTITY")
            need(tr["split"]=="train" and type(tr["row_id"]) is int and
                 bt[i]["index"]==bte[i]["index"]==i and bt[i]["row_id"]==bte[i]["row_id"]==tr["row_id"],"ORIGINAL_TRAIN_ROW")
            y=tr["label"];need(type(y) is int and y in (-1,1) and bte[i]["terminal_label"]==y and type(bte[i]["terminal_label"]) is int,"TRAIN_LABEL")
            for n in OLD:
                actions[n]=cached_action(bt[i]["scores"][n])
                need(bte[i]["payoffs"][n]==int(actions[n]==y) and type(bte[i]["payoffs"][n]) is int,"ORIGINAL_TRAIN_PAYOFF")
            prot=protection.get(i);checks={}
            if prot:
                for n in NEW:
                    a=actions[n]
                    checks[n]={"original_sign":prot["sign"],"original_role":prot["role"],
                        "current_observed_action":actions["hcsn_nonnegative_residual"],"certified_new_action":a,
                        "current_matches_original_sign":actions["hcsn_nonnegative_residual"]==prot["sign"],
                        "certified_matches_original_sign":None if a is None else a==prot["sign"],
                        "original_sign_correct":prot["sign"]==y,"not_a_new_379_constraint_recheck":True}
                    COUNTS["protection_checks"]+=1
                    protect_match[n]+=int(a==prot["sign"])
            need(ev["role"]==(prot["role"] if prot else "UNPROTECTED_TRAIN") and ev["protection"]==checks,"SAVED_PROTECTION_CHECKS")
        else:
            flow,ai=divmod(sequence-384,5);arm=ARMS[ai];old=evs[flow]
            need(meta=={"kind":"exposed","flow":flow,"arm":arm,"design_sha256":bx[flow]["design_sha256"]["hcsn"][arm],"already_exposed":True},"EXPOSED_DESIGN_IDENTITY")
            need(bx[flow]["index"]==bx[flow]["flow"]==bxe[flow]["index"]==bxe[flow]["flow"]==old["flow"]==flow,"EXPOSED_OLD_FLOW_IDENTITY")
            y=old["terminal_label"];need(type(y) is int and y in (-1,1) and bxe[flow]["terminal_label"]==y,"EXPOSED_LABEL")
            g,within=divmod(flow,32);pair,pos=divmod(within,2);em=old["evaluation_metadata"]
            need(em==bxe[flow]["evaluation_metadata"]==ev["evaluation_metadata"] and
                 em["flow"]==flow and em["family_index"]==g and em["family"]==FAMILIES[g] and
                 em["pair"]==pair and em["mirror"]==(1,-1)[pos],"PAIR_METADATA_IDENTITY")
            if flow not in truth_by_flow:
                if pos:need(y==-truth_by_flow[flow-1],"MIRROR_LABELS")
                truth_by_flow[flow]=y
            else:need(truth_by_flow[flow]==y,"SAME_LABEL_FIVE_DESIGNS")
            for n in OLD:
                actions[n]=cached_action(bx[flow]["scores"][n][arm])
                need(bxe[flow]["payoffs"][n+"::"+arm]==int(actions[n]==y) and
                     type(bxe[flow]["payoffs"][n+"::"+arm]) is int,"ORIGINAL_EXPOSED_PAYOFF")
        need(type(ev["label"]) is int and ev["label"]==y and ev["actions"]==actions and
             all(type(ev["actions"][n]) is int for n in OLD),"SAVED_COMPLETE_EVALUATION")
        for n in NEW:same_current[n]+=int(actions[n]==actions["hcsn_nonnegative_residual"])
        journal({"kind":"SAVED_ROW_CHECKED","sequence":sequence,
            "prediction_line":identity(pred_raw[sequence]),"evaluation_line":identity(eval_raw[sequence]),
            "new_actions":{n:actions[n] for n in NEW},"old_cached_actions":{n:actions[n] for n in OLD},
            "label":y,"two_radius_endpoint_sign_checks":True,"no_dot_replay":True})

    summary=result["summary"]
    groups={"all_train":list(range(384)),"protected":sorted(protection),
            "unprotected":[i for i in range(384) if i not in protection]}
    for role in sorted({x["role"] for x in protection.values()}):
        groups["protected_role/"+role]=[i for i in sorted(protection) if protection[i]["role"]==role]
    need(set(summary["train"])==set(groups) and len(groups)==6 and len(groups["unprotected"])==30,"TRAIN_GROUP_PARTITION")
    compact_train={}
    for name,indices in groups.items():
        guard();table=[evaluations[i] for i in indices];saved=summary["train"][name]
        expected={"rows":len(table),"indices":indices,
            "methods":{n:method_summary(table,n) for n in METHODS},
            "comparisons":{a+"__vs__"+b:contrast_summary(table,a,b,False) for a,b in PAIRS}}
        need(saved==expected,"TRAIN_GROUP_SUMMARY_"+name)
        compact_train[name]={"rows":len(table),"correct":{n:expected["methods"][n]["correct_lower"] for n in METHODS},
            "unknown":{n:expected["methods"][n]["unknown"] for n in NEW},
            "new_vs_current_changes":{n:expected["comparisons"][n+"__vs__hcsn_nonnegative_residual"]["changes_upper"] for n in NEW}}
        journal({"kind":"TRAIN_GROUP_CHECKED","group":name,"rows":len(table),"method_summaries":5,"contrasts":7})
    need(set(summary["exposed"])==set(FAMILIES),"TWO_ORIGINAL_FAMILIES")
    compact_exposed={}
    for g,family in enumerate(FAMILIES):
        need(set(summary["exposed"][family])==set(ARMS),"FIVE_FIXED_DESIGNS")
        compact_exposed[family]={}
        for ai,arm in enumerate(ARMS):
            guard();indices=[384+5*flow+ai for flow in range(32*g,32*(g+1))]
            table=[evaluations[i] for i in indices]
            expected={"methods":{n:method_summary(table,n) for n in METHODS},
                "comparisons":{a+"__vs__"+b:contrast_summary(table,a,b,True) for a,b in PAIRS},
                "independent_pairs":16,"dependent_flows":32,"post_exposure_diagnostic":True}
            need(summary["exposed"][family][arm]==expected,"EXPOSED_PAIRED_SUMMARY")
            compact_exposed[family][arm]={"correct":{n:expected["methods"][n]["correct_lower"] for n in METHODS},
                "unknown":{n:expected["methods"][n]["unknown"] for n in NEW},
                "new_vs_current_changes":{n:expected["comparisons"][n+"__vs__hcsn_nonnegative_residual"]["changes_upper"] for n in NEW}}
            journal({"kind":"EXPOSED_GROUP_CHECKED","family":family,"arm":arm,
                "dependent_flows":32,"independent_pairs":16,"method_summaries":5,"contrasts":7})
    fixed_summary={"unique_designs":704,"new_exact_score_points":1408,"old_observations_reused":2112,
        "independent_exposed_pairs_total":32,"paired_summary_count":70,"old_1920_records_recomputed":False,
        "baseline_dot_products_recomputed":0,"baseline_interval_containment_computed":False,
        "actual_original_C_score_calls":0,"actual_new_numpy_scores_observed":False,
        "finite_graph_rounding_assumptions_required":True,"correctness_bounds_are_conditional":True,
        "stored_joint_q_not_renormalized":True,"new_blind_holdout_rows":0,
        "probability_calibration_defined":False,"financial_payoff_or_NDU_evaluated":False,
        "field_selection":False,"quality_adoption":False,"production_adoption":False}
    need({k:v for k,v in summary.items() if k not in ("train","exposed")}==fixed_summary,"SUMMARY_SCOPE_FLAGS")
    need(COUNTS["saved_interval_checks"]==1408 and COUNTS["saved_cached_actions"]==2112 and
         COUNTS["protection_checks"]==708 and COUNTS["method_summaries"]==80 and
         COUNTS["contrast_summaries"]==112 and COUNTS["row_records"]==720,"COMPLETE_AUDIT_ACCOUNTING")
    counts=result["counts"]
    zeros=("RNG_calls","baseline_dot_products_recomputed","candidate_selection_calls","field_RNE_calls",
        "model_forward_calls","model_imports","new_data_generation_calls","old_1920_recomputed",
        "optimizer_calls","original_C_score_calls")
    for k in zeros:need(type(counts[k]) is int and counts[k]==0,"PRODUCER_ZERO_"+k)
    expected_counts={"new_exact_score_entered":1408,"new_exact_score_returned":1408,
        "exact_row_dot_returned":2816,"exact_point_product_returned":135168,"absolute_scale_accumulations":135168,
        "exact_row_sum_additions":132352,"exact_final_subtractions":1408,"completed_train_designs":384,
        "completed_exposed_designs":320,"design_F64_words_exactly_decoded":33792,"new_F32_words_exactly_decoded":192,
        "design_sha_equalities":704,"interval_radius_evaluations":1408,"interval_endpoint_evaluations":2816,
        "old_score_observations_selected":2112,"cached_payoffs_checked":2112,"new_interval_label_assignments":1408,
        "train_labels_used":384,"unique_exposed_labels_used":64,"protected_interval_action_checks":708,
        "exposed_pair_comparisons":70,"exposed_method_summaries":50,"train_group_contrasts":42,
        "train_method_group_summaries":30,"zip_members_crc_read":189,"protection_metadata_decoded_after_seal":354}
    for k,v in expected_counts.items():need(type(counts[k]) is int and counts[k]==v,"PRODUCER_NAMED_COUNT_"+k)
    need(counts["prediction_sealed"] is True and counts["evaluation_started"] is True,"FINAL_PHASE_FLAGS")
    need(counts.get("four_mode_nonunderflow_certificates",0)==mode_counts.get("ALL_FOUR_STANDARD_ROUNDING_MODES_CONDITIONAL",0)
         and counts.get("rne_only_underflow_certificates",0)==mode_counts.get("RNE_ONLY_WITH_GRADUAL_UNDERFLOW_CONDITIONAL",0)
         and counts.get("strict_positive_certificates",0)==sum(positive.values())
         and counts.get("strict_negative_certificates",0)==sum(negative.values())
         and counts.get("zero_containing_unknown",0)==sum(704-known[n] for n in NEW),"SAVED_INTERVAL_CATEGORY_COUNTS")
    os.fsync(JOURNAL);os.close(JOURNAL);JOURNAL=None
    after=[]
    for d in inputs["files"]:
        guard();b=read_file(Path(d["path"]));after.append({"role":d["role"],**identity(b)})
    own_after={d["path"]:identity(read_file(BASE/d["path"],1<<20)) for d in source_freeze["files"]}
    post={"original_57_files_unchanged":after==before,"audit_frozen_sources_unchanged":own_after==own_before,
          "audit_freeze_unchanged":identity(read_file(BASE/"SOURCE_FREEZE.json",65536))==identity(fb)}
    write_new("INPUTS_AFTER.json",after);write_new("CLOSURE_DIFF.json",post)
    need(all(post.values()),"AUDIT_AFTER_CLOSURE")
    need(not any(k=="numpy" or k.startswith(("numpy.","torch","scipy","interval_math","fixed_inputs","evaluate_saved")) for k in sys.modules),"NO_PRODUCER_OR_NUMERICAL_IMPORT")
    rowdesc=identity(read_file(OUT/"ROW_CHECKS.private.jsonl",2<<20))
    report={"schema":"hepta.exact-interval.saved-independent-review.v1","review_pass":True,
        "producer_result_sha256":PRODUCER_SHA,"producer_source_freeze_sha256":inputs["producer_source_freeze_sha256"],
        "producer_completed_saved_receipt":True,"producer_full_terminal_carrier_retained":False,
        "producer_external_observation_scope":"Saved exact child external receipt and Root's explicitly normalized terminal observation; no reconstructed missing carrier.",
        "source_freeze":identity(fb),"input_binding":identity(ib),"input_files_verified":57,"producer_root_files":52,
        "original_input_files":5,"producer_reruns":0,"dot_replays":0,"new_C_score_calls":0,
        "interval_evidence_scope":"Exact saved S, A and grid-power fields were consumed as producer evidence. Radius, endpoints and sign are independently recomputed; products, sums and grid derivation were not replayed.",
        "conditional_arithmetic_contract":"Correctly rounded binary64 two 48-term row dots and final subtraction; permitted trees/FMA as frozen proof; no FTZ/DAZ, reduced-precision or unqualified backend assertion.",
        "mode_counts":mode_counts,"known_actions":known,"positive_actions":positive,"negative_actions":negative,
        "unknown_actions":{n:704-known[n] for n in NEW},
        "new_actions_equal_current_saved_action":same_current,"protected_original_sign_matches":protect_match,
        "minimum_strict_interval_distance_from_zero":{n:qwrite(q) if q is not None else None for n,q in minimum_slack.items()},
        "all_704_new_actions_equal_current_each_field":all(same_current[n]==704 for n in NEW),
        "train_summary":compact_train,"exposed_summary":compact_exposed,
        "independent_exposed_pairs":32,"exposed_flow_count":64,"five_designs_do_not_multiply_independent_sample_size":True,
        "new_blind_holdout":False,"financial_NDU_evaluated":False,"production_adoption":False,
        "original_numpy_unknown_status_unchanged":True,"original_F32_path_FAILED_status_unchanged":True,
        "old_379_constraint_recheck":False,"new_weight_norm_recompute":False,
        "counts":dict(COUNTS),"row_checks":rowdesc,"after_closure":post,
        "producer_cpu_prefix_s":result["cpu_seconds"],"producer_wall_before_result_fsync_s":result["elapsed_before_result_fsync"],
        "producer_outer_wall_s":external["elapsed_seconds"],"timing_origins_not_additive":True,
        "audit_cpu_interval_prefix_s":time.process_time()-CPU_BOOT,"audit_wall_prefix_s":time.monotonic()-BOOT,
        "original_complete_custody":{"library_file_id":inputs["original_library_file_id"],"version":0,"zip_sha256":inputs["original_zip_sha256"]},
        "limitations":["This audit does not prove the saved exact S/A/grid fields equal a new independently replayed dot product.",
          "The strict interval action statement remains conditional on the frozen arithmetic graph; it is not a new NumPy observation.",
          "Source/runtime/input before-after records and all original file bytes agree; no historical OS memory state or atomic filesystem guarantee is reconstructed.",
          "Classification action equality and saved accuracy counts do not establish probability calibration, financial payoff or NDU improvement."]}
    rd=write_new("RESULT.public.json",report)
    files=[{"path":p.name,**identity(read_file(p,2<<20))} for p in sorted(OUT.iterdir()) if p.is_file()]
    write_new("EVIDENCE_MANIFEST.json",{"files":files,"excludes":["EVIDENCE_MANIFEST.json","TERMINAL.json"]})
    write_new("TERMINAL.json",{"status":"completed","result":rd,"external_exit_required":True,
        "audit_cpu_since_process_start_s":time.process_time(),"audit_wall_before_terminal_fsync_s":time.monotonic()-BOOT,
        "dot_replays":0,"original_target_imports":0})
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    members=list(OUT.iterdir())
    need(len(members)<=16 and sum(p.stat().st_size for p in members)<=8<<20,"FINAL_AUDIT_OUTPUT_CAP")
    need(time.monotonic()-BOOT<28,"FINAL_AUDIT_SUCCESS_DEADLINE")
    print(json.dumps({"status":"SAVED_ONLY_AUDIT_COMPLETED","result":rd,
        "records":COUNTS["row_records"],"intervals":COUNTS["saved_interval_checks"],
        "cached_actions":COUNTS["saved_cached_actions"],"dot_replays":0}))

if __name__=="__main__":
    for sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU):
        signal.signal(sig,lambda s,_:os._exit(124 if s==signal.SIGALRM else 143 if s==signal.SIGTERM else 152))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU})
    signal.alarm(30)
    resource.setrlimit(resource.RLIMIT_CPU,(20,21))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    allowed=sorted(os.sched_getaffinity(0))
    if not allowed:raise RuntimeError("NO_CPU")
    os.sched_setaffinity(0,{allowed[0]})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
    try:main()
    except BaseException as exc:
        if OUT.is_dir():
            try:write_new("FAILURE.json",{"status":"FAILED_SAVED_ONLY_AUDIT","error":type(exc).__name__,
                "message":str(exc)[:1024],"traceback":traceback.format_exc()[-6000:],
                "counts_completed_lower_bounds":dict(COUNTS),"automatic_retry":False,
                "dot_replays":0,"original_target_imports":0})
            except Exception:pass
        raise
    finally:
        if JOURNAL is not None:
            try:os.fsync(JOURNAL)
            finally:os.close(JOURNAL)
