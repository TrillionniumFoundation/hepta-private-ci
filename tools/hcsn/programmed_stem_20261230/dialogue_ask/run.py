"""Frozen replay. Only aggregate counters, synthetic failures and digests are saved."""
from hashlib import sha256
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_ask import simulate,test,replay,score
from dialogue_cell import source as D,guard_run as G
from context_transfer.run import encoded
from context_transfer.model import need

GUARD='8188d525d3dbc27f709c1d9a6c5dcf2d5202d4eed25a4efcc66ddd8c3bb92cc9'
FILES=('policy.py','draft.py','read.py','simulate.py','replay.py','score.py','test.py',
       'WEIGHTS.json','run.py','PROTOCOL_ZH.md')
OLD='1a594a028db57ed19626de777e72a8d779cf6b430643c386fe3fd1fd83326192'


def save(name,collect,**record):
    raw=encoded(dict(record,authority='DENY_ALL',executed=False))
    p=ROOT/(name+'.json')
    if collect and not p.exists():
        with p.open('xb') as fd:
            fd.write(raw)
    need(p.read_bytes()==raw)
    d=sha256(raw).hexdigest()
    print(name,len(raw),d,flush=True)
    return d


def check(pin):
    G.check(GUARD)
    old=(ROOT.parent/'dialogue_cell/DECISIONS.json').read_bytes()
    need(sha256(old).hexdigest()==OLD)
    lock=save('LOCK',pin is None,guard=GUARD,previous=OLD,
              primary='edited',logged='guard',
              sha256={f:sha256((ROOT/f).read_bytes()).hexdigest() for f in FILES})
    need(pin is None or pin==lock)
    return json.loads(old)['panels']


def run(folder,pin,collect,synthetic):
    expected=check(pin)
    save('TEST',collect,lock=pin,**test.run())
    save('SIMULATION',collect,lock=pin,**simulate.run())
    if synthetic:
        return
    raw={}
    output={}
    table={}
    capture=D.L.collect
    def annotate(rows):
        score.reference(rows,table)
        return capture(rows)
    D.L.collect=annotate
    try:
        for k,samples,targets in D.fetch(folder):
            if not k.startswith(('switch_','response_','later_')):
                continue
            need(len(samples)==len(targets)==expected[k]['n'])
            h=sha256()
            group=[]
            truth=[]
            for (history,text),(_,f,_,_) in zip(samples,targets,strict=True):
                answer=replay.run(history,text)
                h.update(encoded(answer))
                group.append(answer)
                ref=table[id(f)]
                need(ref[1]==len(history))
                truth.append(ref)
            output[k]=dict(n=len(group),digest=h.hexdigest())
            raw[k]=(truth,group)
            print('projected',k,len(group),flush=True)
    finally:
        D.L.collect=capture
    need(len(output)==9)
    check(pin)
    saved=save('DECISIONS',collect,lock=pin,panels=output)
    results={k:score.evaluate(*items) for k,items in raw.items()}
    groups={}
    for k in ('response','later','switch'):
        pool=[(g,v) for name,(gs,vs) in raw.items() if name.startswith(k+'_')
              for g,v in zip(gs,vs,strict=True)]
        for i in (1,4,-1):
            subset=[(a,b) for a,b in pool if (a[0]==i if i>=0 else a[0] not in (1,4))]
            if subset:
                gs,vs=zip(*subset,strict=True)
                groups[k+'_'+str(i)]=score.evaluate(gs,vs)
    check(pin)
    save('RESULTS',collect,lock=pin,decisions=saved,panels=results,groups=groups)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    p.add_argument('--synthetic-only',action='store_true')
    a=p.parse_args()
    run(a.data,a.lock,a.collect,a.synthetic_only)
