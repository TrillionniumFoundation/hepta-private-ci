"""Commit predictions for every old training prefix before evaluating any new outcome."""
from hashlib import sha256
from pathlib import Path
import sys,json,argparse
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_state import source as S,provenance as P,model as M,state_score as A,test as T
from context_transfer.model import need
from context_transfer.run import encoded

FILES=('source.py','provenance.py','normalize.py','read.py','model.py','state_score.py',
       'test.py','run.py','WEIGHTS.json','PROTOCOL_ZH.md')
PROFILE='85bbde1aceb98f5456e851dcc9e122ff5a222f326c74ad9d6edcee1dc80efc6d'


def verify(pin):
    S.R.check(S.LOCK)
    need(sha256((ROOT/'PROFILE.json').read_bytes()).hexdigest()==PROFILE)
    d=S.save('LOCK',dict(profile=PROFILE,primary='edited',previous=S.OLD,prior_lock=S.LOCK,
                          sha256={fn:sha256((ROOT/fn).read_bytes()).hexdigest() for fn in FILES}),pin is None)
    need(pin is None or pin==d)
    return d


def replay(panels,base,pin,collect):
    verify(pin)
    S.save('TEST',dict(lock=pin,**T.run()),collect)
    S.save('PROVENANCE',dict(lock=pin,**P.trace(panels)),collect)
    decisions={}
    stored={}
    for key,(inputs,labels) in panels.items():
        h=sha256()
        rows=[]
        for j,((hist,x),old) in enumerate(zip(inputs,base[key],strict=True)):
            answer=M.run(hist,x,old)
            if j%191==0 or key!='switch_train':
                fresh=M.propose(hist,x)
                need(fresh['authority']=='DENY_ALL' and fresh['executed'] is False)
                need(answer['edited']==(fresh['task']==4,fresh['fields']))
            h.update(encoded(answer))
            rows.append(answer)
        decisions[key]=dict(n=len(rows),digest=h.hexdigest())
        stored[key]=(inputs,labels,rows)
        print('sealed',key,len(rows),flush=True)
    verify(pin)
    digest=S.save('DECISIONS',dict(lock=pin,panels=decisions),collect)
    out={k:A.compute(*v) for k,v in stored.items()}
    merged=tuple(sum((list(v[i]) for v in stored.values()),[]) for i in range(3))
    out['all']=A.compute(*merged)
    verify(pin)
    S.save('RESULTS',dict(lock=pin,decisions=digest,panels=out),collect)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    a=p.parse_args()
    verify(a.lock)
    panels,want=S.get(a.data)
    S.profile(panels,a.collect)
    replay(panels,S.old(panels,want),a.lock,a.collect)
