"""Report all blocked cells and fixed contrasts. Never pool supplementary counters."""
import sys

from delay_review import combine,check,fingerprint,wire

SITES=("upms-nr8w","u38e-ybnc","4qej-qvrz","2z5v-ecg8","t8i6-tipf","m2yw-err8")
M,L="auto.28.16","auto"
RULES=[("M-L",M,L),("H_M-E_M","H_M","E_M"),("H_M-R_M","H_M","R_M"),
       ("H_L-E_L","H_L","E_L"),("H_L-R_L","H_L","R_L"),
       ("M-E_M",M,"E_M"),("M-E_L",M,"E_L")]


def aggregate(runs):
    kinds=list(next(iter(runs.values())))
    check(all(set(r)==set(kinds) for r in runs.values()))
    data={}
    for k in kinds:
        data[k]={a:sum(r[k][a] for r in runs.values()) for a in ("fees","hits","labels","loss")}
    check(len({(v["fees"],v["labels"]) for v in data.values()})==1)
    return data


def contrast(sub,x,y):
    diffs={k:r[y]["loss"]-r[x]["loss"] for k,r in sub.items()}
    return dict(n=len(sub),gain=sum(diffs.values()),
                hits=sum(r[x]["hits"]-r[y]["hits"] for r in sub.values()),
                changes=sum(r[x]["actions"]!=r[y]["actions"] for r in sub.values()),
                wins=sum(v>0 for v in diffs.values()),losses=sum(v<0 for v in diffs.values()))


def run():
    fit,use=combine("lock"),combine("score")
    check(use["lock"]==fingerprint(fit))
    retained={}
    exclude={}
    for n,rec in use["cases"].items():
        training=fit["cases"][n]
        gaps=[p for p,v in zip("ABC",[training["a"],training["b"],rec["c"]],strict=True)
              if not v["complete"]]
        check(rec["available"]== (not gaps))
        if gaps:
            exclude[n]=gaps
        else:
            retained[n]=rec["scores"]
            check(len({(v["fees"],v["labels"]) for v in rec["scores"].values()})==1)
            for label,item in training["search"].items():
                for rule in "EHR":
                    check(rec["scores"][rule+"_"+label]==rec["scores"][item["result"][rule]])
    core={n:r for n,r in retained.items() if n[:9] in SITES[:4]}
    sites={s:{n:r for n,r in retained.items() if n[:9]==s} for s in SITES}
    years={str(y):{n:r for n,r in core.items() if n.endswith(str(y))} for y in range(2016,2026)}
    counts={s:len(v) for s,v in sites.items()}
    complete=all(counts[s]>=7 for s in SITES[:4])
    rows={}
    for label,x,y in RULES:
        site={s:contrast(r,x,y) for s,r in sites.items()}
        annual={yr:contrast(r,x,y) for yr,r in years.items()}
        overall=contrast(core,x,y)
        drop={k:overall["gain"]-v["gain"] for k,v in annual.items()}
        numerical=all(site[s]["gain"]>0 for s in SITES[:4]) and min(drop.values())>0
        rows[label]=dict(sites=site,years=annual,overall=overall,omit_year=drop,
                         numerical=numerical,qualified=bool(numerical) if complete else None)
    return dict(lock=fingerprint(fit),outcome=fingerprint(use),complete=complete,eligible=counts,
                excluded=exclude,overall=aggregate(core),by_site={s:aggregate(v) for s,v in sites.items() if v},
                contrasts=rows,search_pass=all(rows[r]["qualified"] for r,_,_ in RULES[1:5]) if complete else None)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
