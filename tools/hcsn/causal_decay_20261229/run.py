"""Historical read-only replay with native HIA Q63 low-pass and 0.1B Q24 recurrence."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory

import numpy as np

from timeline import HERE,BASE,S,R,T,COLD,check,sha,identities,panels,ids,summary

SOURCE_SHA='51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b'
SOURCES=identities()
sys.path.extend([str(S),str(T),str(R)])
from native import Native
from stem import Stem,digest
from temporal import Bank,UNIT,SIZE,wire,unpack_result
from policy import controls, native_filter, oracle

CLOCKS=('seconds','hours','ticks')
BLENDS=[name+'_'+clock for clock in CLOCKS for name in ('spectrum','matched')]+['persist','modes4']


class Kernels:
    def __init__(self,root,source):
        check(sha(source)==SOURCE_SHA,'analytic fixture')
        raw=json.loads(source.read_bytes())['weights']
        rates,weights=raw['rates'],raw['final_positive']
        self.rates=rates
        self.weights=weights
        self.match_rate=-math.log(math.fsum(w*math.exp(-r) for r,w in zip(rates,weights)))
        def make(key,r,frozen):
            folder=Path(root)/key
            folder.mkdir()
            return Bank(folder,r,weights,frozen=frozen)
        self.spectrum=make('spectrum',rates,True)
        self.matched=make('matched',[self.match_rate]*SIZE,False)
        check(self.spectrum.weights==self.matched.weights,'equal weight bytes')
        self.equal=self.spectrum.compile(pack('<151d',*([1/SIZE]*SIZE)),frozen=False)
        self.initial=wire([round(UNIT*COLD)]*SIZE)
        self.transitions=0
        self.max_matched_deviation=0.

    def report(self):
        return dict(source=SOURCE_SHA,matched_rate=self.match_rate,
            initial_q61=round(UNIT*COLD),transitions_per_bank=self.transitions,
            lane_updates_per_bank=self.transitions*SIZE,
            max_matched_vs_single=self.max_matched_deviation,
            equal_weight_sha256=sha256(self.equal).hexdigest(),build=self.spectrum.build,
            calls_spectrum=self.spectrum.calls,calls_matched=self.matched.calls)

    def predict(self,s,clock):
        # All methods start at the same time and hold the same binary drive.
        # ticks: update k is effective for one clock unit before forecast k.
        a=b=self.initial
        ref=unit=COLD
        anchor=held=None
        k=0
        out=[]
        def time_at(j):
            return j if clock=='ticks' else s.t[j]
        def step(end):
            dt=(end-anchor)/(3600. if clock=='hours' else 1.)
            check(dt>=0,'negative time')
            self.transitions+=1
            sa=self.spectrum.advance(a,dt,held*UNIT)[0]
            sb=self.matched.advance(b,dt,held*UNIT)[0]
            def scalar(value,rate):
                return math.exp(-rate*dt)*value-math.expm1(-rate*dt)*held
            return sa,sb,scalar(ref,self.match_rate),scalar(unit,1.)
        for v in s.queries:
            check(k<=v.k,'non-monotone visible prefixes')
            while k<v.k:
                new=s.y[k]
                if held!=new:
                    if held is not None:
                        a,b,ref,unit=step(time_at(k))
                    anchor,held=time_at(k),new
                k+=1
            if k==0:
                out.append([COLD]*4)
                continue
            end=v.k if clock=='ticks' else v.now
            sa,sb,single,simple=step(end)
            p=self.spectrum.readout(sa)[1]/UNIT
            q=self.matched.readout(sb)[1]/UNIT
            raw=self.spectrum.checked('q48_aggregate',self.equal+sa)
            equal=unpack_result(raw)[1]/UNIT
            self.max_matched_deviation=max(self.max_matched_deviation,abs(single-q))
            out.append((p,q,equal,simple))
        check(self.max_matched_deviation<1e-12,'single-rate control')
        return np.array(out)


def load():
    m=Stem.load(S/'results/0.1B/weights.npz')
    ci=Stem.load(S/'results/0.1B/ci_prior.npz')
    row=m.head[8].copy()
    row*=np.float32(.75)
    row[-1]+=np.float32(.225)
    check(m.preset==ci.preset=='0.1B' and m.gain==ci.gain==.25 and np.array_equal(m.book,ci.book)
          and np.flatnonzero((m.head!=ci.head).any(1)).tolist()==[8] and np.array_equal(row,ci.head[8]),
          'dense parents')
    return m,ci


def observed(rows):
    # Never feed outcomes after the final usable prefix into the forward pass.
    lengths=np.array([max(v.k for v in s.queries) for s in rows])
    wide=int(lengths.max())
    values=np.zeros((len(rows),wide),np.int32)
    for j,(s,n) in enumerate(zip(rows,lengths)):
        values[j,:n]=s.y[:n]
    valid=np.arange(wide)[None,:]<lengths[:,None]
    return values,valid


def dense(rows,idx,op,models,primary):
    y,valid=observed(rows)
    m,ci=models
    seen=idx['k']>0
    at=(idx['flow'][seen],idx['k'][seen]-1)
    check(valid[at].all(),'lookup at padding')
    def gather(arr):
        values=np.full(len(seen),COLD)
        values[seen]=arr[at]
        return values
    def pairs():
        return int(op.report['pairs'])
    initial=pairs()
    ctrl=controls(y)
    pred={k:gather(ctrl[key]) for k,key in [('persist','persist'),('prior','prior'),
        ('ewma','ewma'),('jeffreys','jeffreys_transition'),('laplace','laplace'),
        ('ewma_prior','shrunk_ewma')]}
    pred['mean']=gather(np.cumsum(y,axis=1)/np.arange(1,y.shape[1]+1))
    burst,single,_=native_filter(y,op)
    pred['modes4'],pred['one_burst']=gather(burst),gather(single)
    check(np.max(abs(pred['modes4']-gather(oracle(y))))<5e-5,'four-state reference')
    after_filter=pairs()
    x=np.zeros(y.shape+(32,),np.float32)
    x[:,:,0]=np.where(valid,1-2*y,0)
    h=m.run(x,native=op)[0]
    after_dense=pairs()
    pred['dense']=gather(1-m.predict(h)[:,:,2,0].astype(float))
    pred['dense_ci']=gather(1-ci.predict(h)[:,:,2,0].astype(float))
    check(all(np.all((z>=0)&(z<=1)) for z in pred.values()),'probability bounds')
    witness={}
    if primary:
        # Replace every suffix, including padding, and check all earlier keys.
        cut=np.maximum(1,valid.sum(1)//2)
        before=np.arange(valid.shape[1])[None,:]<cut[:,None]
        changed=x.copy()
        changed[:,:,0]=np.where(before,x[:,:,0],np.where(x[:,:,0]==1,-1,1))
        altered=m.run(changed,native=op)[0]
        check(np.array_equal(h[before],altered[before]),'postfix affected past')
        witness=dict(prefix_keys=int(before.sum()),width=int(h.shape[2]),suffix_inputs=int((~before).sum()),
                     original=digest(h[before]),flipped=digest(altered[before]))
    info=dict(valid_observations=int(valid.sum()),padded=int((~valid).sum()),filter_pairs=after_filter-initial,
        dense_pairs=after_dense-after_filter,suffix_check_pairs=pairs()-after_dense,suffix=witness,
        head=digest(m.head),ci_head=digest(ci.head),keys=digest(h[at]))
    return pred,h[at],info


def evaluate(rows,kernels,op,models,primary=True):
    idx=ids(rows)
    print('dense',len(rows),len(idx['k']),flush=True)
    pred,hidden,info=dense(rows,idx,op,models,primary)
    print('spectral',flush=True)
    n0=kernels.transitions
    for clock in CLOCKS:
        outputs=np.vstack([kernels.predict(s,clock) for s in rows])
        for i,name in enumerate(('spectrum','matched','uniform','unit')):
            pred[name+'_'+clock]=outputs[:,i]
    info['transitions_per_bank']=kernels.transitions-n0
    valid=idx['k']>0
    head=models[0].head[8]
    info['rows']={}
    for name in BLENDS:
        # Failure score is 1 - h @ readout, with the last coordinate equal to 1.
        edited=np.tile(np.float32(.25)*head,(len(hidden),1))
        edited[:,-1]+=np.float32(.75*(1-pred[name][valid]))
        score=np.full(len(valid),COLD)
        score[valid]=1.-np.einsum('ij,ij->i',hidden,edited).astype(float)
        formula=.25*pred['dense']+.75*pred[name]
        deviation=float(np.max(abs(score-formula)))
        check(deviation<2e-6 and digest(models[0].head)==info['head'],'readout edit')
        pred['blend_'+name]=score
        info['rows'][name]=dict(rows_sha256=digest(edited),max_formula_error=deviation)
    return idx,pred,info


def run(source,directory):
    a,b=panels()
    repos={s.repo for s in a}
    old={s.repo for s in b}
    overlap=dict(repos=sorted(repos&old),flows=len({(s.repo,s.workflow) for s in a}
                  &{(s.repo,s.workflow) for s in b}),runs=len({r for s in a for r in s.run}
                  &{r for s in b for r in s.run}))
    directory.mkdir(exist_ok=False)
    with TemporaryDirectory(dir=HERE) as tmp:
        op=Native(tmp)
        kernels=Kernels(tmp,source)
        models=load()
        details=dict(schema='hepta.offline.decay-comparison.v1',overlap=overlap,inputs=SOURCES,
            numpy=np.__version__,python=sys.version.split()[0],run_sha256=sha(HERE/'run.py'),
            timeline_sha256=sha(HERE/'timeline.py'),actions=0,gpu=False,retrospective=True)
        for name,rows in (('creation',a),('legacy',b)):
            idx,pred,info=evaluate(rows,kernels,op,models,name=='creation')
            result=summary(rows,idx,pred,None if name=='creation' else repos)
            path=directory/(name+'.npz')
            np.savez_compressed(path,**idx,**pred)
            details[name]=dict(results=result,build=info,artifact=sha(path))
            print(name,'saved',len(pred),'methods',flush=True)
        details['spectral']=kernels.report()
        details['dense_and_filter']=op.report
    (directory/'results.json').write_text(json.dumps(details,ensure_ascii=False,sort_keys=True,
                                                      indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('destination',type=Path)
    ap.add_argument('--source',type=Path,default=BASE/'analytic_target_20261229/RESULTS.portable_v2.json')
    args=ap.parse_args()
    run(args.source,args.destination)
