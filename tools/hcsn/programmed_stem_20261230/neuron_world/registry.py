"""Pinned local components. Inference opens only two detached input channels."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,hashlib,subprocess,tempfile
HERE=Path(__file__).resolve().parent
NV=HERE.parent/'neuron_vocab'
FW=HERE.parent/'fact_world'
FD=HERE.parent/'fact_decision'
sys.path[:0]=[str(HERE),str(NV)]
import bridge as V
from bridge import need,sha,pack,sig,put,read,REL,NULL,C,FP,BASE
import compile_route as compiler
import front
def freeze():
    files={HERE:'registry.py policy.rs build_world.py predict.py metrics.py checks.py replay.py PROTOCOL_ZH.md',
           NV:'bridge.py front.py vocab.rs role.rs compile_route.py LOCK.json RESULTS.json',
           FW:'worlds.py native_world.py support.hepta DEV_SEAL.json NATIVE.json',
           FD:'features.py',FP:'model.py native.py graph.py names.txt cues.txt SEAL.json PRIOR.json NATIVE.json',
           BASE:'build.py SOURCE.json Cargo.lock'}
    return {str((k/f).relative_to(HERE.parent)):sha((k/f).read_bytes()) for k,v in files.items() for f in v.split()}
def locked():
    need(__debug__ and read(HERE/'LOCK.json')==freeze())
    V.locked()
def prepare(tmp,source):
    need(tmp.parent==HERE)
    compiler.HERE=HERE
    compiler.prepare(tmp,source)
def extract(folder):
    from graph import Dictionary,manual
    facts=read(folder/'dev_batch.json')
    questions=read(folder/'dev_questions.json')
    world=read(FW/'DEV_SEAL.json')
    need(sig(facts)==world['requests'] and sig(questions)==world['questions'])
    need(len(questions)==9000 and all(type(q) is str for q in questions))
    groups=[tuple(map(tuple,v)) for v in facts]
    need(len(set(groups))==len(groups)==2314)
    edges=sorted({v for g in groups for v in g})
    prior=list(manual())
    d=Dictionary([*prior,*edges])
    t,b=d.encode(prior)
    u,c=d.encode(edges)
    seal=read(FP/'SEAL.json')
    need(sig(edges)==seal['writes'] and d.digest==seal['lex'] and not b and not c)
    need(len(u)==2764 and len(d.ids)==3775 and all(len(v)==1 for v in u.values()))
    for name,rows in [('prior',t),('request',u),('combined',{**t,**u})]:
        need(sha(C.snapshot(rows))==seal['graphs'][name]['digest'])
    return questions,groups,d,t,u
def plans(q,d,deps,tmp):
    kernels=read(FP/'NATIVE.json')
    modes={k:[] for k in front.MODES}
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        op=front.Native(deps,Path(folder))
        need(op.meta['match']['obj']==kernels['meta']['match']['obj'])
        parser=front.Programs(d,op,kernels['temporal'])
        for text in q:
            _,rs,_=parser.parse(text)
            for m in modes:modes[m].append(rs.get(m,NULL))
        need(op.calls['edge']==0)
    prior=read(NV/'RESULTS.json')['front']
    idx,physical=front.formal_sample(q,modes['field'])
    need(prior['paths']==sig(modes) and prior['sample']==sig(idx) and len(idx)==len(physical)==72)
    need(prior['calls']==op.calls)
    return modes,idx,physical
def canonical(d,u,groups):
    unique=set()
    for g in groups:
        m,b=d.encode(g)
        need(not b and 1<=len(m)<=4 and all(u.get(k)==v and len(v)==1 for k,v in m.items()))
        unique.add(tuple(sorted((a|(r<<12)) for a,r in m)))
    return tuple(sorted(unique))
def mixed(groups):
    import random
    edges=[e for g in groups for e in g]
    random.Random(72013).shuffle(edges)
    out=[]
    at=0
    for g in groups:
        out.append(tuple(sorted(set(edges[at:at+len(g)]))))
        at+=len(g)
    return out
def views(d,u,groups):
    bound=canonical(d,u,groups)
    atoms=canonical(d,u,[(e,) for e in sorted({e for g in groups for e in g})])
    shuffled=canonical(d,u,mixed(groups))
    need(canonical(d,u,list(reversed(groups)))==bound==canonical(d,u,groups+groups))
    return [bound,shuffled,atoms]
