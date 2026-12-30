"""Recompute fixed object identity, numerical arrays, archive membership and conditional score mixtures.
No archive program, pickle, model checkpoint, database, or label fitting is executed.
"""
from pathlib import Path
from hashlib import sha1,sha256
from collections import Counter
import argparse,io,math,json,gzip,tarfile,zipfile,re
import numpy as np

def need(ok):
    if not ok:raise ValueError('verification failed')

def sha(data):return sha256(data).hexdigest()
def median(x):return float(np.median(x))

class Cache:
    def __init__(self,ids,cache):
        self.ids=ids
        self.root=cache
        self.used=set()
        self.bytes=0
    def get(self,key):
        oid=self.ids[key]
        need(re.fullmatch('[0-9a-f]{40}',oid))
        p=self.root/oid
        need(not p.is_symlink() and p.is_file() and p.stat().st_size<=3000000)
        raw=p.read_bytes()
        need(sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==oid)
        if oid not in self.used:
            self.used.add(oid)
            self.bytes+=len(raw)
        return raw
    def report(self,n):return json.loads(self.get('R'+str(n)))
    def arrays(self,n,expected=None,only=None):
        raw=self.get('P'+str(n))
        if expected:need(sha(raw)==expected)
        return arrays(raw,only)

def arrays(raw,only=None):
    with zipfile.ZipFile(io.BytesIO(raw))as arc:
        files=arc.infolist()
        names={x.filename for x in files}
        need(0<len(files)==len(names)<=128 and sum(x.file_size for x in files)<=30_000_000)
        need(all(re.fullmatch('[a-zA-Z0-9_.-]+[.]npy',x.filename)for x in files))
        out={}
        for f in files:
            k=f.filename[:-4]
            if only and k not in only:continue
            b=arc.read(f)
            shape,order,dtype=np.lib.format.read_array_header_1_0(io.BytesIO(b[8:])) if b[:8]==b'\x93NUMPY\x01\x00' else (None,None,None)
            need(shape is not None and dtype.kind in 'buif'and math.prod(shape)*dtype.itemsize<=len(b))
            x=np.load(io.BytesIO(b),allow_pickle=False)
            need(np.isfinite(x).all())
            out[k]=x
        return out

def mixture(u,v,counts,p):
    # Block probability under a hidden expert with transition probability p of staying.
    logw=np.log([.5,.5])
    nll=[]
    for hx,other in zip(u,v):
        g=logw-[hx,other]
        logmass=np.logaddexp(*g)
        nll.append(-logmass)
        logw=g-logmass if p==1 else np.log((1-p)+(2*p-1)*np.exp(g-logmass))
    nll=np.array(nll)
    if p==.5:need(np.allclose(nll,math.log(2)-np.logaddexp(-u,-v),rtol=0,atol=1e-10))
    if p==1:need(abs(nll.sum()-math.log(2)+np.logaddexp(-u.sum(),-v.sum()))<1e-6)
    baseline=u if u.sum()<=v.sum()else v
    switches=int(np.count_nonzero((u<v)[1:]!=(u<v)[:-1]))
    bound=(math.log(2)-(len(u)-1-switches)*math.log(p)-switches*math.log1p(-p))if p<1 else None
    oracle=float(np.minimum(u,v).sum())
    if bound is not None:need(nll.sum()-oracle<=bound+1e-5)
    fixed_bound=math.log(2)-(len(u)-1)*math.log(p)
    need(nll.sum()-baseline.sum()<=fixed_bound+1e-5)
    return dict(oracle_gap_nats=float(nll.sum()-oracle),oracle_switches=switches,
        path_bound_nats=bound,fixed_bound_nats=fixed_bound,stay=p,nll=float(nll.sum()/counts.sum()),ppl=math.exp(nll.sum()/counts.sum()),
        quarter_gains_nats=[float(x.sum())for x in np.array_split(baseline-nll,4)],
        gain_nats=float((baseline-nll).sum()))

def unknown_switch(u,v,counts):
    # Prior switch probability uniform on [0,1]. State contains current expert and
    # count of switches. At time t the mixing state depends only on earlier blocks.
    joint=np.log(np.array([[.5],[.5]]))
    scores=[]
    for t,loss in enumerate(zip(u,v)):
        if t:
            prior=np.full((2,t+1),-np.inf)
            switch=(np.arange(t)+1)/(t+1)
            prior[:,:t]=joint+np.log1p(-switch)
            prior[:,1:]=np.logaddexp(prior[:,1:],joint[::-1]+np.log(switch))
            joint=prior
        need(abs(float(np.exp(joint).sum())-1)<1e-10)
        joint=joint-np.array(loss)[:,None]
        peak=float(np.max(joint))
        logp=peak+math.log(float(np.exp(joint-peak).sum()))
        scores.append(-logp)
        joint-=logp
    B=len(scores)
    S=int(np.count_nonzero((u<v)[1:]!=(u<v)[:-1]))
    weight_bound=math.log(2*B)+math.log(math.comb(B-1,S))
    loss=math.fsum(scores)
    regret=loss-float(np.minimum(u,v).sum())
    fixed=loss-min(float(u.sum()),float(v.sum()))
    need(regret<=weight_bound+1e-5 and fixed<=math.log(2*B)+1e-5)
    return dict(nll=loss/counts.sum(),ppl=math.exp(loss/counts.sum()),gap_oracle=regret,
        gap_fixed=fixed,bound_oracle=weight_bound,bound_fixed=math.log(2*B))

def wiki(cache):
    data=cache.report(10544);controls=cache.report(10540);clock=cache.report(10543)
    a=cache.arrays(10512,data['raw_sha256'])
    b=cache.arrays(10418,controls['raw_sha256'])
    times=cache.arrays(10417,clock['raw_sha256'])
    counts=a['counts']
    need(len(counts)==1919 and np.all(counts[:-1]==128) and counts[-1]==64)
    total=int(counts.sum())
    base={};control={};timings={}
    for row in data['rows']:
        key=row['kind']+'_'+str(row['window'])
        v=a[key]
        nll=float(v.sum()/total);ppl=math.exp(nll)
        need(v.shape==counts.shape and np.all(v>=0)and row['targets']==total)
        need(abs(row['nll']-nll)<1e-10 and abs(row['ppl']-ppl)<1e-7)
        base[key]=dict(nll=nll,ppl=ppl)
    for row in controls['rows']:
        key='_'.join(str(row[k])for k in ['kind','position','local_attention_window','window'])
        v=b[key]
        need(v.shape==counts.shape and np.all(v>=0))
        nll=float(v.sum()/total)
        need(abs(row['nll']-nll)<1e-10)
        control[key]=nll
        if row['position']=='periodic'and row['local_attention_window'] is None:
            need(np.max(np.abs(v-a[row['kind']+'_'+str(row['window'])]))<1e-5)
    for row in clock['rows']:
        key='_'.join(str(row[k])for k in ['kind','window','repeat'])
        host=times[key+'_host_s'];dev=times[key+'_last15_device_s']
        need(len(host)==len(dev)==row['original_prompts'])
        need(abs(median(host)*1000-row['full_16_words_median_ms'])<1e-8)
        need(abs(median(dev)*1000/15-row['last15_ms_per_word'])<1e-8)
        timings.setdefault(key.rsplit('_',1)[0],[]).append(median(host)*1000)
    starts=[(128,128),(512,512),(2048,2048),(2048,128)]
    tests={}
    for i,j in starts:
        u=a['hx_'+str(i)];v=a['sdpa_'+str(j)]
        tests[f'hx{i}_sdpa{j}']=dict(hx_better=int(sum(u<v)),sdpa_better=int(sum(u>v)),
            hindsight_block_min_ppl=math.exp(np.minimum(u,v).sum()/total),
            uniform_switch=unknown_switch(u,v,counts),scores=[mixture(u,v,counts,p)for p in [.5,.75,.95,1.]])
    return dict(targets=total,groups=len(counts),base=base,control_nll=control,
        median_host_16_ms={k:median(v)for k,v in timings.items()},mixtures=tests)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('map',type=Path);p.add_argument('cache',type=Path)
    args=p.parse_args()
    cache=Cache(json.loads(args.map.read_text()),args.cache)
    result=wiki(cache)
    # Compare protocol identities, independently of any execution of old sources.
    source=cache.get('S3').decode('utf8')
    required=("x=F.pad(a[:-1]","y=F.pad(a[1:]", "losses=np.concatenate(lossvals);assert len(losses)==N",
              "reshape(-1,128).sum(1)","totals[key]=blocks","counts=np.minimum(128,")
    need(all(s in source for s in required))
    result['source_columns']=len(required)
    result['source_hashes']={str(i):sha(cache.get('S'+str(i)))for i in range(9)}
    v=cache.report(10541)['rows']['longHX_SDPA:887']
    result['upstream_validation_fit']={k:v[k]for k in ['left','right','global_right_weight','validation_nll']}
    result['upstream_other_validation_models']=len(cache.report(10542)['rows'])
    need(len(cache.used)==len(cache.ids))
    result['unique']=len(cache.used);result['bytes']=cache.bytes
    # Decimal scores rounded for reproducibility across libm implementations.
    def finite(x):
        if isinstance(x,float):return round(float(x),8)
        if isinstance(x,dict):return {k:finite(v)for k,v in x.items()}
        if isinstance(x,list):return list(map(finite,x))
        return x
    print(json.dumps(finite(result),indent=1,sort_keys=True,allow_nan=False))
if __name__=='__main__':main()
