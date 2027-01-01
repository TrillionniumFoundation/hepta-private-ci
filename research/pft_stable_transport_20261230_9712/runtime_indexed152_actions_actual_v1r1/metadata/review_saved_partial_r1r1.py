"""Audit only newly retained R1 partial outputs; never invoke model or router."""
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
SOURCE_FREEZE = (87967, "ed57ee1b50c2bfaea7089ad6f76f80fb70fe34ffeab63a947f11bf08d3fa2a7f")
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


def partial_audit(root,fixture_path,profile_path,outer_path):
    saved=Saved(root)
    fixture=document(fixture_path,65536,FIXTURE)
    profile=document(profile_path,65536,PROFILE)
    freeze=document(Path(fixture_path).parent/"SOURCE_FREEZE_V1.json",131072,SOURCE_FREEZE)
    expected_sources={k:{n:v[n] for n in ("bytes","sha256")} for k,v in freeze["files"].items()}
    check(len(expected_sources)==381,"SOURCE_381")
    intent=document(saved.root/"INTENT.json")
    outer=document(outer_path)
    check(outer["status"]=="failed_retained_prefix" and outer["terminal_unknown"] is False
          and outer["scientific_completed"] is False,"OUTER_FAILED_KNOWN_TERMINAL")
    check(not (saved.root/"OWNER_RESULT.json").exists() and
          not (saved.root/"COMBINATION_RESULT.json").exists(),"NO_INNER_COMPLETION_INVENTED")
    check(intent["source_before"]==expected_sources,"INNER_SOURCE_BEFORE_381")
    before,after=outer["indexed_source_before"],outer["indexed_source_after"]
    check(before==after and before["bound_count"]==381 and before["freeze"]==
          {"bytes":SOURCE_FREEZE[0],"sha256":SOURCE_FREEZE[1]} and
          before["unchanged_from_admitted_v1r1_381"] is True,"ACTIONS_SOURCE_AFTER_BOUND")
    check(before["observed_identity_map_sha256"]==hashlib.sha256(canonical(expected_sources)+b"\n").hexdigest(),"OUTER_SOURCE_MAP")
    check(outer["source_before"]==outer["source_after"] and outer["source_unchanged"] is True,
          "SUPPLY_SOURCE_AFTER")
    phase=outer["phases"][-1]
    check(phase["name"]=="model" and phase["handle_returned"] is True and
          phase["primary_terminal_received"] is True and phase["primary_exit_code"]==-9 and
          phase["owned_tree_empty"] is True and phase["terminal_unknown"] is False and
          phase["complete_owned_cost_available"] is True,"OWNED_KILL_TERMINAL")
    check(phase["errors"]==[{"type":"FileNotFoundError"}] and not phase["cleanup_errors"],
          "OBSERVED_ERROR_TYPE_ONLY")
    check(len(phase["wait4"])==2 and all(x["exit_code"]==-9 and x["origin"]=="cleanup"
          for x in phase["wait4"]),"TWO_OWNED_WAIT4")
    wait_cpu=sum(x["user_seconds"]+x["system_seconds"] for x in phase["wait4"])
    check(wait_cpu==phase["raw_wait4_cpu_sum_seconds"]==phase["whole_owned_cpu_seconds"],
          "WHOLE_OWNED_CPU_NO_NESTED_ADD")
    REPORT["model_phase"]=phase
    REPORT["source_scope"]={"inner_before_381":True,"actions_before_after_381":True,
        "inner_after_missing":True,"inner_completion_missing":True}
    requests=[parse(x) for x in read(saved.root/"REQUESTS.jsonl",2<<20).splitlines()]
    responses=[parse(x) for x in read(saved.root/"RESPONSES.jsonl",32<<20).splitlines()]
    check(len(requests)==88 and len(responses)==87 and requests[0]["op"]=="open"
          and all(x["op"]=="probe" for x in requests[1:]),"PARTIAL_RPC_PREFIX")
    for i,(a,b) in enumerate(zip(requests,responses),1):
        check(a["id"]==b["id"]==f'indexed12-{i:03d}-{a["op"]}' and b["ok"] is True,
              "RPC_ID_OK")
    expected_prefix=[(x["id"],"field",x["input_ids"]) for x in fixture["teacher"]]
    for x in fixture["protection"]:
        expected_prefix.extend(((x["id"],"parent_counterfactual",x["input_ids"]),
                                (x["id"],"field",x["input_ids"])))
    check(len(expected_prefix)==140,"FIXED_PRE_RECURSIVE_PREFIX")
    forwards=[]
    for i,(request,response) in enumerate(zip(requests[1:len(responses)],responses[1:])):
        label,role,ids=expected_prefix[i]
        inputs=request["params"]["inputs"]
        check(inputs["role"]==role and inputs["input_ids"]==ids,"RETURNED_FIXED_FIXTURE")
        v=response["result"]; c=v["computation"]
        forwards.append({"label":label,"role":role,"input_ids":ids,"route":c["selected_route"],
                         "logits":c["raw_logits"],"hidden":c["raw_hidden"],
                         "generation_receipt":v["generation_receipt"]})
    check(len(forwards)==86,"COMPLETE_RETURNED_PREFIX86")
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
    for index,(row,request,response) in enumerate(zip(forwards,requests[1:len(responses)],responses[1:]),1):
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

    check(native==49 and field_count==49 and parent_count==37 and positions==1148,
          "RETURNED_PREFIX_COUNTS")
    ledger_names={p.name for p in (saved.artifacts/"indexed12-native-requests").iterdir()}
    check(ledger_names=={"binding.json"}|{f"{i:03d}.{kind}.json" for i in range(1,50)
          for kind in ("pending","done")},"NATIVE_49_COMPLETE_NO_EXTRA")
    unmatched=[]
    for p in (saved.artifacts/"requests").glob("*.pending.json"):
        if not p.with_name(p.name.replace(".pending.json",".done.json")).exists():
            unmatched.append(document(p))
    check(len(unmatched)==1 and unmatched[0]["request"]==requests[-1]
          and requests[-1]["id"]=="indexed12-088-probe"
          and requests[-1]["params"]["inputs"]["role"]=="parent_counterfactual",
          "ONE_UNANSWERED_PARENT_REQUEST")
    check(requests[-1]["params"]["inputs"]["input_ids"]==expected_prefix[86][2],
          "UNANSWERED_FIXED_FIXTURE")
    REPORT["unanswered_request"]={"request":requests[-1],
        "raw_pending_record":unmatched[0],"model_invocation_known":False,
        "model_return_known":False,"restoration_known":False,
        "must_not_replay_original_identity":True}
    teacher=[]
    for i,item in enumerate(fixture["teacher"]):
        metric=measure_margin(raw_rows[i][0],item["target"])
        metric.update(id=item["id"],route=forwards[i]["route"],
                      expected_route=item["expected_route"],
                      route_matches=forwards[i]["route"]==item["expected_route"])
        teacher.append(metric)
    protection=[]
    for i,item in enumerate(fixture["protection"][:37]):
        a,b=raw_rows[12+2*i],raw_rows[13+2*i]
        metric=measure_retention(a[0],b[0])
        metric.update(id=item["id"],route=forwards[13+2*i]["route"],
                      hidden_bytes_equal=a[1]==b[1])
        protection.append(metric)
    REPORT.update(status="verified_partial_saved_records_not_full_acceptance",
        counts={"complete_probe_responses":86,"complete_field_responses":49,
                "complete_parent_responses":37,"complete_native_calls":49,
                "returned_positions":1148,"unanswered_parent_requests":1,
                "full_workload_expected_forwards":152,"full_workload_expected_native":88,
                "recursive_forwards_returned":0},
        partial_teacher=teacher,partial_protection=protection,
        partial_gates={"teacher12_margin_ge1":all(x["margin_at_least_one"] and
                       x["route_matches"] for x in teacher),
            "complete_37_pairs_full_parent_bytes":all(x["all_bytes_equal"] and
                       x["hidden_bytes_equal"] for x in protection),
            "complete_37_pairs_tolerance":all(x["max_difference_at_most_1_over5000"]
                       for x in protection)},
        scientific_completed=False,full_scientific_gates_passed=False,
        referenced_payloads=saved.refs,
        scope="Only retained prefix; no model/HIA/geometry/RNE rerun. Stored F32 measurements are post-run analysis, not additional forward calls. The one unanswered parent request remains incomplete.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("interfaces","partial"),required=True)
    parser.add_argument("--root",required=True)
    parser.add_argument("--fixture")
    parser.add_argument("--profile")
    parser.add_argument("--output",required=True)
    parser.add_argument("--outer")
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
            partial_audit(a.root,a.fixture,a.profile,a.outer)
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
