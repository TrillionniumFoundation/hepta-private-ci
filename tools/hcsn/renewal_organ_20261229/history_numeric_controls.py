#!/usr/bin/env python3
"""CPU-only audit. Inputs are research data, never executable. Uses the pinned v2 format reader."""
import argparse, collections, hashlib, json, math, runpy
from pathlib import Path
import numpy as np

V2='c98d33fd1782c3c3c15b4021cfe45bd19aafc6354dab3805c1e69fe8b4d1e572'
INDEX='7b9d1bdecaf4ac0d91ca510fec1e0cfdf2fbef8a9f6ae3f73643574bef7de42c'
QUEUE='3171f1be543d18cce066378a767760b501feed74148b362d9dbd257adcb40f39'
RECORDS={
'cases':['ce69365c110c927b1684634fb142a8a91d018607','projective_stem/cases_v2.json'],
'weights':['9e8db735a4e5dc73ca4b805775cccfb1e138d3de','projective_stem/weights_v2/manifest.json'],
'fixture':['e79d265fc4d2341685ce8e638ccc5b9b5ccdbabd','dense_integration/fixture_v1.json']}
BASE='research/hcsn_direct_programmed_20261227/r2/dynamics/'
TIP='f96ac595e14585f6d0046560e5a5497211817065'
Q,D=2**24,2**56

def check(condition,reason):
    if not condition:raise ValueError(reason)
def digest(buf):return hashlib.sha256(buf).hexdigest()
def pinned(p,h):
    x=p.read_bytes()
    check(digest(x)==h,'source digest')
    return x
def err(a,b):return float(np.max(np.abs(np.asarray(a,dtype=float)-np.asarray(b,dtype=float))))
def neq(a,b):
    check(np.shape(a)==np.shape(b),'shape mismatch')
    return int(np.count_nonzero(np.asarray(a)!=np.asarray(b)))
def scalar(current,a,o):
    # Independent two-state CTMC closed form.
    b=(.1,1.)[a]
    t=(.4,.8)[a]
    p=current+(.5-(.5+b)*current)*(-math.expm1(-(.5+b)*t)/(.5+b))
    l=(.85,.15)[o]*(1-p)
    r=(.2,.8)[o]*p
    return r/(l+r),l+r
def roots(p,cost,remaining,depth):
    # Integer ledger, action order stop/hold/emit. Stop remains a recovery choice when overspent.
    result=[0.,None,None]
    if depth:
        for a in (0,1):
            left=remaining-int(cost[a])
            if left<0:continue
            future=0.
            for o in (0,1):
                post,prob=scalar(p,a,o)
                next_values=roots(post,cost,left,depth-1)
                future+=prob*max(x for x in next_values if x is not None)
            gross=(.02+.33*p,1.25*p)[a]
            result[a+1]=gross-cost[a]/D+math.exp(-(.04,.08)[a])*future
    return result
def choose(rs):
    return max(range(3),key=lambda j:-2*Q if rs[j] is None else round(rs[j]*Q/4))

def reconstruct_params(w):
    from itertools import product
    event=np.empty((2,2,2,2))
    for a,o,i in product((0,1),repeat=3):
        p,q=scalar(i,a,o)
        event[a,o,i]=[(1-p)*q,p*q]
    errors={'event_weights':err(event,w['event_weights'])}
    units=[[int(float(c)*D)for c in row] for row in w['action_cost']]
    errors['cost_slots']=neq(units,w['action_cost_units'])
    valid=0;cost_bad=act_bad=mask_bad=0;alpha_bad=0.
    for j,cost in enumerate(units):
        policies=[(np.zeros(2),0,2)]
        for h in range(4):
            if h:
                nxt=[(np.zeros(2),0,2)]
                for a in (0,1):
                    base=np.array(((.02,.35),(0.,1.25))[a])-cost[a]/D
                    for (v,b,_),(u,c,_)in product(policies,repeat=2):
                        future=event[a,0]@v+event[a,1]@u
                        nxt.append((base+math.exp(-(.04,.08)[a])*future,cost[a]+max(b,c),a))
                policies=nxt
            n=len(policies);valid+=n
            al,co,ac=zip(*policies)
            alpha_bad=max(alpha_bad,err(al,w['alpha'][j,h,:n]))
            cost_bad+=neq(co,w['policy_cost_units'][j,h,:n])
            act_bad+=neq(ac,w['policy_action'][j,h,:n])
            mask_bad+=neq(np.arange(723)<n,w['policy_valid'][j,h])
    return dict(**errors,rows=valid,alpha_max=alpha_bad,cost_differences=cost_bad,root_differences=act_bad,
                mask_differences=mask_bad)
def class_limits(ep):
    # Empirical oracle over equivalence classes, only for a lower bound. No classifier is fitted.
    result=[]
    for k in range(7):
        d=collections.defaultdict(list)
        for history,q,pr,depth,post,y,rs in ep:
            d[(history[len(history)-k:],q,pr,depth)].append((post,y,rs))
        err_count=0;brier=0.;regret=0.;separated=0
        for vals in d.values():
            post,ys,options=zip(*vals)
            err_count+=len(ys)-max(collections.Counter(ys).values())
            mu=sum(post)/len(post)
            brier+=sum((x-mu)**2 for x in post)
            best=sum(max(v for v in row if v is not None) for row in options)
            same=max(sum(c) for c in zip(*options) if all(v is not None for v in c))
            regret+=max(0.,best-same)
            separated+=int(len(set(ys))>1)
        result.append(dict(history_length=k,classes=len(d),mixed_action_classes=separated,events=len(ep),
                           bayes_action_disagreements=err_count,mean_min_regret=regret/len(ep),
                           mean_min_excess_brier=brier/len(ep)))
    return result
def projection(a,records):
    w,stored,reset=a[398],a[2779],a[2780]
    cases=records['cases'];manifest=records['weights']
    check(Q==manifest['scale']and D==manifest['cost_denominator']and cases['model_identity']==manifest['identity'],'case identity')
    check(len(cases['groups'])==8,'fixture')
    params=reconstruct_params(w)
    report=[]; all_alias=[]; dense=[]
    for k,group in enumerate(cases['groups']):
        tag='g%d_'%k
        check(len(group['episodes'])<=64,'episode count')
        forecasts=[];changed=0;loss=[];qerr=[];post_err=[];stop=0
        for episode in group['episodes']:
            initial=episode['prior_q24']/Q
            budget=episode['budget_q24']<<32
            post=initial;spent=0
            hist=[];seq=[]
            check(len(episode['raw_q24'])<=64,'horizon')
            for t,(raw,price)in enumerate(zip(episode['raw_q24'],episode['price_profile'],strict=True)):
                act,obs=raw[0]//Q,raw[1]//Q
                hist.append((tuple(raw),price))
                post=scalar(post,act,obs)[0]
                short=scalar(initial,act,obs)[0]
                depth=min(3,63-t)
                cost=[int(x) for x in w['action_cost_units'][price]]
                spent+=cost[act];remaining=budget-spent
                rs=roots(post,cost,remaining,depth);short_rs=roots(short,cost,remaining,depth)
                y,z=choose(rs),choose(short_rs)
                changed+=int(y!=z)
                best=max(v for v in rs if v is not None)
                regret=max(0.,best-rs[z]);regret_self=max(0.,best-rs[y])
                stop+=int(remaining<0)
                loss.append(regret);qerr.append(regret_self);post_err.append((post-short)**2)
                scores=[-2. if v is None else v/4 for v in rs[1:]]
                end=[post+(.5-(.5+b)*post)*(-math.expm1(-(.5+b)*u)/(.5+b))for b,u in ((.1,.4),(1.,.8))]
                f=[post,*end,*scores,max(0.,*scores),cost[act]/(4*D),remaining/(256*D),0.]
                seq.append(dict(posterior=post,spent_units=spent,features=f,
                                 feature_q24=[round(v*Q)for v in f],selected_action=y,
                                 reset_action=z,reset_posterior=short,reset_regret=regret,stateful_q24_regret=regret_self))
            forecasts.append(seq)
            if k==7:
                check(len(hist)==6 and group['name']=='observation_aliasing','aliasing experiment')
                all_alias.append((tuple(hist),remaining,episode['prior_q24'],depth,post,y,rs))
        result={s:np.asarray([[r[s]for r in seq]for seq in forecasts])for s in forecasts[0][0]}
        errors={}
        for key,x in result.items():
            bank=reset if key.startswith('reset_') or key=='stateful_q24_regret' else stored
            y=bank[tag+key]
            errors[key]=neq(x,y)if x.dtype.kind in 'iu' else err(x,y)
        report.append(dict(group=k,events=len(loss),overspent=stop,reset_different=changed,
                           excess_brier_sum=sum(post_err),regret_sum=sum(loss),self_regret_sum=sum(qerr),
                           discrepancies=errors))
        if k<=1:
            for j in (2776,2777,2778):
                ar=a[j]; y=result['selected_action']
                z=ar[tag+'full']; lane=ar[tag+'lane']
                first=lambda values:np.rint(values.astype(float)[...,[8,3,4]]*Q).argmax(-1)
                dense.append(dict(rank=j,group=k,events=y.size,
                     raw_differences=neq([r['raw_q24']for r in group['episodes']],ar[tag+'raw_q24']),
                     compact_vs_scalar=neq(y,ar[tag+'compact_action']),
                     full_vs_scalar=neq(y,first(z)),lane_vs_scalar=neq(y,first(lane)),
                     full_vs_saved=neq(first(z),ar[tag+'full_action']),lane_vs_saved=neq(first(lane),ar[tag+'lane_action']),
                     projection_max_abs=err(z,lane),probe_max_abs=err(ar[tag+'full_probe'],ar[tag+'lane_probe']),
                     compact_features_vs_scalar=err(result['features'],ar[tag+'compact'])))
    n=sum(z['events']for z in report)
    return dict(params=params,groups=report,latest_alias_lower_bounds=class_limits(all_alias),dense=dense,
                counts=dict(events=n,changed=sum(z['reset_different'] for z in report),
                   excess_brier=sum(z['excess_brier_sum']for z in report)/n,
                   regret=sum(z['regret_sum']for z in report)/n,
                   self_regret=sum(z['self_regret_sum']for z in report)/n))

def body(a,fixture):
    check(fixture['action_columns']==[8,3,4] and fixture['scale']==Q,'fixture contract')
    out=[]
    for i in range(3):
        w=a[395+i];r=a[2773+i];f=r['features_q24'];source=f.astype(float)/Q
        z=r['full_outputs'].astype(float);x=r['lane_outputs'].astype(float)
        alt=r['alternate_state_outputs'].astype(float)
        choose=lambda v:np.rint(Q*v[...,[8,3,4]]).argmax(-1)
        y=choose(source)
        initial=source@w['feature_encoder'].astype(float).T
        margin=np.sort(source[...,[8,3,4]],axis=-1)
        gap=margin[:,:,-1]-margin[:,:,-2]
        error=np.max(np.abs(z[...,[8,3,4]]-source[...,[8,3,4]]),axis=-1)
        out.append(dict(rank=395+i,events=y.size,input_error=err(initial,r['inputs_fp32']),
            differs_reference=neq(y,r['reference_actions']),full_error=neq(y,choose(z)),
            projection_error=neq(y,choose(x)),alternative_error=neq(y,choose(alt)),
            projection_discrepancy=err(z[...,:9],x[...,:9]),alternate_discrepancy=err(z[...,:9],alt[...,:9]),
            alternate_probe=err(z[...,9],alt[...,9]),projection_probe=err(z[...,9],x[...,9]),
            gap_certified=int(np.sum(gap>2*error+1/Q)),min_gap=float(gap.min())))
    return out
def edits(a):
    s={}
    for i in (2911,2912,2913):
        x=a[i]
        f=dict(parent_matches=neq(x['original'],a[i-2911+454]['head'][20:28])==0,
               equal_requests=neq(x['offsets'],a[2911]['offsets'])==0)
        for key in ('minimum','background','hidden_field','raw_field','history_table','frame_table'):
            table=x[key+'_trace'];ids=x[key+'_ids'];status=x[key+'_status']
            check(table.shape==(160,14) and table.dtype.kind=='f','trace')
            flags=table[:,0]>0
            f[key]=dict(accepted=int(flags.sum()),identity_from_trace=np.array_equal(ids,np.flatnonzero(flags)),
                status_vs_trace=int(np.count_nonzero(flags!=(status=='ok'))),
                nonzero_far_steps=int((table[:,13]>0).sum()),peak_far_flips=int(table[:,13].max()),
                final_far_flips=int(table[-1,13]),peak_far_mae=float(table[:,12].max()),
                final_far_mae=float(table[-1,12]),peak_prior=float(table[:,9].max()))
        s[str(i)]=f
    return s
def other(a):
    out={}
    for i in (2827,2828,2829,2830):
        x=a[i]
        out[str(i)]={key:dict(different=neq(x[r],x[l]),rank=int(np.linalg.matrix_rank(x[r].astype(float)-x[l])))
                     for key,l,r in [('first','E0','E1'),('second','E1','E2'),('pooled','E2','pooled'),('reset','E2','reset')]}
    for i in (2881,2882,2883,2884):
        x=a[i]
        out[str(i)]=dict(shape=x['initial'].shape,changed=neq(x['initial'],x['terminal']),
                         delta_rank=int(np.linalg.matrix_rank(x['terminal'].astype(float)-x['initial'])))
    for i in (2842,2843,2844):
        x=a[i]
        out[str(i)]={k:dict(changed=neq(x['parent'],x[k]),norm=float(np.linalg.norm(x[k].astype(float)-x['parent'])))
                     for k in ('bounded','scaled','guard')}
    for i in (2907,2908,2909,2910):
        x=a[i]['matrix']
        out[str(i)]=dict(shape=x.shape,rank=int(np.linalg.matrix_rank(x.astype(float))))
    out['pft_1908']=dict(shape=a[1908]['weight'].shape,rank=int(np.linalg.matrix_rank(a[1908]['weight'])))
    out['414_vs_415']=dict(changed=neq(a[414]['arr'],a[415]['arr']),delta_rank=int(np.linalg.matrix_rank(a[414]['arr']-a[415]['arr'])))
    return out
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--index',type=Path,required=True)
    p.add_argument('--queue',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    opt=p.parse_args()
    reader=Path(__file__).with_name('history_numeric_heads_v2.py')
    pinned(reader,V2)
    u=runpy.run_path(str(reader))
    idx=json.loads(pinned(opt.index,INDEX))
    queue=json.loads(pinned(opt.queue,QUEUE))
    get=lambda k:u['git'](opt.cache,k)
    check(len(queue)==101 and len(set(z[1] for z in queue))==101,'count')
    a={}
    for n,(path,b,size,tip)in zip(u['heads'],queue,strict=True):
        check(idx['sources'][b]==[path,tip] and idx['payloads'][str(n)]==b,'index order')
        x=get(b)
        if n not in u['HOLDOUT']:
            _,a[n]=u['arrays'](x,path.endswith('.npz'),False)
    records={k:json.loads(get(b))for k,(b,path)in RECORDS.items()}
    check(records['weights']['weights_sha256']==digest(get(idx['payloads']['398'])),'model')
    check(records['cases']['original_fixture_sha256']==digest(get(RECORDS['fixture'][0])),'fixture')
    report=dict(index=INDEX,queue=QUEUE,artifacts=len(queue),auxiliary={k:[b,BASE+path,TIP]for k,(b,path)in RECORDS.items()},
        projective=projection(a,records),lane=body(a,records['fixture']),sequential=edits(a),matrices=other(a))
    raw=json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    with opt.output.open('xb')as f:f.write(raw)
    print('sha256',digest(raw))
if __name__=='__main__':main()
