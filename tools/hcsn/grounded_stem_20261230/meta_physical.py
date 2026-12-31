"""Full physical two-level direct rewrites. Run in an isolated process via python3 -IB."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2])]
from meta_source import SourceSet,need
SOURCE=SourceSet(HERE.parents[2])
VM=SOURCE.bind()
from hashlib import sha256
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_child as h
from meta_vm import compile_vm,controls,pack
from joint_select import assemble
from joint_physical import readcounts
from dogo_physical import installable
from dogo_native import exercise
from late_optic import bits
from joint_fields import encode,unpack77
from math import trunc

def nested(a):
    v=np.array(readcounts(a)).reshape(4,8,3).transpose(1,0,2).reshape(32,3)
    res=v[:,::-1].cumsum(1)[:,::-1].copy()
    need(np.array_equal(installable(res)[1],a),'decode')
    return res

def read_policy(a):
    need(a.shape==(32,2) and np.all((a>=0)&(a<=6)),'digits')
    return (a@[1,7]-24).reshape(8,4).tolist()

def bydomain(data):
    return {k:slice(i*32,(i+1)*32) for i,k in enumerate(sorted(data))}

def parents(root,field):
    parent,slices,old=assemble(root,field)
    ref=parent.actions()
    fp=parent.digest()
    _,_,prior=h.read(parent)
    del parent
    policy=bydomain(slices)
    layout=np.c_[np.zeros((1017,2),np.int64),old]
    layout[:160,:2]=3
    cell=h.m.Bank(root,h.SCALE,layout)
    need(cell.out.indices(1024)==(0,1017,1),'full field')
    got,err,x=h.read(cell)
    need(np.array_equal(got,layout) and bits(x[:,2:],prior[:,2:])==0,'original fields')
    need(cell.actions()==ref,'ACT')
    return cell,slices,policy,got,x,dict(old=fp,mother=cell.digest(),act=ref,error=err)

def proposal(call,a,b,digits,votes=None):
    # Votes are not present in the pre-evaluation pass.
    new=np.empty_like(a)
    nxt=np.empty_like(digits)
    action=[]
    for c in range(8):
        t=slice(4*c,4*c+4)
        x=digits[t].ravel().tolist()
        v=([3]*4 if votes is None else [k+3 for k in votes[c]])
        for j in range(4):
            i=4*c+j
            r=call(x+v+a[i].tolist()+b[i].tolist())
            if j==0:
                action.append(r[0])
                nxt[t]=np.array(r[1:9]).reshape(4,2)
            else:
                need(r[0]==action[-1] and r[1:9]==nxt[t].ravel().tolist(),'nonlocal')
            new[i]=r[9:12]
    return action,installable(new)[1],nxt

def votes(arms,v):
    Q=1<<32
    results=[]
    for c in range(8):
        J=range(c*4,c*4+4)
        costs=[]
        for q in arms:
            hcost=[]
            for u in (0,1):
                a=0
                for i in J:
                    n,x=v[i][0],v[i][1+u]
                    b=q[i][u]
                    need(0<b<Q,'mass')
                    a+=n*b*b+x*Q*(Q-2*b)
                hcost.append(a)
            costs.append(hcost)
        win=lambda x,y:int(x[0]<y[0] and x[1]<y[1])
        results.append([sum(win(a,b)-win(b,a) for b in costs) for a in costs]
                       if sum(v[i][0] for i in J)>=16 else [0]*4)
    return results

def digest(a):
    return sha256(a.astype('<i8').tobytes()).hexdigest()

def branch(cell,target,start,act,ref,revoke=True):
    # Clone, apply only the specified delta, cold-read every address and then undo.
    child=h.fork(cell)
    mask=target!=start
    child.writable[mask]=target[mask]
    new=child.digest()
    got,err,x=h.read(child)
    need(np.array_equal(got,target) and act==child.actions(),'readback')
    drift=bits(x[:,2:29],ref[:,2:29])+bits(x[:,34:],ref[:,34:])
    need(drift==0,'other outputs')
    if revoke:
        child.writable[mask]=start[mask]
        need(child.digest()==cell.base,'trial restore')
    return got,dict(hash=new,writes=int(mask.sum()),fields=digest(got),error=err,cross=drift)

def counter(hypotheses,slices):
    payload={}
    donor=None
    for name,z in hypotheses.items():
        d=z[160:176,34:46].tolist()
        if donor is None:
            donor=d
        need(donor==d,'prior drift')
        for k,s in slices.items():
            payload[name+'_'+k]=dict(counts=readcounts(z[s,29:34]))
    mv=exercise(SOURCE.root,dict(donor=donor,siblings=payload))
    need(mv['stats']['successes']==96+32*len(payload) and mv['stats']['rejections']==11,'native')
    return mv

def event_checks(got):
    # A proposal is a pure value. No host call or authority is granted.
    tests=[]
    for i in [0,1,60,719,720,1375,1439]:
        tests+=[('draft',i),('yes',None),('ask',None),('yes',i),('yes',None),
                ('draft',i),('ask',i),('yes',(i+1)%1440),('cancel',None),('yes',None)]
    state=0
    observed=[]
    for name,v in tests:
        z=h.draft_step(got[:,77:1017],state,name,v)
        need(z==h.d.vm_step(state,name,v),'draft')
        observed.append(z)
        state=z[0]
    need([x for _,x in observed if x is not None]==[0,1,60,719,720,1375,1439],'one use')
    return dict(events=len(observed),proposals=7,receipt=sha256(json.dumps(observed).encode()).hexdigest())

def run(root,field):
    call,log=compile_vm(VM)
    controls(call)
    ctl=dict(log)
    bank,slices,policy,got,ref,summary=parents(root,field)
    fixed=summary['act']
    need(event_checks(got)['proposals']==7,'draft')
    data=h.frozen('progress_select_counts.json')
    first=h.frozen('progress_first.json')
    feeds=h.frozen('dogo_scores.json')['domains']
    oracle=h.frozen('meta_choice_dev.json')
    prefix={k:feeds[k]['by'] for k in slices}
    outcomes={k:[v['actual'] for v in first[k]['outcomes']]+[v['full'] for v in data[k]['windows']] for k in slices}
    # Reserve three lanes for the predeclared Japanese ablations.
    jp=h.frozen('meta_ja_counts.json')['modes']
    target=got.copy()
    for i,k in enumerate(sorted(jp)):
        lane='jp'+k
        sl=slice(656+96*i,752+96*i)
        pol=slice(160+32*i,192+32*i)
        slices[lane]=sl
        policy[lane]=pol
        target[sl,29:34]=installable(jp[k][0]['full'])[1]
        target[pol,:2]=3
        prefix[lane]=jp[k][1]['full']
        outcomes[lane]=[j['full'] for j in jp[k][2:5]]
    cell=h.fork(bank)
    cell.writable[:]=target
    cell.base=cell.digest()
    got,e,lat=h.read(cell)
    need(np.array_equal(got,target) and cell.actions()==fixed,'extended parent')
    need(bits(lat[:,2:29],ref[:,2:29])+bits(lat[:,34:],ref[:,34:])==0,'parent drift')
    summary.update(extended=cell.base,boot_error=e,inputs=digest(got),controls=ctl,
        lanes={k:[s.start,policy[k].start] for k,s in slices.items()},events=event_checks(got),
        production_actions=0,rounds=[],numpy=np.__version__)
    rows=['carry','hold','half','reset']
    names=rows+['meta']
    for t in range(6):
        h.need(cell.digest()==cell.base,'entry')
        start=cell.base
        active={k:s for k,s in slices.items() if k in data or t<4}
        plans={s:got.copy() for s in names}
        chosen={}
        # No current outcomes in the proposal interface.
        for k,s in active.items():
            old=nested(got[s,29:34])
            f=np.array(prefix[k],np.int64)
            pol=got[policy[k],:2]
            chosen[k],plans['meta'][s,29:34],_=proposal(call,old,f,pol)
            for name,values in zip(rows,[old+f,old,old//2+f,f],strict=True):
                plans[name][s,29:34]=installable(values)[1]
        # Hold requires no rewrite and reuses the current measured checkpoint.
        need(np.array_equal(got,plans['hold']),'hold')
        measured={'hold':got}
        trials={'hold':dict(hash=start,writes=0,fields=digest(got),reuse=True)}
        for name in ['carry','half','reset','meta']:
            measured[name],trials[name]=branch(cell,plans[name],got,fixed,ref)
        out=counter(measured,active)
        q=out['q32']
        proposed=measured['meta'].copy()
        details={}
        for k,s in active.items():
            pol=got[policy[k],:2]
            prior=read_policy(pol)
            evals=[q[n+'_'+k] for n in rows]
            actual=q['meta_'+k]
            need(all(actual[i]==evals[chosen[k][i//4]][i] for i in range(32)),'action')
            z=dict(choice=chosen[k],q=actual,prior=prior,
                   edits=int((got[s,29:34]!=proposed[s,29:34]).sum()))
            if t<len(outcomes[k]):
                valid=outcomes[k][t]
                v=votes(evals,valid)
                a,b,w=proposal(call,nested(got[s,29:34]),np.array(prefix[k],np.int64),pol,v)
                need(a==chosen[k] and np.array_equal(b,proposed[s,29:34]),'hindsight')
                proposed[policy[k],:2]=w
                z.update(votes=v,after=read_policy(w),policy_edits=int((w!=pol).sum()))
                prefix[k]=valid
                if k not in data and t==2:
                    prefix[k]=(np.array(valid)+jp[k[2:]][5]['full']).tolist()
                if k in data:
                    ext=oracle[k]['rounds'][t]
                    for u,l in [('choice','action'),('q','q'),('prior','prior'),('after','after'),
                              ('edits','mainWrites'),('policy_edits','metaWrites'),('votes','votes')]:
                        need(z[u]==ext[l],k+':'+l)
            details[k]=z
        delta=proposed!=got
        child=h.fork(cell)
        child.writable[delta]=proposed[delta]
        final=child.digest()
        child.writable[delta]=got[delta]
        need(child.digest()==start and cell.digest()==start,'undo')
        child.writable[delta]=proposed[delta]
        need(child.digest()==final and bank.digest()==summary['mother'],'redo')
        child.base=final
        now,err,x=h.read(child)
        need(np.array_equal(now,proposed) and child.actions()==fixed,'closed')
        drift=bits(x[:,2:29],ref[:,2:29])+bits(x[:,34:],ref[:,34:])
        need(drift==0 and summary['events']==event_checks(now),'functions')
        summary['rounds'].append(dict(start=start,trials=trials,final=final,fields=digest(now),drift=drift,
            writes=int(delta.sum()),results=details,error=err,graph=out['graph'],stats=out['stats']))
        got,cell=now,child
        print('closed',t+1,final,file=sys.stderr,flush=True)
    summary.update(policy=log,loaded=SOURCE.check())
    return summary

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
