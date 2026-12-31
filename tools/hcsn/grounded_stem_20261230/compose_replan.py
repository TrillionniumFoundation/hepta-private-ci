"""Recover a changed transition from repeated synthetic traces, use it, then undo one F32."""
from pathlib import Path
from hashlib import sha256
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compose_physical import r,f,h,carve,domain,digest,patch,read,install,need,SOURCE,COLS,ROWS
import compose_cell as c

def world(state,word,closed):
    # Test apparatus only. No access to the operation weights or the edited model.
    out=[]
    for t in word:
        bag,pos=divmod(state,8)
        y,x=divmod(pos,4)
        if t==0 and not (closed and bag and y==0 and x==1):
            x=min(x+1,3)
        if t==1:y=1
        if t==2:x=max(x-1,0)
        if t==3:y=0
        if t==4 and pos==0:bag=1
        if t==5 and pos==3:bag=0
        if t==6:x=y=bag=0
        state=8*bag+4*y+x
        out.append(state)
    return out
def valid(start,word,states):
    return bool(word and len(word)==len(states) and word[-1]==5
                and ([start]+states)[-2:]==[11,3])
def agreement(weights,origin,word,copies):
    if type(copies) is not list or len(copies)!=3:return None
    proposals=[c.infer(weights,origin,word,trace) for trace in copies]
    for trace,p in zip(copies,proposals,strict=True):
        if p and copies.count(trace)>=2:return p
    return None
def realized(words,command,compose,closed):
    states=c.prefix(words,command,compose)
    for i in range(16):
        need([s[i] for s in states]==world(i,command,closed),'trajectory')
    return states
def experiment(path):
    parent,act=r.bind(path)
    kernel,box=carve(parent)
    need(box['old']< -25.9 and box['hot']>11.9 and box['cold']< -25.9 and
         box['low']> -87 and box['ratio']<.1 and box['minimum']>.00035,'layout')
    spec=c.load_weights()
    need(ROWS.tolist()==spec['rows'] and COLS[0]==spec['firstColumn'],'addresses')
    initial,e=install(kernel,spec['weights'])
    w,_=read(initial)
    del spec
    first=c.synthesize(w,16)
    word=first[0]
    need(word==[4,0,0,0,5],'shortest')
    compose,log=c.compile_ops()
    prior=realized(w,word,compose,False)
    need(valid(0,word,[p[0] for p in prior]),'prior plan')
    traces=[world(0,word,True) for _ in range(3)]
    need(not valid(0,word,traces[0]),'change absent')
    change=agreement(w,0,word,traces)
    need(change is not None,'not identifiable')
    bad=wrong=corrected=noop=0
    for j,value in enumerate(traces[0]):
        for v in range(16):
            if v==value:continue
            corrupt=traces[0].copy()
            corrupt[j]=v
            q=c.infer(w,0,word,corrupt)
            bad+=int(q is not None and q!=change)
            wrong+=int(q!=change)
            for index in range(3):
                mixed=traces.copy()
                mixed[index]=corrupt
                need(agreement(w,0,word,mixed)==change,'single fault')
                corrected+=1
            old=world(0,word,False)
            need(agreement(w,0,word,[old,old,corrupt]) is None,'no fault')
            noop+=1
    need(bad==2 and corrected==225,'corruption benchmark')
    reject=0
    for t in [traces[:1],traces[:2],[traces[0],traces[1][:-1],[]]]:
        need(agreement(w,0,word,t) is None,'missing observations')
        reject+=1
    a,i,x,y=[change[k] for k in ('action','state','from','to')]
    branch=patch(initial,a,i,x,y)
    try:
        patch(branch,a,i,x,y)
    except (ValueError,RuntimeError):
        reject+=1
    else:
        raise AssertionError('double write')
    revised,err=read(branch)
    failed=realized(revised,word,compose,True)
    need([s[0] for s in failed]==traces[0],'replay')
    options=c.synthesize(revised,16)
    need(c.synthesize(revised,6)[0] is None and len(options[0])==7,'budget')
    previous_misses=0
    behavior=sha256()
    for start,(old,plan) in enumerate(zip(first,options,strict=True)):
        need(valid(start,old,world(start,old,False)),'old')
        previous_misses+=int(not valid(start,old,world(start,old,True)))
        full=realized(revised,plan,compose,True)
        out=[row[start] for row in full]
        need(valid(start,plan,out),'delivery')
        need(c.synthesize(revised,len(plan)-1)[start] is None,'minimal')
        behavior.update(bytes([start,len(plan),*plan,*out]))
    need(previous_misses==10,'changed mission')
    inv=patch(branch,a,i,y,x)
    need(inv.digest()==initial.digest() and read(inv)[0]==w,'undo')
    groups=domain(parent)
    old=digest(parent,groups)
    need(all(digest(m,groups)==old and m.actions()==act for m in (initial,branch)),'protected')
    need(parent.digest()==r.PIN and branch.digest()!=initial.digest(),'identity')
    SOURCE.check()
    return dict(source=r.PIN,installed=initial.digest(),edited=branch.digest(),reversed=inv.digest(),
        protection=old,requests=sum(map(len,groups)),max_error=max(e,err),changed_parameters=1,
        vote=change,corruptions=75,wrong_edits=bad,inconclusive_or_wrong=wrong,single_fault_votes=corrected,
        no_change=noop,refused=reject,cases=16,prior_invalid=previous_misses,success=16,
        original=word,observed=traces[0],revised=options[0],budget_six='refused',log=log,
        plans=behavior.hexdigest(),device_operations=0)
if __name__=='__main__':
    print(json.dumps(experiment(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
