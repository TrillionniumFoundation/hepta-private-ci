"""Frozen causal transcript replay and role-only audit trail."""
from collections import Counter
from dataclasses import astuple
from hashlib import sha256
from pathlib import Path
import argparse,json,sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_cell import source as D
from dialogue_cell import state as S
from dialogue_cell import spans as X
from dialogue_cell import score
from context_transfer.run import encoded
from context_transfer.model import need


def verify(pin):
    raw=(ROOT/'LOCK.json').read_bytes()
    need(sha256(raw).hexdigest()==pin)
    for fn,d in json.loads(raw)['sha256'].items():
        need(sha256((ROOT.parent/fn).read_bytes()).hexdigest()==d)
    need(S.E.verify()==S.W['clock'])
    D.L.check(D.SECOND)


def record(name,data,collect):
    raw=encoded(data)
    path=ROOT/(name+'.json')
    if collect and not path.exists():
        with path.open('xb') as f:
            f.write(raw)
    need(path.read_bytes()==raw)
    digest=sha256(raw).hexdigest()
    print(name,len(raw),digest,flush=True)
    return digest


def infer(history,text):
    # Same input and no history for every primary first-turn record.
    mem={k:S.Memory() for k in S.MODES}
    trace=sha256()
    for speaker,s in history:
        if speaker=='SYSTEM':
            for k in S.MODES:
                if k in ('single','user_only'):
                    continue
                start=S.Memory(seen=mem[k].seen) if k=='prompt_only' else mem[k]
                mem[k]=S.system(start,s)
        elif speaker=='USER':
            signal=S.observe(s)
            for k in S.MODES:
                mem[k]=S.transition(mem[k],s,k,signal).memory
        else:
            raise ValueError('invalid speaker')
        trace.update(encoded([speaker,astuple(mem['full']),astuple(mem['user_only'])]))
    signal=S.observe(text)
    out={}
    for k in S.MODES:
        v=S.transition(mem[k],text,k,signal)
        out[k]=(v.index,v.phase,v.asked)
    old={}
    enhanced={}
    for index,phase,mask in set(out.values()):
        if index>=0:
            if index not in old:
                old[index]=D.M.params(index,text)
            if phase=='fill':
                enhanced[index,mask]=X.extract(index,text,mask,old[index])
    return trace.hexdigest(),out,old,enhanced


def decision(row):
    trace,out,old,new=row
    return [trace,out,old,[[i,m,new[i,m]] for i,m in sorted(new)]]


def replay(history,text,prediction):
    _,actual,old,new=prediction
    for k in ('full','user_only'):
        actor=X.Dialogue(k)
        for speaker,s in history:
            actor.feed(speaker,s)
        answer=actor.feed('USER',text)
        need(answer['authority']=='DENY_ALL' and not answer['executed'])
        need((answer['index'],answer['phase'],answer['asked'])==actual[k])
        i,p,m=actual[k]
        val=new[i,m] if p=='fill' else old.get(i,((),'abstain',None))
        need((answer['spans'],answer['prior_parser_status'],answer['minute'])==val)


def run(folder,pin,collect):
    verify(pin)
    reports={}
    raw={}
    for name,inputs,refs in D.fetch(folder):
        predictions=[]
        d=sha256()
        checked=0
        for i,(hist,s) in enumerate(inputs):
            out=infer(hist,s)
            if i%251==0 or name=='response_train':
                replay(hist,s,out)
                checked+=1
            predictions.append(out)
            d.update(encoded(decision(out)))
        reports[name]=dict(n=len(inputs),digest=d.hexdigest(),checked=checked)
        raw[name]=(refs,predictions)
        print('predicted',name,len(inputs),flush=True)
    verify(pin)
    stamp=record('DECISIONS',dict(lock=pin,arms=S.MODES,panels=reports,
                                authority='DENY_ALL',executed=False),collect)
    final={}
    for name,(refs,predictions) in raw.items():
        final[name]=score.run(refs,predictions)
    verify(pin)
    record('RESULTS',dict(lock=pin,decisions=stamp,panels=final,
                          authority='DENY_ALL',executed=False),collect)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    a=p.parse_args()
    run(a.data,a.lock,a.collect)
