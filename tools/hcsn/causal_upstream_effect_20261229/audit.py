"""Independent finite-law and NDU recomputation. No upstream source execution."""
import argparse
from fractions import Fraction
import hashlib
from io import BytesIO
from itertools import product
import json,math
from pathlib import Path
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
COMMIT='9198f5afa9c35bb820e5c515b35ebae1a8277c2a'


def need(flag,why):
    if not flag:raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_inputs(cache,repository=None):
    data={}
    digests={}
    index=json.loads((HERE/'INPUTS.json').read_bytes())
    for name,(path,oid,length) in index.items():
        if repository is not None:
            raw=subprocess.check_output(['git','--no-replace-objects','-C',str(repository),
                                         'cat-file','blob',COMMIT+':'+path])
        else:
            raw=(cache/oid).read_bytes()
        need(len(raw)==length and hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==oid,'blob '+name)
        digests[name]=sha(raw)
        if name.endswith('.npz'):
            with np.load(BytesIO(raw),allow_pickle=False) as z:
                values={k:z[k] for k in z}
                need(all(np.isfinite(x).all() for x in values.values()),'finite arrays')
                data[name]=values
        else:
            data[name]=json.loads(raw)
    return data,digests


def tv(data):
    # Integer numerators for a 12-point denominator. The first profile is rescaled by two.
    laws=[(i,j,12-i-j) for i in range(13) for j in range(13-i)]
    n=equal=0
    mean_max=variance_max=Fraction(0)
    for v in ((0,1,2),(-2,-1,0),(-10,-3,-1)):
        w=max(v)-min(v)
        means=[sum(i*x for i,x in zip(p,v)) for p in laws]
        variances=[12*sum(i*x*x for i,x in zip(p,v))-m*m for p,m in zip(laws,means)]
        for i,p in enumerate(laws):
            for j,q in enumerate(laws):
                n+=1
                d=sum(abs(x-y) for x,y in zip(p,q))//2
                m=abs(means[i]-means[j])
                z=abs(variances[i]-variances[j])
                need(m<=d*w and z<=12*d*w*w,'TV')
                if not d:
                    need(m==z==0,'identity')
                    equal+=1
                else:
                    mean_max=max(mean_max,Fraction(m,d*w))
                    variance_max=max(variance_max,Fraction(z,12*d*w*w))
    eps=Fraction(1,2**54)
    variance=1-eps-(1-eps)**2
    need(variance==eps*(1-eps) and variance>eps/4,'sharpness')
    result=dict(probability_laws=len(laws),ordered_law_profile_comparisons=n,
                zero_distance_comparisons=equal,checks_executed=2*n+equal+2,
                largest_mean_bound_ratio=str(mean_max),largest_variance_bound_ratio=str(variance_max),
                sharpness_variance_bound_ratio=str(variance/eps))
    for tag in ('normal','optimized'):
        saved=data['mem_RESULT_V2_'+tag+'.json']
        need(all(saved[k]==value for k,value in result.items()),'TV archive')
    return result


def maxdiff(a,b):
    need(a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all(),'matched finite shapes')
    return float(np.max(np.abs(a-b)))


def fixed_point(rhs):
    # Contraction factor <= 0.075/1.2 = 1/16. Independent of the archived Newton code.
    u=rhs/1.2
    for _ in range(16):
        u=(rhs-.075*np.log(np.cosh(u)))/1.2
    need(np.max(np.abs(1.2*u+.075*np.log(np.cosh(u))-rhs))<1e-13,'root equation')
    return u


def solve(c,q):
    """Compute early/final emissions analytically, then solve unknown late, Z and root values."""
    budget,deadline,rate=c.T
    need(q.shape==(len(c),5,4) and np.min(q)>=-1e-12 and
         np.max(q[:,0].sum(1)[:,None]+q[:,1:].sum(2))<=1+1e-12,'carry')
    a=51*budget[:,None]/160
    cost=budget*rate
    early=-np.expm1(-a*q[:,0])/-np.expm1(-a)
    terminal=-np.expm1(-a[:,None,:]*(q[:,1:]+q[:,:1]))/-np.expm1(-a[:,None,:])
    stop=-((early[:,None,:]-np.eye(4))**2).sum(axis=2)
    late=fixed_point(-((terminal-np.eye(4))**2).sum(axis=2)-cost[:,None]*q[:,1:].sum(2))
    mean=deadline*stop.mean(1)+(1-deadline)*late.mean(1)
    # The seven centered columns span the 8-atom mean-zero subspace. Recover
    # Z using independent +/- contrasts, and its norm again from the variance.
    sign=np.array([[1,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]])
    std=np.sqrt(deadline*(1-deadline))
    z0=std*(stop.mean(1)-late.mean(1))
    z1=(deadline[:,None]*stop+(1-deadline[:,None])*late)@sign/4
    z2=std[:,None]*(stop-late)@sign/4
    z=math.sqrt(2)*np.column_stack([z0,z1,z2])
    variance=deadline*((stop-mean[:,None])**2).mean(1)+(1-deadline)*((late-mean[:,None])**2).mean(1)
    need(maxdiff((z*z).sum(1),2*variance)<1e-12,'Parseval identity')
    v=fixed_point(mean-cost*q[:,0].sum(1)-.15*(np.sqrt(1+2*variance)-1))
    return dict(early=early,final=terminal,value=v,z=z,late=late)


def policy(weight,c):
    need(sum(x.size for x in weight.values())==98,'actor size')
    x=(c-np.array([1.,.5,.1]))/np.array([.75,.25,.1])
    hidden=np.tanh(x@weight['w1']+weight['b1'])
    s,t=(1/(1+np.exp(-(hidden@weight['w2']+weight['b2'])))).T
    q=np.empty((len(c),5,4))
    q[:,0]=s[:,None]/4
    q[:,1:]=np.eye(4)*((1-s)*t)[:,None,None]
    return q


def round_policy(q,k):
    # Stable largest remainder, including a fifth no-allocation slot.
    def allocate(row,budget,total):
        if not budget or total<=0:return [0]*4
        shares=np.append(row,max(0.,total-row.sum()))/total
        scaled=[max(0.,float(v))*budget for v in shares]
        ints=[math.floor(x) for x in scaled]
        n=budget-sum(ints)
        need(0<=n<=5,'rounded units')
        order=sorted(range(5),key=lambda i:(ints[i]-scaled[i],i))
        for i in order[:n]:ints[i]+=1
        return ints[:4]
    x=allocate(q[0],k,1.)
    return np.array([x]+[allocate(row,k-sum(x),1.-q[0].sum()) for row in q[1:]])/k


def grid_oracle(c,k):
    """Re-solve every old integer optimum. Never consume a saved choice or score here."""
    count=np.array([(i,j,l,x) for i in range(k+1) for j in range(k+1-i)
                    for l in range(k+1-i-j) for x in range(k+1-i-j-l)],dtype=int)
    need(len(count)==math.comb(k+4,4),'early simplex cardinality')
    spent=count.sum(1)
    remaining=(k-spent)[:,None]
    opt=[]
    for budget,d,price in c:
        # For each possible target, allocating late service elsewhere never helps.
        # The risk driver is increasing in every successor on this parameter domain.
        need(1-.15*math.sqrt(2*(4/min(d,1-d)-1))>0,'finite atom monotonicity')
        a=51*budget/160
        cost=price*budget/k
        axis=np.arange(k+1)
        response=-np.expm1(-a*axis/k)/-np.expm1(-a)
        table=np.minimum(axis[:,None]+axis[None,:],k)
        best=np.maximum.accumulate(-(response[table]-1)**2-cost*axis[None,:],axis=1)
        early=response[count]
        miss=(early**2).sum(1,keepdims=True)-early**2
        stop=-(early-1)**2-miss
        late=fixed_point(best[count,remaining]-miss)
        m=d*stop.mean(1)+(1-d)*late.mean(1)
        variance=d*((stop-m[:,None])**2).mean(1)+(1-d)*((late-m[:,None])**2).mean(1)
        rhs=m-cost*spent-.15*(np.sqrt(1+2*variance)-1)
        opt.append(float(fixed_point(rhs.max())))
    return np.array(opt)

def independent_cold(contexts):
    """Scalar optimization over symmetric policies, without any archived q or value."""
    b,d,c=contexts.T
    a=51*b/160
    price=b*c
    e=np.exp(-a)
    den=1-e
    target=np.clip(-np.log((e+np.sqrt(e*e+2*price*den*den/a))/2)/a,0.,1.)
    def rhs(x):
        y=np.minimum(np.maximum(target-x,0.),1-4*x)
        g=-np.expm1(-a*x)/den
        h=-np.expm1(-a*(x+y))/den
        stop=-(1-g)**2-3*g*g
        late=fixed_point(-(1-h)**2-3*g*g-price*y)
        var=d*(1-d)*(stop-late)**2
        return d*stop+(1-d)*late-4*price*x-.15*(np.sqrt(1+2*var)-1)
    lo=np.zeros(len(contexts))
    hi=np.full_like(lo,.25)
    # Compare interior thirds; the monotone root map preserves the maximizer.
    for _ in range(80):
        left=(2*lo+hi)/3
        right=(lo+2*hi)/3
        choose=rhs(left)<rhs(right)
        lo,hi=np.where(choose,left,lo),np.where(choose,hi,right)
    maximum=np.maximum.reduce([rhs(np.zeros_like(lo)),rhs(np.full_like(lo,.25)),rhs((lo+hi)/2)])
    return fixed_point(maximum)


def recompute(data,digests):
    proto=data['act_PRE_RUN_PROTOCOL.json']
    old=data['act_SCORED_POLICIES.npz']
    seal=data['act_ACTOR_BEFORE_ORACLE.json']
    train=data['act_TRAINING.json']
    replay=data['res_REPLAY_QUALIFICATION.json']
    plan=data['res_PRE_RUN_PROTOCOL.json']
    actual=data['res_ACTUAL_FLOW_POLICY_REPLAY.npz']
    conditional=data['cond_CONTINUOUS_SOLUTIONS.npz']
    frozen=data['cond_CONTINUOUS_SEAL.json']
    saved_grid=data['cond_GRID_SCORES.npz']
    need(train['protocol_sha256']==plan['actor_protocol_sha256']==digests['act_PRE_RUN_PROTOCOL.json']
         and train['source_freeze_sha256']==plan['actor_source_freeze_sha256'],'actor protocol')
    need(frozen['replay_sha256']==digests['res_REPLAY_QUALIFICATION.json']
         and frozen['continuous_sha256']==digests['cond_CONTINUOUS_SOLUTIONS.npz']
         ==digests['cond_ALL_CONTINUOUS_OR_PARTIAL.npz'],'conditional identity')
    need(replay['upstream_sha256']==plan['upstream_sha256'] and replay['upstream_commit']==plan['upstream_commit']
         and replay['training_steps']==replay['actor_parameters_updated']==0,'frozen flow metadata')
    need(digests['res_ACTUAL_FLOW_POLICY_REPLAY.npz']=='2f8ef3eece143df3d994a72c7baa1493f8998a325b2199113dbf29623f774e2b',
         'saved flow')
    for key,h in replay['input_sha256'].items():
        need(digests['act_'+key]==h,'replay actor artifact')
    for key,h in frozen['actor_artifacts'].items():
        if key.endswith('/ASSESSMENT.json'):continue
        need(digests['act_'+key.split('/')[-1]]==h,'conditional actor artifact')
    need(digests['act_ACTOR_EVALUATION.npz']==seal['actor_evaluation_sha256'],'actor seal')
    for key,value in data['act_ACTOR_EVALUATION.npz'].items():
        need(np.array_equal(old[key],value),'old score rows')
    fields=('budget','deadline_probability','service_cost')
    contexts=[v for g in ['train_cartesian','heldout_cartesian']
              for v in product(*(proto[g][name] for name in fields))]
    contexts.append(tuple(proto['known_regression'][name] for name in fields))
    c=np.array(contexts)
    need(c.shape==(61,3) and np.array_equal(c,conditional['contexts']) and
         np.array_equal(c[24:],old['contexts']),'context order')
    need(np.array_equal(conditional['raw_q'][:,24:],old['raw_q']),'same old policies')
    table=dict()
    for i,seed in enumerate(proto['seeds']):
        file=f'act_final_{seed}.npz'
        need(digests[file]==seal['weight_sha256'][str(seed)]==train['seeds'][i]['weight_sha256'],
             'fixed network identity')
        q=policy(data[file],c)
        table['policy_seed_'+str(seed)]=maxdiff(q,conditional['raw_q'][i])
    residual={}
    observed=np.tile(c[24:],(4,1))
    for label in ('raw','refined'):
        q=old[label+'_q'].reshape(-1,5,4)
        check=solve(observed,q)
        row={name:maxdiff(check[name],actual[label+'_actual_'+name])
             for name in ('early','final','value','z')}
        row['saved_original_value']=maxdiff(check['value'],old[label+'_value'].ravel())
        for name in ('value','z'):
            row['archived_actual_vs_reference_'+name]=maxdiff(actual[label+'_actual_'+name],
                                                               actual[label+'_reference_'+name])
        residual[label]=row
    best_symmetric=independent_cold(c)
    cold=solve(c,conditional['conditional_q'])
    for k in ('value','late','z'):
        key='late_value' if k=='late' else k
        table['cold_'+k]=maxdiff(cold[k],conditional['conditional_'+key])
    table['independent_symmetric_optimum_61']=maxdiff(best_symmetric,conditional['conditional_value'])
    table['wait_value']=maxdiff(solve(c[24:],old['wait_q'])['value'],old['wait_value'])
    def lift(p,context):
        return solve(np.tile(context,(4,1)),p.reshape(-1,5,4))['value'].reshape(4,len(context))
    raw=lift(conditional['raw_q'],c)
    late=lift(conditional['late_only_q'],c)
    refined=lift(old['refined_q'],c[24:])
    warm=lift(conditional['warm_q'],c[24:])
    slsqp=lift(conditional['slsqp_q'],c[24:])
    solved=np.tile(cold['value'][24:],(4,1))
    table['warm_vs_cold']=maxdiff(warm,solved)
    table['forced_vs_cold']=maxdiff(slsqp,solved)
    table['train_seed_mean']=maxdiff(raw[:,:24].mean(1),np.array([r['final_mean_value'] for r in train['seeds']]))
    failures=(old['raw_observed_root_budgeted_gap'][:,:36]>.005).sum(axis=1)
    need(failures.tolist()==[len(row['raw_failed_contexts']) for row in seal['seed_results']]
         and replay['raw_actor_gate_outcomes']==(failures==0).tolist(),'actor gates')
    table['fixed_sign_checks']=float(np.max(np.maximum(raw-late,0)))
    continuous={name:float(value.mean()) for name,value in {
       'raw':raw[:,24:60], 'late_only':late[:,24:60], 'old_gated':refined[:,:36],
       'wait':old['wait_value'][:36],'cold':solved[:,:36],'warm':warm[:,:36],
       'forced':slsqp[:,:36]}.items()}
    hist={'cold_minus_gated':float((solved-refined)[:,:36].mean()),
          'cold_minus_raw':float((solved-raw[:,24:])[:,:36].mean()),
          'cold_minus_wait':float((solved-old['wait_value'])[:,:36].mean())}
    labels=('raw','gated','cold','warm','forced','late_only')
    policies=(old['raw_q'],old['refined_q'],np.broadcast_to(conditional['conditional_q'][24:],(4,37,5,4)),
              conditional['warm_q'],conditional['slsqp_q'],conditional['late_only_q'][:,24:])
    integer={}
    for h,k in enumerate([12,24]):
        best=grid_oracle(c[24:],k)
        table[f'K{k}_oracle']=maxdiff(best,old['oracle_value'][:,h])
        values=[]
        for p in policies:
            ints=np.stack([round_policy(q,k) for q in p.reshape(-1,5,4)])
            values.append(solve(observed,ints)['value'].reshape(4,37))
        all_values=np.stack(values,-1)
        all_regrets=best[None,:,None]-all_values
        need(all_regrets.min()>=-1e-11,'optimality')
        for tag,archive,actual_ref in [('value',saved_grid['value'],all_values),('regret',saved_grid['regret'],all_regrets)]:
            table[f'K{k}_new_'+tag]=maxdiff(archive[:,:,h],actual_ref[:,:,2:])
            table[f'K{k}_old_'+tag]=maxdiff(old['integer_'+tag][:,:,h],actual_ref[:,:,:2])
        need(np.array_equal(saved_grid['old_raw_regret'][:,:,h],old['integer_regret'][:,:,h,0])
          and np.array_equal(saved_grid['old_refined_regret'][:,:,h],old['integer_regret'][:,:,h,1]),'old replicated')
        delta=all_values[:,:36,2]-all_values[:,:36,1]
        integer[str(k)]={'mean_regret_36':dict(zip(labels,map(float,all_regrets[:,:36].mean((0,1))))),
            'early_states_per_context':math.comb(k+4,4),'contexts':len(best),
            'cold_minus_gated_mean_utility':float(delta.mean()),
            'paired_win_loss_tie':[int((delta>1e-11).sum()),int((delta< -1e-11).sum()),
                                   int((abs(delta)<=1e-11).sum())],
            'cold_warm_forced_max_spread':float(np.ptp(all_values[:,:,2:5],axis=-1).max())}
    need(max(table.values())<1e-10 and max(max(a.values()) for a in residual.values())<1e-10,'numerical replay')
    return dict(commit=COMMIT,distinct_blobs=len(set(digests.values())),paths=len(digests),
                tv=tv(data),errors=table,actual_flow_errors=residual,
                failures_from_stored_gaps=failures.tolist(),late_only_strict_improvements=int((late>raw).sum()),
                mean_continuous_value_36=continuous,continuous_changes=hist,
                independent_integer_oracles=74,integer=integer,
                scope='historical fixed controls only, no new neural training, no new HCSN deployment evidence')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument('--repository',type=Path)
    m.add_argument('--cache',type=Path)
    args=p.parse_args()
    r=recompute(*read_inputs(args.cache,args.repository))
    print(json.dumps(r,indent=2,allow_nan=False,sort_keys=True))
