"""Development-only replay on two public, already inspected panels."""
from collections import defaultdict
from hashlib import sha256
import argparse
import math
import resource
import time
from stream import *
from mix import Adaptive,softmax
from reserve import Reserve

K=len(EXPERTS)
NAMES=EXPERTS+('uniform','static_bayes','free_formula','free_physical','global','file_reset')


def to_prob(counts):
    total=sum(counts)
    return np.array([a/total for a in counts])


def cols(x,names=EXPERTS):
    return dict(zip(names,x.tolist(),strict=True))


def summary(rows):
    d=np.stack([row['loss'] for row in rows])
    n=np.array([row['n'] for row in rows])
    vals=d/n[:,None]
    main=vals[:,NAMES.index('global')]
    return dict(files=len(rows),n=int(n.sum()),macro=cols(vals.mean(0),NAMES),
                micro=cols(d.sum(0)/n.sum(),NAMES),
                global_better=cols((main[:,None]<vals).sum(0),NAMES))


def state_save(out,repo,head,gate):
    state=dict(W=head.W,local=head.local,document=head.file,share=head.share,selector=head.selector,
               t=np.array(str(gate.t)),wallet=np.array([str(a) for a in gate.wallet]))
    file=out/(repo+'.npz')
    with file.open('xb') as f:
        np.savez_compressed(f,**state)
    with np.load(file,allow_pickle=False) as f:
        check(all(np.array_equal(f[k],v) for k,v in state.items()),'round trip')
    return dict(file=file.name,sha=sha(file),weight=digest(head.W),wallet_bits=sum(v.bit_length() for v in gate.wallet),
                fp32=head.W.nbytes,fp64=sum(x.nbytes for x in (head.local,head.file,head.share,head.selector)))


def evaluate(repo,out,field,records):
    previous=load(CROSS/'report.json')['repos'][repo]['files']
    audit=load(CROSS/'data/audit.json')[repo]
    match=dict(dual='rolling_dual',pole='rolling_pole',group='rolling_group',calibrated='rolling',
               guarded='rolling_guarded')
    bank=Bank(field,records)
    head=Adaptive(K,field)
    gate=Reserve(K)
    local=Reserve(K)
    cumulative=np.zeros(len(NAMES))
    highest=np.full(K,-np.inf)
    local_high=highest.copy()
    step_high=highest.copy()
    instant=highest.copy()
    lowest=1.
    counters=defaultdict(float)
    scores={}
    records={}
    n=0
    margin=0.
    lag=0.
    run=sha256()
    for number,(name,(rows,side)) in enumerate(sources(CROSS/'data',repo),1):
        bank.begin()
        head.new_file()
        local.reset()
        sums=np.zeros(len(NAMES))
        offers=sha256()
        start=gate.t
        for (_,j,y),x in zip(rows,side,strict=True):
            p=bank.predict(j,x)
            exact=softmax(-cumulative[:K])@p
            q,direct=head.predict(j,p)
            mass,left=gate.prepare(p,q)
            extra,_=local.prepare(p,q)
            offer=to_prob(mass)
            estimate=np.vstack([p,p.mean(0),exact,direct,q,offer,to_prob(extra)])
            check((estimate>0).all() and abs(estimate.sum(1)-1).max()<1e-12,'outputs')
            # Hash all exact integer forecasts before using y.
            offers.update((' '.join(map(str,mass))+'\n').encode('ascii'))
            run.update(estimate.astype('<f8').tobytes())
            for event in (head,gate,local,bank):
                event.reveal(y)
            loss=-np.log(estimate[:,y])
            sums+=loss
            cumulative+=loss
            n+=1
            weight=left/sum(mass)
            counters['free_sum']+=weight
            lowest=min(lowest,weight)
            counters['output_roundtrip']=max(counters['output_roundtrip'],abs(1.-math.fsum(offer)))
            counters['row_normalization']=max(counters['row_normalization'],float(abs(estimate.sum(1)-1).max()))
            highest=np.maximum(highest,cumulative[-2]-cumulative[:K])
            local_high=np.maximum(local_high,sums[-1]-sums[:K])
            step_high=np.maximum(step_high,loss[-2]-loss[:K])
            instant=np.maximum(instant,cumulative[K+1]-cumulative[:K])
            # Numerical check of the theoretically exact, wallet-dependent certificate.
            cap=gate.capacity(gate.t)
            certificate=np.log([2*K*(w/cap) for w in gate.wallet])+3/(gate.base-1)
            margin=max(margin,float((cumulative[-2]-cumulative[:K]-certificate).max()))
            lag=max(lag,float((sums[-2]-sums[:K]).max()))
        entry=bank.finish()
        baseline=previous[name]
        check(entry==baseline['receipt'] and start==n-len(rows)+1,'history')
        for left,right in match.items():
            counters['baseline']=max(counters['baseline'],
                abs(float(sums[NAMES.index(left)])/len(rows)-baseline['nll'][right]))
        scores[name]=dict(n=len(rows),loss=sums)
        records[name]=dict(start=start,n=len(rows),source=entry['after'],digest=offers.hexdigest(),
                           wallet=[str(v) for v in gate.wallet],residual=digest(head.W),
                           nll=cols(sums/len(rows),NAMES))
        if number%32==0:
            print(repo,number,n,'max regret',highest.max(),flush=True)
    check(n==gate.t-1 and max(highest.max(),local_high.max())<gate.bound()+1e-8 and
          instant.max()<math.log(K)+1e-8 and counters['baseline']<1e-11 and margin<1e-8,'precision')
    groups={}
    for group in ('all','kept','excluded','strict'):
        chosen=[scores[k] for k,v in audit.items() if group=='all' or group==v['status'] or
                (group=='excluded' and v['status']!='kept') or (group=='strict' and v.get('score',1)<.60)]
        groups[group]=summary(chosen)
    return dict(sections=groups,files=records,state=state_save(out,repo,head,gate),events=n,
                prefix=cols(highest),file_prefix_reset=cols(local_high),one_step=cols(step_high),
                bayes_prefix=cols(instant),final_difference=cols(cumulative[-2]-cumulative[:K]),
                global_on_file_prefix=lag,wallet_rounding_excess=margin,average_free=counters['free_sum']/n,
                minimum_free=lowest,numerics=dict(counters),digest=run.hexdigest(),
                writes=head.writes,readout=head.max_error,silent=head.silent,log_gap=head.max_log)


def run(out):
    verify_data()
    out.mkdir(exist_ok=False)
    field=Field('0.1B')
    records=starting()
    seal={p:sha(CROSS/p) for p in ('FREEZE.sha256','RESULTS.sha256')}
    report=dict(inputs=seal,k=K,experts=EXPERTS,field=field.identity,bound=Reserve(K).bound(),repos={})
    for repo in ARMS:
        start=time.perf_counter()
        entry=report['repos'][repo]=evaluate(repo,out,field,records)
        print(repo,'seconds',round(time.perf_counter()-start,3),'KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        print(entry['sections']['kept']['macro'],flush=True)
    save(out/'report.json',report)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    run(parser.parse_args().out)
