"""After endpoint freeze, compare reference/v2/BP in one original F64 Actor."""
import argparse,gzip,json,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from support import Inputs,build_actor,head,profile,read_protocol,sha,write_json
from fixed_value_core import prepare_law,evaluate

def ff(x):return F.from_float(float(x))
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def region(model,parent,reference,H):
    theta=list(map(ff,head(model).ravel()));par=list(map(ff,head(parent).ravel()));ref=list(map(ff,head(reference).ravel()))
    delta=[a-b for a,b in zip(theta,par)];bd=[a-b for a,b in zip(theta[147:],ref[147:])]
    norm=dot(delta,delta);refnorm=dot([a-b for a,b in zip(ref,par)],[a-b for a,b in zip(ref,par)])
    trust=max(abs(dot(list(map(ff,h)),bd)) for h in H)
    w1m=np.asarray(model['network']['w1']).ravel();w1p=np.asarray(parent['network']['w1']).ravel()
    fixed=sum(((ff(a)-ff(b))**2 for a,b in zip(w1m,w1p)),F(0))
    same=all(model[k]==reference[k] for k in model if k!='network') and all(model['network'][k]==reference['network'][k] for k in ['w1','b1'])
    return {'same_frozen_parameters':same,'head_norm_squared_exact':str(norm),'head_norm':float(norm)**.5,
            'trust_max_exact':str(trust),'region_pass':same and norm<=16 and trust<=1,
            'reference_distance_not_exceeded':norm<=refnorm,'total_w1_plus_head_norm':float(fixed+norm)**.5,
            'Q_words_changed_from_reference':sum(a!=b for a,b in zip(theta[:147],ref[:147])),
            'Belief_words_changed_from_reference':sum(a!=b for a,b in zip(theta[147:],ref[147:]))}

def action_q(law,V,i,a):
    if a in (0,4,5):return law['rewards'][i][a]
    return sum((p*(V[ch]-fee) for p,ch,fee in law['edges'][i][a]),F(0))

def verify(root,protocol,out,data):
    began=time.monotonic();train=root/'output/train'
    frozen=json.loads((train/'CANDIDATE_FREEZE.json').read_bytes());b=(train/'CANDIDATE_FROZEN_PRIVATE.json.gz').read_bytes()
    if sha(b)!=frozen['sha256'] or frozen['endpoint']!=2048:raise ValueError('BP endpoint not frozen')
    ledger=json.loads((train/'READ_LEDGER.json').read_bytes())
    if any(x['role']!='train' for x in ledger):raise ValueError('training evaluation leak')
    bp=json.loads(gzip.decompress(b))
    # The evaluation-only v2 checkpoint is first read after the above freeze.
    models={'reference':data.json('train/reference.json.gz'),'v2':data.json('eval/v2.json.gz'),'autograd':bp}
    parent=data.json('train/parent.json.gz');rep=data.npz('train/representations.npz');groups=data.json('train/groups.json')
    reference=models['reference'];order=data.json('eval/world_order.json')['inputs']
    if len(order)!=33:raise ValueError('design world count')
    Actor=build_actor(data);actors={name:Actor(m) for name,m in models.items()}
    write_json(out/'ENVIRONMENT.json',profile())
    checks={name:region(m,parent,reference,rep['hidden49']) for name,m in models.items()}
    group_of=np.full(13452,-1,dtype=int);group_safe=[]
    for gi,g in enumerate(groups):group_of[g['members']]=gi;group_safe.append(set(g['safe']))
    if (group_of<0).any():raise ValueError('group coverage')
    reconstructed=[set(range(6)) for g in groups];cost={};world_rows=[];offset=0;baseline_equal=True
    actor_calls=0;all_safe={k:True for k in models};all_values={k:True for k in models}
    for item in order:
        phase,index=item['phase'],item['index']
        if phase not in ('old','train','validation'):raise ValueError('forbidden unseen partition')
        prefix=f'{phase}_{index:02d}';world=data.json(f'eval/worlds/{prefix}.json.gz')
        prior=data.json(f'eval/reference_values/{prefix}.json.gz');n=len(world['states'])
        mask=np.asarray(world['masks'],dtype=bool)
        if not np.array_equal(mask,rep['masks'][offset:offset+n]):raise ValueError('world ordering/mask mismatch')
        forwarded={};action_vectors={};rows={name:{} for name in models};saved={}
        for name,actor in actors.items():
            pred=[actor.predict(world['public'],s) for s in world['states']];actor_calls+=n
            q=np.asarray([x['q'] for x in pred],dtype=np.float64)
            if q.shape!=(n,6) or not np.isfinite(q).all():raise ValueError('invalid original Actor output')
            actions=np.where(mask,q,-np.inf).argmax(1).astype(np.int64).tolist();action_vectors[name]=actions
            unsafe=[i for i,a in enumerate(actions) if a not in group_safe[group_of[offset+i]]]
            all_safe[name]&=not unsafe;rows[name]['unsafe_actual_states']=unsafe
            rows[name]['argmax_tie_states']=int(np.sum(np.sum((q==np.where(mask,q,-np.inf).max(1)[:,None])&mask,axis=1)>1))
            comparisons=violations=bad_states=0;maximum=F(0)
            for i in range(n):
                g=groups[group_of[offset+i]];w=g['witness'];qw=ff(q[i,w]);bad=False
                for u in np.flatnonzero(mask[i]).tolist():
                    if u not in group_safe[group_of[offset+i]]:
                        c=(F(1,2**20) if u<w else F(0))-qw+ff(q[i,u]);comparisons+=1
                        if c>0:violations+=1;bad=True;maximum=max(maximum,c)
                bad_states+=bad
            rows[name]['original_fixed_witness']={'comparisons':comparisons,'violations':violations,
                'violating_states':bad_states,'maximum_violation_exact':str(maximum)}
            saved[name+'_q']=q;saved[name+'_actions']=np.asarray(actions)
            for key in ['belief','logit','mass','bank']:saved[name+'_'+key]=np.asarray([x[key] for x in pred],dtype=np.float64)
        with (out/(prefix+'_forward.private.npz')).open('xb') as f:np.savez_compressed(f,**saved)
        for name in models:rows[name]['changed_actions_from_reference']=sum(a!=b for a,b in zip(action_vectors[name],action_vectors['reference']))
        values_out={};safe_state=[set(np.flatnonzero(mask[i]).tolist()) for i in range(n)]
        for lawname in ('independent','learned'):
            law=prepare_law(world['raw_laws'][lawname],world['states'],world['masks'],cost)
            refV=list(map(F,prior[lawname]['candidate_values']));parentV=list(map(F,prior[lawname]['parent_values']))
            if len(refV)!=n or len(parentV)!=n:raise ValueError('reference value extent')
            for i in range(n):safe_state[i]&={a for a in np.flatnonzero(mask[i]).tolist() if action_q(law,refV,i,a)>=refV[i]}
            values_out[lawname]={'stored_reference':list(map(str,refV))}
            for name in models:
                V=evaluate(law,action_vectors[name],cost,198,80712);d=[v-r for v,r in zip(V,refV)];root_index=world['root']
                if name=='reference':baseline_equal&=all(x==0 for x in d)
                all_values[name]&=all(x>=0 for x in d)
                rows[name][lawname]={'negative_states':sum(x<0 for x in d),'positive_states':sum(x>0 for x in d),
                    'minimum_delta_exact':str(min(d)),'root_delta_exact':str(d[root_index]),'root_value_exact':str(V[root_index]),
                    'root_parent_delta_exact':str(V[root_index]-parentV[root_index])}
                values_out[lawname][name]=list(map(str,V))
        for i,safe in enumerate(safe_state):reconstructed[group_of[offset+i]]&=safe
        payload=gzip.compress(json.dumps(values_out,sort_keys=True,separators=(',',':')).encode(),mtime=0)
        with (out/(prefix+'_values.private.json.gz')).open('xb') as f:f.write(payload)
        entry={'phase':phase,'world':index,'states':n,'arms':rows}
        write_json(out/(prefix+'_summary.json'),entry);world_rows.append(entry);offset+=n
    if offset!=13452 or actor_calls!=40356 or cost['fresh_value_passes']!=198 or cost['fresh_value_updates']!=80712:raise ValueError('verification budget/coverage mismatch')
    if reconstructed!=group_safe:raise ValueError('frozen safe intersection differs from exact reference values')
    accepted={}
    for name in models:
        witnesses=[r['arms'][name]['original_fixed_witness'] for r in world_rows]
        witness_violations=sum(r['violations'] for r in witnesses)
        checks[name].update(actual_actions_safe=all_safe[name],all_state_values_ge_stored_reference=all_values[name],
            original_fixed_witness_comparisons=sum(r['comparisons'] for r in witnesses),
            original_fixed_witness_violations=witness_violations,
            original_fixed_witness_max_violation_exact=str(max(F(r['maximum_violation_exact']) for r in witnesses)),
            original_fixed_witness_nonlinear_conditions_pass=witness_violations==0)
        accepted[name]=bool(baseline_equal and checks[name]['region_pass'] and checks[name]['reference_distance_not_exceeded'] and all_safe[name] and all_values[name])
    gate=accepted['autograd']
    gated_bytes=b if gate else data.raw('train/reference.json.gz')
    with (out/'GATED_CHECKPOINT_PRIVATE.json.gz').open('xb') as f:f.write(gated_bytes)
    if not gate and gated_bytes!=data.raw('train/reference.json.gz'):raise ValueError('rollback identity mismatch')
    cost.update(original_actor_calls=actor_calls,new_worlds=0,new_entropy=0,new_solver_calls=0,unseen_test_reads=0)
    summary={}
    for name in models:
        summary[name]={}
        for lawname in ('independent','learned'):
            deltas=[F(r['arms'][name][lawname]['root_delta_exact']) for r in world_rows]
            summary[name][lawname]={'mean_root_delta_exact':str(sum(deltas,F(0))/33),'minimum_root_delta_exact':str(min(deltas)),
                'negative_roots':sum(x<0 for x in deltas),'positive_roots':sum(x>0 for x in deltas),
                'negative_states':sum(r['arms'][name][lawname]['negative_states'] for r in world_rows),
                'positive_states':sum(r['arms'][name][lawname]['positive_states'] for r in world_rows)}
    return {'status':'completed','bp_gate_pass':gate,'gate_target':'autograd' if gate else 'reference',
            'gated_sha256':sha(gated_bytes),'reference_same_runtime_values_match_stored':baseline_equal,
            'arm_acceptance':accepted,'arm_checks':checks,'summary':summary,'worlds':world_rows,'cost':cost,
            'wall_seconds':time.monotonic()-began,'scope':'Existing design states; actual original F64 Actor; normalized frozen laws; no F32 or fresh generalization claim'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--protocol-sha256',required=True);args=ap.parse_args()
    root=Path(args.root).resolve();protocol=read_protocol(root,args.protocol_sha256);out=root/'output/verification';out.mkdir(parents=True,exist_ok=False)
    data=Inputs(root,{'train','eval'})
    try:result=verify(root,protocol,out,data)
    except BaseException as exc:result={'status':'failed','error':repr(exc),'traceback':traceback.format_exc()}
    write_json(out/'READ_LEDGER.json',data.ledger);write_json(out/'RESULT.json',result)
    print(json.dumps({'status':result['status'],'bp_gate_pass':result.get('bp_gate_pass'),'result_sha256':sha((out/'RESULT.json').read_bytes())}),flush=True)
    return 0 if result['status']=='completed' else 1

if __name__=='__main__':sys.exit(main())
