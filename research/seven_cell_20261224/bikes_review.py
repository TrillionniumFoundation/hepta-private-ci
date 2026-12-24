"""Verify published results without the retained machine or private study inputs."""
from collections import Counter
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from bikes_assess import predictions,assess
from bikes_counter import summarize,offsets
from bikes_native import pin


def review():
    main=read(HERE/"bikes_results.json")
    meta,rows,views=predictions(HERE,main["freeze"])
    check(main==assess(meta,rows,views,main["outcomes"]),"main score")
    starts=read(HERE/"bikes_dispatch.json")
    shadow=read(HERE/"bikes_shadow.json")
    fold=read(HERE/"bikes_fold.json")
    pairs=read(HERE/"bikes_pairs.json")
    check(shadow["source"]==digest((HERE/"bikes_shadow.py").read_bytes()) and
          shadow["parent"]==fold["predictions"]==main["freeze"] and fold["shadow"]==pin(shadow)
          and pairs["outcome"]==pin(main) and pairs["evidence"]==pin(fold) and
          len(pairs["pairs"])==96 and pairs["summary"]==summarize(pairs["pairs"]),"audit links")
    proposals=[]
    for k,v in sorted(shadow["files"].items()):
        data=read(HERE/k)
        check(pin(data)==v,"rejected identity")
        proposals.extend(data)
    for i,(d,r) in enumerate(zip(starts["markers"],rows,strict=True)):
        check(d["unit"]==r["unit"]==i and d["terminal"]==r["terminal"] and
              r["elapsed_ns"]<=d["exit_marker_ns"]<starts["timeout_seconds"]*10**9 and
              d["verdicts"]==[e["decision"] for e in r["events"]] and
              r["scope"]["max_memory"]==starts["memory_max_bytes"]==2**31 and
              r["scope"]["peak"]<=2**31 and r["scope"]["quota"]==r["scope"]["period"] and
              r["retained"]<=2**29,"unit receipt")
        if i<8:
            continue
        z=proposals[i-8]
        check(z["unit"]==i,"proposal order")
        for g,e in enumerate(r["events"]):
            item=pairs["pairs"][2*(i-8)+g]
            count=views["spans"][f"select{g+1}"]["positive"]
            check(pin(z["models"][g])==e["candidate"] and e["theta_changed"] and
                  z["models"][g]["theta"]!=r["models"][g]["theta"] and
                  (item["g"],item["arm"],item["unit"])==(g+1,r["arm"],i) and
                  item["parent"]==main["paired"][i]["q48"][g] and
                  item["offset"]==[offsets(s,count) for s in e["validation_sums"]],"comparison")
    check(len(proposals)==48 and starts["retries"]==0,"complete attempts")
    compare=[]
    for g in range(2):
        delta=[abs(x-y) for s in range(8) for x,y in zip(proposals[s]["models"][g]["theta"],
              proposals[s+8]["models"][g]["theta"],strict=True)]
        compare.append(dict(l1=sum(delta),linf=max(delta),changed=sum(d>0 for d in delta)))
    n=read(HERE/"niche_freeze.json")
    check(n["inputs"]==meta["inputs"] and n["training"]["words"]==n["static"]["words"] and
          n["training"]["posterior"]==n["static"]["posterior"] and
          len(n["streams"])==len(n["paths"])==350,"static model identity")
    first=main["methods"]["hia_local"]
    check(first["sums"]==main["methods"]["frozen"]["sums"] and
          main["totals"]["eligibility"]==69632 and main["totals"]["update"]==3072,
          "outcome and raw counts")
    return dict(freeze=main["freeze"],comparison=compare,shadow=pin(shadow),pairs=pin(pairs),
                selected=Counter(e["decision"] for r in rows for e in r["events"]),
                max_grad=max(e["method"].get("gradient_max",0) for r in rows for e in r["events"]),
                elapsed_ns=sum(d["exit_marker_ns"] for d in starts["markers"]))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review()))
