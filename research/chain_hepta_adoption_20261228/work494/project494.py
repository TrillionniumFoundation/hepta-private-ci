"""Archive projection. Static identities, scalar arithmetic on already recorded data.
No import from any upstream source. All NPY values used here must be plain C-order F64.
"""
from pathlib import Path
from hashlib import sha256,sha1
from itertools import product
from fractions import Fraction
from collections import Counter,defaultdict
from zipfile import ZipFile
import ast
import json
import math
import struct

ROOT=Path(__file__).resolve().parents[1]
BASE='experiments/multimodal_output_portfolio/'
FLOW=BASE+'residual_hcsn_replay_20261229/'
ACTOR=BASE+'residual_controller_20261229/'
RES='results_rog_v1/'
COMMIT='19887a661693df01cf77f1c837b45d49f044e58d'
TARGET='ACTUAL_FLOW_POLICY_REPLAY.npz'
MODES=('raw','refined')
def ck(b,label):
    if not b:raise ValueError(label)
def sha(b):return sha256(b).hexdigest()
def record(p):return dict(sha256=sha(p.read_bytes()),bytes=p.stat().st_size)
def read(p):return json.loads(p.read_bytes())

def arrays(path,required,exact):
    out={}
    with ZipFile(path) as z:
        names=[m.filename for m in z.infolist()]
        ck(len(set(names))==len(names),'unique arrays')
        if exact:ck(set(names)=={s+'.npy' for s in required},'full archive')
        for key,shape in required.items():
            m=z.getinfo(key+'.npy')
            size=math.prod(shape)*8
            ck(size<m.file_size<=size+1024,key+' size')
            data=z.read(m)
            ck(data[:8]==b'\x93NUMPY\x01\x00',key+' format')
            end=10+int.from_bytes(data[8:10],'little')
            ck(len(data)-end==size and data[end-1]==10,key+' length')
            header=ast.literal_eval(data[10:end].decode('ascii'))
            ck(header==dict(descr='<f8',fortran_order=False,shape=shape),key+' layout')
            values=struct.unpack_from('<%dd'%math.prod(shape),data,end)
            ck(all(map(math.isfinite,values)),key+' finite')
            out[key]=values
    return out

def provenance():
    src=ROOT/'local489'; path=src/FLOW; run=path/RES
    idx={}
    for index in ('index.json','supplement.json'):
        for r in read(src/index):
            if not r or not r['path'].startswith(FLOW):continue
            p=src/r['path'];data=p.read_bytes()
            ck(len(data)==r['size'] and sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==r['sha'],'indexed object')
            idx[p.name]=[r['size'],r['sha'],sha(data)]
    manifest=path/'ACTUAL_ARTIFACT_MANIFEST.json'
    ck(len(idx)==10 and sha(manifest.read_bytes())=='e784b96a30d10eb94a0d01ffb6924cbb0b9760a2dc0cbd27edd6428f53504dee','manifest')
    listing=read(manifest)
    listed=set()
    for r in listing['files']:
        p=ROOT/('local464' if r['group']=='source' else 'local489')/r['path']
        ck(record(p)=={k:r[k] for k in ('sha256','bytes')},p.name)
        listed.add(r['path'])
    ck(len(listed)==14 and listed=={p for group in listing['groups'] for p in group['paths']},'manifest coverage')
    observed=read(run/'REPLAY_QUALIFICATION.json')
    receipt=read(run/'RUN_RECEIPT.json')
    outer=read(run/'ROG_RUN_RECEIPT.json')
    review=read(run/'INDEPENDENT_REVIEW.json')
    archive=read(run/'ARTIFACT_REVIEW.json')
    ck(read(run/'replay.stdout.log')==observed and not (run/'replay.stderr.log').read_bytes(),'console identity')
    ck(all(observed[k]==v for k,v in archive['qualification_summary'].items()),'cross summary')
    ck(receipt['exit_code']==outer['exit_code']==archive['transport_exit_code']==0 and not
       (receipt['timed_out'] or outer['timed_out'] or outer['source_changed']),'success')
    ck(observed['all_passed'] and receipt['all_passed'] and review['all_passed'] and
       archive['all_archive_checks_passed'] and archive['zip_crc_passed'] and archive['sources_exact'],'reported')
    ck(outer['original_colab_state']=='RECONCILIATION_REQUIRED' and outer['original_colab_ownership_unconfirmed'] and
       not outer['original_colab_bind_or_science_receipt_present'],'route')
    ck(receipt['bundle_sha256']==outer['source_sha256']==archive['source']['sha256'],'input bundle')
    ck(all(outer['outputs']['residual_hcsn_replay_results.zip'][k]==v for k,v in archive['archive'].items()),'output bundle')
    ck(review['training_steps']==review['scientific_reruns']==observed['training_steps']==observed['actor_parameters_updated']==0,'no training')
    for key,label in [('report','REPLAY_QUALIFICATION.json'),('npz',TARGET),('transport','RUN_RECEIPT.json'),('rog_receipt','ROG_RUN_RECEIPT.json')]:
        ck(review['original_'+key]==record(run/label),label)
    source=receipt['source_identities']
    ck(source==archive['source_identities'] and len(source)==archive['source_input_count']==review['source_inputs_verified']==25,'receipt identities')
    ck(len(archive['members'])==archive['member_count']==review['archive_members_verified']==30,'members')
    counts=Counter(); keys=[]
    for key,meta in source.items():
        kind,rel=key.split('/',1)
        if kind=='science_repo':
            loc=next(n for prefix,n in [(FLOW,464),(ACTOR,431),(BASE+'finite_ndu_hcsn_bridge_',396),('tools/hcsn/',359)] if rel.startswith(prefix))
            p=ROOT/('local'+str(loc))/rel
        else:
            ck(kind=='actor_data','actor')
            p=ROOT/'local431'/ACTOR/RES/'results'/rel
            ck(observed['input_sha256'][p.name]==meta['sha256'],'actor digest')
        ck(record(p)==meta==archive['members']['source/'+key],p.name)
        counts[kind]+=1; keys.append([meta['bytes'],meta['sha256']])
    for k,v in archive['members'].items():
        if not k.startswith('source/'):ck(record(run/Path(k).name)==v,'output identity')
    paths=ROOT/'local464'/FLOW
    knobs=read(paths/'PRE_RUN_PROTOCOL.json')
    frozen=read(paths/'SOURCE_FREEZE.json')
    ck(record(paths/'SOURCE_FREEZE.json')['sha256']==listing['source_freeze_sha256'],'source')
    ck(frozen['expected_policies']==knobs['expected_policies']==observed['replayed_policies']==review['replayed_policies']==296,'roster')
    ck({s:v['sha256'] for s,v in frozen['files'].items()}==observed['source_sha256'],'program inputs')
    ck(knobs['upstream_commit']==observed['upstream_commit'] and knobs['upstream_sha256']==observed['upstream_sha256'],'flow')
    for key,digest in knobs['upstream_sha256'].items():
        ck(digest==source['science_repo/tools/hcsn/direct_stem_20261227/upstream/'+key]['sha256'],'upstream source')
    a=ROOT/'local431'/ACTOR
    policy=read(a/'PRE_RUN_PROTOCOL.json')
    tr=read(a/RES/'results/train/TRAINING.json')
    prior=a/RES/'results/assess'
    seal=read(prior/'ACTOR_BEFORE_ORACLE.json')
    ck(knobs['actor_protocol_sha256']==tr['protocol_sha256']==record(a/'PRE_RUN_PROTOCOL.json')['sha256'],'protocol')
    ck(frozen['actor_source_freeze_sha256']==knobs['actor_source_freeze_sha256']==tr['source_freeze_sha256']==record(a/'SOURCE_FREEZE.json')['sha256'],'actor')
    ck(seal['oracle_calls_so_far']==tr['oracle_reads']==0 and tr['all_passed'],'training record')
    ck(seal['actor_evaluation_sha256']==observed['input_sha256']['ACTOR_EVALUATION.npz'],'frozen policies')
    ck(policy['fixed_profile']==dict(dt=.5,discount=.4,utility_curvature=.15,risk_weight=.3,noise_profile='complete'),'profile')
    ck(policy['primary_gate']['continuous_raw_actor_max_observed_gap']==policy['refinement']['trigger_observed_gap']==.005 and
       policy['refinement']['target_observed_gap']==.00001,'gap rules')
    ck(knobs['autograd']['context'] and knobs['autograd']['seed']==policy['seeds'][0]==291201 and
       knobs['autograd']['step']==2e-5 and len(knobs['autograd']['directions'])==4,'directions')
    ck(observed['raw_actor_gate_outcomes']==review['raw_quality_failures_preserved']==[False]*4,'raw gate')
    ck(observed['refinement_target_failures']==[0]*4,'triggered gate')
    ck(tr['trained_parameters']==policy['actor']['parameters']==98 and tr['contexts']==policy['training']['full_batch_contexts']==24,'training')
    ck(len(tr['seeds'])==len(seal['seed_results'])==len(policy['seeds'])==4,'seed count')
    for t,z,s in zip(tr['seeds'],seal['seed_results'],policy['seeds']):
        ck(t['seed']==s==z['seed'] and t['completed'] and
           seal['weight_sha256'][str(s)]==t['weight_sha256']==observed['input_sha256'][f'final_{s}.npz']==z['weight_sha256'],'frozen seed')
    timing=[observed['elapsed_seconds'],receipt['elapsed_seconds'],outer['elapsed_seconds']]
    ck(0<timing[0]<timing[1]<timing[2],'timing')
    info=dict(commit=COMMIT,objects=idx,manifest_items=len(listed),source_counts=counts,
      source_list_sha256=sha(json.dumps(sorted(keys),separators=(',',':')).encode()),bundle_members=len(archive['members']),
      upstream_commit=knobs['upstream_commit'],training_steps=0,parameter_updates=0,reported_seconds=timing,
      resources=receipt['resource_enforcement'],cloud_science_receipt=False,cloud_unresolved=True,
      older_protocol_steps=policy['training']['steps'],older_contexts=tr['contexts'],older_parameters=tr['trained_parameters'],
      older_complete=sum(t['completed'] for t in tr['seeds']),thresholds=knobs['thresholds'],
      older_means=[[t['initial_mean_value'],t['final_mean_value'],t['final_train_max_gap']] for t in tr['seeds']])
    return info,observed,review,policy,seal,run/TARGET,prior/'ACTOR_EVALUATION.npz'

def part(v,i,width):return v[i*width:(i+1)*width]
def dot(x,y):
    ck(len(x)==len(y),'dimensions')
    return math.fsum(a*b for a,b in zip(x,y))
def contrast(v):
    a,b,c,d=v
    return a+b-c-d,a-b+c-d,a-b-c+d
def budget(q):
    return min(q)>=-2e-13 and max(math.fsum(q[:4]+part(q,t+1,4)) for t in range(4))<=1+2e-13
def residual(e,f,u,z,q,ctx):
    # Recover the conditional successors from the observed innovation coefficients.
    # No fit, root solver, numerical differentiation or model forward pass.
    B,d,c=ctx; cost=B*c
    chi=((1,1,1),(1,-1,-1),(-1,1,-1),(-1,-1,1))
    a=math.sqrt((1-d)/d); b=-1/a; scale=math.sqrt(.5)
    stop=[-math.fsum((x-int(i==j))**2 for i,x in enumerate(e)) for j in range(4)]
    mean=math.fsum(stop)/4-scale*a*z[0]
    events=[(r,*t,*(r*x for x in t)) for r in (a,b) for t in chi]
    rebuilt=[mean+scale*dot(x,z) for x in events]
    late=rebuilt[4:]
    def lhs(x):return 1.2*x+.075*math.log(math.cosh(x))
    root=abs(lhs(u)+cost*math.fsum(q[:4])+.15*(math.sqrt(1+dot(z,z))-1)-mean)
    late_err=[]
    for j,v in enumerate(late):
        scat=math.fsum((y-int(i==j))**2 for i,y in enumerate(part(f,j,4)))
        late_err.append(abs(lhs(v)+scat+cost*math.fsum(part(q,j+1,4))))
    # Rebuild the expected Z coordinates directly by conditional signed sums.
    ct=contrast(stop); cl=contrast(late)
    obs=[math.sqrt(d*(1-d)/.5)*(math.fsum(stop)-math.fsum(late))/4]
    obs.extend((d*x+(1-d)*y)/(4*scale) for x,y in zip(ct,cl))
    obs.extend(math.sqrt(d*(1-d)/.5)*(x-y)/4 for x,y in zip(ct,cl))
    extra=dict(z_consistency=max(abs(x-y) for x,y in zip(obs,z)),stop=max(abs(x-y) for x,y in zip(stop,rebuilt)),
               late=max(late_err),root=root,root_scaled=root/(1+abs(u)),
               late_scaled=max(err/(1+abs(l)) for err,l in zip(late_err,late)))
    # Scalar output and local analytic derivative from the already observed normalized outputs.
    alpha=(51*B)/160
    normal=-math.expm1(-alpha)
    coords=tuple(q[:4])+tuple(q[i%4]+x for i,x in enumerate(q[4:]))
    errors=[abs(y-(-math.expm1(-alpha*x)/normal)) for y,x in zip(e+f,coords)]
    def slope(v):return 1.2+.075*math.tanh(v)
    w=[p*(1-.3*scale*dot(z,x)/math.sqrt(1+dot(z,z)))/slope(u)
       for p,x in zip([d/4]*4+[(1-d)/4]*4,events)]
    weights=[x/slope(y) for x,y in zip(w[4:],late)]
    def contrib(y,i,t):return 2*alpha*(1/normal-y)*(int(i==t)-y)
    g=[math.fsum(w[t]*contrib(e[i],i,t)+weights[t]*contrib(f[4*t+i],i,t)
       for t in range(4))-cost/slope(u) for i in range(4)]
    g.extend(weights[t]*(contrib(f[4*t+i],i,t)-cost) for t in range(4) for i in range(4))
    late_support=math.fsum(max(0,max(part(g,t,4))) for t in range(1,5))
    gap=max(late_support,max(g[:4]))-dot(g,q)
    return errors,extra,g,gap

def products20(g,d):
    ck(len(g)==len(d)==20,'gradient width')
    x=[a*b for a,b in zip(g,d)]
    lane=[x[i]+x[i+8] for i in range(8)]
    y=[lane[i]+lane[i+1] for i in range(0,8,2)]
    p=(y[0]+y[1])+(y[2]+y[3])
    for a in x[16:]:p+=a
    exact=sum((Fraction(a)*Fraction(b) for a,b in zip(g,d)),Fraction())
    return p,exact

def directions(r,q):
    gold=r['actual_gradient']
    errors=[abs(x-y) for x,y in zip(gold,r['analytic_gradient'])]
    lane=[];rational=[];fd=[]
    for j in range(4):
        def endpoint(i):
            if j==0:return 0.
            if j==1:return float(i==0)
            if j==2:return float(i>=4 and i%4==i//4-1)
            return .1 if i<4 else .6*int(i%4==i//4%4)
        d=part(r['directions'],j,20)
        ck(d==tuple(endpoint(i)-x for i,x in enumerate(q)),'direction origin')
        p,s=products20(gold,d)
        h=r['directional_autograd'][j]
        lane.append(abs(p-h));rational.append(float(abs(s-Fraction(h))))
        fd.append(abs(h-r['directional_fd'][j]))
    return dict(grad=errors,product=lane,exact_product=rational,fd=fd)

def summary(errors):
    return {name:[len(xs),sum(v==0 for v in xs),max(xs)] for name,xs in errors.items()}

def project():
    info,recorded,review,ap,seal,flow,control=provenance()
    layout=dict(actual_early=(148,4),actual_final=(148,4,4),actual_value=(148,),actual_z=(148,7),
                reference_value=(148,),reference_z=(148,7),actual_gradient=(5,4),analytic_gradient=(5,4),
                directions=(4,5,4),directional_autograd=(4,),directional_fd=(4,))
    recv=arrays(flow,{m+'_'+name:shape for m in MODES for name,shape in layout.items()},True)
    needs={m+'_'+name:(4,37,5,4) if name=='q' else (4,37)
           for m in MODES for name in ('q','value','gap','observed_root_budgeted_gap')}
    prior=arrays(control,dict(needs,contexts=(37,3)),False)
    axes=('budget','deadline_probability','service_cost')
    held=list(product(*(ap['heldout_cartesian'][k] for k in axes)))
    trained=set(product(*(ap['train_cartesian'][k] for k in axes)))
    contexts=held+[tuple(ap['known_regression'][k] for k in axes)]
    ck(len(set(held))==36 and len(set(contexts))==37 and len(trained)==24 and not set(contexts)&trained,'cohorts')
    ck(tuple(x for row in contexts for x in row)==prior['contexts'],'order')
    ck(contexts[-1]==(1.,.35,.15),'known')
    out=dict(provenance=info,shape=layout,mode={},gates=[])
    for j,m in enumerate(MODES):
        ref=recorded['policies'][j]; grad=recorded['autograd'][j]; other=review['rows'][j]
        ck(m==ref['method']==grad['method']==other['method'] and ref['count']==other['policies']==148,'agency')
        ck((grad['seed'],grad['context_index'],grad['directions'])==(291201,36,4),'scope')
        r={k:recv[m+'_'+k] for k in layout}
        per=[]
        all_grad=None
        for i,s in enumerate(ap['seeds']):
            err=defaultdict(list)
            for j0,context in enumerate(contexts):
                k=i*37+j0
                q=part(prior[m+'_q'],k,20)
                ck(budget(q),'feasibility')
                e=part(r['actual_early'],k,4); f=part(r['actual_final'],k,16)
                u=r['actual_value'][k]; z=part(r['actual_z'],k,7)
                ve,ext,derived,gap=residual(e,f,u,z,q,context)
                err['early'].extend(ve[:4]);err['final'].extend(ve[4:])
                for name,v in ext.items():err[name].append(v)
                err['value'].append(abs(u-r['reference_value'][k]))
                err['reference_prior'].append(abs(r['reference_value'][k]-prior[m+'_value'][k]))
                err['z'].extend(abs(v-w) for v,w in zip(z,part(r['reference_z'],k,7)))
                err['gap'].append(abs(gap-prior[m+'_gap'][k]))
                if k==36:
                    deriv=directions(r,q)
                    deriv['recovered_gradient']=[abs(g-x) for g,x in zip(derived,r['actual_gradient'])]
                    all_grad=summary(deriv)
            per.append(summary(err))
        maxpairs=[ref['max_output_error'],ref['max_value_error'],ref['max_z_error'],grad['full_gradient_error'],
                  grad['directional_finite_difference_error'],0.]
        ck(maxpairs==[other[k] for k in ['output_error','value_error','z_error','gradient_error','directional_fd_error','direction_product_error']],'old independent review')
        out['mode'][m]=dict(per_seed=per,known_gradient=all_grad,reported_max=maxpairs,
          reported_internal=[ref['root_residual'],ref['late_residual'],ref['flow']['ready_error'],ref['flow']['replicated_early_error']])
    for i,s in enumerate(ap['seeds']):
        t=seal['seed_results'][i]
        group=[]
        for start,n in [(0,36),(36,1)]:
            calls=[];iters=[];gains=[];keep=[];score=[];triggered=[];discrepancy=[];passing=[]
            raw=[];late=[]
            for j in range(start,start+n):
                k=i*37+j
                a=prior['raw_observed_root_budgeted_gap'][k]
                b=prior['refined_observed_root_budgeted_gap'][k]
                raw.append(a);late.append(b)
                status=t['refinement'][j]
                ck(status['triggered']==(a>.005),'trigger')
                v=recv['refined_actual_value'][k]-recv['raw_actual_value'][k]
                if status['triggered']:
                    ck(status['target_passed']==(status['observed_gap']<=1e-5),'solver status')
                    ck(status['target_passed']==(b<=1e-5),'per-row and batch classification')
                    discrepancy.append(abs(status['observed_gap']-b))
                    passing.append(status['optimizer_success'])
                    triggered.append(j); score.append(b);gains.append(v)
                    calls.append(status['function_calls']);iters.append(status['iterations'])
                else:
                    ck(part(prior['raw_q'],k,20)==part(prior['refined_q'],k,20) and v==0 and a==b,'unchanged')
                    keep.append(v)
            if start==0:
                ck(triggered==t['raw_failed_contexts'] and max(raw)==t['raw_max_gap'] and
                   (not triggered)==t['raw_primary_gate_passed'] and
                   sum(g>1e-5 for g in score)==t['refinement_target_failures'],'per-seed gate')
            group.append(dict(n=n,mask=sum(1<<i for i in triggered),triggered=len(gains),unchanged=len(keep),
                              positive=sum(g>0 for g in gains),sum_gain=math.fsum(gains),min_gain=min(gains,default=None),
                              max_raw=max(raw),max_triggered=max(score,default=None),max_refined=max(late),
                              all_over_target=sum(x>1e-5 for x in late),calls=sum(calls),iterations=sum(iters),
                              opt_success=sum(passing),gap_change_max=max(discrepancy,default=0)))
        out['gates'].append([s,*group])
    return out
if __name__=='__main__':print(json.dumps(project(),sort_keys=True,indent=2,allow_nan=False))
