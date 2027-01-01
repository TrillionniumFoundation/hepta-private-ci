"""Fit frozen E6 READ-row halfspaces; actual policy gates control admission."""
from pathlib import Path
from fractions import Fraction as F
import argparse,copy,gzip,json,sys,time
import numpy as np
import scipy
from scipy.optimize import LinearConstraint,linprog,minimize
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'margin_repair'))
import margin_common as mc

def pins():
    paths=['PROTOCOL.json','METHOD.md','fit_guards_padded.py','data/RESULT.json',
           'data/OUTPUT_MANIFEST.json','data/FAMILIES.json','data/E6_MODEL.json.gz',
           'data/STATE_RECORDS.json.gz','data/PHI49.f64le.gz']
    for family in ('utility','cost'):
        paths += ['data/'+family+'/'+n for n in ('A.f64le.gz','b.f64le','ROWS.json.gz','PROPOSAL.json')]
    return {name:mc.pin((HERE/name).read_bytes()) for name in paths}

def freeze():
    p=dict(schema='hepta.e6-policy-improvement-fit-padded.v2',status='FROZEN_BEFORE_FIT',
      inputs=pins(),uniform_RHS_tightening='0.000000000001',previous_fit_protocol=mc.pin((HERE/'FIT_PROTOCOL.json').read_bytes()),
      revision_reason='Original exact margin gate rejected2QP for8.23e-17 target margin deficit; retain v1, strengthen all constraints, no new-world exposure',original_protocol_sha256='079675557af579f7b45a0baafdb080a351d547352cbea50474c0f2a905e2bf89',
      solver='Original protocol: HiGHS box feasibility then SLSQP minnorm ftol1e-14 maxiter2000',
      control='Projected dual gradient exactly2000 steps; retain raw and admitted model',
      admission='No forbidden actual crossing, target action and margin hold, all target ancestors retained, radius holds; otherwise E6 abstention',
      no_alternate_target=True,no_holdout_selection=True,model_BP_steps=0,
      CPU_seconds=300,wall_seconds=360,threads=1,numpy=np.__version__,scipy=scipy.__version__)
    raw=mc.jb(p)
    with (HERE/'FIT_PROTOCOL_PADDED.json').open('xb') as stream:stream.write(raw)
    print(json.dumps(mc.pin(raw)),flush=True)

def read_array(path,shape):
    raw=path.read_bytes()
    if raw[:2]==b'\x1f\x8b':raw=gzip.decompress(raw)
    a=np.frombuffer(raw,dtype='<f8').reshape(shape)
    assert np.isfinite(a).all()
    return a

def exact_squared(delta):
    return sum((F(float(v))**2 for v in delta),F(0))

def run(expected):
    start,cpu=time.monotonic(),time.process_time();mc.bounds(300,360)
    fp=mc.load(HERE/'FIT_PROTOCOL_PADDED.json')
    assert mc.pin((HERE/'FIT_PROTOCOL_PADDED.json').read_bytes())['sha256']==expected
    assert fp['inputs']==pins()
    p=mc.load(HERE/'PROTOCOL.json');writer=mc.Writer(HERE/'fit_padded')
    records=mc.load(HERE/'data/STATE_RECORDS.json.gz')
    phi=read_array(HERE/'data/PHI49.f64le.gz',(len(records),49))
    model=mc.load(HERE/'data/E6_MODEL.json.gz')
    net0={k:np.asarray(v,dtype=np.float64) for k,v in model['network'].items()}
    theta0=np.c_[net0['w2'],net0['b2']]
    interface=mc.head_programs.load(mc.HERE/'pinned_source/pinned',np)
    parent_outputs=[interface.cached_head(mc.network(theta0),row[:48]) for row in phi]
    for rec,out in zip(records,parent_outputs):
        assert mc.first(mc.out8(out,interface),rec['mask'])==rec['parent']
    families=mc.load(HERE/'data/FAMILIES.json');sealed={};work={}
    for family,proposal in families.items():
        a=read_array(HERE/'data'/family/'A.f64le.gz',(proposal['rows'],49))
        b=read_array(HERE/'data'/family/'b.f64le',(proposal['rows'],))
        b=np.nextafter(b-float(F(fp['uniform_RHS_tightening'])),-np.inf)
        rows=mc.load(HERE/'data'/family/'ROWS.json.gz')
        candidates={};detail={};t=time.process_time()
        if proposal['target'] is not None:
            lp=linprog(np.zeros(49),A_ub=a,b_ub=b,bounds=[(-p['radius'],p['radius'])]*49,method='highs')
            detail['linprog']=dict(success=bool(lp.success),status=int(lp.status),message=str(lp.message))
            if lp.success:
                opt=minimize(lambda x:.5*float(x@x),lp.x,jac=lambda x:x,
                    constraints=LinearConstraint(a,-np.inf,b),method='SLSQP',
                    options=dict(ftol=1e-14,maxiter=2000))
                candidates['minimum_norm']=np.asarray(opt.x)
                detail['slsqp']=dict(success=bool(opt.success),message=str(opt.message),iterations=int(opt.nit),
                    max_residual=float(np.max(a@opt.x-b)),objective=.5*float(opt.x@opt.x))
        detail['primary_CPU_seconds']=time.process_time()-t
        candidates.setdefault('minimum_norm',np.zeros(49))
        multiplier=np.zeros(len(b));lipschitz=float(np.linalg.eigvalsh(a.T@a)[-1]);t=time.process_time()
        if proposal['target'] is not None:
            assert lipschitz>0
            for step in range(2000):multiplier=np.maximum(0.,multiplier-(b+a@(a.T@multiplier))/lipschitz)
        candidates['dual2000']=-a.T@multiplier
        detail['dual_CPU_seconds']=time.process_time()-t
        detail['dual_steps']=2000 if proposal['target'] is not None else 0
        detail['dual_lipschitz']=lipschitz
        detail['dual_bound']=float(-.5*np.sum((a.T@multiplier)**2)-b@multiplier)
        writer.save(family+'/DUAL_MULTIPLIER.f64le',mc.words(multiplier))
        work[family]=detail
        for method,delta in candidates.items():
            arm=family+'_'+method+'_read49'
            seal_candidate(writer,arm,delta,theta0,model,interface,records,phi,parent_outputs,
                           rows,a,b,proposal,family,p,sealed,detail,method)
    result=dict(completed=True,protocol_sha256=expected,parent='E6',arms=sealed,work=work,
        cached_head_forward_calls=len(records)*(1+len(sealed)),model_BP_steps=0,
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    writer.json('RESULT.json',result);writer.finish()
    print(json.dumps(dict(completed=True,arms={k:{q:v[q] for q in ('admitted','changed_parameter_words','incremental_l2','forbidden_crossings','target_crossed','target_margin_pass')} for k,v in sealed.items()},work=work,CPU_seconds=result['CPU_seconds'])),flush=True)

def seal_candidate(writer,arm,delta,theta0,model,interface,records,phi,parent_outputs,
                   rows,a,b,proposal,family,p,sealed,detail,method):
    theta=theta0.copy();theta[1]+=delta;actual_delta=theta[1]-theta0[1]
    assert mc.words(theta[[0,2,3]])==mc.words(theta0[[0,2,3]])
    network=mc.network(theta);outputs=[];actions=[];forbidden=[];unexpected=[];prefix=[]
    frozen=0;target=proposal['target'];target_record=records[target] if target is not None else None
    for i,(r,row,old) in enumerate(zip(records,phi,parent_outputs)):
        out=interface.cached_head(network,row[:48]);q=mc.out8(out,interface)
        action=mc.first(q,r['mask']);actions.append(action);outputs.append(q)
        frozen+=int(np.count_nonzero(out[[0,2,3]].view('<u8')!=old[[0,2,3]].view('<u8')))
        if action not in (r['parent'],r['alternative']):unexpected.append(i)
        if action!=r['parent'] and r[family+'_forbidden']:forbidden.append(i)
        if target_record is not None and r['world']==target_record['world'] and r['state'] in proposal['prefix_state_ids'] and action!=r['parent']:prefix.append(i)
    violations=[];maximum=F(0)
    for i,row in enumerate(rows):
        j=row['record'];r=records[j];q=outputs[j]
        target_row=row['role']=='target';desired=r['alternative'] if target_row else r['parent']
        competitor=r['parent'] if target_row else r['alternative']
        requested=F(p['target_score_margin'] if target_row else r['retention_margin'])
        residual=requested-(F(float(q[desired]))-F(float(q[competitor])))
        maximum=max(maximum,residual)
        if residual>0:violations.append(dict(row=i,record=j,role=row['role'],residual_exact=str(residual)))
    crossed=target is not None and actions[target]==target_record['alternative']
    target_margin_pass=target is not None and F(float(outputs[target][target_record['alternative']]))-F(float(outputs[target][target_record['parent']]))>=F(p['target_score_margin'])
    radius_ok=exact_squared(actual_delta)<=F(p['radius'])**2
    solver_ok=method!='minimum_norm' or detail.get('slsqp',{}).get('success',False)
    admitted=bool(solver_ok and target_margin_pass and crossed and not(forbidden or unexpected or prefix or frozen or violations) and radius_ok)
    proposed_model=copy.deepcopy(model)
    proposed_model['network']['w2'][1]=theta[1,:48].tolist()
    proposed_model['network']['b2'][1]=float(theta[1,48])
    writer.save(arm+'/PROPOSED_THETA.f64le',mc.words(theta))
    writer.json(arm+'/PROPOSED_MODEL.json',proposed_model)
    parameter_pin=writer.save(arm+'/THETA.f64le',mc.words(theta if admitted else theta0))
    model_pin=writer.json(arm+'/MODEL.json',proposed_model if admitted else model)
    writer.save(arm+'/READ_LEGAL_ACTIONS.u8',bytes(actions))
    writer.json(arm+'/VIOLATIONS.json.gz',dict(margins=violations,forbidden_crossings=forbidden,
        prefix_crossings=prefix,unexpected_actions=unexpected))
    info=dict(admitted=admitted,abstention_model_is_E6=not admitted,parameters=parameter_pin,model=model_pin,
        changed_parameter_words=int(np.count_nonzero(theta.view('<u8')!=theta0.view('<u8'))),
        incremental_l2=float(np.linalg.norm(actual_delta)),radius_exact_pass=bool(radius_ok),
        forbidden_crossings=len(forbidden),unexpected_actions=len(unexpected),prefix_crossings=len(prefix),
        frozen_output_word_differences=frozen,actual_margin_violations=len(violations),
        maximum_actual_margin_violation=mc.scalar(maximum),linear_residual=float(np.max(a@actual_delta-b)),
        target_crossed=bool(crossed),target_margin_pass=bool(target_margin_pass),solver_success=bool(solver_ok),
        both_law_development_policy_improvement_guarantee=admitted,
        all_nonnegative_uniform_call_price_guarantee=admitted and family=='cost',
        new_world_generalization_guarantee=False,root_target_gain_lower_bounds={})
    if admitted:
        info['root_target_gain_lower_bounds']={law:mc.scalar(F(target_record['occupancies'][law])*F(target_record['utility_advantages'][law])) for law in mc.LAWS}
    writer.json(arm+'/RESULT.json',info);sealed[arm]=info

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=('freeze','run'))
    parser.add_argument('--protocol-sha256');args=parser.parse_args()
    if args.phase=='freeze':freeze()
    else:run(args.protocol_sha256)
