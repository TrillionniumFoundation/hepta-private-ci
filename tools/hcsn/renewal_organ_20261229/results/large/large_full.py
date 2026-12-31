"""Strict causal feedback over all command prefixes. Only identical input histories share a computation."""
import time,sys,resource,numpy as np
from clock_draw import save
from large_lanes import (check,sm,step,head,inputs,ROWS,COUNT,audit,restore,aggregate,diff_state,digest)
from large_episodes import (events,EVENT,child,ROOTS,sha,encode_output,secret,packet)
def reload_reader(file,pin,w):
    from large_lanes import slot
    check(sha(file.read_bytes())==pin,'reader package')
    with np.load(file,allow_pickle=False)as f:
        check(tuple(f['rows'])==ROWS,'rows')
        for j,i in enumerate(ROWS):
            for src,name in [('readout','weight'),('bias','bias')]:
                k,r=slot(i,name)
                v=f[src][j]
                check(v.dtype.str=='<f4'and np.array_equal(w[k][r],v),'stored readout')
                w[k][r]=v
def prefix_blocks(p,w,xs,block,keep=False):
    order=sorted(range(len(xs)),key=xs.__getitem__)
    decisions=[None]*len(xs);packets=[None]*len(xs)
    history=[];n=0;low=-1e30;high=1e30;gap=1e30;least=1.e30
    for offset in range(0,len(xs),block):
        subset=order[offset:offset+block]
        # prefix -> (location of full continuous state, feedback, sequence of decoded fields)
        tree={(): (0,0,())};states=None
        for j in range(1,max(map(lambda i:len(xs[i]),subset))+1):
            keys=list(dict.fromkeys(xs[i][:j]for i in subset if len(xs[i])>=j))
            prev=[tree[k[:-1]]for k in keys]
            ids=np.asarray([16*old[1]+k[-1]for k,old in zip(keys,prev)],dtype='<i8')
            if states is not None:
                ix=np.array([old[0]for old in prev])
                b,a,m,t=states
                check(t==j-1,'clock')
                states=b[:,ix,:],a[:,ix,:],m[ix],t
                del b,a,m
            h,states,proof=step(p.config,w,inputs(ids),states,True)
            v=audit(ids,proof,states[0])
            low=max(low,v['match_max']);high=min(high,v['others_min']);gap=min(gap,v['gap_min'])
            z=head(w,h)[:,ROWS]
            check(np.isfinite(z).all()and not np.any(z==0),'reader')
            least=min(least,float(abs(z).min()))
            tree={}
            for i,(k,q,old)in enumerate(zip(keys,z,prev)):
                fields=sm.decode(q)
                check(fields is not None,'decode')
                tree[k]=(i,fields[0],old[2]+(fields,))
            for i in subset:
                if len(xs[i])==j:
                    decoded=tree[xs[i]][2]
                    decisions[i]=sm.dispatch(decoded)
                    packets[i]=[int((u<<11)|(v<<8)|(c<<6)|(r<<3)|(b<<1)|ok)for u,v,c,r,b,ok in decoded]
            history.append([offset,j,len(keys),digest(ids),digest(z)])
            n+=len(keys)
        if offset%max(1,block*4)==0:print('processed',offset+len(subset),n,flush=True)
    check(all(packets),'truncated')
    evidence=dict(rows=len(xs),cold_prefix_calls=n,scheduled_events=sum(map(len,xs)),
        unique_nonempty_prefixes=len({x[:j]for x in xs for j in range(1,len(x)+1)}),
        batch_prefix_log=sha(encode_output(history)),prefix_batches=len(history),
        largest_active=low,smallest_inactive=high,min_abs=least,min_gap=gap,block=block)
    check(least>.05,'signal bound')
    return decisions,packets,evidence
def run(path,d,size,reader_file,pin,block=384):
    xs=events(path)
    p,w,base,undo=child(size)
    reload_reader(reader_file,pin,w)
    check(aggregate(diff_state(w))==ROOTS[size][1],'loaded tensor set')
    t=time.process_time()
    decisions,packets,evidence=prefix_blocks(p,w,xs,block)
    duration=time.process_time()-t
    results=secret(d,'full_predictions.json',encode_output(decisions))
    commands=secret(d,'full_packets.json',encode_output(packets))
    check(aggregate(diff_state(w))==ROOTS[size][1],'mutated parameters')
    restore(w,undo)
    check(aggregate(diff_state(w))==ROOTS[size][0],'rollback')
    save(d,'full.json',dict(size=size,events=EVENT,reader=pin,prefixes=evidence,
         refused=decisions.count(None),decisions=results,packets=commands,restored=True))
    save(d,'timing.json',dict(size=size,inference_cpu_seconds=duration,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
