"""Independent sufficient-statistic replay and re-materialization of the final head."""
from pathlib import Path
import argparse
from final_trial import HERE,verify,unpack,load,train_data,support,Data,Field,digest,check
from history import save
from collections import defaultdict
from condition import Model,Q
from base import commit,WEIGHTS,INIT,softmax,np
from editor import Calibrator


def run(path):
    verify()
    report=load(HERE/'report.json')
    rows=load(HERE/'data/events.json')
    panel={k:r for k,r in rows.items() if r}
    _,source=train_data()
    donor=Data(source+[(r,x) for _,r,x in support()])
    with np.load(HERE/'prior.npz',allow_pickle=False) as z:
        actual=z['actual']
        predicted=z['expected']
    initial=np.log((actual[0]+.25)/(predicted[0]+.25))
    edit=Calibrator(Field('0.1B'),actual,predicted)
    check(digest(edit.W)==report['initial'],'initial W')
    errors={}
    start_count=actual[0].sum(1)
    strata=defaultdict(lambda:[0,0.,0.,0.,0.])
    for name,(stream,side) in zip(panel,unpack(HERE/'data/features.npz',panel),strict=True):
        engine=Model(donor)
        edit.begin()
        b=np.full(7,Q//2,dtype=np.int64)
        a=b.copy()
        pole=np.zeros(7)
        correction=np.log((actual+.25)/(predicted+.25))
        counts=actual[0].sum(1)-start_count
        table={}
        dc=np.zeros_like(actual)
        de=np.zeros_like(predicted)
        for (_,j,y),x in zip(stream,side,strict=True):
            values=engine.predict(j,x)
            g=engine.group
            dual=12.8*((b+3*a)/(4*Q)-.5)
            p=softmax(INIT[g]+.5*dual)@values
            q=softmax(INIT[g]+.5*pole)@values
            ix=g*192+int(p.argmax())*32+j
            other=g*192+int(q.argmax())*32+j
            physical,_=edit.predict(j,g,p,q)
            base=p**1.15
            temp=p**1.3
            temp/=temp.sum()
            forecasts=dict(count_group=WEIGHTS[g]@values,count_pole=q,count_dual=p,
                           temperature=temp,count_mix=actual[0,ix]+16384*temp,
                           frozen_correction=base*np.exp(initial[ix]/2),
                           pole_correction=q**1.15*np.exp(correction[1,other]/2),
                           formula=base*np.exp(correction[0,ix]/2),edited=physical['edited'])
            for method,v in forecasts.items():
                table[method]=table.get(method,0.)-np.log(v[y]/v.sum())
            past=counts[ix]
            tag='0' if past==0 else ('1-7' if past<8 else ('8-63' if past<64 else '64+'))
            prior='known' if start_count[ix] else 'novel'
            row=strata[prior+'_'+tag]
            adjusted=forecasts['formula']
            b0=forecasts['frozen_correction']
            delta=np.log(b0[y]/b0.sum())-np.log(adjusted[y]/adjusted.sum())
            if past==0:
                check(abs(delta)<1e-12,'unvisited correction')
            row[0]+=1
            row[1]+=float(delta)
            row[2]+=float(delta)/(len(stream)*len(panel))
            row[3]+=float(delta<0)
            row[4]+=float(delta>0)
            for lane,index,dist in [(0,ix,p),(1,other,q)]:
                dc[lane,index,y]+=1
                de[lane,index]+=dist
            ll=np.log(values[:,y])
            z=np.tanh((ll-ll.mean())/4)
            b=(24*b+7*a+16)//32+Q//64
            a=(3*a+4)//8+np.floor(5*Q/16*(1+z)).astype(np.int64)
            pole=(43/96)*pole+3*z
            engine.reveal(y)
            edit.reveal(y)
        actual+=dc
        predicted+=de
        commit(donor,stream,side)
        receipt=edit.finish()
        record=report['files'][name]
        check(receipt['after']==record['editor']['after'] and np.array_equal(predicted,edit.expected)
              and np.array_equal(actual,edit.count),'physical update')
        for method,total in table.items():
            err=abs(total/len(stream)-record['nll'][method])
            errors[method]=max(errors.get(method,0.),float(err))
            check(err<1e-11,'independent formula '+method)
    print('files',len(panel),'maximum file error',errors,'head',digest(edit.W))
    out=dict(weights=edit.W,actual=actual,expected=predicted)
    diagnostics={k:dict(n=n,micro=d/n,macro_contribution=c,better=int(w),worse=int(l))
                 for k,(n,d,c,w,l) in strata.items()}
    ref=report['sections']['all']['macro']
    check(abs(sum(r['macro_contribution'] for r in diagnostics.values())-
              (ref['formula']-ref['frozen_correction']))<1e-10,'attribution')
    if path is not None:
        save(path.with_suffix('.json'),diagnostics)
    else:
        check(load(HERE/'final.json')==diagnostics,'diagnostics')
    if path is None:
        with np.load(HERE/'final.npz',allow_pickle=False) as stored:
            check(all(np.array_equal(stored[k],v) for k,v in out.items()),'saved endpoint')
    else:
        with path.open('xb') as f:
            np.savez_compressed(f,**out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path)
    run(p.parse_args().out)
