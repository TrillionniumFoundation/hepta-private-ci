"""External assessor. A prediction-only child process exits before the target file opens."""
import json
import hashlib
from fractions import Fraction
import sys
import subprocess
from pathlib import Path
from collections import Counter
import runpy

D=Path(__file__).resolve().parent
FRESH=D.parent/"quantity_fresh"
PRED="934ef5701f373b2e128849078ea39d407ce2924cbd4565d32a84452cc5f62297"
ORIGINAL="6221b53ea71cf4c134f369464435be535c917577fb114b5738d4f02eba7c0e75"


def verify(path,sha):
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha:
        raise ValueError("wrong frozen artifact")
    return data


def state(x,y):
    return "skip" if x is None else ("right" if x==y else "wrong")


def pair(a,b,y,idx):
    c=Counter(state(a[i],y[i])+"_to_"+state(b[i],y[i]) for i in idx)
    return dict(histogram=dict(c), changed=sum(a[i]!=b[i] for i in idx),
                delta=(c["skip_to_right"]-4*c["skip_to_wrong"]+5*(c["wrong_to_right"]-c["right_to_wrong"])
                       +4*c["wrong_to_skip"]-c["right_to_skip"]))


def score(root,physical):
    protocol=json.loads(verify(D/"PREDICTIONS.json",PRED))
    prior=json.loads(verify(FRESH/"SUBMITTED.json",ORIGINAL))
    judge=runpy.run_path(str(FRESH/"judge.py"))
    check=judge["validate"]
    locked=judge["LOCK"]
    assert hashlib.sha256((FRESH/"LOCK.json").read_bytes()).hexdigest()==prior["panel_lock"]
    args=[sys.executable,"-B",str(D/"freeze.py"),str(root/"binding"),"--pipe"]
    if physical:args.append("--physical")
    pp=subprocess.run(args,capture_output=True,check=True)
    raw=json.loads(pp.stdout)
    assert set(raw)==set(protocol["arms"])
    results={}
    for k,v in raw.items():
        b=json.dumps(v,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()
        assert hashlib.sha256(b).hexdigest()==protocol["arms"][k]["sha256"]
        results[k]=check(b)
    bank={k:check(verify(root/"binding"/"once"/"answers"/(k+".json"),s["answer"]))
          for k,s in prior["runs"].items()}
    assert results["previous"]==bank["T10_previous"]
    # First target access. No exercise statements, options or raw sources are needed here.
    labels=json.loads(verify(root/"quantity_fresh"/"private"/"labels.json",locked["projection"]["labels.json"]))
    y=[Fraction(t["target"]) for t in labels]
    groups={k:[i for i,t in enumerate(labels) if t["lang"]==k] for k in ("en","zh")}
    groups["total"]=list(range(len(labels)))
    summary={}
    paired={}
    for name,a in results.items():
        rec={}
        for k,idx in groups.items():
            s=judge["segment"]([(y[i],a[i]) for i in idx])
            rec[k]={f:s[f] for f in ("n","issued","right","wrong","net")}
            if k!="total":
                rec[k]["passed"]=s["passed"]
        rec["pass_both"]=rec["en"]["passed"] and rec["zh"]["passed"]
        summary[name]=rec
        paired[name]={k:pair(results["previous"],a,y,idx) for k,idx in groups.items()}
        for k in groups:
            assert paired[name][k]["delta"]==rec[k]["net"]-summary_net(results["previous"],y,groups[k])
    union={}
    for k,idx in groups.items():
        old={i for i in idx if any(z[i]==y[i] for z in bank.values())}
        fresh={i for i in idx if results["normal"][i]==y[i]}
        main={i for i in idx if results[protocol["primary"]][i]==y[i]}
        union[k]=dict(previous_10=len(old),normal=len(fresh),main=len(main),
                      correct_new_to_bank=len(fresh-old),new_in_main=len(main-old),
                      retained_by_primary=len(old & main),combined_upper=len(old|fresh))
    assert summary["normal"]==summary["direct"]
    assert raw["normal"]==raw["direct"]
    return dict(primary=protocol["primary"],registered=PRED,source_registry=ORIGINAL,
                pass_both=summary[protocol["primary"]]["pass_both"],scores=summary,
                paired_from_previous=paired,oracle_union=union,seen_development=True,
                equal_predictions_direct=True)


def summary_net(a,y,idx):
    return sum((1 if a[i]==y[i] else -4) for i in idx if a[i] is not None)


if __name__=="__main__":
    if not __debug__: raise ValueError
    print(json.dumps(score(Path(sys.argv[1]),"--physical" in sys.argv),sort_keys=True,indent=2))
