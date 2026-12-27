"""Check retained receipts offline. Private raw streams have a separate readback path."""
from hashlib import sha256
from pathlib import Path
import json

from renewal_exact import check,proof
from renewal_lower import family

HERE=Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE/name).read_bytes())


def evidence(entry,raw):
    r=entry["normal"]
    check(r["state"]=="succeeded" and r["exit_code"]==0)
    check(r["output_durable"] and r["output_complete"] and r["terminal_publication_confirmed"])
    check(r["audit_recorded"] and not r["automatic_retry"] and not r["timed_out"] and not r["cancelled"])
    for field in ("stdout","stderr"):
        n=len(entry[field].encode())
        check(n==r["log_bytes"][field]["seen"]==r["log_bytes"][field]["stored"])
        check(not r["log_truncated"][field] and not r["log_errors"][field] and r["log_synced"][field])
    check(not entry["stderr"] and json.loads(entry["stdout"])==[len(raw),sha256(raw).hexdigest()])


def run():
    pin=load("renewal_pins.json")
    book=load("renewal_book.json")
    check(book["main"]["main"]==pin["head"] and book["main"]["parent"]==pin["before"])
    data=book["data"]
    ids=set()
    for key,items in book["records"].items():
        check(set(items)=={"rog","pocket4"})
        for s,entry in items.items():
            ids.add(entry["normal"]["job_id"])
            if key=="compile":
                raw=(HERE/"renewalcert.json").read_bytes()
            else:
                raw=(entry["raw"] if key in ("torch","core") else data[key]).encode()
            evidence(entry,raw)
    check(len(ids)==16)
    check(json.loads(data["lower"])==family())
    artifact=load("renewalcert.json")["artifacts"]["renewalcert"]
    check(sha256((HERE/"renewalcert.hepta").read_bytes()).hexdigest()==artifact["source_sha256"])
    result={}
    for mode,n in (("core",6272),("torch",6426)):
        detail=json.loads(data[mode+"_review"])
        cert=json.loads(data[mode+"_cert"])
        check(detail["inside"] and detail["steps"]==n and detail["calls"]==2*n)
        check(detail["coefficient_mismatches"]==detail["max_delta"]==[0]*5)
        check(detail["certificate"]==proof() and detail["decimal"]["points"]==6144)
        check(detail["call_content"]==cert["call_content"] and cert["archived"]=={"0":n})
        check(sum(cert["samples"].values())==110000 and set(cert["samples"])==set("01246"))
        check(cert["counterexample"]["first"]==64)
        first=set()
        same=[]
        for host,r in book["records"][mode].items():
            packet=json.loads(r["raw"])
            check(packet["mode"]==mode)
            first.add(packet["first"])
            rows=packet["runs"]
            check("NATIVE_RETURNS.jsonl" not in rows["original"]["files"])
            for k,t in rows.items():
                check(t["exit"]==0 and t["wall_ns"]>0 and t["cpu_us"]>0)
                check(t["streams"][0][0]>0 and t["streams"][1][0]==0)
                check("FAILURE.json" not in t["files"])
                check(t["files"]["TRAJECTORIES.json"][1]==detail["trace"])
                check(t["numbers"]["native_sha256"]==pin["elf"] and t["numbers"]["native_calls"]==2*n)
                check(t["numbers"]["native_integer_max_word_error"]==0)
                check(t["numbers"]["invalid_inputs_rejected_before_ffi"]==12)
                same.append(t["numbers"])
            check(rows["durable"]["files"]["NATIVE_RETURNS.jsonl"][0]<64*1024**2)
            result[mode+"/"+host]=[rows[k]["wall_ns"] for k in ("original","durable")]
        check(first=={"original","durable"} and all(u==same[0] for u in same))
    return result


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
