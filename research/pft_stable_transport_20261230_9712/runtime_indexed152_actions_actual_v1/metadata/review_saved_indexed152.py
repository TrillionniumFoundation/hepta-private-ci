"""SOURCE_ONLY: audit retained indexed152 outputs; never invoke model or router."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import struct
import time

V, UNIT = 50304, 1 << 149
FIXTURE = (42643, "35e297322206ee9d06a7d71463650114695c4eeb77694de2cfeef7ea2ba7c274")
PROFILE = (25560, "9845ae0c5af26a2e704e1d46e25bfef05184393094425ddd64a7e734d7bde570")
SOURCE_FREEZE = (87614, "8606bf291ada234e50bc2bed045bc00f9bf845882286f631db0ba39f93f1867a")
ELF = (22224, "4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2")
BODY = (6272, "ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac")
REPORT = {"schema":"pft.indexed152-retained-record-audit.v1",
          "status":"entered", "checks":0, "failures":[], "forwards":[],
          "native_records":[], "new_model_calls":0, "new_ELF_calls":0,
          "new_geometry_or_RNE_calls":0, "files_read":0, "bytes_read":0,
          "scope":"Retained JSON, opaque bytes and exact stored-F32 measurements only"}
CACHE = {}

def check(ok, code):
    REPORT["checks"] += 1
    if not ok:
        raise RuntimeError(code)

def pairs(items):
    result = {}
    for k,v in items:
        check(k not in result, "DUPLICATE_JSON_KEY")
        result[k] = v
    return result

def bad_constant(text):
    raise RuntimeError("NONFINITE_JSON")

def finite_float(text):
    x = float(text)
    check(math.isfinite(x), "NONFINITE_JSON")
    return x

def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant,
                      parse_float=finite_float)

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def read(path, cap, pin=None):
    path = Path(path)
    check(path.is_file() and not path.is_symlink() and path.resolve(strict=True)==path,
          "LOCAL_REGULAR_CANONICAL")
    st = path.stat()
    check(0 <= st.st_size <= cap, "READ_CAP")
    with path.open("rb") as f:
        before = os.fstat(f.fileno())
        raw = f.read(cap+1)
        after = os.fstat(f.fileno())
    identity = lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    check(identity(before)==identity(after) and len(raw)==before.st_size, "READ_CHANGED")
    REPORT["files_read"] += 1
    REPORT["bytes_read"] += len(raw)
    actual = (len(raw),hashlib.sha256(raw).hexdigest())
    if pin is not None:
        check(actual==tuple(pin), "READ_PIN")
    return raw

def document(path, cap=1<<20, pin=None):
    return parse(read(path,cap,pin))

def integer_token(text):
    check(type(text) is str and re.fullmatch(r"-?(0|[1-9][0-9]{0,99})",text) is not None,
          "INTEGER_TOKEN")
    return int(text)

def units(raw):
    check(len(raw)==4*V,"LOGIT_BYTES")
    out=[]
    for (word,) in struct.iter_unpack("<I",raw):
        exp, frac = (word>>23)&255, word&0x7fffff
        check(exp!=255,"LOGIT_NONFINITE")
        magnitude = frac if exp==0 else ((1<<23)+frac) << (exp-1)
        out.append(-magnitude if word>>31 else magnitude)
    return out

def measure_margin(raw,target):
    value=units(raw)
    check(type(target) is int and 0<=target<V,"TARGET")
    best=max(range(V),key=value.__getitem__)
    competitor=max((i for i in range(V) if i!=target),key=value.__getitem__)
    delta=value[target]-value[competitor]
    return {"target":target,"argmax":best,"competitor":competitor,
            "margin_units_2pow_minus149":str(delta),
            "margin_at_least_one":delta>=UNIT,"strict_target_argmax":delta>0}

def measure_retention(parent,field):
    a,b=units(parent),units(field)
    maximum=max(abs(x-y) for x,y in zip(a,b))
    changed=sum(parent[i:i+4]!=field[i:i+4] for i in range(0,4*V,4))
    return {"all_50304_compared":True,"all_bytes_equal":parent==field,
            "changed_bit_patterns":changed,"max_units_2pow_minus149":str(maximum),
            "max_difference_at_most_1_over5000":maximum*5000<=UNIT,
            "argmax_equal":max(range(V),key=a.__getitem__)==max(range(V),key=b.__getitem__)}

def session_payloads(raw,logits,hidden):
    check(len(raw)>=8,"SAFETENSORS_HEADER")
    n=int.from_bytes(raw[:8],"little")
    check(0<n<=65536 and 8+n<=len(raw),"SAFETENSORS_HEADER_CAP")
    header=parse(raw[8:8+n]); payload=raw[8+n:]
    check(set(header)=={"last_hidden","next_token_logits"},"SESSION_OUTPUT_ROSTER")
    ranges=[]
    for name,expected,shape in (("last_hidden",hidden,[1,128]),
                                ("next_token_logits",logits,[1,50304])):
        item=header[name]; offsets=item["data_offsets"]
        check(item["dtype"]=="F32" and item["shape"]==shape and len(offsets)==2 and
              all(type(x) is int for x in offsets),"SESSION_OUTPUT_SCHEMA")
        a,b=offsets
        check(0<=a<=b<=len(payload) and payload[a:b]==expected,"SESSION_RAW_PAYLOAD")
        ranges.append((a,b))
    ranges.sort()
    check(ranges[0][0]==0 and ranges[0][1]==ranges[1][0] and
          ranges[1][1]==len(payload)==201728,"SESSION_PAYLOAD_PARTITION")

class Saved:
    def __init__(self,root):
        self.root=Path(root).resolve(strict=True)
        self.admission=document(self.root/"CHILD_ADMISSION.json")
        self.origin=PurePosixPath(self.admission["output_root"])/"artifacts"
        self.artifacts=self.root/"artifacts"
        self.refs={}

    def reference(self,ref,expected_length=None):
        check(type(ref) is dict and type(ref.get("path")) is str,"REF_TYPE")
        original=PurePosixPath(ref["path"])
        check(original.is_absolute() and ".." not in original.parts and
              original.is_relative_to(self.origin),"REF_ORIGIN")
        relative=original.relative_to(self.origin)
        path=self.artifacts/str(relative)
        count=ref["byte_length"]
        check(type(count) is int and 0<=count<=1<<20,"REF_CAP")
        if expected_length is not None:
            check(count==expected_length,"REF_LENGTH")
        key=(str(path),count,ref["sha256"])
        if key not in CACHE:
            CACHE[key]=read(path,1<<20,(count,ref["sha256"]))
        if "artifact_id" in ref:
            body={k:v for k,v in ref.items() if k!="artifact_id"}
            check(digest(body)==ref["artifact_id"],"REF_ID")
            descriptor=document(self.artifacts/(ref["artifact_id"]+".ref.json"))
            check(descriptor==ref,"REF_DESCRIPTOR")
        self.refs[str(relative)]={"bytes":count,"sha256":ref["sha256"]}
        return CACHE[key]

    def json_ref(self,ref):
        return parse(self.reference(ref))

def interface_audit(root):
    owner=document(Path(root)/"OWNER_RESULT.json",2<<20)
    result=document(Path(root)/"INTERFACE_RESULT.json",65536)
    REPORT["interface_owner_status"]=owner.get("status")
    REPORT["interface_result_status"]=result.get("status")
    check(owner["status"]=="completed_interfaces" and not owner.get("terminal_unknown",False),
          "INTERFACE_OWNER_COMPLETE")
    check(result["schema"]=="pft.indexed12-literal-interface-controls.v1" and
          result["status"]=="passed" and result["error"] is None,"INTERFACE_COMPLETE")
    expected=[("role_field","returned"),("role_parent","returned"),
              ("old_generation","FIELD_INPUT_IDENTITY"),("unknown_role","FIELD_ROLE"),
              ("old_boolean_schema","FIELD_INPUT_SCHEMA"),("index12_not_boolean","returned"),
              ("domain_parent","returned"),("high32_ABI_not_truncated","ABI_OR_NATIVE_OBSERVATION_REJECTED"),
              ("generation_not_parent","GENERATION_MISMATCH")]
    check(result["groups"]==8 and result["API_entries"]==len(result["records"])==9,
          "INTERFACE_COUNTS")
    for row,(name,kind) in zip(result["records"],expected):
        check(row["name"]==name and row["pass"] is True,"INTERFACE_CASE")
        check("returned" in row if kind=="returned" else row.get("refused")==kind,
              "INTERFACE_OUTCOME")
    for key in ("model_calls","ELF_invocations","VM_calls","native_calls",
                "geometry_pack_calls","old_qualification_replays"):
        check(result[key]==0,"INTERFACE_ZERO_SCOPE")
    check(read(Path(root)/"worker.stdout",65536)==read(Path(root)/"INTERFACE_RESULT.json",65536),
          "INTERFACE_STDOUT_SAME_BYTES")
    check(owner["source_before"]==owner["source_after"] and owner["inventory_complete"] is True,
          "INTERFACE_SOURCE_INVENTORY")
    REPORT["interface_records"]=result["records"]
    REPORT["status"]="verified_interface_records"

def model_audit(root,fixture_path,profile_path):
    saved=Saved(root)
    fixture=document(fixture_path,65536,FIXTURE)
    profile=document(profile_path,65536,PROFILE)
    freeze=document(Path(fixture_path).parent/"SOURCE_FREEZE_V1.json",131072,SOURCE_FREEZE)
    expected_sources={k:{n:v[n] for n in ("bytes","sha256")} for k,v in freeze["files"].items()}
    check(len(expected_sources)==381,"SOURCE_381")
    result=document(saved.root/"COMBINATION_RESULT.json")
    owner=document(saved.root/"OWNER_RESULT.json",2<<20)
    REPORT["observed_model_status"]=result.get("status")
    REPORT["observed_owner_status"]=owner.get("status")
    check(result["schema"]=="pft.runtime-indexed12-combination-result.v1" and
          result["generation"]=="2","MODEL_SCHEMA")
    if result["status"] not in ("completed_passed","completed_negative"):
        REPORT["observed_prefix_counts"]=result.get("counts")
        REPORT["observed_prefix_errors"]=result.get("errors")
        REPORT["status"]="failure_prefix_retained_not_complete_review"
        return
    check(owner["status"] in ("completed_scientific_pass","completed_scientific_negative") and
          owner["source_before"]==owner["source_after"] and owner["inventory_complete"] is True and
          not owner.get("terminal_unknown",False),"MODEL_OWNER_COMPLETE")
    check(owner["source_before"]==expected_sources and owner["assets_before"]==
          owner["assets_after"]==profile["assets"] and owner["python_before"]==owner["python_after"],
          "OWNER_SOURCE_ASSET_PYTHON")
    check(owner["admission"]["run_id"]==saved.admission["run_id"] and
          owner["primary_exit_code"]==0 and owner["complete_owned_cost_available"] is True and
          0<=owner["whole_owned_cpu_seconds"]<=450 and not owner["errors"],"OWNER_COST_TERMINAL")
    request_raw=read(saved.root/"REQUESTS.jsonl",2<<20)
    response_raw=read(saved.root/"RESPONSES.jsonl",32<<20)
    requests=[parse(x) for x in request_raw.splitlines()]
    responses=[parse(x) for x in response_raw.splitlines()]
    check(len(requests)==len(responses)==result["rpc_attempts"]<=154,"RPC_COUNTS")
    check(requests[0]["op"]=="open" and requests[-1]["op"]=="close" and
          all(x["op"]=="probe" for x in requests[1:-1]),"RPC_ORDER")
    for i,(a,b) in enumerate(zip(requests,responses),1):
        check(a["id"]==b["id"]==f'indexed12-{i:03d}-{a["op"]}' and b["ok"] is True,"RPC_ID_OK")
    forwards=result["raw_forward_records"]
    check(len(forwards)==len(requests)-2==result["counts"]["model_returned"]<=152,"FORWARD_COUNT")
    check(result["counts"]["model_attempted"]==len(forwards),"NO_FAILED_FORWARD_IN_COMPLETE")
    expected_prefix=[]
    for x in fixture["teacher"]:
        expected_prefix.append((x["id"],"field",x["input_ids"]))
    for x in fixture["protection"]:
        expected_prefix.extend(((x["id"],"parent_counterfactual",x["input_ids"]),
                                (x["id"],"field",x["input_ids"])))
    check(len(forwards)>=140,"FIXED_PREFIX_COMPLETE")
    for row,(label,role,ids) in zip(forwards,expected_prefix):
        check((row["label"],row["role"],row["input_ids"])==(label,role,ids),"FIXED_PREFIX")
    body_pin={"bytes":BODY[0],"sha256":BODY[1]}
    elf_pin={"bytes":ELF[0],"sha256":ELF[1]}
    baseline=profile["parent_state"]
    check(len(baseline)==76,"PROFILE_STATE76")
    head_docs=[]
    for p in sorted(saved.artifacts.glob("*.ref.json")):
        doc=document(p)
        if doc.get("kind")=="indexed12-derived-full-heads":
            head_docs.append(saved.json_ref(doc))
    check(len(head_docs)==1,"HEAD_TABLE_ROSTER")
    heads=head_docs[0]["heads"]
    check(set(heads)=={str(i) for i in range(13)} and heads["0"]==baseline["lm_head.weight"],
          "HEAD_TABLE")
    check(head_docs[0]["generation"]=="2" and
          head_docs[0]["candidate"]==profile["assets"]["candidate_rows.bin"] and
          head_docs[0]["parent_state_sha256"]==digest(baseline) and
          all(heads[k]==v for k,v in profile["historical_head_pins"].items()),"HEAD_TABLE_BINDING")
    raw_rows=[]
    native=0
    positions=0
    field_count=parent_count=field_positions=parent_positions=0
    for index,(row,request,response) in enumerate(zip(forwards,requests[1:-1],responses[1:-1]),1):
        value=response["result"]
        computation=value["computation"]
        inputs=request["params"]["inputs"]
        check(inputs["generation"]=="2" and inputs["role"]==row["role"] and
              inputs["input_ids"]==row["input_ids"],"FORWARD_INPUT")
        positions+=len(row["input_ids"])
        if row["role"]=="field":
            field_count+=1;field_positions+=len(row["input_ids"])
        else:
            parent_count+=1;parent_positions+=len(row["input_ids"])
        check(computation["validated"] is True and computation["all_76_restored"] is True and
              computation["body_invocations"]==computation["head_invocations"]==
              computation["head_returns"]==1,"BODY_HEAD_RESTORE")
        check(computation["head_input_shape"]==[1,len(row["input_ids"]),128] and
              computation["full_head_output_shape"]==[1,len(row["input_ids"]),50304] and
              computation["optimizer_calls"]==computation["backprop_calls"]==
              computation["tokenizer_calls"]==0 and computation["feature_cache_enabled"] is False,
              "FULL_HEAD_AND_ZERO_EXTRA_WORK")
        check(computation["selected_route"]==row["route"] and type(row["route"]) is int and
              0<=row["route"]<=12,"ROUTE")
        check(computation["raw_logits"]==row["logits"] and computation["raw_hidden"]==row["hidden"],
              "RAW_REFERENCE_BINDING")
        logits=saved.reference(row["logits"],201216)
        hidden=saved.reference(row["hidden"],512)
        check(all(((x[0]>>23)&255)!=255 for x in struct.iter_unpack("<I",hidden)),"HIDDEN_FINITE")
        check(row["generation_receipt"]==value["generation_receipt"],"GENERATION_REF")
        lease=saved.json_ref(row["generation_receipt"])
        check(lease["status"]=="completed" and lease["generation"]=="2" and
              lease["source_before_matches"] is True and lease["source_after_matches"] is True and
              lease["provider_poisoned"] is False and lease["computation"]==computation and
              lease["session_evidence"]==value["evidence"],"GENERATION_COMPLETION")
        budget=lease["budget"]
        check(all(budget[k]==index for k in ("attempted","admitted","invoked","returned","validated")) and
              all(budget[k]==positions for k in ("positions_reserved","positions_invoked",
                                                "positions_returned","positions_validated")) and
              budget["field_reserved"]==field_count and budget["parent_counterfactual_reserved"]==parent_count and
              budget["field_positions"]==field_positions and
              budget["parent_counterfactual_positions"]==parent_positions,"CUMULATIVE_BUDGET")
        evidence=saved.json_ref(value["evidence"])
        check(evidence["computation"]==computation and evidence["input_spec"]==inputs and
              evidence["gradient_steps"]==evidence["optimizer_calls"]==0,"SESSION_EVIDENCE")
        session_payloads(saved.reference(evidence["outputs"]),logits,hidden)
        state_obs=computation["state_observations"]
        check([x["label"] for x in state_obs]==["before","selected_before_original_head","restored"],
              "STATE_OBSERVATION_ROSTER")
        selected=dict(baseline)
        selected["lm_head.weight"]=heads[str(row["route"])]
        for observation,expected in zip(state_obs,(baseline,selected,baseline)):
            state=saved.json_ref(observation["full_state_artifact"])["state"]
            check(state==expected and observation["fields"]==76 and
                  observation["state_sha256"]==digest(state),"FULL_STATE_BINDING")
        gate=computation["gate"]
        if row["role"]=="field":
            native+=1
            check(gate["ordinal"]==native and gate["status"]=="accepted_route_only" and
                  gate["returned"] is True and gate["termination_confirmed"] is True and
                  gate["result_retention_complete"] is True and gate["route"]==row["route"] and
                  gate["body_identity"]==body_pin and gate["query_identity"]==
                  {"bytes":512,"sha256":hashlib.sha256(hidden).hexdigest()},"NATIVE_GATE")
            retained=gate["runner_result"]
            raw=b"".join(saved.reference(x) for x in retained["chunks"])
            check(len(raw)<=4<<20 and retained["identity"]==
                  {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},"RUNNER_FULL_JSON")
            runner=parse(raw)
            report=runner["report"]
            check(runner["status"]=="returned" and runner["returncode"]==0 and
                  runner["termination_confirmed"] is True and report["complete"] is True and
                  report["artifact_sha256"]==ELF[1],"NATIVE_TERMINAL")
            check([report[k] for k in ("planned_cases","completed_cases","warmup","repetitions","measured_calls")]
                  ==[1,1,0,1,1] and len(report["observations"])==1,"NATIVE_ONE_CALL")
            obs=report["observations"][0]
            check(obs["status"]=="returned" and obs["mismatch"] is False and obs.get("abi_status",0)==0 and
                  obs["values"]==[gate["core_u32"]],"NATIVE_U32")
            code=gate["core_u32"]
            check(type(code) is int and (0<=code<=12 or code==0x80000000),"NATIVE_DOMAIN_CODE")
            check(row["route"]==(0 if code==0x80000000 else code),"INDEX_NOT_BOOLEAN")
            buffers=[{"argument":0,"kind":"readbuf","byte_length":512,"sha256":hashlib.sha256(hidden).hexdigest()},
                     {"argument":1,"kind":"readbuf","byte_length":6272,"sha256":BODY[1]}]
            check(obs["buffers"]==buffers and runner["buffer_snapshots"]==[{"case":0,"buffers":buffers}],
                  "NATIVE_BUFFERS")
            pending=document(saved.artifacts/"indexed12-native-requests"/f"{native:03d}.pending.json",65536)
            done=document(saved.artifacts/"indexed12-native-requests"/f"{native:03d}.done.json",65536)
            check(done["termination_confirmed"] is True and done["record"]==gate and
                  done["pending_sha256"]==gate["pending_sha256"]==digest(pending) and
                  pending["ordinal"]==native and pending["no_automatic_retry"] is True,"NATIVE_LEDGER")
            check(pending["binding"]["generation"]=="2" and pending["binding"]["body"]==body_pin and
                  pending["binding"]["elf"]==elf_pin,"NATIVE_BINDING")
            call=pending["call"]
            check(call["expected_buffers"]==buffers and call["generation"]=="2" and
                  call["elf_identity"]==elf_pin and call["body_identity"]==body_pin and
                  call["query_identity"]==gate["query_identity"] and
                  call["kwargs"]["warmup"]==0 and call["kwargs"]["repetitions"]==1 and
                  call["kwargs"]["memory_bytes"]==268435456 and
                  1<=call["kwargs"]["timeout_ms"]<=10000,"NATIVE_PENDING_CONTRACT")
            case=call["cases"]
            check(len(case)==1 and case[0]["function"]=="q16_cell_index_bounded_v2" and
                  len(case[0]["arguments"])==4 and case[0]["arguments"][0]=={"bytes_hex":hidden.hex()} and
                  case[0]["arguments"][2:]==[2,0],"NATIVE_ACTUAL_INPUT")
            packed=bytes.fromhex(case[0]["arguments"][1]["bytes_hex"])
            check((len(packed),hashlib.sha256(packed).hexdigest())==BODY,"NATIVE_PACKED_BODY")
            for k in ("native_wait4_cpu_seconds","native_wait4_rss_bytes"):
                check(gate[k] is None,"NATIVE_UNKNOWN_COST_NOT_INVENTED")
            REPORT["native_records"].append({"ordinal":native,"route":row["route"],
                                             "query":gate["query_identity"],"body":body_pin,
                                             "runner_json":retained["identity"]})
        else:
            check(row["route"]==0 and gate=={"status":"explicit_parent_counterfactual",
                  "native_invoked":False,"route":0},"PARENT_NO_NATIVE")
        raw_rows.append((logits,hidden))
        REPORT["forwards"].append({"ordinal":index,"label":row["label"],"role":row["role"],
            "route":row["route"],"positions":len(row["input_ids"]),"logits_sha256":row["logits"]["sha256"],
            "hidden_sha256":row["hidden"]["sha256"],"restore76":True})
    check(native==result["counts"]["native_spawn_attempts"]<=88 and
          positions==result["counts"]["positions_returned"],"NATIVE_POSITION_COUNTS")
    ledger_names={p.name for p in (saved.artifacts/"indexed12-native-requests").iterdir()}
    check(ledger_names=={"binding.json"}|{f"{i:03d}.{kind}.json" for i in range(1,native+1)
                                          for kind in ("pending","done")},"COMPLETE_NATIVE_PREFIX")
    check(sum(x["role"]=="field" for x in forwards)==result["counts"]["field_returned"] and
          sum(x["role"]=="parent_counterfactual" for x in forwards)==
          result["counts"]["parent_counterfactual_returned"],"ROLE_COUNTS")
    check(len(result["teacher"])==12 and len(result["protection"])==64 and
          len(result["recursive"])==4,"METRIC_ROSTER")
    for i,(item,metric) in enumerate(zip(fixture["teacher"],result["teacher"])):
        got=measure_margin(raw_rows[i][0],item["target"])
        check(all(metric[k]==v for k,v in got.items()) and metric["id"]==item["id"] and
              metric["route"]==forwards[i]["route"] and
              metric["expected_route"]==item["expected_route"] and
              metric["route_matches"]==(metric["route"]==item["expected_route"]),"TEACHER_MEASUREMENT")
    for i,(item,metric) in enumerate(zip(fixture["protection"],result["protection"])):
        a,b=raw_rows[12+2*i],raw_rows[13+2*i]
        got=measure_retention(a[0],b[0])
        check(all(metric[k]==v for k,v in got.items()) and metric["id"]==item["id"] and
              metric["route"]==forwards[13+2*i]["route"] and
              metric["hidden_bytes_equal"]==(a[1]==b[1]) and
              metric["parent_route"]==(metric["route"]==0),"PROTECTION_MEASUREMENT")
    historical=[]
    for i,item in enumerate(fixture["teacher"]):
        logits,hidden=raw_rows[i]
        historical.append({"id":item["id"],
            "hidden_hash_equal":hashlib.sha256(hidden).hexdigest()==item["historical_hidden_sha256"],
            "logits_hash_equal":hashlib.sha256(logits).hexdigest()==item["historical_logits_sha256"]})
    for i,item in enumerate(fixture["protection"]):
        logits,hidden=raw_rows[12+2*i]
        historical.append({"id":item["id"],
            "parent_hidden_hash_equal":hashlib.sha256(hidden).hexdigest()==item["historical_parent_hidden_sha256"],
            "parent_logits_hash_equal":hashlib.sha256(logits).hexdigest()==item["historical_parent_logits_sha256"]})
    check(historical==result["historical_drift"],"SEPARATE_HISTORICAL_DRIFT")
    REPORT["historical_drift"]=historical
    cursor=140
    route_by_prefix={tuple(x["input_ids"]):x["expected_route"] for x in fixture["teacher"]}
    for item,sequence in zip(fixture["recursive"],result["recursive"]):
        prefix=list(item["initial_ids"])
        generated=[]
        check(sequence["id"]==item["id"] and sequence["expected_ids"]==item["expected_ids"] and
              1<=len(sequence["steps"])<=item["generation_cap"],"RECURSIVE_FIXTURE")
        for j,metric in enumerate(sequence["steps"]):
            row=forwards[cursor]
            check(row["input_ids"]==prefix and row["role"]=="field" and
                  row["label"]==f'{item["id"]}_recursive_{j}',"RECURSIVE_REAL_PREFIX")
            got=measure_margin(raw_rows[cursor][0],item["expected_ids"][j])
            check(all(metric[k]==v for k,v in got.items()) and metric["input_ids"]==prefix,
                  "RECURSIVE_MEASUREMENT")
            check(metric["route"]==row["route"] and metric["step"]==j,"RECURSIVE_ROUTE_RECORD")
            expected=route_by_prefix.get(tuple(prefix))
            check(metric["expected_route_if_target_prefix"]==expected and
                  metric["target_prefix_route_matches"]==(expected is None or expected==row["route"]),
                  "RECURSIVE_ROUTE")
            generated.append(got["argmax"])
            prefix.append(got["argmax"])
            check(got["argmax"]!=item["eos_id"] or j==len(sequence["steps"])-1,"EARLY_EOS_NO_PADDING")
            cursor+=1
        check(sequence["generated_ids"]==generated and
              sequence["stopped_on_eos"]==bool(generated and generated[-1]==item["eos_id"]) and
              sequence["exact_sequence_including_eos"]==(generated==item["expected_ids"]),"RECURSIVE_SEQUENCE")
    check(cursor==len(forwards),"NO_EXTRA_FORWARD")
    check(result["close"]==responses[-1]["result"] and result["close"]["closed"] is True and
          result["close"]["forward_examples"]==len(forwards),"SESSION_CLOSE")
    teacher=result["teacher"]; protection=result["protection"]; recursive=result["recursive"]
    gates={
      "teacher12_margin_ge1":all(x["margin_at_least_one"] and x["route_matches"] for x in teacher),
      "protect64_parent_route":all(x["parent_route"] for x in protection),
      "protect64_full_parent_bytes":all(x["all_bytes_equal"] and x["hidden_bytes_equal"] for x in protection),
      "protect64_difference_le_1_over5000":all(x["max_difference_at_most_1_over5000"] for x in protection),
      "protect64_argmax":all(x["argmax_equal"] for x in protection),
      "four_recursive_eos":all(x["exact_sequence_including_eos"] and
          all(y["target_prefix_route_matches"] for y in x["steps"]) for x in recursive),
      "positive_full_workload":result["counts"]["field_returned"]==88 and
          result["counts"]["parent_counterfactual_returned"]==64 and positions==2032 and native==88,
      "all_returned_restore76":all(x["all_76_restored"] for x in forwards)}
    check(result["gates"]==gates and result["scientific_gates_passed"]==all(gates.values()),"SCIENTIFIC_GATES")
    check(result["status"]==("completed_passed" if all(gates.values()) else "completed_negative"),
          "SCIENTIFIC_STATUS")
    for key in ("new_weight_constructions","new_weight_RNE","retries","HIA_registration_build_or_adoption_calls"):
        check(result[key]==0,"NO_EXTRA_SCIENCE")
    check(result["native_original_stdout_stderr"] is None and result["native_separate_wait4_cpu"] is None,
          "NATIVE_EVIDENCE_LIMIT")
    REPORT.update(status="verified_complete_positive" if all(gates.values()) else "verified_complete_negative",
                  scientific_gates=gates,counts=result["counts"],referenced_payloads=saved.refs,
                  whole_archive_custody="Separate full ZIP/CRC/SHA/manifest inventory is required")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("interfaces","model"),required=True)
    parser.add_argument("--root",required=True)
    parser.add_argument("--fixture")
    parser.add_argument("--profile")
    parser.add_argument("--output",required=True)
    a=parser.parse_args()
    started=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(60,75))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def timeout(signum,frame): raise RuntimeError("AUDIT_WALL")
    signal.signal(signal.SIGALRM,timeout);signal.alarm(120)
    try:
        if a.mode=="interfaces":
            interface_audit(a.root)
        else:
            model_audit(a.root,a.fixture,a.profile)
    except BaseException as e:
        REPORT["status"]="audit_incomplete_or_inconsistent"
        REPORT["failures"].append({"type":type(e).__name__,"code":str(e)[:256]})
    finally:
        signal.alarm(0)
        r=resource.getrusage(resource.RUSAGE_SELF)
        REPORT["review_cost_before_encoding"]={"wall_seconds":time.monotonic()-started,
          "user_seconds":r.ru_utime,"system_seconds":r.ru_stime,"peak_RSS_KiB":r.ru_maxrss}
    raw=canonical(REPORT)+b"\n"
    if len(raw)>8<<20: raise RuntimeError("AUDIT_OUTPUT_CAP")
    with Path(a.output).open("xb") as f:
        if f.write(raw)!=len(raw): raise RuntimeError("AUDIT_SHORT_WRITE")
        f.flush();os.fsync(f.fileno())
    print(json.dumps({"status":REPORT["status"],"checks":REPORT["checks"],
                      "failures":REPORT["failures"],"output_bytes":len(raw),
                      "sha256":hashlib.sha256(raw).hexdigest()},sort_keys=True))
    return 0 if not REPORT["failures"] else 1

if __name__=="__main__":
    raise SystemExit(main())
