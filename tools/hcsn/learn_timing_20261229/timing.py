"""Post-hoc identifiability. Permutations use only closed training prefixes."""
from pathlib import Path
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import argparse
from collections import defaultdict
from itertools import permutations
import json
import struct
import sys
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_timing_20261229'
sys.path.insert(0,str(HERE.parent/'learn_guard_20261229'))
from cross import cross
from bounded import INDEX,q24,toward_zero
from run import read_panels,trace,edit,sha,check,Q,F,clip
import numpy as np

PLAN='1541052f63e01bc01c2ecc5c7df529615cd7320f0b53163a005e04118473c1db'
PERMS=np.array(list(permutations(range(7))),dtype=np.int64)
REVERSE=5039
SHIFT=int(np.flatnonzero(np.all(PERMS==np.roll(np.arange(7),-3),axis=1))[0])


def trust(x):
    a=x.clip(-Q//4,Q//4)
    total=abs(a).sum(axis=1)
    ix=total>Q//2
    a[ix]=np.sign(a[ix])*((abs(a[ix])*(Q//2))//total[ix,None])
    return a


def all_orders(g,error):
    check(g.shape[0]==7 and error.shape==(7,) and max(abs(g).sum(1))<=3*Q,'group size')
    # Operands fit the exact mantissa. Both divisions are powers of two.
    l=np.rint(g/8).astype('<i8')
    table=np.rint(l[:,None,:]*error[None,:,None]/Q).astype('<i8')
    totals=sum(table[j,PERMS[:,j]] for j in range(7))
    delta=trust(totals)
    check(np.array_equal(PERMS[0],np.arange(7)) and len(totals)==5040,'orders')
    return l,totals,delta


def describe(totals,delta):
    fields={}
    for name,matrix in [('before',totals),('after',delta)]:
        gap=abs(matrix[1:]-matrix[0]).sum(axis=1)
        fields[name+'_exact_other']=int((gap==0).sum())
        fields[name+'_l1_max']=int(gap.max())
        fields[name+'_l1_sum']=int(gap.sum())
        fields[name+'_l1_min']=int(gap.min())
        fields[name+'_unique']=int(len(np.unique(matrix,axis=0)))
    return fields


def lift(point,base,legacy):
    if legacy:
        a,b=point
        return np.array([a+(2*float(base[-1])-1)*b]+(2*b*base[:-1].astype(float)).tolist())
    return point


def evaluate(g,error,base,h,rows,deltas,rates,predictions,y,legacy,repo,indices):
    l,raw,all_delta=all_orders(g,error)
    check(np.array_equal(all_delta[indices],deltas),'actual credit')
    orders=describe(raw,all_delta)
    fields=[]
    for pos,index in enumerate(indices[1:],start=1):
        err=error-error[PERMS[index]]
        check(int(err.sum())==0,'residual sum')
        offset=l-l.mean(0)
        innovation=(l.T@err)/Q
        check(np.allclose(offset.T@err/Q,innovation,atol=1e-7,rtol=0),'centered contrast')
        cauchy=np.sqrt((offset**2).sum(0))*np.linalg.norm(err.astype(float))/Q
        check(np.all(abs(innovation)<=cauchy+1e-7),'Cauchy')
        raw_gap=raw[0]-raw[index]
        rounding=abs(raw_gap-innovation)
        check(np.max(rounding)<=7,'paired rounding')
        zero=bool(np.array_equal(l,l[PERMS[index]]) or not np.any(err))
        check(not zero or not np.any(raw_gap),'constant within cycles')
        clipped=raw[[0,index]].clip(-Q//4,Q//4)
        projected=bool(np.any(abs(clipped).sum(1)>Q//2))
        raw_l1=int(abs(raw_gap).sum())
        diff=deltas[0]-deltas[pos]
        l1=int(abs(diff).sum())
        common_round=np.where(np.all(l==l[PERMS[index]],axis=0),0.,7.)
        l1_cert=float((abs(innovation)+common_round).sum())
        if projected:
            l1_cert=min(float(Q),2*l1_cert+2*len(diff))
        check(l1<=l1_cert+1e-7,'trust certificate')
        a,b=float(rates[0]),float(rates[pos])
        fixed=min(a,b)*diff
        branch=(a-b)*(deltas[0] if a>b else deltas[pos])
        check(np.array_equal(fixed+branch,a*deltas[0]-b*deltas[pos]),'amplitude')
        x=h.astype(float)/Q
        if legacy:
            v=np.column_stack((np.ones(len(h)),x))
            u=np.column_stack((np.ones(len(h)),2*x@base[:-1].astype(float)+(2*float(base[-1])-1)))
            active=np.r_[1024,np.arange(1024)]
        else:
            v=np.column_stack((np.ones(len(h)),x[:,INDEX[1:]]))
            u=v
            active=INDEX
        row_delta=q24(rows[0])[active]-q24(rows[pos])[active]
        exact=lift(fixed+branch,base,legacy)
        float_residual=row_delta-exact
        check(np.max(abs(float_residual))<=9.000001,'serialization bound')
        m=u@fixed
        switch=u@branch
        tail=v@float_residual
        direct=v@row_delta
        check(np.allclose(m+switch+tail,direct,atol=1e-6,rtol=0),'post-materialization decomposition')
        u_max=abs(u).max(axis=1)
        upper=u_max*(min(a,b)*l1_cert+abs(a-b)*Q/2)+9*abs(v).sum(axis=1)
        check(np.all(abs(direct)<=upper+1e-6),'analytic movement')
        z=predictions[:,0]
        zp=predictions[:,pos]
        check(np.all(abs(z-zp)<=np.ceil(abs(direct))), 'toward-zero bound')
        p=z.clip(0,Q)/Q
        q=zp.clip(0,Q)/Q
        labels=y[9:16]
        change=(p-labels)**2-(q-labels)**2
        eps=np.minimum(1.,np.ceil(np.abs(direct))/Q)
        coarse=np.minimum(1.,np.ceil(upper)/Q)
        check(np.all(abs(change)<=eps*(2-eps)+1e-15) and np.all(eps<=coarse+1e-15),'Brier bound')
        joint=(p==q)&((p==0)|(p==1))
        check(not joint.any() or np.all(change[joint]==0),'joint clipping')
        components=dict(raw_diff=bool(np.any(raw_gap)),post_diff=bool(np.any(diff)),
            covariance_nonzero=bool(np.any(innovation)),
            covariance_sufficient=bool(np.any(abs(innovation)>7)),rounding_peak=float(rounding.max()),
            cauchy_sum=float(cauchy.sum()),innovation_l1=float(abs(innovation).sum()),
            after_trust_l1=l1,before_trust_l1=raw_l1,post_trust_bound=l1_cert,
            constant_by_cycle=zero,global_projection=projected,
            group_projection=bool(np.any(clipped!=raw[[0,index]])),
            scale_branch=a!=b,serialized_diff=bool(np.any(row_delta)),coefficient_gap_l1=int(abs(row_delta).sum()),
            same_prefix_bit=bool(np.ptp(y[:8])==0),visible=bool(np.any(p!=q)),
            tied_loss=bool(abs(change.mean())<=1e-10))
        event=dict(fixed=abs(m)/Q,branch=abs(switch)/Q,serialization=abs(tail)/Q,
            raw_movement=abs(z-zp)/Q,after_clip=abs(p-q),loss=change,
            exact_movement_bound=eps,analytic_movement_bound=coarse,
            analytic_loss_bound=coarse*(2-coarse),realized_row_loss_bound=eps*(2-eps),same_endpoint=joint)
        fields.append(dict(owner=repo,stream=components,event=event))
    return orders,fields


def aggregate(records,mask):
    event={key:np.stack([r['event'][key] for r in records])[mask] for key in records[0]['event']}
    if not len(event['loss']):
        return dict(events=0)
    return dict(events=len(event['loss']),raw_equal=int((event['raw_movement']==0).sum()),
                clipped_equal=int((event['after_clip']==0).sum()),same_endpoint=int(event['same_endpoint'].sum()),
                paired_win=int((event['loss']<0).sum()),paired_loss=int((event['loss']>0).sum()),
                mean_abs_brier=float(abs(event['loss']).mean()),
                peak_brier_bound=float(event['realized_row_loss_bound'].max()),
                means={k:float(v.mean()) for k,v in event.items() if k!='same_endpoint'})


def stats(records):
    summaries={}
    for key,value in records[0]['stream'].items():
        group=np.array([r['stream'][key] for r in records])
        if isinstance(value,bool):
            summaries[key]=int(group.sum())
        else:
            summaries[key]=dict(mean=float(group.mean()),peak=float(group.max()))
    flags=[r['stream'] for r in records]
    all_events=np.ones((len(records),7),dtype=bool)
    endpoint=np.stack([r['event']['same_endpoint'] for r in records])
    layers=dict(all=aggregate(records,all_events),same_endpoint=aggregate(records,endpoint),
                other=aggregate(records,~endpoint))
    for key in ('same_prefix_bit','scale_branch'):
        selected=np.array([f[key] for f in flags])[:,None]&all_events
        layers[key]=aggregate(records,selected)
        layers['without_'+key]=aggregate(records,~selected)
    by_repo=defaultdict(list)
    for item in records:
        by_repo[item['owner']].append(float(item['event']['loss'].mean()))
    signed=np.array([np.mean(v) for v in by_repo.values()])
    return dict(streams=len(records),repos=len(by_repo),counts_and_envelopes=summaries,
        bands=layers,paired_minus_misaligned=float(signed.mean()),win=int((signed< -1e-10).sum()),
        tied=int((abs(signed)<=1e-10).sum()),loss=int((signed>1e-10).sum()))


def summarize(info,names):
    summary={}
    groups=[r[0] for r in info]
    for arm in ('before','after'):
        def field(k):
            return np.array([item[arm+'_'+k] for item in groups])
        summary[arm]=dict(streams=len(groups),orders_per_stream=5040,alternative_orders=len(groups)*5039,
            all_equal_streams=int((field('exact_other')==5039).sum()),
            no_other_equal_streams=int((field('exact_other')==0).sum()),
            alternate_equal_total=int(field('exact_other').sum()),min_unique=int(field('unique').min()),
            max_unique=int(field('unique').max()),mean_unique=float(field('unique').mean()),
            mean_l1_q24=float(field('l1_sum').sum()/(len(groups)*5039)),
            min_l1_q24=int(field('l1_min').min()),max_l1_q24=int(field('l1_max').max()))
    return dict(enumeration=summary,comparisons={name:stats([r[1][k] for r in info])
                for k,name in enumerate(names)})


def first(repo,packet,capture=None):
    raw=packet.read_bytes()
    ref=json.loads((OUT.parent/'hcsn_learn_real_20261229/RESULT.json').read_bytes())
    check(sha(raw)==ref['physical']['packet_sha256'],'first packet')
    repos,times,y=read_panels(repo)
    heads=np.frombuffer(raw[42:42+28*1025*4],dtype='<f4').reshape(28,1025)
    base=heads[8]
    off=42+28*1025*4
    dictionary=np.frombuffer(raw[off:off+349*4096],dtype='<i4').reshape(349,1024).astype('<i8')
    off+=349*4096
    info=[]
    for n in range(92):
        indices=[]
        scores=[]
        for j in range(16):
            t,bit,key=struct.unpack_from('<QBH',raw,off+j*123)
            check(t==times[n][j] and bit==y[n,j],'first stream')
            indices.append(key)
            scores.append(struct.unpack_from('<28i',raw,off+j*123+11))
        read=off+16*123
        changes=np.array(struct.unpack_from('<12i',raw,read)).reshape(6,2)[:2]
        posterior=np.array(struct.unpack_from('<48i',raw,read+48)).reshape(8,6)[:7,:2]
        states=trace(times[n][:8],scores[:8])
        g=np.array([[Q,2*clip(toward_zero(z[8],F))-Q] for z in states[:7]])
        err=np.array([Q*y[n,k+1]-clip(scores[k][8]) for k in range(7)])
        h=dictionary[indices[8:15]]
        rows=np.stack([edit(base,c) for c in changes])
        m=Q*q24(rows[:,-1])+h@q24(rows[:,:-1]).T
        check(np.array_equal(np.sign(m)*(abs(m)//Q),posterior),'first posterior')
        if capture:
            capture(repos[n],y[n],g,err,h,base,rows[0],posterior[:,0],None,None)
        info.append(evaluate(g,err,base,h,rows,changes,[1,1],posterior,y[n],True,repos[n],[0,REVERSE]))
        off+=13476
    check(off==len(raw),'packet')
    report=summarize(info,['reverse'])
    compare(report,ref)
    return report


def compare(report,ref):
    for name,actual in report['comparisons'].items():
        control=ref['evaluation']['comparisons'][name]
        check(abs(actual['paired_minus_misaligned']+control['gain'])<1e-13,'fixed results')
        check((actual['win'],actual['tied'],actual['loss'])==(control['win'],control['tie'],control['loss']),
              'winner identities')


def second(repo,weights,capture=None):
    info=[]
    def audit(repos,y,heads,h,scores,pre,e,updates,shifts,bounds,rows,posterior):
        for n in range(92):
            err=np.array([Q*y[n,k+1]-clip(scores[n,k,8]) for k in range(7)])
            indices=[0,2,3]
            rates=[0 if k<0 else 2.**(-k) for k in shifts[n,indices]]
            check(np.array_equal(e[n,0],e[n,2]) and np.array_equal(e[n,0],e[n,3]),'action eligibility')
            if capture:
                capture(repos[n],y[n],e[n,0],err,q24(h[n,8:15]),heads[8],rows[n,0],
                        posterior[n,:7,0],q24(h[n,:8]),scores[n,:8,8])
            info.append(evaluate(e[n,0],err,heads[8],q24(h[n,8:15]),rows[n,indices],updates[n,indices],
                rates,posterior[n,:7][:,indices],y[n],False,repos[n],[0,REVERSE,SHIFT]))
    measured=cross(repo,weights,audit)
    previous=OUT.parent/'hcsn_learn_guard_20261229'
    check(measured==json.loads((previous/'CROSS.json').read_bytes()),'frozen C++ match')
    result=summarize(info,['reverse','shift'])
    compare(result,json.loads((previous/'RESULT.json').read_bytes()))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('weights',type=Path)
    parser.add_argument('packet',type=Path)
    args=parser.parse_args()
    check(sha((OUT/'PLAN.md').read_bytes())==PLAN,'scope')
    result=dict(plan=PLAN,retrospective=True,changed_selection=False,
        first=first(args.repo,args.packet),second=second(args.repo,args.weights))
    print(json.dumps(result,sort_keys=True,indent=2))
