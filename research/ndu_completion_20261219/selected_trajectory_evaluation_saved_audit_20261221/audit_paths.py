"""Validate saved trace ledgers and payloads without replaying a random draw."""
import gzip
import json
import math
import numpy as np
from audit_common import COSTS, ROUTES, require

LAYERS = {'encoder.0':(128,32),'encoder.2':(32,16),'text_head':(16,10),'image_head':(16,64),
          'text_refiner.0':(90,32),'text_refiner.2':(32,10),'image_refiner.0':(90,32),
          'image_refiner.2':(32,64),'linear_actor':(96,3)}


def decoded(raw, width):
    value = np.frombuffer(bytes.fromhex(raw), dtype='<f8')
    require(value.shape == (width,) and np.isfinite(value).all(), 'Trace F64 encoding')
    return value


def one(record, samples, law, row, seed, checks, tag):
    route = record['route']
    require(record['seed'] == seed and record['input_id'] == int(samples['id'][row])
            and record['static'] is False and record['terminal_tree_enumerated'] is False and route in ROUTES, 'Trace identity')
    route_index = ROUTES.index(route)
    require(route_index == int(samples['route'][row]) and record['token'] == int(samples['token'][row])
            and record['macs'] == int(samples['macs'][row]) == COSTS[route_index], 'Trace/sample terminal')
    image = decoded(record['image_f64_le_hex'],64)
    checks.condition(tag+'/image_bytes', record['image_f64_le_hex'] == samples['image'][row].astype('<f8',copy=False).tobytes(order='C').hex())
    draws, decisions = record['draws'], record['decisions']
    require(len(draws) == 1+int(route in ('T','TI','IT')) and len(decisions) == (1 if route == 'STOP' else 2), 'Trace event inventory')
    i = int(draws[0]['token'])
    require(0 <= i < 10 and record['initial_rng'] == draws[0]['rng_before'], 'Initial trace state')
    previous = record['initial_rng']
    for k, draw in enumerate(draws):
        require(draw['kind'] == ('draft' if k == 0 else 'T') and draw['rng_before'] == previous, 'Saved RNG continuity')
        p = decoded(draw['probabilities_f64_le_hex'],10)
        require(np.array_equal(p,np.asarray(draw['probabilities'])) and (p >= 0).all()
                and abs(math.fsum(map(float,p))-1) <= 2e-13
                and type(draw['token']) is int and 0 <= draw['token'] < 10 and p[draw['token']] > 0, 'Draw support')
        expected = law['p0'][row] if k == 0 else law['pit' if route == 'IT' else 'pt'][row,i]
        checks.numeric(tag+'/draw_'+str(k),p,expected,'path_probability')
        previous = draw['rng_after']
    require(previous == record['final_rng'] and record['token'] == draws[-1]['token'], 'Final saved RNG/token state')
    spent, token, used, letters = 5792, i, [False,False], ''
    sequence = ['encoder.0','encoder.2','text_head','image_head']
    h = None
    for number, d in enumerate(decisions):
        require(not all(used), 'Decision after forced stop')
        legal = [True, not used[0], not used[1]]
        require(d['state'] == (letters or 'root') and d['token'] == token and d['used'] == used
                and d['legal'] == legal and d['spent_before'] == spent and d['spent_after'] == spent+288
                and d['actor_macs'] == 288, 'Decision physical ledger')
        p = decoded(d['probabilities_f64_le_hex'],3)
        require(np.array_equal(p,np.asarray(d['probabilities'])) and (p >= 0).all()
                and (p[np.logical_not(legal)] == 0).all() and abs(math.fsum(map(float,p))-1) <= 2e-13, 'Actor probability validity')
        expected = law['a0'][row,i] if not letters else law['at'][row,i,token] if letters == 'T' else law['ai'][row,i]
        checks.numeric(tag+'/actor_'+str(number),p,expected,'path_probability')
        action = d['action']
        require(type(action) is int and action == int(p.argmax()) == int(expected.argmax()) and legal[action], 'Actual first argmax')
        feature = decoded(d['feature_f64_le_hex'],96)
        if h is None:
            h = feature[:16].copy()
        checks.numeric(tag+'/encoder_unchanged_'+str(number),feature[:16],h,exact=True)
        checks.numeric(tag+'/onehot_'+str(number),feature[16:26],np.eye(10)[token],exact=True)
        current_image = law['image_i'][row,i] if letters == 'I' else law['image0'][row]
        current_p = law['pt'][row,i] if letters == 'T' else law['p0'][row]
        top = sorted(map(float,current_p))
        checks.numeric(tag+'/image_feature_'+str(number),feature[26:90],current_image,'image')
        checks.numeric(tag+'/budget_feature_'+str(number),feature[90:93],[*used,(18000-spent)/18000])
        checks.numeric(tag+'/confidence_'+str(number),feature[93:],[float(current_p[token]),top[-1],top[-1]-top[-2]],'path_probability')
        checks.numeric(tag+'/candidate_'+str(number),decoded(d['image_before_f64_le_hex'],64),current_image,'image')
        sequence.append('linear_actor'); spent += 288
        if action == 0:
            require(number == len(decisions)-1 and d['image_before_f64_le_hex'] == record['image_f64_le_hex'], 'STOP payload')
        else:
            letter, layer, cost = ('T','text_refiner',3200) if action == 1 else ('I','image_refiner',4928)
            require(spent+cost <= 18000, 'Tool exceeds hard budget')
            used[action-1] = True; letters += letter; spent += cost
            sequence.extend((layer+'.0',layer+'.2'))
            if action == 1:
                token = int(draws[1]['token'])
    require((letters or 'STOP') == route and token == record['token'] and spent == record['macs']
            and spent <= 18000 and record['forced_stop'] == (route in ('TI','IT')), 'Terminal budget/route')
    expected_stop = None if route in ('TI','IT') else dict(token=token,image_f64_le_hex=record['image_f64_le_hex'])
    require(record['stop_payload'] == expected_stop and (all(used) or decisions[-1]['action'] == 0), 'STOP completion')
    chosen_image = law['image0'][row] if route in ('STOP','T') else law['image_ti'][row,token] if route == 'TI' else law['image_i'][row,i]
    checks.numeric(tag+'/law_image',image,chosen_image,'image')
    calls = record['linear_calls']
    require([c['layer'] for c in calls] == sequence, 'Returned Linear sequence')
    for call in calls:
        width,height = LAYERS[call['layer']]; actor = call['layer'] == 'linear_actor'
        require(call['input_shape'] == [1,width] and call['output_shape'] == [1,height]
                and call['weight_shape'] == ([width,height] if actor else [height,width])
                and call['weight_layout'] == ('in_out' if actor else 'out_in') and call['macs'] == width*height, 'Linear shape or fee')
    require(sum(c['macs'] for c in calls) == spent and record['actor_macs'] == 288*len(decisions)
            and record['generator_macs'] == spent-record['actor_macs'], 'Returned work sum')
    checks.condition(tag+'/trace_closed',True)
    return len(calls),len(decisions),spent


def traces(path, samples, law, info, seed, policy, checks):
    total_calls=total_decisions=total_macs=0
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        for row,input_id in enumerate(samples['id']):
            records = [json.loads(next(stream)) for _ in range(3)]
            start,returned,verified = records
            require(start == dict(event='path_started',seed=seed,policy=policy,input_id=int(input_id),index=row)
                    and returned['event'] == 'path_returned' and returned['index'] == row
                    and verified['event'] == 'path_verified' and verified['index'] == row
                    and verified['parity']['passed'] is True and verified['parity']['model_rerun'] is False,'Path journal ordering')
            a,b,c = one(returned['observation'],samples,law,row,seed,checks,f'{seed}/{policy}/path/{row}')
            total_calls+=a;total_decisions+=b;total_macs+=c
        require(next(stream,None) is None,'Unexpected trailing path events')
    counts = {name:int(np.count_nonzero(samples['route']==i)) for i,name in enumerate(ROUTES)}
    require(info['recorded_linear_calls'] == total_calls and info['actor_decisions'] == total_decisions
            and info['policy_macs'] == total_macs and info['route_counts'] == counts,'Policy trace totals')
    return dict(paths=len(samples['id']),linear_calls=total_calls,actor_decisions=total_decisions,
                macs=total_macs,rng_state_continuity_checked=True,rng_transition_or_sampler_executed=False)
