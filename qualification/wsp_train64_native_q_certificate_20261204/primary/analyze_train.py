"""One sealed TRAIN64 target-class investigation; no model evaluations."""
from array import array
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
from types import SimpleNamespace
import warnings

import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

import train_algebra as algebra

HERE = Path(__file__).resolve().parent
INPUT = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
N = 147
DELTA = F(1, 2**20)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def exact_action_row(description, hidden, terminal_scores, original):
    sid, target, opponent = description
    h = [F.from_float(float(x)) for x in hidden[sid]]
    coefficients = {}
    old = [sum(x*y for x,y in zip(row,h)) for row in original]
    if target in (1,2,3):
        for j,x in enumerate(h):
            coefficients[(target-1)*49+j] = -x
        if opponent in (1,2,3):
            for j,x in enumerate(h):
                coefficients[(opponent-1)*49+j] = x
            rhs = old[target-1]-old[opponent-1]-DELTA
        else:
            rhs = old[target-1]-F.from_float(terminal_scores[sid])-DELTA
    else:
        assert opponent in (1,2,3)
        for j,x in enumerate(h):
            coefficients[(opponent-1)*49+j] = x
        rhs = F.from_float(terminal_scores[sid])-old[opponent-1]-DELTA
    return coefficients,rhs


def exact_system_row(index, descriptions, hidden, terminal_scores, original):
    if index < len(descriptions):
        return exact_action_row(descriptions[index],hidden,terminal_scores,original)
    aux = index-len(descriptions)
    if aux < 2*N:
        coordinate = aux//2
        return {coordinate:F(1 if aux%2==0 else -1),N+coordinate:F(-1)},F(0)
    assert aux == 2*N
    return {N+j:F(1) for j in range(N)},F(128)


def exact_witness(proposal, descriptions, hidden, terminal_scores, original):
    raw = np.asarray(proposal.ineqlin.marginals, dtype=np.float64)
    assert len(raw) == len(descriptions)+2*N+1
    multipliers = np.maximum(-raw,0.)
    stationarity = [F(0)]*(2*N)
    objective = F(0); weight = F(0); support = []
    for i,y_float in enumerate(multipliers):
        if y_float == 0:
            continue
        assert math.isfinite(float(y_float))
        y = F.from_float(float(y_float))
        row,b = exact_system_row(i,descriptions,hidden,terminal_scores,original)
        objective -= b*y
        for j,x in row.items():
            stationarity[j] += x*y
        if i < len(descriptions):
            weight += y
        support.append({'row':i,'multiplier_f64':float(y_float),'multiplier_exact':str(y),
                        'description':descriptions[i] if i<len(descriptions) else ['aux',i-len(descriptions)]})
    correction = -16*sum(abs(x) for x in stationarity[:N])+16*sum(min(F(0),x) for x in stationarity[N:])
    value = objective+correction
    return {'schema':'hepta.train64.bounded-affine-farkas.v1','K':str(value),'K_display':float(value),
        'objective':str(objective),'box_residual_correction':str(correction),
        'action_multiplier_sum':str(weight),'minimum_slack_lower':str(value/weight) if weight>0 else None,
        'minimum_slack_lower_display':float(value/weight) if weight>0 else None,
        'certified_infeasible':value>0,'support':support,'stationarity':[str(x) for x in stationarity],
        'negative_y_proposals_projected_to_zero':int(np.count_nonzero(-raw<0)),
        'exact_native_floating_point_impossibility_claimed':False}


def main():
    started,cpu_started = time.perf_counter(),time.process_time()
    plan_raw = (HERE/'PLAN.json').read_bytes(); plan = json.loads(plan_raw)
    for pin in plan['inputs']+plan['sources']:
        raw = Path(pin['path']).read_bytes()
        assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],pin['path']
    out = HERE/'output'; out.mkdir(mode=0o700)
    report = {'schema':'hepta.train64.affine-class-analysis.v1','status':'RUNNING','plan_sha256':sha(plan_raw),
        'worlds':[],'model_calls':0,'new_random_draws':0,'owner_calls':0,'optimizer_calls':0,
        'numpy':np.__version__,'scipy':scipy.__version__,'python':sys.version,'fresh64_accessed':False}
    try:
        report['controls'] = algebra.controls()
        control_hidden = np.asarray([[0.]*48+[1.]],dtype=np.float64)
        control_original = [[F(0)]*49 for _ in range(3)]
        control_descriptions = [[0,1,4],[0,4,1]]
        control_dual = np.zeros(2+2*N+1); control_dual[:2] = -.5
        control = exact_witness(SimpleNamespace(ineqlin=SimpleNamespace(marginals=control_dual)),control_descriptions,control_hidden,[.25],control_original)
        assert F(control['K'])==DELTA and control['certified_infeasible']
        control_dual[1] = 0.
        control = exact_witness(SimpleNamespace(ineqlin=SimpleNamespace(marginals=control_dual)),control_descriptions,control_hidden,[.25],control_original)
        assert F(control['K'])<0 and not control['certified_infeasible']
        report['controls'].extend(['exact_affine_conflicting_terminal_margins','residual_penalty_blocks_one_row_false_certificate'])
        assert np.__version__=='2.3.5' and scipy.__version__=='1.16.3'
        extraction = json.loads((INPUT/'extraction/RESULT.json').read_text())
        assert extraction['status']=='PASS' and extraction['worlds']==64 and len(extraction['calls'])==32
        model = json.loads((INPUT/'artifacts/TRAINED_MODEL.json').read_text())
        original_float = np.asarray([model['network']['w2'][j]+[model['network']['b2'][j]] for j in range(3)],dtype=np.float64)
        original_exact = [[F.from_float(float(x)) for x in row] for row in original_float]
        hidden_flat = array('d'); terminal_scores = []; state_locations = []; descriptions = []
        values = array('d'); columns = array('i'); pointers = array('i',[0]); rhs = array('d')

        def append_row(coefficients,b,action):
            for j,x in sorted(coefficients.items()):
                if x:
                    columns.append(j); values.append(x)
            if action:
                columns.append(2*N); values.append(-1.)
            pointers.append(len(values)); rhs.append(b)

        targets_path = out/'TARGETS.jsonl.gz'
        with targets_path.open('xb') as raw_targets, gzip.GzipFile(fileobj=raw_targets,mode='wb',mtime=0) as targets:
            for call in extraction['calls']:
                compressed = Path(call['response']['path']).read_bytes()
                assert sha(compressed)==call['response']['sha256']
                raw = gzip.decompress(compressed); assert sha(raw)==call['response_sha256']
                response = json.loads(raw)
                for world in response['worlds']:
                    ordinal = len(report['worlds']); native = world['rows']; rows = algebra.parse_rows(native)
                    assert world['world_id']==f'train_fit53_{ordinal:04d}'
                    before = [r['baseline'] for r in rows]
                    before_values = algebra.evaluate(rows,before)
                    free = algebra.dynamic_program(rows,False)
                    restricted = algebra.dynamic_program(rows,True)
                    difference = algebra.difference(rows,before,restricted['selected'],before_values,restricted['selected_policy_value'])
                    quotient = algebra.charge_quotient(native,rows,free['optimal_value_bounds'])
                    free_root = free['optimal_value_bounds'][0]; restricted_root = restricted['optimal_value_bounds'][0]
                    value_gap = free_root[0]-restricted_root[1],free_root[1]-restricted_root[0]
                    assert value_gap[1]>=0
                    summary = {'ordinal':ordinal,'id':world['world_id'],'public_sha256':world['public_sha256'],
                        'states':len(rows),'unrestricted_root':algebra.band(free_root),'fixed_b_root':algebra.band(restricted_root),
                        'fixed_b_optimum_limitation':algebra.band(value_gap),'baseline_root':algebra.band(before_values[0]),
                        'selected_policy_root':algebra.band(restricted['selected_policy_value'][0]),
                        'selected_policy_root_delta':algebra.band(difference[0]),'selected_policy_retention':algebra.counts(difference),
                        'free_ambiguous_states':len(free['ambiguities']),'restricted_ambiguous_states':len(restricted['ambiguities']),
                        'charge_quotient':{k:v for k,v in quotient.items() if k!='details'}}
                    report['worlds'].append(summary)
                    detail = {'world':summary,'charge_groups':quotient['details'],'free_ambiguities':free['ambiguities'],
                        'restricted_ambiguities':restricted['ambiguities'],'states':[]}
                    for i,(native_row,row) in enumerate(zip(native,rows)):
                        sid = len(terminal_scores); h = algebra.floats(native_row['feature_hidden_f64_le_hex'])+[1.]
                        assert len(h)==49 and all(math.isfinite(x) for x in h)
                        hidden_flat.extend(h); state_locations.append([ordinal,i])
                        terminal = row['terminal']; terminal_score = float(row['scores'][terminal]); terminal_scores.append(terminal_score)
                        target = restricted['selected'][i]; old_scores = original_float @ np.asarray(h)
                        opponents = [a for a in (1,2,3) if row['legal'][a] and a!=target]
                        if target in (1,2,3):
                            opponents.append(terminal)
                        for opponent in opponents:
                            coefficients = {}
                            if target in (1,2,3):
                                coefficients.update({(target-1)*49+j:-x for j,x in enumerate(h)})
                                if opponent in (1,2,3):
                                    coefficients.update({(opponent-1)*49+j:x for j,x in enumerate(h)})
                                    bound = old_scores[target-1]-old_scores[opponent-1]-float(DELTA)
                                else:
                                    bound = old_scores[target-1]-terminal_score-float(DELTA)
                            else:
                                coefficients.update({(opponent-1)*49+j:x for j,x in enumerate(h)})
                                bound = terminal_score-old_scores[opponent-1]-float(DELTA)
                            descriptions.append([sid,target,opponent]); append_row(coefficients,float(bound),True)
                        detail['states'].append({'native_state_index':i,'global_state_index':sid,'baseline_action':before[i],
                            'terminal_winner':terminal,'selected_action':target,'free_selected_action':free['selected'][i],
                            'free_optimal_value_bounds':algebra.band(free['optimal_value_bounds'][i]),
                            'restricted_optimal_value_bounds':algebra.band(restricted['optimal_value_bounds'][i]),
                            'selected_policy_value':algebra.band(restricted['selected_policy_value'][i]),
                            'selected_policy_delta':algebra.band(difference[i])})
                    targets.write((json.dumps(detail,sort_keys=True,separators=(',',':'))+'\n').encode())
                    print(json.dumps({'phase':'graph_analysis','worlds':ordinal+1,'states':len(terminal_scores),'constraints':len(descriptions)}),flush=True)
        assert len(report['worlds'])==64 and len(terminal_scores)==extraction['rows']
        action_count = len(descriptions)
        for j in range(N):
            append_row({j:1.,N+j:-1.},0.,False); append_row({j:-1.,N+j:-1.},0.,False)
        append_row({N+j:1. for j in range(N)},128.,False)
        hidden = np.frombuffer(hidden_flat,dtype=np.float64).reshape(-1,49)
        matrix = csr_matrix((np.frombuffer(values,dtype=np.float64),np.frombuffer(columns,dtype=np.int32),np.frombuffer(pointers,dtype=np.int32)),shape=(len(rhs),2*N+1))
        b = np.frombuffer(rhs,dtype=np.float64)
        np.save(out/'HIDDEN.npy',hidden,allow_pickle=False)
        dump(out/'CONSTRAINT_DESCRIPTIONS.json',{'action_count':action_count,'states':state_locations,'terminal_scores':terminal_scores,'rows':descriptions,'final_delta':str(DELTA),'exact_dot_product_scope':True})
        report.update(states=len(terminal_scores),action_constraints=action_count,auxiliary_rows=2*N+1,sparse_nonzeros=int(matrix.nnz),graph_analysis_seconds=time.perf_counter()-started)
        cost = np.zeros(2*N+1); cost[-1]=1.
        options = {'time_limit':60.,'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9,'presolve':True,'threads':1}
        bounds = [(-16.,16.)]*N+[(0.,16.)]*N+[(0.,None)]
        then = time.perf_counter()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            proposal = linprog(cost,A_ub=matrix,b_ub=b,bounds=bounds,method='highs',options=options)
        report['optimizer_calls'] += 1
        report['minimax'] = {'status':int(proposal.status),'message':str(proposal.message),'iterations':int(proposal.nit),
            'wall_seconds':time.perf_counter()-then,'numeric_objective':None if proposal.fun is None else float(proposal.fun),
            'warnings':[str(w.message) for w in caught]}
        witness = None
        if proposal.status==0:
            np.savez_compressed(out/'MINIMAX_PROPOSAL.npz',x=proposal.x,marginals=proposal.ineqlin.marginals,residual=proposal.ineqlin.residual)
            witness = exact_witness(proposal,descriptions,hidden,terminal_scores,original_exact)
            report['witness'] = dump(out/'EXACT_WITNESS.json',witness)
            report['certified_bounded_class_infeasible'] = witness['certified_infeasible']
            report['minimum_action_slack_lower'] = witness['minimum_slack_lower']
            report['minimum_action_slack_lower_display'] = witness['minimum_slack_lower_display']
        if witness is not None and witness['certified_infeasible']:
            report['status'] = 'CERTIFIED_BOUNDED_AFFINE_TARGET_CLASS_INFEASIBLE'
            report['candidate_created'] = False
        elif proposal.status==0 and float(proposal.fun)<=1e-9:
            candidate_matrix = matrix[:,:2*N].tocsr()
            candidate_rhs = b.copy(); candidate_rhs[:action_count] -= float(DELTA)
            candidate_cost = np.r_[np.zeros(N),np.ones(N)]
            then = time.perf_counter()
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                candidate_fit = linprog(candidate_cost,A_ub=candidate_matrix,b_ub=candidate_rhs,bounds=bounds[:-1],method='highs',options=options)
            report['optimizer_calls'] += 1
            report['candidate_lp'] = {'status':int(candidate_fit.status),'message':str(candidate_fit.message),'wall_seconds':time.perf_counter()-then,'warnings':[str(w.message) for w in caught]}
            report['status'] = 'CANDIDATE_PROPOSAL_INCONCLUSIVE';report['candidate_created']=False
            if candidate_fit.status==0:
                candidate = copy.deepcopy(model)
                for a in range(3):
                    for j in range(48):candidate['network']['w2'][a][j]=float(original_float[a,j]+candidate_fit.x[a*49+j])
                    candidate['network']['b2'][a]=float(original_float[a,48]+candidate_fit.x[a*49+48])
                proposal_pin = dump(out/'CANDIDATE_PROPOSAL.json',candidate)
                actual = json.loads((out/'CANDIDATE_PROPOSAL.json').read_text())
                updated = [actual['network']['w2'][a]+[actual['network']['b2'][a]] for a in range(3)]
                delta = [F.from_float(float(updated[a][j]))-original_exact[a][j] for a in range(3) for j in range(49)]
                violations=[];inner=[]
                for i,description in enumerate(descriptions):
                    row,exact_b=exact_action_row(description,hidden,terminal_scores,original_exact)
                    value=sum(x*delta[j] for j,x in row.items())
                    if value>exact_b:violations.append({'row':i,'excess':str(value-exact_b)})
                    if value>exact_b-DELTA:inner.append({'row':i,'excess':str(value-exact_b+DELTA)})
                l1=sum(abs(x) for x in delta);linf=max(abs(x) for x in delta)
                protected=copy.deepcopy(actual);protected['network']['w2'][:3]=model['network']['w2'][:3];protected['network']['b2'][:3]=model['network']['b2'][:3]
                assert protected==model
                report['serialized_candidate']={'proposal':proposal_pin,'delta_l1':str(l1),'delta_linf':str(linf),'final_violations':violations,'internal_violations':inner,'protected_words':4177}
                if not violations and l1<=128 and linf<=16:
                    report['candidate']=dump(out/'CANDIDATE_APPROVED.json',actual)
                    report['status']='QUALIFIED_EXACT_AFFINE_CANDIDATE_PENDING_NATIVE';report['candidate_created']=True
        else:
            report['status']='SOLVER_OR_WITNESS_INCONCLUSIVE';report['candidate_created']=False
        report['mean_baseline_root']=[float(sum(F(w['baseline_root'][side]) for w in report['worlds'])/64) for side in ('lo','hi')]
        report['mean_free_root']=[float(sum(F(w['unrestricted_root'][side]) for w in report['worlds'])/64) for side in ('lo','hi')]
        report['mean_fixed_b_root']=[float(sum(F(w['fixed_b_root'][side]) for w in report['worlds'])/64) for side in ('lo','hi')]
        report['mean_fixed_b_optimum_limitation']=[float(sum(F(w['fixed_b_optimum_limitation'][side]) for w in report['worlds'])/64) for side in ('lo','hi')]
        report['charge_inconsistent_groups']=sum(w['charge_quotient']['action_inconsistent_groups'] for w in report['worlds'])
        report['inputs_unchanged']=all(sha(Path(p['path']).read_bytes())==p['sha256'] for p in plan['inputs']+plan['sources'])
        assert report['inputs_unchanged']
    except BaseException as error:
        report['status']='FAIL';report['error']=repr(error)
        import traceback
        report['traceback']=traceback.format_exc()
    report['wall_seconds']=time.perf_counter()-started;report['cpu_seconds']=time.process_time()-cpu_started
    report['maximum_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    receipt=dump(out/'RESULT.json',report)
    print(json.dumps({'status':report['status'],'receipt':receipt,'states':report.get('states'),'constraints':report.get('action_constraints'),
        'optimizer_calls':report['optimizer_calls'],'wall_seconds':report['wall_seconds'],'error':report.get('error'),
        'minimum_action_slack_lower_display':report.get('minimum_action_slack_lower_display')},sort_keys=True),flush=True)
    if report['status']=='FAIL':raise SystemExit(2)


if __name__=='__main__':
    main()
