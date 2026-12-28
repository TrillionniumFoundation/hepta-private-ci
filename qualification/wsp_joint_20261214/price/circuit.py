"""Component-level intervention and paired missing-label extrema on actual coupled candidates."""
from coupled import audit, Archive, Path, sys, require, np
from price import Pairs
from scipy.special import log_softmax, softmax
import csv
import itertools
import json
import tempfile


class Retained(Archive):
    def preview(self,d1,d3,limit):
        z,meta=super().preview(d1,d3,limit)
        self.history[meta['candidate']]=(d1.copy(),d3.copy(),z.copy(),meta)
        return z,meta


def metrics(y,z):
    i=np.flatnonzero(y>=0)
    j=Pairs(np.zeros_like(y),y)
    return np.array([j.loss(z),-log_softmax(z[i],axis=1)[np.arange(len(i)),y[i]].sum(),
                    float(np.sum(z[i].argmax(1)==y[i]))])


def summarize(a,images):
    raw={k:[] for k in images}
    filled={k:[] for k in images}
    cnt=[]
    states=1
    for day in a.days[3:]:
        ok=a.day==day
        y=a.y[ok].copy()
        missing=y<0
        cnt.append((int((~missing).sum()),len(y)))
        for k,z in images.items():
            raw[k].append(metrics(y,z[ok]))
        assignments=list(itertools.product(range(7),repeat=int(missing.sum())))
        states*=len(assignments)
        for k,z in images.items():
            choices=[]
            for labels in assignments:
                y[missing]=labels
                choices.append(metrics(y,z[ok]))
            filled[k].append(np.array(choices))
    assert states==117649 and sum(x[0] for x in cnt)==226
    divisor=np.array([6,226,1])
    total=np.array([6,232,1])
    out=dict(rows=cnt,label_completions=states,columns=['pair_loss','NLL','hits'],
             metrics={k:(np.sum(v,axis=0)/divisor).tolist() for k,v in raw.items()})
    for name in ['direct','adam_pair','adam_ce']:
        out[name+'_interaction']=np.round((np.array(out['metrics'][name+'_both'])-
           np.array(out['metrics'][name+'_first'])-np.array(out['metrics'][name+'_last'])+
           np.array(out['metrics']['source'])),14).tolist()
    for k,ref in [('direct_both','source'),('direct_both','adam_pair_both'),
                  ('direct_both','adam_ce_both'),('direct_both','direct_last'),
                  ('direct_both','prior76')]:
        change=np.array(raw[k])-np.array(raw[ref])
        choices=[u-v for u,v in zip(filled[k],filled[ref],strict=True)]
        low=np.stack([d.min(0) for d in choices])
        high=np.stack([d.max(0) for d in choices])
        known_scale=np.array([[1,n,1] for n,m in cnt])
        def omit(amount):
            # Largest possible edited-minus-reference losses over arbitrary completions.
            # Pair loss is day weighted. NLL is row weighted. Inputs are shared.
            results=[]
            for keep in itertools.combinations(range(6),6-amount):
                bound=high[list(keep),:2].sum(0)
                results.append(bound/[len(keep),sum(cnt[i][1] for i in keep)])
            return np.max(results,axis=0).tolist()
        out[k+'_minus_'+ref]=dict(known=(change.sum(0)/divisor).tolist(),
              known_by_day=(change/known_scale).tolist(),
              min_all=(low.sum(0)/total).tolist(),max_all=(high.sum(0)/total).tolist(),
              max_losses_after_removing_1=omit(1),max_losses_after_removing_2=omit(2))
    return out


def main(path):
    a=Retained(path)
    a.history={}
    with tempfile.TemporaryDirectory() as dest:
        audit(a,Path(dest))
        original=Path(__file__).with_name('results')/'coupled.csv'
        require((Path(dest)/'coupled.csv').read_bytes()==original.read_bytes(),'coupled reproduction')
    fit=(a.day<a.days[2])&(a.y>=0)
    hist=np.log(np.bincount(a.y[fit],minlength=7)+.5)
    images=dict(source=a.z0,prior76=np.broadcast_to(hist,a.z0.shape))
    variants={}
    with original.open() as f:
        experiments=list(csv.DictReader(f))
    for r in experiments:
        if r['support']!='joint16': continue
        k=r['method']
        u,v,z,meta=a.history[r['candidate']]
        require(meta['n1']==256 and meta['n3']==768,'joint support')
        images[k+'_both']=z
        for name,x,y,n in [('first',u,a.l-a.p,256),('last',a.L-a.P,v,768)]:
            az,record=a.preview(x,y,a.r3)
            require(record['n1']+record['n3']==n,'support')
            require((record['n1']==0)==(name=='last'),'layer drift')
            images[k+'_'+name]=az
            variants[k+'_'+name]=dict(words=n,digest=record['candidate'])
    assert a.nundo==12
    def affine(z):
        return np.log(a.beta+a.alpha*softmax(z,axis=1))
    raw=summarize(a,images)
    for r in experiments:
        if r['support']=='joint16':
            np.testing.assert_allclose(raw['metrics'][r['method']+'_both'],
                list(map(float,[r['test_pair'],r['test_nll'],r['test_hits']])),atol=1e-12,rtol=0)
    return dict(source_sha256=meta_source(a.raw),previews=a.nundo,reverted=a.nundo,
                extra_interventions=variants,raw=raw,
                fixed_v8_sensitivity=summarize(a,{k:affine(z) if k!='prior76' else z for k,z in images.items()}))


def meta_source(raw):
    import hashlib
    return hashlib.sha256(raw).hexdigest()


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(main(Path(sys.argv[1])),indent=2,allow_nan=False))
