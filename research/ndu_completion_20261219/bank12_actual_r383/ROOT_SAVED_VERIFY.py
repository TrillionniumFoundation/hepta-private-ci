"""Verify existing Bank12 bytes; do not import or rerun scientific code."""
import hashlib,json,traceback
from pathlib import Path
R=Path("/workspace/scratch/282018167c22/ndu_input_bank_stdlib12_v2")
E=Path("/workspace/scratch/282018167c22/ndu_input_bank_stdlib12_v2_external")
D=Path("/tmp/ndu_r383_bank12_saved_verify_v1")
checks=[]
def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def need(ok,label):
    checks.append(dict(label=label,passed=bool(ok)))
    if not ok:
        raise AssertionError(label)
def binary(v):
    need(type(v) is dict and set(v)=={"bytes","sha256","hex"},"binary schema")
    b=bytes.fromhex(v["hex"])
    need(b.hex()==v["hex"] and pin(b)=={k:v[k] for k in ("bytes","sha256")},"complete binary identity")
    return b
out=dict(schema="bank12-root-saved-byte-validation-v1",status="FAILED",first_error=None,candidate_calls=0,model_calls=0,provider_calls=0,checks=checks)
try:
    owner_raw=(R/"EXECUTION.json").read_bytes()
    owner=json.loads(owner_raw)
    raw=(R/"STDOUT.original.jsonl").read_bytes()
    rows=[json.loads(line) for line in raw.splitlines()]
    need(len(rows)==3 and [x["stream_index"] for x in rows]==[0,1,2],"three complete original records")
    start,record,summary=rows
    need(owner_raw==(E/"OWNER.stdout.original.json").read_bytes(),"original owner copies equal")
    need(owner["status"]=="PASS" and owner["child_launch_attempts"]==1 and owner["exit_code"]==0 and owner["terminal_observed"] and not owner["timed_out"],"single child terminal")
    need(all(not owner[k] for k in ("first_error","cleanup_errors","retention_errors","source_integrity_errors")),"owner errors empty")
    need(owner["source_before"]==owner["source_after"] and owner["interpreter_before"]==owner["interpreter_after"],"actual source and interpreter identities")
    need(owner["worker_summary"]==summary and owner["streams"]["STDOUT.original.jsonl"]["sha256"]==pin(raw)["sha256"],"saved worker identity")
    need(not (R/"STDERR.original.txt").read_bytes() and not (E/"OWNER.stderr.original.txt").read_bytes(),"complete empty stderr")
    raw_sizes=[]
    def walk(v):
        if type(v) is dict:
            if set(v)=={"bytes","sha256","hex"}:
                raw_sizes.append(len(binary(v)))
            else:
                for x in v.values(): walk(x)
        elif type(v) is list:
            for x in v: walk(x)
    walk(rows)
    need((len(raw_sizes),sum(raw_sizes))==(170,339832),"all raw fields and bytes")
    retained=record["retained"]
    bank_total=token_total=token_count=0
    for i,n in enumerate((25,1,2,128)):
        cid="B"+str(i)
        fixture=retained["fixtures"][cid]
        actual=retained["actual_cases"][cid]
        original=binary(fixture["original_words"])
        bank=binary(actual["bank_words"])
        need(bank==(original+bytes(128) if i==0 else original),cid+" complete bank")
        attempts=actual["token_attempts"]
        need(len(attempts)==n and [a["requested_ordinal"] for a in attempts]==list(range(n)),cid+" complete positional prefix")
        parts=[]
        for j,a in enumerate(attempts):
            word=binary(a["words"])
            need(len(word)==256 and word==bank[256*j:256*(j+1)] and a["outcome"]=="RETURNED_RAW_RETAINED",cid+" actual token "+str(j))
            need(a["descriptor"]==record["journal"][i]["token_rows"][j],cid+" descriptor "+str(j))
            parts.append(word)
        length=fixture["valid_length"]
        need(b"".join(parts)[:8*length]==original[:8*length],cid+" complete valid coordinates")
        if i==2: need(parts[0][:8].hex()=="0000000000000080","valid negative zero")
        bank_total+=len(bank)
        token_total+=sum(map(len,parts))
        token_count+=len(parts)
    need((bank_total,token_total,token_count)==(104704,39936,156),"actual bank/token totals")
    need([x["case_id"] for x in record["journal"]]==["B"+str(i) for i in range(12)],"ordered twelve cases")
    need([x["status"] for x in record["journal"]]==["SUCCEEDED"]*4+["EXPECTED_REJECTION"]*8,"four normal and eight refusals")
    need(retained["work"]==summary["work"]==dict(factory_started=10,factory_returned=4,tokens_started=157,tokens_returned=156),"actual call ledger")
    need(summary["status"]=="QUALIFIED_FIXED_12" and summary["cases_completed"]==12 and summary["source_before"]==summary["source_after"]==start["source_before"],"fixed final qualification")
    need(all(summary[k]==0 for k in ("model_calls","Torch_calls","risk_calls","H_calls","isqrt_calls","training_calls","provider_calls","parameter_writes")),"storage-only scope")
    freeze=json.loads((R/"RUN_FREEZE.json").read_bytes())
    for name,p in dict(freeze["sources"],**{"LOCAL_OWNER.py":freeze["owner_source"]}).items():
        need(pin((R/name).read_bytes())==p,"current frozen source "+name)
    need(pin((R/"RUN_FREEZE.json").read_bytes())["sha256"]=="657cc8661651c085f79d1f9813354f3a0c47d9e3ac77afbc9264fb7b9567ad2e","original run freeze")
    dispatch=json.loads((E/"RESULT.json").read_bytes())
    need(dispatch["owner_launch_attempts"]==1 and dispatch["exit_code"]==0 and not dispatch["outer_timeout"],"root dispatch terminal")
    out.update(status="VERIFIED_SAVED_FIXED_12",raw_fields=170,raw_bytes=339832,owner=pin(owner_raw),worker_stdout=pin(raw),worker_predicates=summary["worker_predicates"],owner_wall_seconds=owner["wall_elapsed_seconds"],worker_wall_seconds=summary["wall_elapsed_seconds"],live_Torch_consumer_qualified=False)
except BaseException as e:
    out["first_error"]=dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc())
out["checks_count"]=len(checks)
with (D/"RESULT.json").open("x") as f:
    f.write(json.dumps(out,sort_keys=True,indent=2)+"\n")
print(json.dumps({k:v for k,v in out.items() if k!="checks"},sort_keys=True))
raise SystemExit(0 if out["status"]=="VERIFIED_SAVED_FIXED_12" else 1)

