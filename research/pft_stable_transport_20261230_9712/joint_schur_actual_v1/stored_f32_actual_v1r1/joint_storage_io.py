"""One source-bound stored-F32 pass after a compatible Schur terminal; stdlib only."""
import base64
import encodings.cp437
import hashlib
import io
import json
import math
import os
import re
import resource
import signal
import stat
import sys
import time
import types
import zipfile
from fractions import Fraction

ARCHIVE = (2765970,"efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa")
INPUT = (86463,"1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316")
CAPSULE = (42008,"77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8")
SCHUR_FREEZE = (4696,"017ea2d51e1833d03d798545ecbaec3f750f837a98fedad1e784ec74970bff45")
DEPS = {
 "joint_storage_step_draft.py":(9599,"03d4e88fb50389d3456f2d20b55b1ca99f425ee53e4aa3e3c58ccf86cecdbd5f"),
 "exact_binary32_rne.py":(2541,"59b22bce2744b4e17376f6d386b70095cebb007fe566d32772ce858282b2c456"),
 "affine_actual_spec.py":(6193,"1bfb7eef2eb77531b6650ba5bdd153fcee112e716df28ae1011b84d686feb0c2")}
FILE_CAPS = {"archive":ARCHIVE[0],"schur_freeze":8192,"witness":25165824,
             "summary":131072,"terminal":65536}
OUT_CAPS = {"INTENT.json":32768,"JOINT_ROWS_F32_LE.private.bin":1536,
           "STORAGE_DIAGNOSTICS.private.json":1048576,"STORAGE_RECEIPT.json":131072}
OLD_NAMES = ("affine_contract.py","affine_linear.py","affine_lift.py",
 "wire_process_cleanup_v2.py","affine_actual_spec.py","affine_actual_inputs.py","affine_actual_run.py")
ZIP_ROSTER = {"ARTIFACT_MANIFEST.json"} | {"prepared/"+x for x in OLD_NAMES +
 ("AFFINE_INPUT_V1.json","EXECUTION_PROTOCOL.json","ACTUAL_FREEZE.json")} | {
 "actual/"+x for x in ("CALL_INTENT.json","AFFINE_WITNESS.private.json",
 "AFFINE_TRACE.json","AFFINE_SUMMARY.json","child.stdout","child.stderr")}
SHA = re.compile(r"[0-9a-f]{64}")
HEX = re.compile(r"-?(?:0|[1-9a-f][0-9a-f]*)")
T, CORE_TRACE, ERRORS, WRITES = {}, {}, [], {}
START, CPU = time.monotonic(), time.process_time()

class Failure(Exception):
    pass

def need(value,code):
    if not value:
        raise Failure(code)

def tick(key,n=1):
    T[key] = T.get(key,0)+n

def err(stage,exc):
    return {"stage":stage,"type":type(exc).__name__,
            "code":str(exc) if isinstance(exc,Failure) else "ORDINARY_EXCEPTION"}

def identity(raw):
    tick("hash_calls"); tick("hashed_bytes",len(raw))
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def record(pin):
    return {"bytes":pin[0],"sha256":pin[1]}

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)

def same(a,b):
    return canonical(a)==canonical(b)

def close_fd(fd):
    tick("closes_attempted")
    try:
        os.close(fd); tick("closes_returned"); return True
    except BaseException as exc:
        ERRORS.append(err("close",exc)); return False

def read_file(path,pin,cap):
    tick("file_reads_attempted")
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    tick("file_opens_returned")
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=cap,"FILE_TYPE_CAP")
        with os.fdopen(fd,"rb",closefd=False) as stream:
            raw=stream.read(cap+1)
            tick("file_reads_returned"); tick("file_bytes_returned",len(raw))
        after=os.fstat(fd)
        need(len(raw)==before.st_size and len(raw)<=cap and
             all(getattr(before,k)==getattr(after,k) for k in
                 ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"FILE_CHANGED")
        observed=identity(raw); need(same(observed,record(pin)),"FILE_PIN")
    finally:
        closed=close_fd(fd)
    need(closed,"READ_CLOSE"); tick("file_reads_validated")
    return raw,observed

def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,"DUPLICATE_KEY"); out[k]=v
        return out
    def bad(value):
        raise Failure("NONFINITE_JSON")
    tick("json_reads_attempted")
    value=json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
    tick("json_reads_returned"); return value

def rat(value):
    tick("fraction_records_attempted")
    need(type(value) is dict and set(value)=={"numerator_hex","denominator_hex"},"FRACTION_FIELDS")
    a,b=value["numerator_hex"],value["denominator_hex"]
    need(type(a) is str and type(b) is str and len(a)<=8193 and len(b)<=8192
         and HEX.fullmatch(a) and HEX.fullmatch(b),"FRACTION_HEX")
    n,d=int(a,16),int(b,16); tick("fraction_records_decoded")
    need(d>0 and format(n,"x")==a and format(d,"x")==b and
         max(abs(n).bit_length(),d.bit_length())<=32768 and math.gcd(n,d)==1,"FRACTION_CANONICAL")
    tick("fraction_records_validated"); return Fraction(n,d)

def get_input(raw):
    tick("zip_opens_attempted")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        tick("zip_opens_returned")
        entries=z.infolist()
        need(len(entries)==17 and {e.filename for e in entries}==ZIP_ROSTER
             and not z.comment and sum(e.file_size for e in entries)<=ARCHIVE[0],"ZIP_ROSTER")
        for e in entries:
            need(e.compress_type==zipfile.ZIP_STORED and e.compress_size==e.file_size
                 and e.flag_bits==0 and stat.S_ISREG(e.external_attr>>16),"ZIP_METADATA")
        name="prepared/AFFINE_INPUT_V1.json"
        tick("zip_members_attempted")
        with z.open(name) as f:
            payload=f.read(INPUT[0]+1)
            tick("zip_members_returned"); tick("zip_bytes_returned",len(payload))
        need(len(payload)==z.getinfo(name).file_size and same(identity(payload),record(INPUT)),"INPUT_MEMBER_PIN")
        tick("zip_members_validated")
    tick("zip_closes_completed")
    return parse(payload)

def bind_terminal(w,s,o,freeze,ids):
    need(freeze["schema"]=="pft.incremental-schur.freeze.v1" and len(freeze["files"])==7,"SCHUR_FREEZE")
    pins=freeze["files"]
    need(o["schema"]=="pft.schur.local-receipt.v1" and o["route"]=="local_executor"
         and o["status"]=="accepted_scientific_terminal" and o["errors"]==[]
         and o["child_start_attempts"]==1 and o["child_handle_observed"] is True
         and o["terminal_confirmed"] is True and o["automatic_retry"] is False,"OUTER_TERMINAL")
    cost=o["whole_child"]
    need(type(cost) is dict and type(cost["returncode"]) is int and cost["returncode"]==0
         and os.WIFEXITED(cost["raw_wait_status"]) and os.WEXITSTATUS(cost["raw_wait_status"])==0,
         "WHOLE_CHILD_EXIT")
    need(o["science_commit"]=="7dd45d79122ae19cdd0793598ee369973e0c912a"
         and same(o["source_before"],pins) and same(o["source_after"],pins)
         and same(o["input_before"],record(ARCHIVE)) and same(o["input_after"],record(ARCHIVE))
         and same(o["science_freeze"],record(SCHUR_FREEZE)),"OUTER_SOURCE_INPUT")
    expected_support={
      "local_once.py":{"bytes":9096,"sha256":"21f8cee96f589df841a694fb9c498abcf0ddb6327c1aaba25968a54b1c98cce9"},
      "run_once.py":{"bytes":21436,"sha256":"17550ee59a0423347df4a20178f2e736dd38430b13600f90f19eaaa262ff9295"},
      "SOURCE_FREEZE_V1.json":record(SCHUR_FREEZE)}
    need(same(o["support_source_before"],expected_support) and
         same(o["support_source_after"],expected_support),"OUTER_SUPPORT_IDENTITY")
    need(s["schema"]=="pft.incremental-schur.summary.v1" and
         s["status"]==o["scientific_status"]=="completed_compatible" and s["compatible"] is True
         and s["errors"]==[] and s["solver_calls_attempted"]==s["solver_calls_returned"]==7
         and s["solver_calls_incompatible"]==0,"COMPATIBLE_SUMMARY")
    for name,key in (("SCHUR_WITNESS.private.json","witness"),("SCHUR_SUMMARY.json","summary")):
        need(same(o["scientific_result_files"][name],ids[key]) and
             same(o["artifacts"]["science/"+name],ids[key]),"OUTER_OUTPUT_PIN")
    need(same(s["files"]["SCHUR_WITNESS.private.json"],ids["witness"]),"SUMMARY_WITNESS_PIN")
    wr=s["all_output_writes_before_summary"]["SCHUR_WITNESS.private.json"]
    need(wr["closed"] is True and wr["completed"] is True
         and wr["bytes_returned"]==ids["witness"]["bytes"]
         and wr["sha256"]==ids["witness"]["sha256"],"WITNESS_WRITE_COMPLETE")
    need(w["schema"]=="pft.incremental-schur.witness.v1" and w["status"]=="completed_compatible"
         and w["compatible"] is True and w["all_original_132_and_new_96_equalities_verified"] is True
         and w["fresh_holdout"] is False and w["native_feasibility_verified"] is False,"WITNESS_SCOPE")
    need(type(w["schur_rank"]) is int and 0<=w["schur_rank"]<=32
         and w["joint_rank"]==44+w["schur_rank"]==s["joint_rank"]
         and w["schur_rank"]==s["schur_rank"],"RANK_BINDING")
    rr=w["all_228_constraint_residuals"]
    need(type(rr) is list and len(rr)==3 and all(type(row) is list and len(row)==76 for row in rr),
         "IDEAL_RESIDUAL_SHAPE")
    for row in rr:
        for value in row:
            need(rat(value)==0,"SEALED_IDEAL_RESIDUAL")
            tick("ideal_zero_records")
    need(same(w["minimum_half_energy"],s["minimum_half_energy"])
         and same(w["minimum_half_energy"],w["joint_dual_lower"])
         and rat(w["incremental_orthogonality"])==0,"INHERITED_ENERGY_DUAL")
    energy=rat(w["minimum_half_energy"])
    optimum=w["candidate"]
    need(type(optimum) is list and len(optimum)==3 and
         all(type(row) is list and len(row)==128 for row in optimum),"OPTIMUM_SHAPE")
    return tuple(tuple(rat(v) for v in row) for row in optimum),energy

def bind_input(v,w,spec):
    need(v["schema"]=="pft.exact-affine.actual-reuse-input.v1" and v["source_audit_accepted"] is True,
         "INPUT_SCHEMA")
    science=dict(spec.RESULTS_PIN,git_commit=spec.RESULTS_COMMIT,
        path="research/pft_stable_transport_20261230_9712/kl_actual_compare_v1/RESULTS.json")
    need(same(v["source_science_result"],science) and same(v["source_audit_stdout"],spec.AUDIT_STDOUT_PIN)
         and v["source_audit_code_sha256"]==spec.AUDIT_SOURCE_SHA,"INPUT_LINEAGE")
    need(same(v["parent_checkpoint_metadata"],{"bytes":28143920,"sha256":spec.CHECKPOINT_SHA})
         and same(v["parent_head_metadata"],{"bytes":25755648,"dtype":"float32",
             "shape":[50304,128],"sha256":spec.PARENT_HEAD_SHA}),"PARENT_BINDING")
    need(same(v["head_row_ids"],spec.ROW_IDS) and same(v["wanted_delta_f64"],spec.WANTED_HEX)
         and same(v["dimensions"],{"d":128,"m":44,"k":3,"protected":32,"targets":12})
         and same(v["construction_for_next_core"],spec.EXPECTED_CONSTRUCTION)
         and type(v["original_npz_reads_in_extraction"]) is int and v["original_npz_reads_in_extraction"]==0
         and type(v["model_calls"]) is int and v["model_calls"]==0,"TARGET_BINDING")
    cap=v["capsule"]
    need(cap["schema"]=="pft.kl.exact-lift-reuse-capsule.v1" and
         same(cap["source_archive"],spec.ARCHIVE_PIN) and same(cap["source_results"],spec.RESULTS_PIN)
         and same(cap["data_identity"],record(CAPSULE)),"CAPSULE_IDENTITY")
    need(same(cap["teacher_call_ids"],list(range(65,77))) and
         same(cap["protect_call_ids"],list(range(77,109))) and
         same(cap["parent_new32_call_ids"],list(range(1,33))) and same(cap["row_ids"],spec.ROW_IDS),
         "CALL_ROW_ORDER")
    lineage=w["input_lineage"]
    need(same(lineage["archive"],record(ARCHIVE)) and same(lineage["input"],record(INPUT))
         and same(lineage["capsule"],record(CAPSULE)) and same(lineage["segments"],cap["segments"])
         and same(lineage["old_order"],v["constraint_order"])
         and same(lineage["old_contract"],spec.EXPECTED_CONSTRUCTION)
         and same(lineage["exposed_new_call_ids"],list(range(1,33))),"SCHUR_INPUT_LINEAGE")
    need(type(cap["data_base64"]) is str and len(cap["data_base64"])==56012,"BASE64_SIZE")
    tick("base64_attempted"); raw=base64.b64decode(cap["data_base64"],validate=True)
    tick("base64_returned"); tick("capsule_bytes_decoded",len(raw))
    need(same(identity(raw),record(CAPSULE)) and
         base64.b64encode(raw).decode("ascii")==cap["data_base64"],"CAPSULE_BYTES")
    need(type(cap["segments"]) is list and len(cap["segments"])==6,"SEGMENTS")
    parts={}
    for e,fixed in zip(cap["segments"],spec.SEGMENTS):
        name,offset,size,shape,dtype,npz,npy,sha=fixed
        need(same({k:e[k] for k in ("name","offset","bytes","array","npz","npy")},
          {"name":name,"offset":offset,"bytes":size,"array":{"bytes":size,"shape":shape,
           "dtype":dtype,"sha256":sha},"npz":npz,"npy":npy}),"SEGMENT_METADATA")
        part=raw[offset:offset+size]; need(same(identity(part),{"bytes":size,"sha256":sha}),"SEGMENT_BYTES")
        count=shape[0] if len(shape)==2 else 1
        need(type(e["row_payload_sha256"]) is list and len(e["row_payload_sha256"])==count,"ROW_COUNT")
        for j,sha in enumerate(e["row_payload_sha256"]):
            need(identity(part[j*size//count:(j+1)*size//count])["sha256"]==sha,"ROW_SHA")
        parts[name]=part
    order=v["constraint_order"]
    need(type(order) is list and len(order)==44,"COLUMN_ORDER")
    for i,item in enumerate(order):
        protected,j=i<32,i if i<32 else i-32
        need(item["role"]==("kl_protect" if protected else "kl_teacher")
             and type(item["index_within_role"]) is int and item["index_within_role"]==j
             and type(item["call_id"]) is int and item["call_id"]==(77 if protected else 65)+j
             and item["hidden_sha256"]==cap["segments"][1 if protected else 0]["row_payload_sha256"][j],
             "COLUMN_ROLE_BINDING")
    ids=[]
    for offset in (0,8,16):
        ids.append(int.from_bytes(parts["row_ids"][offset:offset+8],"little",signed=True))
        tick("i64_decodes")
    need(ids==spec.ROW_IDS,"ROW_IDS")
    def decode(raw):
        rows=[]
        for offset in range(0,len(raw),512):
            row=[]
            for i in range(offset,offset+512,4):
                tick("feature_f32_attempted")
                word=int.from_bytes(raw[i:i+4],"little")
                tick("feature_f32_returned")
                e,f=(word>>23)&255,word&0x7fffff
                need(e!=255,"FEATURE_NONFINITE")
                u=f if e==0 else (0x800000|f)<<(e-1)
                row.append(-u if word>>31 else u); tick("feature_f32_validated")
            rows.append(tuple(row))
        return rows
    H=decode(parts["protect_hidden"])+decode(parts["teacher_hidden"])+decode(parts["parent_new32_hidden"])
    q=[[0]*76 for unused in range(3)]
    for i,row in enumerate(spec.WANTED_HEX):
        for h,text in enumerate(row):
            tick("dyadic_attempted")
            m=re.fullmatch(r"(-?)0x1\.([0-9a-f]{13})p([+-][0-9]+)",text)
            need(m is not None,"D_FORMAT"); e=int(m[3])-52; need(-56<=e<=-49,"D_EXPONENT")
            q[h][32+i]=(-1 if m[1] else 1)*int("1"+m[2],16)<<(298+e)
            tick("dyadic_returned")
    need(T["feature_f32_validated"]==9728 and T["i64_decodes"]==3 and T["dyadic_returned"]==36,
         "INPUT_DECODE_COUNTS")
    return parts["original_rows"],H,q

def ready(value):
    if type(value) is Fraction:
        return {"numerator_hex":format(value.numerator,"x"),"denominator_hex":format(value.denominator,"x")}
    if type(value) is dict:
        return {k:ready(v) for k,v in value.items()}
    if type(value) in (tuple,list):
        return [ready(v) for v in value]
    if type(value) is float:
        need(math.isfinite(value),"NONFINITE_METADATA_FLOAT")
        return value
    need(value is None or type(value) in (str,int,bool),"JSON_VALUE_TYPE")
    return value

def write_file(out,name,raw):
    need(len(raw)<=OUT_CAPS[name],"OUTPUT_SIZE")
    wr=WRITES[name]={"attempted":1,"bytes_returned":0,"closed":False,"completed":False}
    fd=os.open(os.path.join(out,name),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    try:
        while wr["bytes_returned"]<len(raw):
            n=os.write(fd,raw[wr["bytes_returned"]:])
            need(n>0,"ZERO_WRITE"); wr["bytes_returned"]+=n
    finally:
        wr["closed"]=close_fd(fd)
    need(wr["closed"],"WRITE_CLOSE"); wr["completed"]=True
    return identity(raw)

def encode(value):
    return (canonical(ready(value))+"\n").encode("ascii")

def main():
    out=None; stage="entry"; before={}; after={}; sources={}; input_specs={}; ids={}; outputs={}
    completed=False; manifest_identity=None; manifest_spec=None; limits=None
    try:
        need(len(sys.argv)==5 and SHA.fullmatch(sys.argv[3]) and SHA.fullmatch(sys.argv[4]),"ARGV")
        need(sys.platform=="linux" and (3,11)<=sys.version_info[:2]<=(3,14) and
             sys.flags.isolated==sys.flags.no_site==1 and sys.dont_write_bytecode,"RUNTIME")
        for key,lim in ((resource.RLIMIT_CPU,(29,30)),(resource.RLIMIT_AS,(536870912,)*2),
           (resource.RLIMIT_FSIZE,(1048576,)*2),(resource.RLIMIT_CORE,(0,0)),(resource.RLIMIT_NOFILE,(32,32))):
            resource.setrlimit(key,lim)
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        os.nice(max(0,15-os.getpriority(os.PRIO_PROCESS,0)))
        def stop(signum,frame):
            raise Failure("DEADLINE_OR_CPU")
        signal.signal(signal.SIGALRM,stop); signal.signal(signal.SIGXCPU,stop); signal.alarm(35)
        limits={"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),"address_space_bytes":536870912,
          "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
          "child_alarm_seconds":35,"filesize_bytes":1048576}
        own=os.path.abspath(__file__); root=os.path.dirname(own)
        pin=(os.stat(own,follow_symlinks=False).st_size,sys.argv[3])
        unused,before["joint_storage_io.py"]=read_file(own,pin,32768); sources["joint_storage_io.py"]=(own,pin)
        modules={}
        for name,pin in DEPS.items():
            path=os.path.join(root,name); code,before[name]=read_file(path,pin,16384); sources[name]=(path,pin)
            tick("module_loads_attempted"); module=types.ModuleType("_joint_storage_"+name[:-3])
            module.__file__=path; exec(compile(code,path,"exec"),module.__dict__)
            tick("module_loads_returned"); modules[name]=module
        manifest_path=os.path.abspath(sys.argv[1])
        mpin=(os.stat(manifest_path,follow_symlinks=False).st_size,sys.argv[4])
        raw,manifest_identity=read_file(manifest_path,mpin,16384); request=parse(raw)
        manifest_spec=(manifest_path,mpin)
        need(set(request)=={"schema","request_id","files","root_observed_schur_outer_exit_code",
             "root_observed_schur_outer_terminal"} and request["schema"]=="pft.joint76.storage-inputs.v1"
             and request["request_id"]=="pft971240-joint76-stored-once-v1"
             and request["root_observed_schur_outer_terminal"] is True
             and type(request["root_observed_schur_outer_exit_code"]) is int
             and request["root_observed_schur_outer_exit_code"]==0,"MANIFEST_ADMISSION")
        need(set(request["files"])==set(FILE_CAPS),"INPUT_ROSTER")
        inputs={}
        for name,entry in request["files"].items():
            need(set(entry)=={"path","bytes","sha256"} and type(entry["path"]) is str
                 and os.path.isabs(entry["path"]) and len(entry["path"])<=4096
                 and type(entry["bytes"]) is int and 0<entry["bytes"]<=FILE_CAPS[name]
                 and type(entry["sha256"]) is str and SHA.fullmatch(entry["sha256"]),"INPUT_ENTRY")
            input_specs[name]=(entry["path"],(entry["bytes"],entry["sha256"]),FILE_CAPS[name])
        need(input_specs["archive"][1]==ARCHIVE and input_specs["schur_freeze"][1]==SCHUR_FREEZE,"FIXED_INPUTS")
        wanted=os.path.abspath(sys.argv[2]); os.mkdir(wanted,0o700); out=wanted
        outputs["INTENT.json"]=write_file(out,"INTENT.json",encode({"schema":"pft.joint76.storage-intent.v1",
          "source":before,"request":manifest_identity,"limits":limits,"maximum_core_calls":1,
          "maximum_rne_calls":384,"old_controls":0,"solver_model_npz_native_calls":0}))
        stage="read_and_bind"
        for name,(path,pin,cap) in input_specs.items():
            raw,ids[name]=read_file(path,pin,cap)
            inputs[name]=raw if name=="archive" else parse(raw)
        optimum,energy=bind_terminal(inputs["witness"],inputs["summary"],inputs["terminal"],inputs["schur_freeze"],ids)
        v=get_input(inputs["archive"])
        parent,H,q=bind_input(v,inputs["witness"],modules["affine_actual_spec.py"])
        stage="one_storage_core"; tick("storage_core_attempted")
        result=modules["joint_storage_step_draft.py"].analyze_joint_storage(
            optimum,parent,H,q,energy,modules["exact_binary32_rne.py"].round_binary32_exact,trace=CORE_TRACE)
        tick("storage_core_returned")
        rows=result.pop("raw_rows")
        need(CORE_TRACE["rne_attempted"]==CORE_TRACE["rne_returned"]==CORE_TRACE["rne_finite"]==384
             and CORE_TRACE["parent_words_decoded"]==CORE_TRACE["new_words_decoded"]==384
             and CORE_TRACE["residual_subtractions"]==228,"CORE_COUNTS")
        for key in ("all_228_residual_numerators","all_228_rounding_envelope_numerators"):
            result[key]=[[format(n,"x") for n in row] for row in result[key]]
        result.update(integer_matrix_encoding="canonical_signed_hex",
          input_identities=ids,head_row_ids=v["head_row_ids"],external_lineage_verified_by_adapter=True,
          inherited_joint_dual_and_ideal_feasibility=True,full_input_f32_words=10112,
          adapter_feature_words=9728,core_parent_words=384,new_rne_words=384,
          protection_constraints=192,protection_comparisons=192,
          protection_half_ulp_sufficient_comparisons=192,
          oldY_numeric_decodes=0,old_witness_member_reads=0)
        stage="write_candidate_and_diagnostics"
        outputs["JOINT_ROWS_F32_LE.private.bin"]=write_file(out,"JOINT_ROWS_F32_LE.private.bin",rows)
        outputs["STORAGE_DIAGNOSTICS.private.json"]=write_file(out,"STORAGE_DIAGNOSTICS.private.json",encode(result))
        completed=True
    except BaseException as exc:
        ERRORS.append(err(stage,exc))
    finally:
        for name,(path,pin) in sources.items():
            try:
                unused,after[name]=read_file(path,pin,32768)
            except BaseException as exc:
                ERRORS.append(err("source_after_"+name,exc))
        for name,(path,pin,cap) in input_specs.items():
            try:
                unused,observed=read_file(path,pin,cap)
                need(name in ids and same(observed,ids[name]),"INPUT_AFTER")
                tick("input_after_validated")
            except BaseException as exc:
                ERRORS.append(err("input_after_"+name,exc))
        if manifest_spec is not None:
            try:
                path,pin=manifest_spec
                unused,observed=read_file(path,pin,16384)
                need(same(observed,manifest_identity),"MANIFEST_AFTER")
                tick("manifest_after_validated")
            except BaseException as exc:
                ERRORS.append(err("manifest_after",exc))
        if sources and not same(before,after):
            ERRORS.append({"stage":"source_after","type":"IdentityError","code":"SOURCE_CHANGED"})
    report={"schema":"pft.joint76.storage-receipt.v1","completed":completed and not ERRORS,
       "stage":stage,"errors":ERRORS,"counts":T,"core_trace":CORE_TRACE,"writes":WRITES,
       "source_before":before,"source_after":after,"input_identities":ids,"request_identity":manifest_identity,
       "outputs":outputs,"limits":limits,"python":sys.version,"whole_child_cost":None,
       "compute_cutoff":{"wall_seconds":time.monotonic()-START,"cpu_seconds":time.process_time()-CPU,
          "maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          "excludes":"following final receipt/stdout/exit; external wait4 required"},
       "solver_model_npz_native_calls":0,"qualification_replays":0,"candidate_installed":False}
    try:
        need(out is not None,"NO_OUTPUT_DIRECTORY")
        write_file(out,"STORAGE_RECEIPT.json",encode(report))
    except BaseException as exc:
        ERRORS.append(err("receipt",exc)); report["completed"]=False
    final=encode({"schema":"pft.joint76.storage-final.v1","completed":report["completed"] and not ERRORS,
                  "errors":ERRORS,"counts":T,"core_trace":CORE_TRACE,"outputs":outputs})
    need(len(final)<=16384,"STDOUT_CAP")
    sys.stdout.buffer.write(final); sys.stdout.buffer.flush(); signal.alarm(0)
    return 0 if report["completed"] and not ERRORS else 1

if __name__=="__main__":
    try:
        code=main()
    except BaseException as exc:
        try:
            os.write(2,("STORAGE_UNHANDLED:"+type(exc).__name__+"\n").encode("ascii","replace")[:256])
        except BaseException:
            pass
        code=2
    raise SystemExit(code)
