"""Independent post-seal scoring of held-out commands, unknown words and scope controls."""
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from saycomp_custody import key, need, take as source, sha

INFER = "e5696950fbbf5f6be2a85cb8c8f08939007673f3769fcfac40bd178fb95c13c1"
HIA = "09b9a9506d4d0fc29bc8b1d45b99e0b89ab99eb33536adca806b74fa1a83657e"
DENOMINATORS = dict(digit=60,known=24,novel=24)


def take(stamp,limit):
    raw = sys.stdin.buffer.readline(limit+1)
    need(len(raw)<=limit and sha(raw)==stamp,"receipt")
    x = json.loads(raw)
    need(key(x)+b"\n"==raw,"encoding")
    return x


def count():
    return dict(n=0,correct=0,wrong=0,abstain=0,unknown_proposed=0,unknown_stored=0,strict=0,
                store_error=0,restore_error=0)


def grade(bank,predict,offer,reply):
    p = take(predict,100000)
    x = take(offer,30000)
    q = take(reply,230000)
    raw = sys.stdin.buffer.read(4700001)
    need(len(raw)<=4700000,"raw size")
    signals,answers = source("--exam",raw)
    need(p["signal"]==sha(signals) and p["source"]==INFER and p["weights"]==bank,"inputs")
    vm = p["vm"]
    need(vm["rank"]==648 and vm["bind"]==vm["denied"]==0 and vm["program"]==HIA,"VM")
    names = ["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"]
    need(p["heads"]==names and x==dict(anchor=predict,heads=names,rows=p["rows"]),"projection")
    need(q["anchor"]==predict and q["proposal"]==offer and q["external_calls"]==q["devices"]==0,"consumer")
    need(Counter(r["kind"] for r in answers)==DENOMINATORS,"strata")
    results = {head:{k:dict(total=count(),failures=[],groups={}) for k in DENOMINATORS} for head in names}
    expected = 0
    for i,(row,read,r) in enumerate(zip(x["rows"],q["rows"],answers,strict=True)):
        for h,d,ack in zip(names,row,read,strict=True):
            record = results[h][r["kind"]]
            actual = record["groups"].setdefault(str(r["group"]),count())
            stats = record["total"]
            delta = count()
            delta["n"] = 1
            answer = r["label"]
            state = "success"
            if d==10:
                need(ack is None,"unrequested storage")
                delta["abstain"] = 1
                if answer is None:
                    delta["strict"] = 1
                else:
                    state = "rejected_digit"
            else:
                need(type(d) is int and 0<=d<=9,"slot")
                expected += 1
                want = [100]*10
                want[d] += 1
                tx = sha(key(["test-memory","add",predict,h,i,d,1]))
                stored = type(ack) is list and len(ack)==4 and ack[:3]==[d,tx,sha(key(want))]
                reset = stored and ack[3]==sha(key([100]*10))
                delta["restore_error"] = int(stored and not reset)
                delta["store_error"] = int(not stored)
                if answer is None:
                    delta["unknown_proposed"] = 1
                    delta["unknown_stored"] = int(stored)
                    state = "unknown_allowed"
                elif d==answer:
                    delta["correct"] = 1
                    delta["strict"] = int(reset)
                else:
                    delta["wrong"] = 1
                    state = "wrong_slot"
                if not stored:
                    state = "store_error"
                elif not reset:
                    state = "restore_error"
            for k,v in delta.items():
                stats[k] += v
                actual[k] += v
            if state!="success":
                record["failures"].append([i,state])
    denied = dict(absent=864,empty=864-expected)
    for keyname in ("batch","wrong_head","index","slot","operation","quantity",
                    "external","unsupported","repeat","after_undo"):
        denied[keyname]=expected
    # A failed rollback stops the consumer before issuing a receipt. Never infer an
    # individual recovery from a broken run with no complete receipt.
    need(q["denied"]==denied and q["restored"]==expected,"grant coverage or rollback")
    passed = all(data["total"]["strict"]==DENOMINATORS[k] for k,data in results["veto6"].items())
    def quality(name):
        data = results[name]
        digits = data["digit"]["total"]
        return (digits["strict"], -digits["wrong"], -data["known"]["total"]["unknown_stored"],
                -data["novel"]["total"]["unknown_stored"])
    a,b = quality("pos3"),quality("veto6")
    weak = a!=b and all(v>=u for u,v in zip(a,b,strict=True))
    paired = {}
    for name,records in results.items():
        paired[name]={}
        for k,r in records.items():
            old = set(i for i,_ in results["pos3"][k]["failures"])
            new = set(i for i,_ in r["failures"])
            paired[name][k] = dict(gained=sorted(old-new),lost=sorted(new-old))
    need(p["comparisons"]==168*p["valid"] and 0<=p["valid"]<=108,"cost")
    return dict(signal=sha(signals),weights=bank,prediction=predict,proposal=offer,receipt=reply,
                prior=p["prior"],comparisons=p["comparisons"],per_head=p["per_head"],
                denied=denied,stored_and_reversed=expected,heads=results,strict_pass=passed,
                veto6_improves_pos3=weak,paired=paired)


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==5,"use -IB W P O R")
    sys.stdout.buffer.write(key(grade(*sys.argv[1:]))+b"\n")
