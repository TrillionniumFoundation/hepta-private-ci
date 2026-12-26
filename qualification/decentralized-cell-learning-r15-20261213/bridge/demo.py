"""The CLI is driven via stdin. Predict each new account before submitting any of its events."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'adapter'))
from demo import load,R14

names=['wait']+['action_'+str(i) for i in range(1,27)]

def flag(b):
    return format(b,'061b')[::-1]

class Hook:
    def __init__(self,root,create=True):
        self.p=subprocess.Popen([sys.executable,'-B',str(HERE/'sidecar.py'),str(root)]+(['--create'] if create else []),
                                stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    def submit(self,s,u,op,ok=True,g=0,**kwargs):
        record=dict(op=op,source=s,user=u,generation=g,**kwargs)
        self.p.stdin.write(json.dumps(record)+'\n')
        self.p.stdin.flush()
        result=json.loads(self.p.stdout.readline())
        assert result['ok']==ok,(s,op,ok)
        return result['result']
    def close(self):
        self.p.stdin.close()
        self.p.stdout.close()
        assert self.p.wait(timeout=20)==0

def main(root):
    (root/'schema.json').write_text(json.dumps(dict(actions=names,flags=[f'bit_{j}' for j in range(61)])))
    owner,bits,y,events,outcomes=load()
    ref=json.loads((R14/'shadow/result.json').read_bytes())
    order=sorted(set(owner),key=lambda u:hashlib.sha256(f'r15-live/{u}'.encode()).digest())
    a=Hook(root)
    acc=[]
    seen=0
    for j,u in enumerate(order):
        if j==43:
            a.close()
            a=Hook(root,False)
        idx=[k for k,v in enumerate(owner) if v==u]
        pred=dict(reader=j%2,request=j,flags=[flag(bits[i]) for i in idx])
        assert len(idx)<=1024
        for s in range(4):
            assert a.submit(s,u,'grant',role='user')
            if u==order[0]:
                a.submit(s,u,'predict',False,**pred)
            assert a.submit(s,u,'grant',role='provider')
        if j:
            before=a.submit(0,u,'predict',**pred)
            assert before['count']==seen
            guess=[names.index(w) for w in before['actions']]
            acc.append([len(idx),sum(i==y[k] for k,i in zip(idx,guess)),sum(y[k]==0 for k in idx)])
            if j==1:
                a.submit(0,u,'predict',False,**pred)
        for s in range(4):
            ev=[dict(id=i,flags=flag(b),action=names[c],episode=l) for x,g,i,b,c,l in events[s] if x==u]
            if not ev:
                continue
            fb=[dict(anchor=i,success=r,turns=t) for x,g,i,r,t in outcomes[s] if x==u]
            if j==0:
                a.submit(s,u,'observe',False,events=ev,raw='not-accepted')
                a.submit(s,u,'terminal',False,outcomes=fb)
            assert a.submit(s,u,'observe',events=ev)==len(ev)
            assert a.submit(s,u,'observe',events=ev)==0
            if j==0:
                a.submit(s,u,'observe',False,events=[dict(ev[0],id=100000000)])
            assert a.submit(s,u,'terminal',outcomes=fb)==len(fb)
            assert a.submit(s,u,'terminal',outcomes=fb)==0
            seen+=len(ev)
    assert seen==15607
    all_=a.submit(0,order[-1],'predict',reader=0,request=100,flags=[flag(0)])
    assert all_['model']==ref['installed'] and all_['terminals']==ref['by_source_success_turns']
    u=owner[0]
    for s in range(4):
        cut=a.submit(s,u,'retire',role='user')
        assert cut[2] and a.submit(s,u,'status')==cut
        a.submit(s,u,'grant',False,role='user')
        a.submit(s,u,'predict',False,reader=0,request=102,flags=[flag(0)])
    a.close()
    a=Hook(root,False)
    v=next(x for x in order if x!=u)
    r=a.submit(0,v,'predict',reader=1,request=101,flags=[flag(0)])
    assert r['count']==len(y)-owner.count(u)
    assert r['model']==ref['after_revoke']
    a.close()
    report=dict(held_accounts=len(acc),rolling_totals=list(map(sum,zip(*acc))),first_excluded=owner.count(order[0]),
                public_simulation=True,observed=seen,retained=r['count'],installed=all_['model'],
                withdrawn=r['model'],terminal_count=sum(x[0] for x in all_['terminals']),
                restarts=2,external_effects=False,formal_host_verified=False)
    print(json.dumps(report,sort_keys=True,indent=2))

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
