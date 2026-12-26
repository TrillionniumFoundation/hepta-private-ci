"""Replay all endpoints, then integrate decisions over hidden histories and trained parameters."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark,duration
from ..student_personal import live as prior,moments as m,menu as u,study
from . import paths as p,train


def replay(scores,decisions,tag,exact=None):
    total=0
    for status,(choices,routes) in enumerate(decisions):
        path=routes[tag] if exact is None else p.optimal(exact[None],choices,tag)[0]
        ids=choices.codes[path]
        rows=scores[8*status:8*(status+1)]
        total=total+rows[np.arange(8),ids].sum(axis=2)
    return total


def integrate(reward,history,weights,den):
    m.check(reward.shape==(len(weights),4,2,4) and history.shape==(4,2))
    m.check(0<=reward.min() and int(reward.max())*int(history.sum())<2**62)
    sums=(reward*history[None,:,:,None]).sum(axis=(1,2))
    normal=int(history.sum())*den*sum(weights)
    values=[F(sum(mass*int(value) for mass,value in zip(weights,col,strict=True)),normal)
            for col in sums.T]
    ok,cov,wrong,cost=values
    m.check(0<=ok<=cov<=1 and ok+wrong<=cov and 0<=cost<=2)
    return dict(zip((*u.FIELDS,"net"),(*values,ok-wrong-(1-cov+cost)/10),strict=True))


def measure(scores,den,decisions,previous,selector):
    profiles=study.profile_scores(selector,scores)
    columns={mode:replay(scores,decisions,mode) for mode in p.MODES}
    panels={}
    for name,(source,target) in m.SCENARIOS.items():
        observations,normal=m.sample(source,64)
        m.check([state for state,_ in observations]==train.configurations())
        weights=[count for _,count in observations]
        m.check(sum(weights)==normal)
        true=p.history(m.truth(target))
        record={}
        for mode,raw in columns.items():
            report=integrate(raw,true,weights,den)
            bound=integrate(replay(scores,decisions,mode,true),true,[1],den)
            m.check(report["net"]<=bound["net"])
            if mode!="open":
                m.check(report["wrong_proposal"]<=F(1,50))
            record[mode]=report|dict(optimal=bound["net"])
        old=previous[name]
        m.check(record["open"]["net"]==F(old["exact_net"]))
        for metric,value in old["estimates"]["64"][3].items():
            m.check(float(record["open"][metric])==value)
        controls={key:study.tasks(selector,profiles,None,target,den,3,key)["net"]
                  for key in ("local","ignore")}
        for mode in p.MODES:
            rec=record[mode]
            rec["cost"]=record["open"]["net"]-rec["net"]
            rec["vs_local"]=rec["net"]-controls["local"]
            rec["vs_ignore"]=rec["net"]-controls["ignore"]
        panels[name]={tag:dict({k:float(v) for k,v in vals.items()},exact=str(vals["net"]))
                      for tag,vals in record.items()}
    return panels


def diagnostics(states,decisions):
    result={}
    for mode in p.MODES:
        values=[opt.errors[paths[mode]] for opt,paths in decisions]
        endpoints=np.stack(values)
        result[mode]=dict(per_history=float(endpoints.max()/p.WEIGHT),
                          coefficients=max(x[mode]["beta4_max"] for x in states.values())/(4*p.WEIGHT),
                          per_context=max(x[mode]["single_context_max"] for x in states.values())/u.SCALE,
                          p_zero=float(endpoints[:,:,0,1].max()/p.WEIGHT),
                          p_one=float(endpoints[:,:,3,0].max()/p.WEIGHT))
    result["same_choices"]=all(np.array_equal(routes["bernstein"],routes["endpoint"])
                               for _,routes in decisions)
    return result


def gate(panels,diag):
    checks=dict(risk=diag["bernstein"]["coefficients"]<=.02,
                endpoint=diag["endpoint"]["per_history"]<=.02)
    for name in ("balanced","skewed"):
        candidate=panels[name]["bernstein"]
        checks[name+"_local"]=candidate["vs_local"]>0
        checks[name+"_ignore"]=candidate["vs_ignore"]>0
        checks[name+"_cost"]=candidate["cost"]<=.02
    return dict(checks=checks,passed=all(checks.values()))


def run(repo):
    start=mark()
    lock,(objects,decisions)=train.rebuild(repo)
    m.check(lock==json.loads((train.HERE/"lock.json").read_bytes()))
    tools,db,groups,reader,bank,table,selector=objects
    before=root(db.model_dump())
    samples,den,manifest=prior.execute(tools,db,groups,reader,bank,table)
    old=json.loads((train.old.HERE/"results.json").read_bytes())
    m.check(manifest==old["audit"] and before==root(db.model_dump()))
    result=measure(samples,den,decisions,old["results"],selector)
    diag=diagnostics(lock["states"],decisions)
    return dict(scores=result,gate=gate(result,diag),bounds=diag,pristine=True,
                reproduction=manifest,elapsed=duration(start),
                sources={n:sha256((train.HERE/n).read_bytes()).hexdigest() for n in ("lock.json","live.py")})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
