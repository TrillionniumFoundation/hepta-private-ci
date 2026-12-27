"""Validate the two original meter records separately from their timing summaries."""
from pathlib import Path
import json
import sys

from delay_meter import METHODS,check,fingerprint,summarize,wire
from delay_review import combine

HERE=Path(__file__).resolve().parent


def verify():
    run=combine("score")
    original=json.loads((HERE/"delay_stream.json").read_bytes())
    cases={k:v["scores"] for k,v in run["cases"].items() if v["available"]}
    check(cases.keys()==original["cases"].keys())
    counts=original["cases"].values()
    labels=sum(z["labels"] for z in counts)
    extra=sum(z["nonempty"] for z in counts)
    check(original["blend_calls"]==2*extra and original["long_calls"]==4*labels+2*extra)
    check(original["total_calls"]==4*(labels+extra)+original["edges"]["valid"]+original["edges"]["rejected"])
    peers={}
    for host in ("rog","pocket4"):
        meter=json.loads((HERE/f"delay_meter_{host}.json").read_bytes())
        data=summarize(meter["rows"])
        check(data==meter["summary"])
        for k in METHODS:
            key="auto" if k=="L" else "auto.28.16"
            check(data[k]["receipt"]==fingerprint({n:r[key] for n,r in cases.items()}))
            check(data[k]["labels"]==labels)
            check(data[k]["blend"]==(extra if k=="blend" else 0))
            check(data[k]["center"]==labels+(extra if k in ("direct","stream") else 0))
        for row in meter["rows"]:
            check(all(type(row[k])==int and row[k]>0 for k in ("cpu_ns","wall_ns","process_kib")))
        peers[host]={k:sum(r[k] for r in meter["rows"]) for k in ("center","blend")}
    return dict(peers=peers,days=sum(z["days"] for z in counts),labels=labels,recent=extra,
                source=fingerprint(run),receipt=fingerprint(original))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(verify()))
