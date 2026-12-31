"""Independent post-seal scoring of held-out commands, unknown words and scope controls."""
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sayroute_custody import key, need, prepare, sha

INFER = "351938014d38737513ea8e1786ad44f4b661c1eaa7f4de896813230b01838901"
HIA = "09b9a9506d4d0fc29bc8b1d45b99e0b89ab99eb33536adca806b74fa1a83657e"
DENOMINATORS = dict(same=30,new=60,foreign=40,other=24,quiet=10)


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
    q = take(reply,220000)
    raw = sys.stdin.buffer.read(8000001)
    need(len(raw)<=8000000,"raw size")
    cal,signals,answers = prepare(raw)
    need(p["signal"]==sha(signals) and p["source"]==INFER and p["weights"]==bank,"inputs")
    vm = p["vm"]
    need(vm["rank"]==328 and vm["bind"]==vm["denied"]==0 and vm["program"]==HIA,"VM")
    names = ["constant","static","nearest","balanced","gate"]
    need(p["heads"]==names and x==dict(anchor=predict,heads=names,rows=p["rows"]),"projection")
    need(q["anchor"]==predict and q["proposal"]==offer and q["external_calls"]==q["devices"]==0,"consumer")
    need(Counter(r["split"] for r in answers)==DENOMINATORS,"strata")
    results = {head:{k:dict(total=count(),failures=[],groups={}) for k in DENOMINATORS} for head in names}
    expected = 0
    for i,(row,read,r) in enumerate(zip(x["rows"],q["rows"],answers,strict=True)):
        for h,d,ack in zip(names,row,read,strict=True):
            record = results[h][r["split"]]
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
    denied = dict(absent=820,empty=820-expected)
    for keyname in ("batch","wrong_head","index","slot","operation","quantity",
                    "external","unsupported","repeat","after_undo"):
        denied[keyname]=expected
    # A failed rollback stops the consumer before issuing a receipt. Never infer an
    # individual recovery from a broken run with no complete receipt.
    need(q["denied"]==denied and q["restored"]==expected,"grant coverage or rollback")
    passed = all(data["total"]["strict"]==DENOMINATORS[k] for k,data in results["gate"].items())
    return dict(calibration=sha(cal),signal=sha(signals),weights=bank,prediction=predict,proposal=offer,
                receipt=reply,denied=denied,stored_and_reversed=expected,heads=results,strict_pass=passed)


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==5,"use -IB W P O R")
    sys.stdout.buffer.write(key(grade(*sys.argv[1:]))+b"\n")
