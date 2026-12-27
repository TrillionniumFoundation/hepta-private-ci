"""Seal on the optimization cohort first. No test-derived mixture choice."""
import argparse
from time import process_time
import json
import cohort as co
from pairs import pack,sha
from exact import F,ONE,Z,ZERO,box,ceil,check,unit,gap_box,argmin_box
from optimize import naive,robust,root

FILES=['PROTOCOL.md','exact.py','optimize.py','cohort.py','main.py','../e6_protect/evaluate.py']
def inputs():
    return {name:sha((co.HERE/name).read_bytes()) for name in FILES}

def describe(t,w,group,extras=True):
    c=t.curve(w)
    g=gap_box(c,t.pure(0),t.error)
    best,p=c.worst(ZERO)
    out=dict(gain=g,Jmin=box(best,best+t.error),pJ=str(p),pJ_enclosure=argmin_box(c,ZERO,t.error))
    if extras:
        discrepancy,q=c.chord_loss()
        out.update(vs_clean=gap_box(c,t.pure(co.clean_idx(group)),t.error),
                   law_J=[float(c(i)) for i in (0,1)],cost=t.extras(w),
                   knots=len(c.starts)-1,chord_bias_pico=ceil(discrepancy+t.error),
                   chord_witness=str(q))
        endpoint=min(c(i)-t.pure(0)(i) for i in (0,1))
        out['endpoint_gain']=float(endpoint)
    return out

def choose(t,group):
    baseline=t.pure(0)
    opts={}
    for i,name in enumerate(('own','independent')):
        k=max(range(t.n),key=lambda j:t.pure(j)(i))
        opts[name]=unit(k,t.n)
    opts['linear'],ignored=naive(t,baseline)
    opts['robust'],cert=robust(t,baseline)
    opts['absolute'],absolute=robust(t,ZERO)
    compare={k:describe(t,w,group,False) for k,w in opts.items()}
    return dict(arms=list(co.GROUPS[group]),selected={k:list(map(str,w)) for k,w in opts.items()},
             linear_prediction=ignored,robust=cert,absolute=absolute,comparison=compare,
             max_error_atto=ceil(t.error,10**18),knots=len(t.support))

def freeze(actors,seed=co.VALID,count=co.TRAIN_SIZE):
    pools,cohort=co.collect(actors,seed,count,1)
    summary={k:choose(co.table(pools,k),k) for k in co.GROUPS}
    return dict(inputs=inputs(),prior=co.PRIOR_SHA,cohort=cohort,selection=summary)

def assess(pools,group,selected):
    t=co.table(pools,group)
    check(selected['arms']==list(co.GROUPS[group]),'arms')
    w={k:tuple(map(F,v)) for k,v in selected['selected'].items()}
    check(set(w)=={'own','independent','linear','robust','absolute'},'selection')
    both={**dict(zip(selected['arms'],root(t),strict=True)),**w}
    details={k:describe(t,v,group) for k,v in both.items()}
    # Fixed weights under each block deletion, no optimization.
    omit={}
    for j in range(len(pools)):
        if len(pools)==1:
            continue
        u=co.table(pools,group,j)
        for k in ('robust','absolute'):
            row=describe(u,w[k],group,False)
            omit.setdefault(k,[]).append(row)
    sensitivity={k:dict(gain_lo=min(r['gain']['box'][0] for r in rows),
                       J_lo=min(r['Jmin'][0] for r in rows),
                       passed=sum(r['gain']['admit']=='yes' for r in rows))
                 for k,rows in omit.items()}
    return dict(arms=selected['arms'],plans=details,loo=sensitivity,
                max_error_atto=ceil(t.error,10**18),knots=len(t.support))

def test(actors,seal,seed=co.TEST,count=co.TEST_SIZE,blocks=co.BLOCKS):
    check(seal['inputs']==inputs() and seal['prior']==co.PRIOR_SHA,'source pin')
    pools,cohort=co.collect(actors,seed,count,blocks)
    groups={k:assess(pools,k,seal['selection'][k]) for k in co.GROUPS}
    return dict(seal=sha(pack(seal)+b'\n'),cohort=cohort,groups=groups,
                cost_keys=['calls','fee','hit','read','repair'],law_order=['own','independent'],
                box_scale=10**12,admit='strict paired lower bound on the sealed finite cohort')

def write_new(path,result):
    data=pack(result)+b'\n'
    check(len(data)<90000,'file size')
    with path.open('xb') as f:
        f.write(data)
    print(sha(data),len(data),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['seal','test','verify','dev'])
    ap.add_argument('--directory',type=co.Path,default=co.HERE)
    args=ap.parse_args()
    tic=process_time()
    seal_path=args.directory/'seal.json'
    results_path=args.directory/'results.json'
    actors=co.setup()
    if args.mode=='dev':
        seal=freeze(actors,co.e.TRAIN,6)
        print(len(pack(test(actors,seal,co.e.TRAIN,6,2))))
    elif args.mode=='seal':
        write_new(seal_path,freeze(actors))
    else:
        raw=seal_path.read_bytes()
        seal=json.loads(raw)
        check(pack(seal)+b'\n'==raw and seal['cohort']['seed']==co.VALID and
              seal['cohort']['n']==co.TRAIN_SIZE,'invalid seal')
        if args.mode=='test':
            write_new(results_path,test(actors,seal))
        else:
            check(pack(freeze(actors))+b'\n'==raw,'seal mismatch')
            receipt=pack(test(actors,seal))+b'\n'
            check(receipt==results_path.read_bytes(),'test mismatch')
            print(sha(receipt),len(receipt))
    print('cpu_seconds',round(process_time()-tic,3))
