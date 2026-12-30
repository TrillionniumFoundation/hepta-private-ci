"""Second-source evaluation. Knowledge and numeric thresholds frozen before data access."""
from collections import Counter
from hashlib import sha256,sha1
from pathlib import Path
import csv,io,json,sys
import numpy as np
from . import role_intent as q,intent_eval as e,intent_cell as c,intent_attention as att
from .scale_replay import require

SERVICE=dict(exchange_rate="exchange_rate",lost_or_stolen_card="report_lost_card",
             declined_card_payment="card_declined",change_pin="pin_change")
HERE=c.HERE


def lock(vm):
    e.lock(vm)
    path=HERE/"ROLE_INTENT_FROZEN.sha256"
    for line in path.read_text().splitlines():
        pin,filename=line.split()
        require(sha256((HERE/filename).read_bytes()).hexdigest()==pin,"changed "+filename)
    return sha256(path.read_bytes()).hexdigest()


def bank(path):
    names,_=e.load(path/"categories.json","cdd2a5c77a4079a455f8fb7e751d1ecee0e2a5a4")
    raw=(path/"test.csv").read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==
            "799687a8367359432985b8b13d85a2baf73f92dd","unexpected banking object")
    rows=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    require(len(rows)==3081 and rows[0][0].strip().lower()=="text" and
            all(len(row)==2 for row in rows),"unexpected banking table")
    query,target=permute(rows[1:])
    require(Counter(target)==Counter(dict.fromkeys(names,40)) and set(SERVICE)<=set(names),"banking targets")
    return query,[SERVICE.get(k,"oos") for k in target],sha256(raw).hexdigest()


def permute(rows):
    keys=sorted(range(len(rows)),key=lambda i:sha256(b"roles-v2/"+str(i).encode()).digest())
    return [rows[k][0] for k in keys],[rows[k][1] for k in keys]


def panels(path):
    labels,dkey=e.domains(path)
    prev,old,source=e.rows(path)
    yield "dev",prev,old,source
    data,key=e.load(path/"data_full.json",e.BLOBS["data_full.json"])
    require(key==source,"file change")
    text,gold=permute(data["val"]+data["oos_val"])
    del data
    require(Counter(gold)==Counter({**dict.fromkeys(sum(labels.values(),[]),20),"oos":100}),"validation")
    yield "same_source",text,gold,key
    text,gold,key=bank(path)
    yield "new_source",text,gold,key


def predict(texts,events,tables,before,after):
    matcher=q.Reader(events)
    scores={k:sha256() for k in (*q.PANELS,"symbolic","attention")}
    picks={k:[] for k in scores}
    count=Counter()
    for text in texts:
        ids=matcher.active(text)
        joint=matcher.separate(ids,after)
        dedup=matcher.separate(ids,before)
        count["events"]+=len(ids)
        count["removed"]+=len(ids)-len(joint)
        count["new"]+=sum(i>=1005 for i in ids)
        # Intermediate ablations are algebraic. Only the two endpoints have dense physical reads.
        output=dict(original=before[ids].sum(axis=0),
                    coefficients=tables["coefficients"][ids].sum(axis=0),
                    dedup=before[dedup].sum(axis=0),
                    extra=tables["extra"][ids].sum(axis=0),
                    edited=after[ids].sum(axis=0),joint=after[joint].sum(axis=0),
                    symbolic=tables["joint"][joint].sum(axis=0),attention=att.scores(tables["joint"],joint))
        for k,row in output.items():
            scores[k].update(row.astype("<i8").tobytes())
            picks[k].append(c.pick(c.rank(row),c.MAIN))
    answers={k:np.asarray(v,dtype=np.int64) for k,v in picks.items()}
    seal=dict(scores={k:v.hexdigest() for k,v in scores.items()},
              predictions={k:c.fingerprint(v) for k,v in answers.items()},events=dict(count))
    for item in ("scores","predictions"):
        x=seal[item]
        require(x["joint"]==x["symbolic"]==x["attention"],"inconsistent route")
    return answers,seal


def measure(names,gold,answers,new):
    y=np.array([names.index(k) if k!="oos" else -1 for k in gold],int)
    inside=y>=0
    groups=({key:(y==names.index(label)) for key,label in SERVICE.items()} if new else
            {str(i):((y>=15*i)&(y<15*(i+1))) for i in range(10)})
    def n(mask):
        return int(mask.sum())
    result={}
    restricted={}
    for method,v in answers.items():
        pick=np.where(np.isin(v,[names.index(x) for x in SERVICE.values()]),v,-1) if new else v
        restricted[method]=pick
        sent=pick>=0
        rows=(inside&(pick==y),inside&sent&(pick!=y),inside&~sent)
        emitted=n(sent)
        result[method]=dict(correct=n(rows[0]),wrong=n(rows[1]),miss=n(rows[2]),
                    outside_false=n((~inside)&sent),all_open_outside_false=n((~inside)&(v>=0)),
                    all_open_wrong=n(inside&(v!=y)&(v>=0)),all_emitted=emitted,
                    by_group={k:[n(z&mask) for z in rows] for k,mask in groups.items()})
    joint,old=result["joint"],result["original"]
    gain=(restricted["joint"]==y)&(restricted["original"]!=y)
    loss=(restricted["joint"]!=y)&(restricted["original"]==y)
    paired=dict(inside_gain=n(inside&gain),inside_loss=n(inside&loss),outside_gain=n(~inside&gain),
                outside_loss=n(~inside&loss))
    gates=dict(more_correct=joint["correct"]>old["correct"],
               no_more_false=joint["outside_false"]<=old["outside_false"],
               at_least_60=5*joint["correct"]>=3*n(inside),
               at_most_5=20*joint["outside_false"]<=n(~inside))
    if not new:
        gates["domain_40"]=all(v[0]*5>=2*sum(v) for v in joint["by_group"].values())
    return dict(inside=n(inside),outside=n(~inside),counts=result,paired=paired,gates=gates)


def run(source,weights,vm):
    pinned=lock(vm)
    names,features,tables=q.construct()
    proof,before,after=q.physical(weights,tables)
    require(proof==json.loads((HERE/"role_intent_readback.json").read_bytes()),"changed physical result")
    state={}
    c.allow.cache_clear()
    for label,phrases,gold,checksum in panels(source):
        result,seal=predict(phrases,features,tables,before,after)
        print(label,json.dumps(seal,sort_keys=True),file=sys.stderr,flush=True)
        if label=="dev":
            ref=json.loads((HERE/"intent_results.json").read_bytes())["seal"]
            require(seal["scores"]["original"]==ref["scores"]["hcsn"] and
                    seal["predictions"]["original"]==ref["predictions"]["5_2"],"old replay")
        state[label]=dict(seal=seal,source=checksum,**measure(names,gold,result,label=="new_source"))
    passed=all(all(state[k]["gates"].values()) for k in ("same_source","new_source"))
    return dict(physical=proof,panels=state,passes=passed,authority=False,device_actions=0,
                hia_calls=c.allow.cache_info().misses,lock=pinned)


if __name__=="__main__":
    print(json.dumps(run(*(Path(x) for x in sys.argv[1:])),sort_keys=True,indent=2))
