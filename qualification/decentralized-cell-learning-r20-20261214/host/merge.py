"""A read-only projection of finalized demonstrations in four local R15 sources."""
from contextlib import closing
from itertools import combinations
from collections import Counter
from pathlib import Path
import json,sqlite3,hashlib,tempfile
import numpy as np
from world import ACTIONS,observe
from lower import export,compiler,exhaustive
from repair import features
from run import reference

def support(bus,who):
    s,u,g=who
    if who not in bus.live:raise PermissionError('inactive')
    with closing(sqlite3.connect((bus.root/f'home{s}.db').as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('BEGIN')
        assert db.execute('SELECT g,user_ok,provider_ok,retired FROM rights WHERE u=?',(u,)).fetchone()==(g,1,1,0)
        rows={}
        for e,b,a,ep,r,n in db.execute('SELECT e,b,a,episode,success,turns FROM events WHERE u=? AND g=? ORDER BY e',(u,g)):
            rows.setdefault(e//64,[]).append((e,b,a,ep,r,n))
    xx=[];yy=[]
    for k,z in rows.items():
        first=z[0]
        assert first[3:]==(k,1,len(z)) and first[1]<(1<<21)
        assert all(row[0]==64*k+i for i,row in enumerate(z))
        assert z[-1][2]==15 and all(r[3:]==(None,None,None) for r in z[1:])
        steps=[r[2] for r in z[:-1]]
        assert all(1<=j<=14 for j in steps) and steps==sorted(set(steps))
        xx.append([(first[1]>>j)&1 for j in range(21)])
        yy.append([int(a in steps) for a in range(1,15)])
    x=np.asarray(xx,dtype=bool).reshape(-1,21)
    y=np.asarray(yy,dtype=bool).reshape(-1,14)
    literals=[(j,b) for j in range(21) for b in (0,1)]
    hypotheses=[('const',0),('const',1)]
    vals=[np.zeros(len(x),bool),np.ones(len(x),bool)]
    for j,b in literals:
        hypotheses.append(('one',(j,b)))
        vals.append(x[:,j]==b)
    for a,b in combinations(literals,2):
        if a[0]==b[0]:continue
        left,right=x[:,a[0]]==a[1],x[:,b[0]]==b[1]
        hypotheses.extend([('and',a,b),('or',a,b)])
        vals.extend([left&right,left|right])
    ok=(np.stack(vals)[:,:,None]==y[None,:,:]).all(1)
    return len(rows),hypotheses,np.packbits(ok,bitorder='little')

def obtain(bus,users,names):
    with bus.lock:
        if not users or len(set(users))!=len(users):raise ValueError('unique sources required')
        if bus.unsettled:raise RuntimeError('incomplete feedback')
        all_rows=[support(bus,who) for who in users]
        if not any(z[0] for z in all_rows):raise ValueError('no demonstrations')
        catalog=all_rows[0][1]
        assert all(z[1]==catalog for z in all_rows)
        packed=np.bitwise_and.reduce([z[2] for z in all_rows])
        ok=np.unpackbits(packed,bitorder='little')[:len(catalog)*14].reshape(-1,14)
        assert ok.any(0).all()
        rules=[catalog[j] for j in ok.argmax(0)]
        model=dict(features=names,actions=ACTIONS,models={'clean':{'rules':rules}})
        details=dict(per_source=[z[0] for z in all_rows],entries=len(catalog),
                     payload=sum(z[2].nbytes for z in all_rows),remaining=ok.sum(0).tolist())
        return model,details

async def evaluate(bus,users,s,client,repo,reset):
    sample=s.groups['train'][0]
    names=list(features(s.goal(sample),observe(s.reset(sample))))
    model,info=obtain(bus,users,names)
    profile,source=export(model)
    info['program']=hashlib.sha256(source).hexdigest()
    # Compare to the old fit only after constructing and compiling from the database.
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)
        fn,info['machine']=compiler(repo,tmp)(tmp/'frozen.so',source)
        info['check']=exhaustive(fn,profile)
        assert info['check']['differences']==0
        ref=json.loads((Path(__file__).resolve().parent.parent/'telecom/evidence/policy.json').read_bytes())
        assert source==export(ref)[1]
        for mode in ('initial_set','staged_set'):
            stats=Counter()
            for key in s.groups['test']:
                goal=s.goal(key)
                w=reset(key)
                actions=[]
                def query():
                    obs=features(goal,observe(w))
                    stats['reads']+=13
                    return fn(sum(int(v)<<i for i,v in enumerate(obs.values())))
                async def write(action):
                    assert action not in actions
                    if not all(bus.allowed(who) for who in users):raise PermissionError('withdrawn')
                    assert not (await client.call_tool(action,{})).isError
                    actions.append(action)
                mask=query()
                if mode=='staged_set' and mask>>1&1:
                    await write(ACTIONS[1])
                    mask=query()
                choices=[a for i,a in enumerate(ACTIONS) if mask>>i&1]
                if len(actions)+len(choices)<=12:
                    for a in choices:await write(a)
                win=s.score(w,key)
                extra=len(set(actions)-set(reference(s,key)))
                stats.update(n=1,success=int(win),clean=int(win and not extra),writes=len(actions),extra=extra)
            info[mode]=stats
        before=bus.retire(users[0],'user')
        assert before[-1]
        try:obtain(bus,users,names)
        except PermissionError:pass
        else:raise AssertionError('stale synthesis')
        try:await write(next(a for a in ACTIONS if a not in actions))
        except PermissionError:pass
        else:raise AssertionError('stale execution')
        _,details=obtain(bus,users[1:],names)
        info['retained_after_withdrawal']=sum(details['per_source'])
    return info
