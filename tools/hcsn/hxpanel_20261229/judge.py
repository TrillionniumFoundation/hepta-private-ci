"""Score only the frozen, closed observation interval. No tuning or promotion."""
from collections import Counter, defaultdict
from datetime import datetime,timezone,timedelta
from pathlib import Path
import json
import math
import sys
import numpy as np
from .forecast import NAMES, FROZEN, sha, SIZES
from .native import U
from ..forward_panel_20261229.judge import read, utc, STOP, BOUND
from ..forward_panel_20261229.commit import require, windows, Q, token, clip

ROOT=Path(__file__).resolve().parents[3]/"research/hcsn_hxpanel_20261229"
START="2026-12-29T07:32:00Z"
FORECAST="3c8883177243ef80fe3a89fde5e668ad485ae7ad"
DIGEST="2c3ca5c17408c098b0ce7f9e32cf87fe25cf914cea1598bc66c1db6c240e3295"
COMPARE=[*range(4,10),10,11,1,3,12]


def frozen():
    prior=read()
    b=(ROOT/"PREDICTIONS.json").read_bytes()
    require(sha(b)==DIGEST,"forecast pin")
    obj=json.loads(b)
    require(obj["protocol"]==FROZEN and obj["context"]==BOUND and
            tuple(obj["methods"])==NAMES and tuple(obj["scales"])==SIZES,"forecast binding")
    for filename,digest in obj["source"].items():
        require(sha(Path(__file__).with_name(filename).read_bytes())==digest,"method changed")
    keys=windows(prior["panel"])
    require(set(obj["forecasts"])=={token(k) for k in keys},"prefix set")
    for k in keys:
        ps,raw,ctrl,wi,wo,h=obj["forecasts"][token(k)]
        require(len(ps)==len(NAMES) and ps[2]==ps[3] and ctrl[2]==ctrl[3],"negative control")
        require(all(1<=v<=U for v in wi+wo) and len(wi)==6 and len(wo)==2,"controller state")
        require(len(h)==64 and len(raw)==3 and all(len(x)==5 and x[3]==x[4] for x in raw),"scale")
        require(ps[:4]==[clip(x/Q) for x in raw[0][1:]] and
                ps[14:]==[clip(x[1]/Q) for x in raw[1:]] and ps[12]==ctrl[0]/U,"stored forecasts")
        require(ps[4]==k[-1] and ps[11]==prior["forecasts"][token(k)][5][0],"baseline anchor")
    return prior["panel"],obj["forecasts"]


def eligible(parts,flows):
    seen=defaultdict(set)
    next_time=utc(START)
    for chunk in parts:
        require(utc(chunk["start"])==next_time and chunk["start"]<=chunk["end"],"gaps")
        next_time=utc(chunk["end"])+timedelta(seconds=1)
        require(len(chunk["rows"])<=chunk["total"] and
                chunk["pages"]==max(1,math.ceil(chunk["total"]/100))<=10,"pages")
        for run,w,c,t,state,n in chunk["rows"]:
            require(type(run)==int and w in flows and chunk["start"]<=c<=chunk["end"] and
                    utc(c)<=utc(t),"run scope")
            seen[run].add((w,c,t,state,n))
    require(next_time==utc(STOP)+timedelta(seconds=1),"incomplete window")
    d=defaultdict(list)
    for rid,records in seen.items():
        if len(records)!=1:
            continue
        w,c,t,state,n=next(iter(records))
        if type(n)==int and n==1 and state in ("success","failure") and START<=t<=STOP:
            d[w].append((t,rid,int(state=="success")))
    for w,group in d.items():
        freq=Counter(t for t,r,y in group)
        d[w]=sorted(x for x in group if freq[x[0]]==1)[:4]
    return d


def aggregate(scores):
    return {k:np.mean(v,axis=0) for k,v in scores.items() if len(v)}


def score(panel,forecasts,source,now):
    require(source["forecast"]==FORECAST and source["start"]==START and source["end"]==STOP
            and utc(STOP)<=now,"unfrozen or premature")
    group=defaultdict(dict)
    for s in panel:
        if "history" in s:
            group[s["repo"]][s["workflow"]]=s["history"]
    require(set(group)==set(source["by_repo"]),"repository scope")
    scores=defaultdict(list)
    blocks=[defaultdict(list),defaultdict(list)]
    streams=[]
    incomplete=[]
    n=failures=changes=0
    for repo,flows in group.items():
        parts=source["by_repo"][repo]
        if parts is None:
            incomplete.append(repo)
            continue
        rows=eligible(parts,set(flows))
        for w,hist in flows.items():
            y=[k[-1] for k in hist]
            used={k[1] for k in hist}
            losses=[]
            obs=[]
            for t,r,target in rows[w]:
                require(r not in used and t>hist[-1][0],"future separation")
                used.add(r)
                k=token(y[-16:])
                p=forecasts[k][0]
                changes+=int(p[0]!=p[1])
                losses.append((np.array(p)-target)**2)
                obs.append([r,k,target])
                y.append(target)
                n+=1
                failures+=1-target
            streams.append(dict(repo=repo,flow=w,observed=obs))
            if losses:
                scores[repo].append(np.mean(losses,axis=0))
                for i,part in enumerate((losses[:2],losses[2:])):
                    if part:
                        blocks[i][repo].append(np.mean(part,axis=0))
    data=aggregate(scores)
    active=sum(bool(r["observed"]) for r in streams)
    valid=not incomplete and len(data)>=12 and active>=30 and failures>=12
    result=dict(window=[START,STOP],unresolved=incomplete,methods=NAMES,repositories=len(data),flows=active,
                n=n,failures=failures,changed=changes,coverage=valid,streams=streams,stable=None)
    if not data:
        return result
    matrix=np.stack(list(data.values()))
    delta=matrix[:,0:1]-matrix[:,COMPARE]
    require(len(COMPARE)==11 and np.array_equal(matrix[:,2],matrix[:,3]),"comparisons")
    rng=np.random.default_rng(29122026)
    idx=rng.integers(0,len(matrix),size=(50000,len(matrix)))
    draws=delta[idx].mean(axis=1)
    high=np.quantile(draws,1-.05/11,axis=0)
    result.update(brier=dict(zip(NAMES,matrix.mean(0).tolist())),
                  by_repo={k:v.tolist() for k,v in data.items()},
                  comparisons={NAMES[j]:dict(delta=float(delta[:,i].mean()),upper=float(high[i]),
                        worst=float(delta[:,i].max()),repo=list(data)[int(delta[:,i].argmax())])
                      for i,j in enumerate(COMPARE)},
                  stable=bool(np.all(high<0)) if valid else None,
                  physical_minus_readonly=float((matrix[:,0]-matrix[:,13]).mean()))
    result["segments"]=[]
    for block in blocks:
        pairs=aggregate(block)
        ds=[v[0]-v[1] for v in pairs.values()]
        result["segments"].append(dict(repos=len(pairs),flows=sum(len(x) for x in block.values()),
                                       nested_minus_inner=float(np.mean(ds)) if ds else None))
    return result


if __name__=="__main__":
    print(json.dumps(score(*frozen(),json.loads(Path(sys.argv[1]).read_bytes()),datetime.now(timezone.utc)),
                     indent=2,allow_nan=False))
