"""Second frozen guard. Same source and cohorts, separate decision and result receipts."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import argparse,sys,json

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_cell import guard as G
from dialogue_cell import run as R
from dialogue_cell import guard_stress
from dialogue_cell.state import need
from context_transfer import score
from context_transfer.later import group
from context_transfer.run import encoded

OLD='deec91d82d6a23f7f7671d5223e7dabfbfd8b2b73be6f72c5a39a99a31f8f9ab'


def check(pin):
    raw=(ROOT/'GUARD_LOCK.json').read_bytes()
    need(sha256(raw).hexdigest()==pin)
    for key,h in json.loads(raw)['sha256'].items():
        need(sha256((ROOT/key).read_bytes()).hexdigest()==h)
    R.verify(OLD)


def predict(past,text):
    states={k:G.State() for k in G.MODES}
    for role,x in past:
        if role=='SYSTEM':
            states={k:G.prompt(v,x,k) for k,v in states.items()}
        else:
            need(role=='USER')
            signal=G.S.observe(x)
            states={k:G.update(v,x,k,signal)[0] for k,v in states.items()}
    prior=G.S.observe(text)
    outputs={}
    cache={}
    for k,v in states.items():
        nxt,d=G.update(v,text,k,prior)
        i=d.index
        vals=((),'abstain',None)
        if i>=0:
            if i not in cache:
                cache[i]=G.params(i,text)
            vals=cache[i]
            if d.phase=='fill':
                vals=G.X.extract(i,text,d.asked,vals)
        outputs[k]=(i,d.phase,vals[0],vals[2])
    return outputs


def summarize(raw,preds):
    support=Counter()
    effects=defaultdict(Counter)
    groups=defaultdict(Counter)
    for (s,f,old,params),values in zip(raw,preds,strict=True):
        name=f['service']+'.'+f['state']['active_intent']
        y=R.D.M.SPEC['actions'].get(name,-1)
        gold=score.tagged(s,f) if y>=0 else set()
        exact_time=score.canonical(f) if y>=0 else None
        support['supported' if y>=0 else 'outside']+=1
        support['explicit']+=int(bool(gold))
        support['time']+=int(exact_time is not None)
        info=groups[group(name)]
        info['n']+=1
        b,phase,slots,time=values['full']
        previous=b==y and gold==set(slots)
        for mode,(i,p,spans,minute) in values.items():
            out=effects[mode]
            R.score.update(out,y,i,b,gold,set(spans),exact_time,minute,p)
            if gold:
                now=i==y and gold==set(spans)
                out['joint_gain']+=int(now and not previous)
                out['joint_loss']+=int(previous and not now)
            if mode in ('full','guard'):
                info[mode+'_correct' if y>=0 else mode+'_false']+=int(i==y if y>=0 else i>=0)
    return dict(n=len(raw),counts=support,by=effects,groups=groups)


def run(folder,pin,collect):
    check(pin)
    R.record('GUARD_STRESS',guard_stress.run(),collect)
    stored,receipts={},{}
    for key,inputs,raw in R.D.fetch(folder):
        digest=sha256()
        predictions=[]
        for j,(hist,text) in enumerate(inputs):
            values=predict(hist,text)
            if j%251==0 or key=='response_train':
                session=G.Guarded()
                for role,x in hist:
                    session.feed(role,x)
                z=session.feed('USER',text)
                need((z['index'],z['phase'],z['spans'],z['minute'])==values['guard'])
            digest.update(encoded(values))
            predictions.append(values)
        receipts[key]=dict(n=len(predictions),decisions=digest.hexdigest())
        stored[key]=(raw,predictions)
        print('predicted',key,len(predictions),flush=True)
    check(pin)
    receipt=R.record('GUARD_DECISIONS',dict(lock=pin,panels=receipts,authority='DENY_ALL',executed=False),collect)
    report={k:summarize(*items) for k,items in stored.items()}
    check(pin)
    R.record('GUARD_RESULTS',dict(lock=pin,decisions=receipt,panels=report,authority='DENY_ALL',executed=False),collect)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    a=p.parse_args()
    run(a.data,a.lock,a.collect)
