"""Transfer to another registered semantic controller without changing the selectors or the body."""
import sys,json,resource,time
from pathlib import Path
import numpy as np
from large_lanes import check,step,inputs,audit,head,matrix,ROWS,COUNT,signals,restore,diff_state,aggregate,digest,save,sha
from large_episodes import child,ROOTS,encode_output
from large_exact import compile_checked
LOCK='d20ec47620cf4f3766ada4d3e5a0af6d6fb16baddd84ea1b83b09e2c2b8bd40c'
SEAL='0bd2ea447258a637a4d995ab2bb8050e38985e2afee30144df09c5ae7356e121'
def modules(folder):
    b=(folder/'pizza_lock.json').read_bytes()
    check(sha(b)==LOCK,'protocol')
    lock=json.loads(b)
    for name,pin in lock['source'].items():
        check(sha((folder/name).read_bytes())==pin,name)
    b=(folder/'pizza_test_seal.json').read_bytes()
    check(sha(b)==SEAL,'sealed test')
    seal=json.loads(b)
    check(seal['lock']==LOCK and seal['arms']['scope']==seal['arms']['hia'],'identity')
    sys.path.insert(0,str(folder))
    import pizza_scope as q,pizza_dev as dev,pizza_machine as base
    for m in (q,dev,base):
        check(Path(m.__file__).resolve().parent==folder,'source directory')
    tab=q.weights()
    vocab=q.lexicon()
    m=lock['models']['scope']
    check(digest(tab)==m['table'] and base.lex_digest(vocab)==m['lex'],'weights')
    texts=dev.src('test')
    check(sha(dev.serial(texts))==seal['projection']and len(texts)==1357,'inputs')
    rows=[base.lex(x,vocab)for x in texts]
    check(all(1<=len(x)<=161 for x in rows),'lexical bounds')
    return rows,tab,q,dev,seal

def pack(p,w,size,d,table):
    W,b=matrix(w)
    name='scope_'+size+'.npz'
    with (d/name).open('xb')as f:
        np.savez(f,readout=W[list(ROWS)].astype('<f4'),bias=b[list(ROWS)].astype('<f4'),
                 rows=np.asarray(ROWS,dtype='<i4'),signs=table,lock=np.array([LOCK],dtype='S64'))
    buf=(d/name).read_bytes()
    print(name,sha(buf),flush=True)
    return dict(file=name,bytes=len(buf),sha256=sha(buf))

def run(d,folder,size,block=256):
    rows,tab,q,dev,seal=modules(folder.resolve())
    p,w,_,undo=child(size)
    t=time.process_time()
    before=diff_state(w)
    A,b=matrix(w)
    table_id=compile_checked(p,w,tab)
    B,c=matrix(w)
    changed=np.flatnonzero(np.any(A!=B,axis=1)).tolist()
    check(set(changed)<=set(ROWS)and np.array_equal(b,c),'mutation scope')
    child_hash=diff_state(w)
    check(all(key.startswith('heads.')or key.endswith('.bias') or before[key]==val
              for key,val in child_hash.items()),'core')
    check(all(key.startswith('heads.')for key in child_hash if before[key]!=child_hash[key]),'non-head')
    model=pack(p,w,size,d,tab)
    ids=np.arange(COUNT)
    h,s,v=step(p.config,w,inputs(ids),None,True)
    cold=audit(ids,v,s[0]);z=head(w,h)[:,ROWS]
    low=float(np.min(z*tab))
    check(low>.18,'cold all-address readout')
    del s,h,v
    reset=sha(dev.serial(q.streams(rows,lambda ix:z[ix])))
    paths=[tuple(r[0]for r in seq)for seq in rows]
    order=sorted(range(len(paths)),key=paths.__getitem__)
    out=[None]*len(paths)
    least=gap=1.e6
    active=-1.e6
    inactive=1.e6
    calls=0
    trace=[]
    for offset in range(0,len(paths),block):
        jobs=order[offset:offset+block]
        tree={(): (0,0,())}
        state=None
        for t0 in range(1,max(len(paths[i])for i in jobs)+1):
            keys=list(dict.fromkeys(paths[i][:t0]for i in jobs if len(paths[i])>=t0))
            prior=[tree[k[:-1]]for k in keys]
            ids=np.array([16*r[1]+k[-1]for k,r in zip(keys,prior,strict=True)],dtype='<i8')
            if state is not None:
                ix=np.array([r[0]for r in prior])
                b1,a1,m1,clock=state
                check(clock==t0-1,'time')
                state=b1[:,ix,:],a1[:,ix,:],m1[ix],clock
                del b1,a1,m1
            h,state,v=step(p.config,w,inputs(ids),state,True)
            z=head(w,h)[:,ROWS]
            evidence=audit(ids,v,state[0])
            active=max(active,evidence['match_max'])
            inactive=min(inactive,evidence['others_min'])
            gap=min(gap,evidence['gap_min'])
            # Tab is checked only after inference. It does not enter state or pick addresses.
            u=float(np.min(z*tab[ids]))
            check(u>.18,'readout')
            least=min(least,u)
            trace.append((offset,t0,len(keys),digest(ids),digest(z)))
            calls+=len(ids)
            tree={}
            for i,(k,r,row)in enumerate(zip(keys,prior,z,strict=True)):
                fields=q.unpack(row)
                tree[k]=(i,fields[0],r[2]+(fields,))
            for i in jobs:
                if len(paths[i])==t0:
                    fields=tree[paths[i]][2]
                    out[i]=q.dispatch([(f,payload)for f,(_,payload)in zip(fields,rows[i],strict=True)])
        print('processed',offset+len(jobs),calls,flush=True)
    predictions=sha(dev.serial(out))
    compare=seal['arms']['scope']['outputs']
    check(child_hash==diff_state(w),'inference mutation')
    compile_checked(p,w,signals())
    check(before==diff_state(w),'reverse specialization')
    restore(w,undo)
    check(aggregate(diff_state(w))==ROOTS[size][0],'parent undo')
    save(d,'pizza_dense.json',dict(size=size,lock=LOCK,seal=SEAL,table=table_id,package=model,
        scan=aggregate(before),pizza=aggregate(child_hash),edited=changed,changed_scalars=int(np.sum(A!=B)),
        trajectories=len(out),events=sum(map(len,paths)),calls=calls,block=block,batches=len(trace),
        unique_nonempty_prefixes=len({x[:j]for x in paths for j in range(1,len(x)+1)}),
        evidence=sha(encode_output(trace)),cold=cold,min_cold=low,min_signed=least,
        minimum_gap=gap,max_active=active,min_inactive=inactive,
        reset=reset,predictions=predictions,expected=compare,matched=(reset==predictions==compare),
        scan_restored=True,parent_restored=True))
    save(d,'pizza_time.json',dict(size=size,post_build_cpu_seconds=time.process_time()-t,
                         max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
