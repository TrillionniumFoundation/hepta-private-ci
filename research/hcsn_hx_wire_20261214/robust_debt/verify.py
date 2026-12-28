"""Verify aggregate deployment reports without input recordings or weights."""
from models import np,json,HERE,ROOT,SEEDS,MODES,DOMAINS,arc,threadpool_limits
import report
from stress import BITS


def same(a,b,tol=1.2e-5):
    np.testing.assert_allclose(a,b,atol=tol,rtol=0,equal_nan=False)


def check_changes(diff,table):
    for key,(point,lo,hi,w,l,p) in diff.items():
        i,j=key.split("-")
        same(point,table[i]-table[j])
        if not (lo<=hi and w>=0 and l>=0 and 0<p<=1):
            raise ValueError("invalid CI or p value")


def main():
    records = {m:report.read(m) for m in MODES}
    plans = {m:json.loads((HERE/f"calibration_{m}.json").read_text()) for m in MODES}
    packed = json.loads((HERE/"transport.json").read_text())
    blind = json.loads((HERE/"blind.json").read_text())
    shrink = json.loads((HERE/"shrink.json").read_text())
    keys={(r["mode"],r["seed"],r["domain"]) for r in packed}
    if keys!={(mode,seed,domain) for mode in MODES for seed in SEEDS for domain in DOMAINS} or len(packed)!=18:
        raise ValueError("missing encoded panels")
    for mode in MODES:
        old=json.loads((ROOT/"debt_put"/f"stack_{mode}.json").read_text())
        if [a["seed"] for a in plans[mode]]!=list(SEEDS):
            raise ValueError("missing calibration")
        for j,entry in enumerate(plans[mode]):
            if (len(entry["weights_sha"])!=64 or max(entry["parity"].values())>1e-11
                    or set(entry["plans"])!={"1","2"}):
                raise ValueError("model or clean parity")
            for k,q in entry["plans"].items():
                values=np.array(q["levels"])
                if not (len(values)==2**int(k) and np.max(abs(values))<=1 and (np.diff(values)>0).all()
                        and q["kl"]<=q["mid_kl"] and q["feedback"] in (0.,.6,1.)):
                    raise ValueError("invalid candidate")
            for d in DOMAINS:
                result=records[mode]["test_"+d]
                prior = next(x[d] for x in old if x["seed"]==entry["seed"])
                same(result["table"]["clean"][j+2],100*prior["acc"])
                if result["n"]!=prior["n"]:
                    raise ValueError("wrong sample count")
                packet=next(r for r in packed if (r["mode"],r["seed"],r["domain"])==(mode,entry["seed"],d))
                if (packet["n"]!=result["n"] or packet["shape"]!=[6 if d=="audio" else 8,16]
                        or packet["uniform_packets"]!=packet["n"]*len(BITS)):
                    raise ValueError("packet coverage")
                if not (arc.hi.B<=packet["min_B"]<=packet["max_B"]<=arc.lo.B):
                    raise ValueError("contract range")
                for b in (1,2):
                    record=packet[str(b)]
                    if (record["bytes_per_sample"]*8!=np.prod(packet["shape"])*b
                            or not 0<=record["outside"]<=packet["n"]*np.prod(packet["shape"])):
                        raise ValueError("packet length")
                    same(100*record["correct"]/packet["n"],result["table"][f"fit{b}"][j+2])
        for d in DOMAINS:
            for stage,key in [("test","test"),("development","dev")]:
                archived=records[mode][key+"_"+d]["table"]
                for coding,item in shrink[mode][d][stage].items():
                    vals={k:row[0] for k,row in item["table"].items()}
                    check_changes(item["paired"],vals)
                    same(item["table"]["none"],archived["clean" if coding=="exact" else "fit2"][:2])
                    if coding=="two" and stage=="test":
                        raw=blind[d]["clean"]["values"][mode]["acc"]
                        same([vals["none"],vals["full"]],[raw["none"],raw["constant"]])
            for item in blind[d].values():
                entry=item["values"][mode]
                check_changes(entry["paired"],entry["acc"])
    actual=report.generate()
    archived=json.loads((HERE/"paired.json").read_text())
    if archived!=actual:
        raise ValueError("paired uncertainty changed")
    print("validated all 9 models, 18 test-panel payload checks, 12 reports, 10 primary contrasts and follow-ups")


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
