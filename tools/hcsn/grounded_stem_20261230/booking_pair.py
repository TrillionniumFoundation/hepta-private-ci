"""Post-seal whole-dialogue comparisons, diagnostic only. No per-user records are emitted."""
from pathlib import Path
from collections import Counter,defaultdict
import argparse,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bitod_eval as b
from booking_trial import require,pin


def stream(p,record):
    require(pin(p)==record["prediction_sha256"],"prediction SHA")
    result=[b.clean(json.loads(x)) for x in p.read_bytes().splitlines()]
    require(len(result)==record["rows"],"row count")
    return result


def kind(pred,query):
    if not pred["commit"]:
        return "miss" if query is not None else "idle",[]
    if query is None:
        return "extra",[]
    errs=[k for k,v in query.items() if v is not b.UNRESOLVED and not b.identical(k,pred[k],v)]
    if errs:
        return "bad",errs
    return ("unclear" if any(v is b.UNRESOLVED for v in query.values()) else "ok"),[]


def analyze(lang,record,work,cache,split):
    origin,docs=b.dataset(cache/(lang+"_"+split+".json"),None)
    require(all(v["source"]==origin for v in record.values()),"source")
    arms={arm:stream(work/(lang+"_"+arm+".jsonl"),v) for arm,v in record.items()}
    metrics={k:Counter() for k in arms}
    pairs=defaultdict(Counter)
    pos=0
    for doc in docs:
        runs={k:True for k in arms}
        unsafe={k:False for k in arms}
        calls=0
        for gold,q,tags in b.references([doc]):
            if q is not None:
                calls+=1
            results={}
            for k,v in arms.items():
                tag,wrong=kind(v[pos],q)
                results[k]=tag
                runs[k]&=tag in ("idle","ok")
                unsafe[k]|=tag in ("extra","bad","unclear")
                m=metrics[k]
                m[tag]+=1
                if tag=="bad":
                    m["wrong_"+"+".join(sorted(wrong))]+=1
                    m["any_name_error"]+=int("name" in wrong)
                if q is not None:
                    m["not_accept"]+=int(v[pos]["reply"]!="accept")
                    m["missing_name"]+=int(v[pos]["name"] is None)
                    m["correct_name"]+=int(b.identical("name",v[pos]["name"],q["name"]))
            for k,tag in results.items():
                if k!="primary" and (q is not None or tag!="idle" or results["primary"]!="idle"):
                    pairs[k]["request_"+tag+"_to_"+results["primary"]]+=1
            pos+=1
        for k in arms:
            m=metrics[k]
            m["dialogs"]+=1
            m["any_bad_or_unclear"]+=unsafe[k]
            if calls:
                m["positive_dialogs"]+=1
                m["all_requests_and_no_extra"]+=runs[k]
                if k!="primary":
                    pairs[k]["dialog_"+str(int(runs[k]))+"_to_"+str(int(runs["primary"]))]+=1
    require(all(len(v)==pos for v in arms.values()),"unscored rows")
    return dict(arms=metrics,to_primary=pairs)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for k in ("work","cache","record"):
        parser.add_argument(k,type=Path)
    parser.add_argument("seal")
    a=parser.parse_args()
    require(pin(a.record)==a.seal,"record")
    r=json.loads(a.record.read_bytes())
    require(r["split"] in ("valid","test"),"full split required")
    result={lang:analyze(lang,part,a.work,a.cache,r["split"]) for lang,part in r["reports"].items()}
    print(json.dumps(dict(seal=a.seal,pairs=result),sort_keys=True))
