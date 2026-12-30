"""Synthetic paragraphs only. Read the frozen classifier and distance weights."""
from pathlib import Path
import importlib.util,json,math,sys,hashlib
import numpy as np
from fractions import Fraction as F
from collections import Counter
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'span_cell'
spec=importlib.util.spec_from_file_location('frozen_span',OLD/'reader.py')
R=importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
K=R.PULSE
Q=R.B['scale']
B=np.asarray(R.B['basis'],dtype=np.int64)
STAGES=(*R.ARMS,'mixed_after','squared','convolved','padded','sentinel')


def features(para,query):
    """Reconstruct the seven original scores; fixed candidate and query features."""
    p=R.Passage(para)
    kind,labels=p.predict(query)
    terms=set(R.root(m.group()) for m in R.TOK.finditer(query) if R.useful(m.group()))
    m=np.array([t in terms for t in p.r])
    marks=np.flatnonzero(m)
    assert len(marks)>0
    w=np.zeros(len(m),dtype='f8')
    for h in marks:
        w[h]=(1.18 if p.w[h][0].isupper() else 1.)/math.sqrt(p.df[p.r[h]])
    s=np.asarray(p.s)
    I=np.arange(len(s))
    d0=np.maximum(p.i[:,None]-I[None,:],I[None,:]+1-p.j[:,None])
    d=np.maximum(0,d0-1)
    allowed=(d0>0)&(p.sent[:,None]==s)
    support=allowed[:,marks]*w[marks]
    total=support.sum(1)
    base=p.prior(kind).copy()
    for ix,(i,j) in enumerate(zip(p.i,p.j)):
        base[ix]-=2.5*m[i:j].sum()
        if kind=='other' and j<len(m) and m[j]:base[ix]+=.35
    logits=2*m-.20*d
    mass=allowed*np.exp(logits)
    attention=(mass[:,marks]*w[marks]).sum(1)/(1.+mass.sum(1))
    pulse=(K[:,np.minimum(128,d[:,marks])]*support*(d[:,marks]<=128)).sum(2)
    direct=(support/(1+.2*d[:,marks])).sum(1)
    constant=base+.85*total
    scores={'shape':base,'sentence':base+1.55*total,
        **{n:constant+1.85*x for n,x in zip(('flow','fast','theta'),pulse)},
        'distance':constant+1.85*direct,'attention':constant+4.6*attention}
    assert all(p.span[int(scores[n].argmax())]==o for n,o in zip(R.ARMS,labels))
    return p,w,constant,pulse,total,scores


def convolution(p,w):
    """Two ordinary FIR passes per sentence (one reversed)."""
    output=np.zeros((3,len(p.i)))
    sent=np.asarray(p.s)
    for g in sorted(set(p.s)):
        index=np.flatnonzero(sent==g)
        start=index[0]
        stop=index[-1]+1
        z=w[start:stop]
        for k,a in enumerate(K):
            left=np.r_[0.,np.convolve(z,a)[:len(z)]]
            right=np.r_[np.convolve(z[::-1],a)[:len(z)][::-1],0.]
            ii=np.flatnonzero(p.sent==g)
            output[k,ii]=left[p.i[ii]-start]+right[p.j[ii]-start]
    return output


def equivalent(p,w):
    """One pooled head with 258 fixed slots. Also an unpacked head plus sentinel ratio."""
    idx=np.arange(129)
    left=p.i[:,None]-1-idx
    right=p.j[:,None]+idx
    slots=np.c_[left,right]
    use=np.clip(slots,0,len(w)-1)
    legal=(use==slots)&(np.asarray(p.s)[use]==p.sent[:,None])
    x=w[use]*legal
    results=[]
    ratios=[]
    for k in K:
        kernel=np.r_[k,k]
        weight=kernel>0
        logits=np.full(258,-np.inf)
        logits[weight]=np.log(kernel[weight])
        # Fixed padding by zero-valued features, not masks in the denominator.
        masses=np.exp(logits-logits.max())
        norm=masses/masses.sum()
        result=(x*norm).sum(1)*kernel.sum()
        results.append(result)
        # Variable-length variant with a null key of unit mass and second channel 1.
        raw=np.exp(logits)[None,:]*legal
        denom=1+raw.sum(1)
        numerator=(raw/denom[:,None]*x).sum(1)
        ratios.append(numerator/(1/denom))
    return x,np.array(results),np.array(ratios)


def evaluate(doc,q):
    p,w,base,pulses,total,scores=features(doc,q)
    x,padded,rescaled=equivalent(p,w)
    convolved=convolution(p,w)
    diffs={}
    for name,vals in [('convolved',convolved),('padded',padded),('sentinel',rescaled)]:
        scores[name]=base+1.85*vals[0]
        diffs[name]=float(np.max(abs(vals-pulses)))
        assert diffs[name]<1e-13
    scores['mixed_after']=base+1.85*(5*pulses[1]+3*pulses[2])/8
    scores['squared']=base+1.85*(x*np.r_[K[0]**2,K[0]**2]).sum(1)
    choose={n:doc[slice(*p.span[int(scores[n].argmax())])] for n in STAGES}
    idx=[next(i for i,z in enumerate(p.span) if doc[slice(*z)]==value) for value in ('17','29')]
    u,v=idx
    pair={name:float(scores[name][u]-scores[name][v]) for name in STAGES}
    return dict(doc=doc,query=q,count=len(p.i),winner=choose,delta_17_minus_29=pair,
        total=[float(total[a]) for a in idx],max_abs_error=diffs)


def sent(value,dleft,dright=None,term='amber'):
    terms=[term]+['the']*dleft+[str(value)]
    if dright is not None:terms+=['the']*dright+['cedar']
    return ' '.join(terms)+'.'


def both(a,b):
    return sent(17,*a)+' '+sent(29,*b)


def synthetic():
    single='How many amber?'
    multi='How many amber cedar?'
    common='amber 17 cedar. cedar 29 amber.'
    cases={
      'static_strict':(sent(17,6,term='Amber')+' '+sent(29,0),single),
      'shape_sentence_tie':(both((1,),(0,)),single),
      'theta_turn':(both((0,),(1,)),single),
      'short_context':('amber 17. amber the 29.',single),
      'denominator':('amber 17 '+'the '*10+'. amber the 29.',single),
      'quant_order':(both((7,19),(9,12)),multi),
      'mixture_ambiguity':(both((0,12),(2,4)),multi),
      'roundoff_tie':(both((4,26),(7,9)),multi),
      'plateau':(both((54,),(53,)),single),
      'outside_kernel':(both((130,),(129,)),single),
      'order_ab':(common,'How many amber before cedar?'),
      'order_ba':(common,'How many cedar before amber?'),
      'sentence_barrier':('amber. 17. 29.',single)}
    r={name:evaluate(*example) for name,example in cases.items()}
    def winner(n,method):
        return r[n]['winner'][method]
    for name,one,two in [('static_strict','sentence','flow'),('shape_sentence_tie','shape','flow'),
            ('theta_turn','flow','theta'),('denominator','flow','attention'),
            ('quant_order','flow','mixed_after'),('mixture_ambiguity','squared','flow'),
            ('plateau','flow','distance'),('outside_kernel','flow','distance')]:
        assert winner(name,one)=='17' and winner(name,two)=='29',(name,one,two,r[name])
    assert winner('short_context','attention')=='17'
    for key in ('order_ab','order_ba','sentence_barrier'):
        assert set(r[key]['winner'].values())=={'17'}
    assert r['order_ab']['delta_17_minus_29']==r['order_ba']['delta_17_minus_29']
    return r


def intervals():
    f,h,t=B
    residual=8*f-5*h-3*t
    lower,upper=F(),F(1)
    lo=hi=None
    for d,(a,b,c) in enumerate(zip(f.tolist(),h.tolist(),t.tolist())):
        if b==c:
            assert abs(a-c)<=1
            continue
        L,U=sorted((F(a-c-1,b-c),F(a-c+1,b-c)))
        if L>lower:lo,lower=d,L
        if U<upper:hi,upper=d,U
    assert lower<F(5,8)<upper
    assert all(t>=0) and all(f>0) and all(h>=0)
    return dict(residual_nonzero=int(np.count_nonzero(residual)),
        residual_extrema=[int(residual.min()),int(residual.max())],
        lower=str(lower),upper=str(upper),lower_lag=lo,upper_lag=hi,
        nonincrease={s:bool((np.diff(row)<=0).all()) for s,row in zip(R.B['order'],B)},
        first_zero=[next((i for i,y in enumerate(row) if y==0),None) for row in B],
        peaks=[int(row.argmax()) for row in B])


def isolate():
    scale=1/math.sqrt(2)
    calibration=evaluate('amber '+'the '*129+'17. 29.','How many amber?')
    beta=calibration['delta_17_minus_29']['flow']
    assert abs(beta-.85)<1e-14
    q='How many amber?'
    counts=0
    errors=Counter()
    disagreement=Counter()
    closest={}
    for d in range(129):
        row=evaluate(both((d,),(129,)),q)
        counts+=row['count']
        for k,name in enumerate(('flow','fast','theta')):
            observed=row['delta_17_minus_29'][name]/(1.85*scale)
            assert round(observed*Q)==int(B[k,d])
            errors[name]=max(errors[name],abs(observed-K[k,d]))
        for name,val in row['max_abs_error'].items():
            errors[name]=max(errors[name],val)
            disagreement[name]+=int(row['winner'][name]!=row['winner']['flow'])
        if d in (0,1,44,45,128):
            closest[d]={a:row['delta_17_minus_29'][a] for a in ('flow','fast','theta')}
    return dict(count=129,candidates=counts,calibrated_beta=beta,errors=errors,
                disagreement=disagreement,representative=closest)


if __name__=='__main__':
    assert __debug__
    data=dict(intervals=intervals(),examples=synthetic(),calibration=isolate())
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(data,indent=1,sort_keys=True)+'\n')
