"""Reconcile case identities separately from product replies and reported scores."""
from hashlib import sha256
from pathlib import Path
import json,sys
from lineage_source import check,wire


def read(name):
    return json.loads(Path(name+".json").read_bytes())


def audit():
    raw=Path("reg118_collect.json").read_bytes()
    check(sha256(raw).hexdigest()=="ecc85667c5fbae52ff1f018394003e4836968b2ec5da76894cc36235378f3020")
    e=json.loads(raw)
    old=read("reg107_suite")
    existing=read("reg113_collect")
    check(e["cli"]==old["cli"] and len(old["ignored"])==13)
    skipped=set(map(tuple,old["ignored"]))
    earlier={(r["suite"],r["name"]) for r in existing["runs"].values()}
    extra={(label,name) for item in e["cases"].values() for label,name,time in item["cases"]}
    check(len(earlier)==5 and earlier<=skipped and extra<=skipped and len(extra)==e["extra_distinct"]==4)
    check(not earlier&extra and e["calendar_process_pass_lines"]==25)
    check(e["cases"]["loopbackA"]["cases"][0][:2]==e["cases"]["loopbackB"]["cases"][0][:2])
    [reply]=e["model"]
    check(reply["http"]==200 and reply["tool_calls"]==0 and reply["completed"]==reply["messages"]==reply["done"]==1)
    check(all(reply[x] is True for x in ("exact","trimmed","message_matches","done_matches")))
    check(reply["text_bytes"]==5 and reply["text_sha256"]==sha256(b"READY").hexdigest())
    book=read("cache_owner")
    check(e["owner"]["sha256"]==sha256(Path("cache_owner.json").read_bytes()).hexdigest())
    check(book["calls"]==[48,80,8] and book["restarts"]==8 and book["ledger_records"]==272)
    check(book["paid_bytes"]==4*sum(book["reads"]))
    hits=[0,0]
    decisions=[0,0]
    receipts=0
    for slot,row in enumerate(book["slots"]):
        use=row["selected"]
        check(row["group"]==slot and use in (0,1) and use<=row["candidate"])
        check(row["cold_action"]==("read" if use else "abstain") and row["receipts"]==6+use)
        hits[use]+=row["use_correct"]
        decisions[use]+=1
        receipts+=row["receipts"]
    check(sum(hits)==book["correct"][-1] and sum(decisions)==8)
    seen=earlier|extra
    left=[n for k,n in sorted(skipped-seen)]
    check(len(left)==4 and "optional_module_process_entrypoint" in left)
    check("real_agentd_external_gpt53_spark_read_only_smoke" in left)
    check(sum("forecast_paired_lookup_qualification" in x or "forecast_partition_process_qualification" in x for x in left)==2)
    return dict(named_direct=len(seen),separately_batched_public_cases=2,parent_entry=1,external_first_party=0,
                kept_adopted=decisions,correct_by_action=hits,paid_bytes=book["paid_bytes"],receipts=receipts,
                read_only_turns=2,stream_checked=1,items_outside_direct=left)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(audit()))
