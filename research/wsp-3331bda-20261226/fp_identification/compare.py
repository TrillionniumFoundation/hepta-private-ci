"""Post-hoc replay of fresh matched targets, contrasting observation interfaces."""
from bench import (np, BASE, DRAFT, prompts, roots, hidden, rebuild, TOL,
                   table_error, peak, meta, HERE, digest, json, reference_six, landing, Profile, gradient)
from hidden import nonlinear, secants, select, HOLD
from matched import INDEPENDENT


def execute():
    assert digest(HERE/'COMPARE.md')=='e312776ef46a78a6b21e3aec7af9748c32944c248ff4d57a6d6c4de8b83cd755'
    assert digest(HERE/'matched.json')=='bbef5a8e9b0d655351c98489203191acb87c4ea168938ae234d701cc2cb02c13'
    cases=prompts()
    design=roots(cases,BASE['network'])
    taps,_=select(secants(design,DRAFT))
    rng=np.random.default_rng(INDEPENDENT)
    rows=[]
    for idx in range(12):
        b,sd,gain,drift,l,h,r,w=rng.uniform([.94,.45,-.42,-.1,-.2,-.2,.5,.075],
                                           [1.06,.7,.42,.1,.2,.2,1.75,.115])
        k=256*(sd/b)**2
        target=rebuild(BASE,[k,.5+8*drift/(b*k),.5+8*(gain+drift)/(b*k),r,l,h,w],b)
        y=np.array([hidden(target,cases,divmod(int(j),48)) for j in taps])
        x,_=nonlinear(design,DRAFT,taps,y)
        pred=design.predict(x).ravel()
        gap=abs(pred[HOLD]-hidden(target,cases,divmod(HOLD,48)))
        fit=peak(pred[taps]-y)
        six=reference_six(target)
        profile=Profile(six)
        cut,_=profile.select()
        seventh=landing(target,cut)
        direct=profile.landing(cut,seventh)
        physical,_=gradient(np.r_[six,seventh],cut,DRAFT)
        rows.append(dict(index=idx,hidden_fit=fit,hidden_guard=float(gap),
                         hidden_gradient_table=table_error(x,target),
                         direct_table=table_error(direct,target),
                         physical_gradient_table=table_error(physical,target)))
    previous=json.loads((HERE/'matched.json').read_bytes())
    control=previous['metrics']['fresh_far']['synthetic']['gradient2']
    assert sum(r['hidden_gradient_table']<TOL for r in rows)==control['restored']
    assert max(r['hidden_gradient_table'] for r in rows)==control['table']['max']
    return dict(**meta('COMPARE.md','hidden.py','matched.py','matched.json','compare.py'),
                seed=INDEPENDENT,rows=rows)


if __name__=='__main__':
    print(json.dumps(execute(),indent=2,sort_keys=True,allow_nan=False))
