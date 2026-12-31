"""Independent six-word aggregate scorer. No model, baseline or corpus I/O."""
from collections import Counter
from fractions import Fraction
from math import comb, lcm
import numpy as np

VOCAB=(4,4,4,25,10,4)
FOUR=(0,1,3,4)
HEADS=('six','four','command','color','preposition','letter','digit','adverb')
H0={(50,50):11}
H1={(50,50):8,(20,30):1,(40,50):1}
DEV={(50,50):32,(51,49):1}

def require(condition,message):
    if not condition:raise ValueError(message)

def _integer(raw,shape):
    a=np.asarray(raw)
    require(a.shape==shape and a.dtype.kind in 'iu','integer array shape')
    require(int(a.min())>=-1 and int(a.max())<=2147483647,'integer width')
    return a.astype(np.int64,copy=False)

def _grammar(y):
    good=((y>=0)&(y<VOCAB)).all(1)
    require((good|(y==-1).all(1)).all(),'unsupported or partial grammar row')
    return good

def _profile(data,rem,profile):
    sp,mode=data[:,:2].T
    require(np.all(sp>=0) and np.isin(sp%5,rem).all(),'speaker split')
    require(np.isin(mode,[0,1]).all(),'condition')
    people,index=np.unique(sp,return_inverse=True)
    c=np.bincount(index*2+mode,minlength=2*len(people)).reshape(-1,2)
    require(Counter(map(tuple,c.tolist()))==Counter(profile),'per-speaker deficit mismatch')

def _sign(changes):
    w=int(np.count_nonzero(changes>0));r=int(np.count_nonzero(changes<0))
    n=w+r
    p=min(Fraction(1,1),Fraction(2*sum(comb(n,k) for k in range(min(w,r)+1)),2**n))
    return dict(positive=w,negative=r,tie=len(changes)-n,nonzero=n,
                numerator=p.numerator,denominator=p.denominator,p=float(p))

def _ratio(x,n):return x/n if n else None

def _cell(idx,truth,valid,seen,filled,hits,added,names,a,b):
    people,index,counts=np.unique(truth[idx,0],return_inverse=True,return_counts=True)
    n=len(index);ns=len(people);width=len(names)
    obs=hits[idx]
    totals=np.zeros((ns,width,len(HEADS)),dtype=np.int64)
    np.add.at(totals,index,obs)
    full=totals.sum(axis=0)
    # The LCM in seen/unseen subgroups may exceed int64, hence Python integers.
    base=lcm(*map(int,counts))
    weights=[base//int(t) for t in counts]
    common=ns*base
    values=totals.tolist()
    m=[[sum(w*block[arm][metric] for w,block in zip(weights,values))
        for metric in range(len(HEADS))] for arm in range(width)]
    answered=filled[idx].sum(axis=0)
    known=int(valid[idx].sum());covered=int(seen[idx].sum())
    out=dict(n=n,speakers=ns,known=known,unscorable=n-known,missing_nominal=int(added[idx].sum()),
             seen=covered,unseen=known-covered,arms={},pair={})
    for j,name in enumerate(names):
        word=full[j]
        row=dict(answered=int(answered[j]),refused=n-int(answered[j]),
                 matched_slots=int(word[2:].sum()),all_slots=n*6,
                 slot_accuracy=_ratio(int(word[2:].sum()),n*6))
        for t,head in enumerate(HEADS):
            correct=int(word[t]);macro=_ratio(m[j][t],common)
            row[head]=dict(correct=correct,accuracy=_ratio(correct,n),speaker_macro=macro)
        out['arms'][name]=row
    for t,head in enumerate(HEADS):
        joint=int((obs[:,a,t]&obs[:,b,t]).sum())
        gain=int(full[b,t])-joint;loss=int(full[a,t])-joint
        sign=_sign(totals[:,b,t]-totals[:,a,t])
        out['pair'][head]=dict(both_correct=joint,both_wrong=n-joint-gain-loss,
            gains=gain,losses=loss,net=gain-loss,accuracy_delta=_ratio(gain-loss,n),
            speaker_macro_delta=_ratio(m[b][t]-m[a][t],common),
            macro_increased=bool(m[b][t]>m[a][t]),speaker_sign=sign)
    return out

def _view(truth,valid,seen,filled,hits,added,names,a,b):
    data={}
    for key,mask in [('hold0',truth[:,0]%5==0),('hold1',truth[:,0]%5==1),
                     ('combined',np.ones(len(truth),bool))]:
        groups={'all':mask,'p':mask&(truth[:,1]==0),'l':mask&(truth[:,1]==1),
                'seen':mask&seen,'unseen':mask&valid&~seen,'unknown':mask&~valid}
        data[key]={k:_cell(idx,truth,valid,seen,filled,hits,added,names,a,b)
                   for k,idx in groups.items()}
    main={}
    for key in ('hold0','hold1'):
        g=data[key]['all']['pair']['six']
        main[key]=dict(accuracy_up=g['net']>0,macro_up=g['macro_increased'])
    s=data['combined']['all']['pair']['six']['speaker_sign']
    significance=20*s['numerator']<s['denominator']
    main['combined_sign']=s
    main['sign_below_0_05']=significance
    main['passed']=all(main[k]['accuracy_up'] and main[k]['macro_up'] for k in ('hold0','hold1')) and significance
    data['primary']=main
    return data

def score(truth,predictions,dev,reference,challenger):
    """Call on hold0 then hold1. The caller also pins the ordered roster digests."""
    truth=_integer(truth,(2040,8))
    dev=_integer(dev,(3300,8))
    _profile(truth[:1100],[0],H0)
    _profile(truth[1100:],[1],H1)
    _profile(dev,[2,3,4],DEV)
    valid=_grammar(truth[:,2:])
    in_dev=_grammar(dev[:,2:])
    require(isinstance(predictions,dict) and predictions and
            all(isinstance(k,str) and k for k in predictions),'prediction arm names')
    names=list(predictions)
    require(reference in names and challenger in names and reference!=challenger,'comparison')
    a=names.index(reference);b=names.index(challenger)
    values=[];answered=[]
    for name in names:
        y=_integer(predictions[name],(2040,6))
        values.append(y);answered.append(_grammar(y))
    filled=np.stack(answered,axis=1)
    slots=(truth[:,None,2:]==np.stack(values,axis=1))&valid[:,None,None]&filled[:,:,None]
    hits=np.concatenate([slots.all(2,keepdims=True),slots[:,:,FOUR].all(2,keepdims=True),slots],axis=2)
    phrases=set(map(tuple,dev[in_dev,2:].tolist()))
    seen=np.fromiter((tuple(row) in phrases for row in truth[:,2:].tolist()),dtype=bool,count=2040)
    require(not (seen&~valid).any(),'impossible coverage')
    ordinary=_view(truth,valid,seen,filled,hits,np.zeros(2040,bool),names,a,b)
    extra=[]
    for person in np.unique(truth[:,0]):
        for mode in (0,1):
            size=int(np.sum((truth[:,0]==person)&(truth[:,1]==mode)))
            require(0<=size<=50,'non-deficit holdout')
            extra.extend([[int(person),mode]+[-1]*6]*(50-size))
    require(len(extra)==60,'deficit count')
    padded=np.vstack([truth,np.asarray(extra,dtype=np.int64)])
    nominal=_view(padded,np.r_[valid,np.zeros(60,bool)],np.r_[seen,np.zeros(60,bool)],
                  np.pad(filled,((0,60),(0,0))),np.pad(hits,((0,60),(0,0),(0,0))),
                  np.arange(len(padded))>=2040,names,a,b)
    for fold in ('hold0','hold1','combined'):
        for group in ('all','p','l','seen','unseen','unknown'):
            left=ordinary[fold][group];right=nominal[fold][group]
            for name in names:
                require(all(left['arms'][name][k]['correct']==right['arms'][name][k]['correct'] for k in HEADS),
                        'changed numerator')
            for head in HEADS:
                lv=left['pair'][head];rv=right['pair'][head]
                for key in ('gains','losses','net','both_correct'):
                    require(lv[key]==rv[key],'changed pair count')
                if group in ('all','p','l'):
                    require(lv['speaker_sign']==rv['speaker_sign'],'changed speaker sign')
    return dict(reference=reference,challenger=challenger,
                four_indices=list(FOUR),dev_rows=len(dev),dev_valid=int(in_dev.sum()),
                dev_unique_complete=len(phrases),actual=ordinary,nominal=nominal,
                both_pass=ordinary['primary']['passed'] and nominal['primary']['passed'])
