"""Full-table regeneration and independent suffix checks. Synthetic inputs only."""
from numeric import *
import argparse
import math
import field
import confirm
from vocabulary import verify

GAIN=(256,64,8,4,2)


def guarantees():
    # The public tables have initial mass >=1649247177 with absolute error <=256.
    r0=1649247177-256
    result={}
    for name,limits in [('confirmation',[382,380,378,376,374]),('general',[4095]*5)]:
        r=r0
        u=[]
        for g,n in zip(GAIN,limits,strict=True):
            r*=g/(g+n)
            u.append(1/r)
        plus=256/r0+256/Q+sum(u)+u[-1]-1/r0
        minus=256/r0+256/Q+sum(u[:-1])+1/r0
        must(minus<1,'readout floor')
        result[name]=dict(max_counts=limits,min_ideal_mass=r,
            positive_log_ratio=math.log1p(plus),negative_log_ratio=-math.log1p(-minus))
    return result


def inputs():
    rng=np.random.default_rng(395520)
    support=[bytes(64),bytes(range(64)),(b'aaab'*16),rng.bytes(64),
             (b'bank.'*13)[:64],(b'suffix state '*5)[:64]]
    queries=[bytes(320)+b'\xff',(bytes(range(256))+bytes(range(65))),
             (b'aaab'*80)+b'b',rng.bytes(321),(b'bank.'*65)[:321],
             (b'suffix state states suffix '*12)[:321]]
    must(all(len(s)==64 for s in support) and all(len(q)==321 for q in queries),'synthetic probes')
    return support,queries


def tests(f,table,probs,op):
    sup,queries=inputs()
    pe=[field.Prefix(r) for r in sup]
    obs=np.array([field.evidence((pe[i],pe[i-1]),q) for i,q in enumerate(queries)],dtype=float)
    prior=np.array([probs[f.encode(q[:-1]),list(q[1:])] for q in queries])
    ideal=confirm.probability(prior,obs,confirm.STOPS,confirm.EDITABLE[0],1)
    scores=confirm.score(prior,prior,prior,obs)
    ref=np.array([-np.log(ideal[:,j:j+64]).mean(axis=1) for j in confirm.QUERIES]+[
                    -np.log(ideal).mean(axis=1)]).T
    rounding=float(abs(scores[:,:,0]-ref).max())
    must(rounding<1e-12,'confirmation')
    worst=log_peak=score_peak=0.
    steps=checks=0
    hh=sha256()
    for i,(support,q) in enumerate(zip(sup,queries,strict=True)):
        h=rt.Head()
        h.support(support)
        backup=h.pack()
        h=rt.Head.unpack(backup,digest(backup))
        idx=f.encode(q[:-1])
        losses=[]
        top=0
        for j in range(1,len(q)):
            ctx=q[max(0,j-5):j]
            y=q[j]
            must(int(f.encode(q[:j])[-1])==int(idx[j-1]),'encoder uses future bytes')
            base=table[idx[j-1]]
            predicted=h.emit(base,ctx,op)
            a=base
            for k,g in enumerate(GAIN,1):
                counts=h.v.get(ctx[-k:],{}) if k<=j else {}
                ff=obs[i,j-1,k-1]
                totals=ff[0]+ff[1]/field.FACTOR[k-1]
                must(int(totals[0])==sum(counts.values()) and int(totals[1])==counts.get(y,0),
                     'local + unit suffix counts')
                if counts:
                    a=oracle(a,counts,g)
                checks+=1
            must(np.array_equal(a,predicted),'full posterior')
            hh.update(predicted.tobytes())
            mass=rt.mass(predicted)
            p=int(mass[y])/Q
            losses.append(-math.log(p))
            top+=int(np.argmax(mass)==y)
            target=ideal[i,j-1]
            worst=max(worst,abs(p-target))
            log_peak=max(log_peak,abs(math.log(p)-math.log(target)))
            h.learned(ctx,y)
            steps+=1
        reset=rt.Head()
        reset.support(support)
        stats=rt.score(f,table,reset,q,op)
        must(abs(stats['edited_nll']-math.fsum(losses)/320)<1e-12 and stats['top1']==top and
             reset.pack()==h.pack(),'aggregate query')
        batched=np.array([sum(losses[j:j+64])/64 for j in confirm.QUERIES]+[sum(losses)/320])
        score_peak=max(score_peak,float(abs(batched-scores[i,:,0]).max()))
    must(log_peak<.01796 and worst<261/Q,'quantization')
    return dict(windows=len(queries),reduction_gap=rounding,steps=steps,suffix_checks=checks,posterior_digest=hh.hexdigest(),
                probability=float(worst),log_probability=log_peak,window_nll=score_peak)


def rare(table,prob,op):
    # Both support and query have valid CLI lengths. The target comes last.
    head=rt.Head()
    support=bytes(4092)
    head.support(support)
    row=table[0]
    target=1+int(np.argmin(prob[0,1:]))
    query=bytes(5)+bytes([target])
    for j in range(1,5):
        head.learned(query[:j],0)
    got=head.emit(row,bytes(5),op)
    r=prob[0,target]
    obs=[]
    for i,g in enumerate(GAIN,1):
        n=sum(head.v[bytes(i)].values())
        must(n==4097-2*i and head.v[bytes(i)][target]==0,'rare support')
        obs.append(n)
        r*=g/(g+n)
    quantum=int(rt.mass(got)[target])
    gap=math.log(quantum/Q/r)
    must(quantum==1 and gap>5,'expected rare-event counterexample')
    return dict(target=target,counts=obs,mass=quantum,prior=float(prob[0,target]),
                ideal_units=float(r*Q),q48_minus_ideal_log=gap)


def audit(folder):
    must(rt.GAIN==GAIN==confirm.STOPS and confirm.EDITABLE[0]==(1.,)*5,'law')
    manifest=json.loads((LEX/'TABLES.json').read_bytes())
    op=rt.Kernel()
    result=dict(bound=guarantees(),tables={})
    for size in rt.SIZES:
        f,a=rt.load_table(folder,size)
        profile=manifest['profiles'][size]
        reject(verify,size,a[:-1])
        changed=a.copy()
        changed[0,0]+=1
        reject(verify,size,changed)
        must(not a.flags.writeable and (a[:,0]>0).all() and (a[:,1:]>a[:,:-1]).all() and
             (a[:,-1]==Q).all(),'all valid')
        idx=np.arange(B)
        for row in a:
            must(np.array_equal(np.searchsorted(row,row-1,side='right'),idx) and
                 np.array_equal(np.searchsorted(row,row,side='right'),idx+1),'boundary ownership')
        # Use the integer reference for the existing state equations and
        # compare against the HIA-generated profile, without calling build().
        field0,p,_,identity=field.parent(size,None)
        must(identity==profile['identity'],'physical identity')
        cdf=np.cumsum(p,axis=1,dtype=np.float64)
        cdf[:,-1]=1.
        regen=np.floor(cdf*F).astype('<u8')+np.arange(1,257,dtype='<u8')
        must(np.array_equal(a,regen),'complete physical table')
        weights=np.diff(a.astype('i8'),axis=1,prepend=0)
        dist=float(abs(weights/Q-p).max())
        must(dist==profile['max_probability_error'] and dist<=256/Q and
             int(weights.min())==profile['minimum']>=1649247177,'profile bounds')
        start=op.calls
        result['tables'][size]=dict(rows=len(a),entries=a.size,max_base_error=dist,
                 min_mass=int(weights.min()),cdf=digest(a.tobytes()),
                 test=tests(f,a,p,op),rare=rare(a,p,op),calls=op.calls-start)
        print(size,result['tables'][size],flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tables',type=Path)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    res=audit(args.tables)
    if args.out:
        with args.out.open('x') as out:
            json.dump(res,out,indent=2,allow_nan=False)
