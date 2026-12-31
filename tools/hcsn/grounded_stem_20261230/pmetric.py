"""A label-limited fit and a no-new-releases veto. No old fold-0 reference here."""
import json,sys
from types import ModuleType
from pathlib import Path
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pacoustic_data as d
import pacoustic_field as f
from pacoustic_data import need
import numpy as np

PINS={"mergeable_readout.py":"f5c411891252fefcfd92bcfc1de9ace67123e0fb2e8ce8ad68ade0730091c7d9","margin_readout.py":"42e9b47fcaca7b434ad9b788d0efa79c580b7608a1f79763c693d27738e59cf2","metric_margin_readout.py":"f5163b02e8f935fdcca85b3753f8ad450b12c3a1b559b1be52017477ad3a9510"}
CACHE='77c601675daa89028e6b3321acd250402dc029595b6f7769715fad110588c28e'
TRIAL='0e9ea764f46a2ade13bcadf10d09d4e8c787d84b3e3f898548957a798591170b'
Q=f.Q

def bind(pf):
    pkg='acoustic_pf'
    need(pkg not in sys.modules,'preload')
    mod=ModuleType(pkg)
    mod.__path__=[]
    sys.modules[pkg]=mod
    for file in ['mergeable_readout.py','margin_readout.py','metric_margin_readout.py']:
        path=pf/file
        raw=path.read_bytes()
        need(d.sha(raw)==PINS[file],'PF bytes')
        name=pkg+'.'+file[:-3]
        t=ModuleType(name)
        t.__package__=pkg
        t.__file__=str(path)
        sys.modules[name]=t
        exec(compile(raw,str(path),'exec'),t.__dict__)
    return sys.modules[pkg+'.margin_readout'],sys.modules[pkg+'.metric_margin_readout']

def target_set(F,w,repair,labels,proposal):
    start=F@w[0]
    pos=[i for i in repair if labels[i] and 2*start[i]>=f.M]
    neg=[i for i in repair if not labels[i] and start[i]>0]
    jobs,anchors,seen=[],set(),set()
    for i in sorted(neg,key=lambda j:(-start[j],j)):
        if proposal[i] in seen:
            continue
        jobs.append(i)
        seen.add(proposal[i])
        anchors.add(min(pos,key=lambda j:(np.linalg.norm(F[j]-F[i]),j)))
        if len(seen)==4:
            break
    need(len(seen)==len(anchors)==4,'target count')
    return jobs,sorted(anchors)

def edit(mm,mr,F,X,coord,base,train,jobs,anchors):
    # The parent is exactly a materialized two-row antisymmetric Q12 matrix.
    H=F[train]/np.sqrt(len(train))
    summary=mm.feature_only_summary(H,train.tolist(),coord)
    gram=H.T@H+f.LAMBDA*np.eye(32)
    w=base
    budget=1.
    log=[]
    done=[]
    for i in jobs:
        v=F[i]
        l,r,z=mm.minimum_metric_margin_patch(summary,coord,w,v,1,f.M,f.LAMBDA)
        after=mr.apply_margin_patch(w,l,r,expected_field_sha256=z['base_field_sha256'])
        direction=np.linalg.solve(gram,v)
        direct=w+np.outer([-1.,1.],direction)*max(0.,f.M/2+w[0]@v)/(v@direction)
        err=float(abs(after-direct).max())
        need(err<1e-10,'metric solve')
        q=f.quant(after)
        stored=np.stack((q,-q))/Q
        price=max(z['requested_update_frobenius_norm'],z['materialized_update_frobenius_norm'],
                  float(np.linalg.norm(stored-w)))
        if price>budget:
            why='budget'
        elif any(2*int(X[j]@q)>-Q*Q//16 for j in done+[i]):
            why='weak'
        elif any(int(X[j]@q)<1 for j in anchors):
            why='anchor'
        else:
            why='write' if price else 'noop'
            w=stored
            budget-=price
            done.append(i)
        log.append(dict(status=why,error=err,price=price,
                        energy=z['materialized_metric_energy'],remaining=budget))
    q=f.quant(w)
    before=f.quant(base)
    need(np.all(X[anchors]@q>0) and np.linalg.norm(w-base)<=1.,'budget or anchor')
    return q,dict(log=log,unresolved=int(np.sum(X[jobs]@q>=0)),
                  retention=float(np.linalg.norm(H@(w-base).T)),
                  q12_l1=int(abs(q-before).sum()),remaining=budget)

def calibrate(s,orig,eligible,repair,labels,proposal,anchors):
    cuts=[]
    report=[]
    for p in range(10):
        idx=[i for i in repair if labels[i] and proposal[i]==p and orig[i]>=1]
        need(idx,'missing proposal')
        k=(3*len(idx)+3)//4
        # Integer order statistic with complete ties, never decline a designated anchor.
        t=sorted((int(s[i]) for i in idx if eligible[i]),reverse=True)
        if len(t)<k or t[k-1]<1:
            return None,dict(failure=p)
        cap=[int(s[i]) for i in anchors if proposal[i]==p]
        c=min([t[k-1]]+cap)
        need(c>=1,'anchor class')
        cuts.append(c)
        report.append([len(idx),k,sum(z>=c for z in t)])
    return cuts,dict(per_class=report)

def fit(pf0,pf,rows,path,trial):
    b,y=d.split(path,rows,stage='fit')
    Z,X=f.design(rows)
    F=X/Q
    p=np.array([r['old'][0] for r in rows])
    usable=(p>=0)&(Z[:,0]==Q)
    b=np.array(b)
    train=np.flatnonzero(usable&(b>=2))
    repair=np.flatnonzero(usable&(b==1))
    need((len(train),len(repair))==(5654,2549),'training split')
    lab=np.array([i in y and y[i]==p[i] for i in range(len(rows))])
    initial,_=f.recover(f.bind(pf0),Z,lab,train,trial['coordinate']+'/base',{'initial':[]})
    w=initial['initial']
    orig=f.quant(w)
    need(orig.tolist()==trial['arms']['initial'][0],'rebuild')
    jobs,anchors=target_set(F,w,repair,lab,p)
    coord=d.sha(d.encode([PINS,trial['coordinate'],orig.tolist(),train.tolist()]))
    mr,mm=bind(pf)
    q,log=edit(mm,mr,F,X,coord,np.stack((orig,-orig))/Q,train,jobs,anchors)
    raw=X@orig
    update=X@q
    good=raw>=1
    bare,naive=calibrate(raw,raw,good,repair,lab,p,anchors)
    cuts,info=calibrate(update,raw,good,repair,lab,p,anchors)
    need(bare is not None,'fallback')
    fallback=cuts is None
    if fallback:
        cuts=bare
    # The original acceptance decision gates every class-conditional threshold.
    new=orig if fallback else q
    models=dict(metric=[q.tolist(),[1]*10],guard=[new.tolist(),cuts],calibration=[orig.tolist(),bare])
    for name,weights in models.items():
        a,t=weights
        ok=(X@a>=np.asarray(t)[np.maximum(0,p)])&good
        info[name+'_anchors']=int(ok[anchors].sum())
        info[name+'_fixed']=int((~ok[jobs]).sum())
    need(info['guard_anchors']==4,'anchor loss')
    return dict(models=models,metric=log,control=naive,chosen=info,fallback=fallback,
        coord=coord,pins=PINS,head='guard',train=len(train),repair=len(repair),
        initial=trial['arms']['initial'][0]),b

def run(vm,pf0,pf,path,cache,pin,old,receipt,out):
    need(d.file_sha(pin)==CACHE and d.file_sha(receipt)==TRIAL,'seals')
    panels=d.load(cache,pin)
    trial=d.checked(old/'model.json',json.loads(receipt.read_bytes())['model'])
    model,b=fit(pf0,pf,panels['valid'],path,trial)
    source=d.SourceSet(vm)
    source.bind()
    from hia_action import choose_receipt
    stream=sha256()
    count=steps=0
    program=None
    evidence={}
    for key,records in panels.items():
        rows=[r for i,r in enumerate(records) if key!='valid' or b[i]==0]
        X=f.design(rows)[1]
        result=[]
        for row,x in zip(rows,X,strict=True):
            p=row['old'][0]
            state={}
            for head,(weights,cuts) in model['models'].items():
                t=cuts[max(0,p)]
                if head=='guard':
                    bits=[]
                    for w,c in ((model['initial'],1),(weights,t)):
                        r=choose_receipt([x.tolist(),(-x).tolist()],w,c,1)
                        a=int(x@w)
                        expected=0 if a>=c else 1 if a<=-c else -1
                        need(r['status']=='returned' and r['word_bits']==64 and
                             r['values']==[expected,a,-a] and program in (None,r['program_sha256']),'gate')
                        count+=1
                        steps+=r['steps']
                        program=r['program_sha256']
                        stream.update(bytes.fromhex(r['input_sha256']))
                        bits.append(r['values'][0]==0)
                    state['guard']=p if all(bits) else -1
                else:
                    state[head]=p if x@weights>=t else -1
            base=int(x@model['initial'])>=1
            state['intersection']=state['metric'] if base else -1
            need(base or max(state[k] for k in ['guard','intersection','calibration'])<0,'expansion')
            result.append([row['id'],row['pcm'],state])
        evidence[key]=result
    need(count==4090,'panel')
    out.mkdir(mode=0o700,exist_ok=False)
    return dict(model=d.save(out/'field.json',model),predictions=d.save(out/'out.json',evidence),
                vm=dict(program=program,calls=count,steps=steps,inputs=stream.hexdigest(),
                        loaded=len(source.check())),trial=TRIAL,cache=CACHE,
                fit=d.file_sha(Path(__file__)))

if __name__=='__main__':
    print(d.encode(run(*map(Path,sys.argv[1:]))).decode(),end='')
