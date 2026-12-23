"""64 development worlds: build teacher without consulting either evaluation law."""
from fractions import Fraction as F
import gzip
from pathlib import Path
import time
import numpy as np
from belief_intervals import guard, first_legal
from experiment_base import (MUTABLE, PROTECTED, actor, sample, save, physical_states,canonical,
    structural_support, full_predictions, q_bounds, identity)
from fit_heads import solve,compile_constraints
from hia_interval_contract import make_row


def develop(I,model,bodies,known,out,cost):
    worlds,known_after = sample(I,'development',2,known,out/'development')
    policies = {n:actor(I,model,bodies[n]) for n in ('parent','old49')}
    rows, hia_rows, dev_axis = [], [], []
    preparation_cpu,preparation_wall = time.process_time(),time.perf_counter()
    for world in worlds:
        public = world['public']
        states,indices,masks = physical_states(I,public)
        predictions = full_predictions(policies,public,states,masks,cost)
        support = structural_support(I,public,states,indices,predictions['parent']['actions'])
        for i in support:
            parent,old = predictions['parent'],predictions['old49']
            lo,hi = q_bounds(parent['bank'][i])
            teacher = guard(float(parent['belief'][i]),float(old['belief'][i]),parent['q'][i,:4].tolist(),masks[i],lo,hi)
            interval = teacher['action_interval'].intersect(teacher['brier'])
            mass,bank,pub = policies['parent'].represent(public,states[i])
            net = policies['parent'].network
            phi = np.r_[np.tanh(net['w1']@np.r_[pub,mass,bank]+net['b1']),1.]
            rows.append(dict(phi=phi,interval=interval,requested_probability=teacher['probability'],
                target=teacher['action'],parent=float(parent['belief'][i]),q_lower=lo,q_upper=hi,
                world_id=world['world_id'],state_index=i,public=public,state=states[i],mask=masks[i]))
            if len(hia_rows)<32:
                iv = teacher['action_interval']
                exported = make_row(float(parent['belief'][i]),float(old['belief'][i]),lo,hi,
                                   iv.lower,iv.upper,iv.lower_open,iv.upper_open)
                exported['source'] = {'world_id':world['world_id'],'state_index':i,'phase':'development',
                    'q_source':'checkpoint public bank[7], outward numeric margin 1e-10',
                    'q_is_statistical_confidence_interval':False,'target_action':teacher['action'],
                    'safe_sign_filter_applied':True,'expected_guard_probability':teacher['probability']}
                hia_rows.append(exported)
        dev_axis.append({'world_id':world['world_id'],'states':len(states),'parent_structural_states':len(support)})
        if len(dev_axis)%16==0:
            print('development',len(dev_axis),'worlds',len(rows),'frozen-feature rows',flush=True)
    preparation = {'cpu_seconds':time.process_time()-preparation_cpu,'wall_seconds':time.perf_counter()-preparation_wall,
                   'extra_original_represent_calls':len(rows),'teacher_guard_calls':len(rows)}
    fitted,fit,a,b = solve(rows,bodies['parent'][MUTABLE])
    repeated_a,repeated_b,phi,target = compile_constraints(rows,bodies['parent'][MUTABLE])
    assert np.array_equal(a,repeated_a) and np.array_equal(b,repeated_b)
    np.savez_compressed(out/'development'/'fit_numeric_system.npz',a=a,b=b,phi=phi,target=target)
    fit['development_preparation_including_all_forwards'] = preparation
    fit['world_axis'] = dev_axis
    fit['arms'] = {}
    for name,data in fitted.items():
        beta = data.pop('beta')
        body = bodies['parent'].copy(); body[MUTABLE] = beta
        assert np.array_equal(body[PROTECTED].view('<u8'),bodies['parent'][PROTECTED].view('<u8'))
        exact_change = [F(float(x))-F(float(y)) for x,y in zip(beta,bodies['parent'][MUTABLE])]
        assert max(map(abs,exact_change))<=F(1,16)
        assert sum(x*x for x in exact_change)<=F(49,256)
        policies[name] = actor(I,model,body); bodies[name] = body
        failures = {'interval':0,'action':0,'brier':0}
        witnesses = []
        cpu,wall = time.process_time(),time.perf_counter()
        for row in rows:
            prediction = policies[name].predict(row['public'],row['state'])
            probability,iv = F(prediction['belief']),row['interval']
            inside = (probability>iv.lower if iv.lower_open else probability>=iv.lower) and (
                      probability<iv.upper if iv.upper_open else probability<=iv.upper)
            actual_action = first_legal(prediction['q'],row['mask'])
            brier_ok = max((probability-F(row['parent']))*(probability+F(row['parent'])-2*F(q))
                           for q in (row['q_lower'],row['q_upper']))<=0
            bad = {'interval':not inside,'action':actual_action!=row['target'],'brier':not brier_ok}
            for k,v in bad.items(): failures[k]+=int(v)
            if any(bad.values()) and len(witnesses)<32:
                witnesses.append({'world_id':row['world_id'],'state_index':row['state_index'],
                                  'probability':float(probability),'target_action':row['target'],
                                  'actual_action':actual_action,**bad})
        data.update(actual_producer_validation={'full_original_Actor_forwards':len(rows),'failures':failures,
            'witnesses':witnesses,'passed':not any(failures.values()),'cpu_seconds':time.process_time()-cpu,
            'wall_seconds':time.perf_counter()-wall},body=save(out/'candidates'/f'{name}.f64le',body.tobytes()))
        fit['arms'][name] = data
    save(out/'development'/'fit.json',fit)
    save(out/'actual_hia_rows.json',{'rows':hia_rows,'provenance':{'selection':'first 32 parent structural development states',
        'source':'complete original E6 Actor','fallback_and_float_action_decoder_require_host_postcheck':True}})
    serial_rows = [{k:(v.tolist() if isinstance(v,np.ndarray) else
        {'lower':str(v.lower),'upper':str(v.upper),'lower_open':v.lower_open,'upper_open':v.upper_open}
        if k=='interval' else v) for k,v in r.items() if k not in ('public','state')} for r in rows]
    for index in range(0,len(serial_rows),512):
        save(out/'development'/f'constraint_rows_{index//512:03}.json.gz',
             gzip.compress(canonical(serial_rows[index:index+512]).encode(),mtime=0))
    save(out/'CANDIDATES_FROZEN_BEFORE_CONFIRMATION.json',{'bodies':{n:identity(v.tobytes()) for n,v in bodies.items()},
        'selection':'all predeclared candidates retained, including rejected weight-contract proposals',
        'confirmation_data_generated':False,'fit':fit})
    return bodies,known_after,fit
