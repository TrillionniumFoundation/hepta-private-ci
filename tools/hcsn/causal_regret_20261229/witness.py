"""Replay every emitted integer offer, proving its capital inequalities independently."""
from hashlib import sha256
import argparse
from run import K,NAMES,Adaptive,Reserve
from stream import *


def rational(row):
    # Alternate conversion from binary64. Common denominators need not be reduced.
    raw=[v.as_integer_ratio() for v in row.tolist()]
    digits=max(b.bit_length() for a,b in raw)
    vals=[a << (digits-b.bit_length()) for a,b in raw]
    return vals,sum(vals)


def verify_step(r,p,offer):
    """For every possible label, check the reserve via integer cross-products."""
    m=K*2**40*r.t**2
    n=K*2**40*(r.t+1)**2
    budget=6*m
    check(sum(offer)==budget and min(offer)>0,'integer simplex')
    rows=list(map(rational,p))
    for y,q in enumerate(offer):
        proof=r.pending[y]
        check(sum(proof)<=n,'total')
        for i,(a,d) in enumerate(rows):
            wanted=(n-K)*(budget-6*K)*r.wallet[i]*a[y]
            divisor=m*d*q
            check((proof[i]-1)*divisor<wanted<=proof[i]*divisor,'certificate')


def review(out,replay):
    verify_data()
    report=load(out/'report.json')
    known=load(CROSS/'report.json')
    status=load(CROSS/'data/audit.json')
    prior=load(CROSS/'analysis.json')
    field=Field('0.1B')
    check(report['field']==field.identity and report['experts']==list(EXPERTS),'basis')
    if replay:
        records=starting()
    for repo,r in report['repos'].items():
        data=known['repos'][repo]['files']
        check(list(r['files'])==list(data),'ordered files')
        state=r['state']
        check(state['sha']==sha(out/state['file']),'state')
        n=0
        if replay:
            a=Adaptive(K,field)
            b=Bank(field,records)
            gate=Reserve(K)
        for name,(rows,side) in sources(CROSS/'data',repo):
            expected=r['files'][name]
            check(expected['start']==1+n and expected['n']==len(rows),'range')
            check(data[name]['receipt']['after']==expected['source'],'source')
            for m,q in [('dual','rolling_dual'),('pole','rolling_pole'),('calibrated','rolling'),
                        ('group','rolling_group'),('guarded','rolling_guarded')]:
                check(abs(expected['nll'][m]-data[name]['nll'][q])<1e-11,'baseline')
            n+=len(rows)
            if replay:
                b.begin()
                a.new_file()
                h=sha256()
                for (_,j,y),x in zip(rows,side,strict=True):
                    p=b.predict(j,x)
                    raw,_=a.predict(j,p)
                    mass,_=gate.prepare(p,raw)
                    verify_step(gate,p,mass)
                    h.update((' '.join(map(str,mass))+'\n').encode('ascii'))
                    a.reveal(y)
                    gate.reveal(y)
                    b.reveal(y)
                check(h.hexdigest()==expected['digest'] and digest(a.W)==expected['residual'],'offer')
                check(b.finish()['after']==expected['source'],'calibration')
                check([int(v) for v in expected['wallet']]==gate.wallet,'portfolio')
        check(n==r['events'],'total')
        for k,summary in r['sections'].items():
            subset=[r['files'][name] for name,v in status[repo].items() if k=='all' or v['status']==k or
                    (k=='excluded' and v['status']!='kept') or (k=='strict' and v.get('score',1)<.60)]
            for method in NAMES:
                check(abs(np.mean([row['nll'][method] for row in subset])-summary['macro'][method])<1e-11,'group')
            check(abs(prior[repo]['macro'][k]['rolling_ratio_only']-summary['macro']['ratio_only'])<1e-11,
                  'diagnostic')
        with np.load(out/state['file'],allow_pickle=False) as s:
            check(digest(s['W'])==state['weight'] and int(s['t'].item())==1+n,'fp32')
            checkpoint=list(r['files'].values())[-1]
            check(s['wallet'].tolist()==checkpoint['wallet'] and digest(s['W'])==checkpoint['residual'],'terminal')
            restored=Adaptive(K,field)
            restored.local=s['local']
            restored.share=s['share']
            restored.selector=s['selector']
            restored.file=s['document']
            restored.write()
            check(np.array_equal(restored.W,s['W']),'rebuild')
        print(repo,n,'integer inequalities' if replay else 'record checks',n*6*K if replay else len(data),flush=True)


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--out',type=Path,default=HERE/'results')
    args.add_argument('--replay',action='store_true')
    command=args.parse_args()
    review(command.out,command.replay)
