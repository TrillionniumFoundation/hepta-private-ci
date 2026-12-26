"""Public, seeded utility experiment. These draws must never be used to privatize real data."""
from privacy import *
N=4096
SEED=38107
FAMILY=3*5*2*3
def rounded(x):return round(float(x),8)
def exact(v,d,pay):
    a=odds(d)
    s=sum(map(int,v))
    h=threshold(a)
    ret=dict(h=h,s=s)
    for name,r in dict(central=prob(s,a),local=local_probability(v,a),certificate=tail(h-s,a)).items():
        record=dict(p=rounded(r))
        for idx,label in enumerate(['clean','extra']):
            left,right=map(int,pay[:,0,(1,3)[idx]])
            record[label]=rounded(left+r*(right-left))
        ret[name]=record
    return ret

def reference(pub,counts,saved):
    """Independent vectorized trainer must match all original full-noise leave-outs."""
    for drop in range(-1,4):
        merged=counts[np.arange(4)!=drop].sum(0)
        j=saved['models'][f'2/{drop}']
        assert np.array_equal(weight(merged[None])[0],j['confusion'])
        ref=j['rules']['4x0']
        rules=np.array(ref['forest'])[ref['book']]
        assert np.array_equal(pub.best(merged[None])[0],rules)
        for mode,row in zip(('original','joint'),pub.test(rules[None])[0]):
            assert row.tolist()==[ref['test'][mode][k] for k in ['success','clean','writes','extra','reads']]

def hist(pub,c,d,drop):
    # Mean and one-sided simultaneous bounds across 90 statistics. The seeded
    # NumPy generator approximates the ideal independent geometric experiment.
    rng=np.random.default_rng([SEED,d,drop+1])
    noise=rng.geometric(1/d,(2,N,6,6))
    draws=pub.test(pub.best(c.sum(0)+noise[0]-noise[1]))
    gap=math.sqrt(math.log(FAMILY/.05)/(2*N))
    baseline=pub.test(pub.rules)[0]
    out={}
    for m,label in enumerate(('original','joint')):
        clean=draws[:,m,1]
        extra=draws[:,m,3]
        better=clean>baseline[m,1]
        bounds=pub.dev[:,m].max(1).sum(0)-pub.dev[:,m].min(1).sum(0)
        out[label]=dict(clean_sum=int(clean.sum()),extra_sum=int(extra.sum()),improved=int(better.sum()),
            clean_lcb=math.floor(1e5*(clean.mean()-bounds[1]*gap))/1e5,
            extra_ucb=math.ceil(1e5*(extra.mean()+bounds[3]*gap))/1e5,
            improve_lcb=max(0,math.floor(1e5*(better.mean()-gap))/1e5))
    return out

def run():
    pub=Public()
    c,saved=load()
    validate(c)
    reference(pub,c,saved)
    v=pub.votes(c)
    pay=pub.test(pub.rules)
    assert np.array_equal(pay[:,0],pay[:,1]) and pay[1,0,1]>pay[0,0,1]
    result=dict(seed=SEED,n=N,family=FAMILY,votes=v.tolist(),counts=c.sum((1,2)).tolist(),
                rules=pub.rules.tolist(),pay=pay.tolist(),noiseless=pub.test(pub.best(c.sum(0)[None])).tolist(),protocols={})
    for d in DEN:
        eps=-math.log(float(odds(d)))
        r=dict(epsilon=rounded(eps),trials={})
        for drop in range(-1,4):
            copy=c.copy()
            if drop>=0:copy[drop]=0
            vec=pub.votes(copy)
            assert np.array_equal(vec,v*(np.arange(4)!=drop))
            row=exact(vec,d,pay)
            row['counts']=hist(pub,copy,d,drop)
            r['trials'][drop]=row
        result['protocols'][d]=r
    return result
if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
