"""Post-seal verification of the serial consumer, rollback and finite-sample limits."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,struct
import experiment as X
import numpy as np
from panel import readarray
H=X.H

def reject(f,*a):
    try:f(*a)
    except (ValueError,OverflowError):return
    raise AssertionError('invalid data accepted')

def storage(models):
    m=H.load()
    bin=m.binary()
    assert not H.allow(None,m)
    assert H.parse(bin).binary()==bin
    assert m.prefix(0).binary()[16:]==models['parent'].binary()[16:]
    # An explicitly constructed version chain. No transaction or persistence assumption.
    snapshots=[m.prefix(0)]
    for row in m.patches:
        next_model=snapshots[-1].extend([row])
        assert next_model.binary()==m.prefix(len(snapshots)).binary()
        snapshots.append(next_model)
    out=m
    for k in range(len(snapshots)-1,-1,-1):
        assert out.binary()==snapshots[k].binary()
        if k:out=out.prefix(k-1)
    assert out.extend(m.patches).binary()==bin
    for blob in (b'',b'u'+bin[1:],bin[:-1],bin+b'x',bin[:272]+struct.pack('<i',3*H.Q)+bin[276:],
        bin[:-400]+bytes(400),bin[:-400]+struct.pack('<i',65*H.Q)+bytes(396)):
        reject(H.parse,blob)
    reject(m.prefix,-1)
    reject(m.prefix,len(m.patches)+1)
    reject(m.extend,[m.patches[0]])
    reject(out.extend,[m.patches[0]]*9)
    for bad in ((0,0,(1,1),(1,),(0,)),(0,0,(1,1),(1,1),(9,1)),(0,0,(1,),(1,),(1,)),
        (2048,0,(1,1),(1,),(1,)),(0,0,(1,1),(17,),(3,)),(0,0,(1,1),(32,),(1,))):
        reject(H.allow,bad,m)
    return dict(skipped_none=True,corrupt=7,version_errors=4,invalid_inputs=6,
          digests=[X.sha(v.binary()) for v in snapshots],rollback_and_restore=True)

def direct_coarse(m,obs):
    a,h,t,_,_=obs
    state=[]
    for i in range(20):
        offset=sum(2**j*((word>>i)&1) for j,word in enumerate(t))
        state.append(tuple(map(int,m.basis[offset+(2**len(t)-4)])))
    return [H.Q]+[(1 if h&(1<<k) else -1)*H.Q for k in range(15)]+[v for row in zip(*state) for v in row]
def dot(v,w):return sum(int(a)*int(b) for a,b in zip(v,w,strict=True))
def rawdelta(z):
    if abs(z)<=H.DEAD:return 0
    return (abs(z)-H.DEAD)*(1 if z>0 else -1)
def decide(z,positive):return bool(z>0 or (z==0 and positive))
def wave(s,g):
    z=[]
    for v,r in zip(s,g,strict=True):
        if z and z[-1][0]==v:z[-1][1]+=r
        else:z.append([v,r])
    return tuple(map(tuple,z))
def feed(root,tag,data,m):
    # Reconnect the public caller including missing candidates. No access to the ledger.
    paths=[root/'mq_features'/(tag+'_input.json'),root/'mq_world_blind'/(tag+'_answers.json'),
           root/'mq_world_input'/(tag+'_questions.json')]
    i=missing=0
    for address,result,question in zip(*(readarray(p) for p in paths),strict=True):
        obj=X.encode(address,result,question)
        if obj is None:
            missing+=1
            assert not H.allow(obj,m)
        else:
            assert obj==data[i]
            i+=1
    assert i==len(data)
    return dict(candidates=i,no_candidate=missing)
def prior_keys(x,y,indicator):
    votes=defaultdict(Counter)
    for key,t,success in zip(x,y,indicator,strict=True):
        if success:
            votes[key][int(t)]+=1
    return votes
def lower(x,y,guards):
    classes=defaultdict(Counter)
    for key,t in zip(x,y,strict=True):classes[key][int(t)]+=1
    floor=sum(min(c[1],c[-1]) for c in classes.values())
    result=dict(classes=len(classes),free_floor=floor)
    for name,votes in guards.items():
        impossible=sum(min(row[1],row[-1]) for row in votes.values())
        if impossible:
            result[name]=dict(conflicting_dev_classes=sum(len(row)>1 for row in votes.values()),
                              dev_min_forgetting=impossible,feasible=False)
            continue
        guard={key:next(iter(v)) for key,v in votes.items()}
        meet=miss=release=0
        full=0
        for key,c in classes.items():
            if key in guard:
                meet+=sum(c.values())
                miss+=c[1]*(guard[key]==-1)
                release+=c[-1]*(guard[key]==1)
                full+=c[-guard[key]]
            else:full+=min(c[1],c[-1])
        assert full>=floor
        result[name]=dict(feasible=True,fixed=meet,forced_wrong=release,forced_missed=miss,total_floor=full,
                          extra_vs_free=full-floor)
    return result

def read(root,tag,models,seal,guards):
    m=models['continuous']
    data=X.data(root,tag)
    assert X.sha(X.pack(data))==seal['data' if tag=='dev' else 'inputs']
    report=feed(root,tag,data,m)
    y=X.labels(root,tag,data)
    targets=('continuous','right','merged_right','states')
    stability={t:dict(feature_changed=0,score_changed=0,decision_changed=0,max_shift_Q40=0,
                       protected_score_changed=0,protected_decision_changed=0) for t in targets}
    logits=defaultdict(list)
    keys=defaultdict(list)
    edits=X.load('EDITS.json')['continuous']
    watch=[Counter() for row in m.patches]
    address_hits=inactive=preserved=pre_pass=aligned=0
    root_changes=Counter()
    for obs,t in zip(data,y,strict=True):
        t=int(t)
        a,h,tr,s,g=obs
        x=direct_coarse(m,obs)
        assert list(m.coarse(h,tr))==x
        bit=(m.signs>>a)&1
        start=(2*bit-1)*H.UNIT+(dot(m.old[a],x) if a in m.old else 0)
        y0=start*t>0
        pre_pass+=y0
        ids=[i for i,(addr,w) in enumerate(m.patches) if addr==a]
        address_hits+=bool(ids)
        on,cut=H.outputs(s,g,False),H.outputs(s,g,True)
        full=x+list(map(int,on['continuous']))
        keys['coarse'].append((a,h,tr))
        keys['raw'].append(obs)
        keys['wave'].append((a,h,tr,wave(s,g)))
        keys['q20'].append((a,np.asarray(full,dtype='<i4').tobytes()))
        cur=start
        if ids:assert m.prefix(ids[0]).score(obs)==start
        for j in ids:
            w=m.patches[j][1]
            z=dot(w,full)
            nxt=cur+rawdelta(z)
            assert m.prefix(j+1).score(obs)==nxt
            watch[j]['active']+=bool(nxt!=cur)
            if cur*t>0:
                watch[j]['saved']+=1
                watch[j]['max_abs_old_Q40']=max(watch[j]['max_abs_old_Q40'],abs(z))
                if tag=='dev':assert nxt==cur and abs(z)<=H.DEAD
            if cur*t<=0 and nxt*t>0:watch[j]['new']+=1
            cur=nxt
        inactive+=bool(ids and cur==start)
        preserved+=bool(y0 and start==cur)
        if tag=='dev' and y0:assert start==cur
        for name,model in models.items():
            v=model.score(obs)
            logits[name].append(v)
            if name=='continuous':
                assert v==cur and H.allow(obs,m)==decide(v,bit)
            if name=='parent':assert v==start
            if name in targets:
                vals=stability[name]
                altered=model.score(obs,split=True)
                vals['feature_changed']+=int(not np.array_equal(on[name],cut[name]))
                vals['score_changed']+=int(v!=altered)
                diff=decide(v,bit)!=decide(altered,bit)
                vals['decision_changed']+=int(diff)
                vals['protected_score_changed']+=int(v!=altered and y0)
                vals['protected_decision_changed']+=int(diff and y0)
                vals['max_shift_Q40']=max(vals['max_shift_Q40'],abs(altered-v))
        if start*cur<0:
            k='new_accept' if cur>0 else 'new_reject'
            root_changes[k]+=1
            root_changes[k+('_good' if t>0 else '_bad')]+=1
        # Worst-case score robustness for this row without crossing address or changing the sign bias.
        total=(sum(map(abs,map(int,m.old[a]))) if a in m.old else 0)
        total+=sum(sum(map(abs,map(int,m.patches[j][1]))) for j in ids)
        if total:
            proof=abs(cur)/(H.Q*total)
            if not aligned or proof<aligned:aligned=proof
    for name,row in logits.items():
        assert X.sha(np.asarray(row,dtype='<i8').tobytes())==seal['readings'][name]['logits'],name
    if tag=='dev':
        for i,row in enumerate(watch):
            assert row['saved']==edits[i]['saved'] and row['new']==edits[i]['new']
            assert row['max_abs_old_Q40']==edits[i]['max_old_dot_Q40']
        for kind,z in keys.items():
            guards[kind]={}
            for arm in ('parent','continuous'):
                ok=np.asarray(logits[arm])*y>0
                guards[kind][arm]=prior_keys(z,y,ok)
    report.update(protected=pre_pass,unchanged_protected_score=preserved,scanned=len(models)*len(data),
          scores_verified=sorted(logits),min_sign_radius=aligned,hit=address_hits,hit_zero_total_delta=inactive,
          cuts=stability,changed=dict(root_changes),watch=[dict(z) for z in watch])
    if tag=='new':report['floors']={k:lower(z,y,guards[k]) for k,z in keys.items()}
    return report

def main(root):
    assert __debug__
    code=X.validate()
    dev,seal,transfer=[X.load(name+'.json') for name in ('DEV','BLIND','TRANSFER')]
    assert code==dev['code'] and X.sha(X.pack(dev))==seal['dev'] and X.sha(X.pack(seal))==transfer['sealed']
    models=X.recover()
    assert all(X.sha(m.binary())==dev['models'][k]['digest'] for k,m in models.items())
    summary=storage(models)
    guards={}
    for tag,d in [('dev',dev),('new',seal)]:
        summary[tag]=read(root,tag,models,d,guards)
    print(X.pack(summary).decode())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    main(Path(sys.argv[1]).resolve())
