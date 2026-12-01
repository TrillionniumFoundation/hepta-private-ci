"""Fixed-Q, fixed-H B49 action-region repair on the old 980 calibration states."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import LinearConstraint, linprog, minimize


def run(original, checkpoint, output):
    started = time.process_time(); output.mkdir(exist_ok=False)
    code = Path(__file__).parent
    sys.path.insert(0,str(original/'source'))
    sys.path.insert(0,str(original/'authenticated_v1/044/outer/source/reference'))
    sys.path.insert(0,str(code.parent/'wsp_repair_capacity_20261201'))
    import frame_groups
    import world_journal
    import data_contract as dc
    import value_graph as vg
    from diagnose import exact_dp, occupied
    model_raw = checkpoint.read_bytes(); model = json.loads(gzip.decompress(model_raw))
    assert hashlib.sha256(model_raw).hexdigest() == 'b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'
    base = dc.head(model); contexts = []; targets = []; all_h = []; all_old = []
    lower = []; upper = []; offsets = []; tau = 2.**-30
    for domain in ('IID','OOD'):
        raw = (original/f'actual_v1/owner/science/INPUT_frame_{domain}.original').read_bytes()
        _, body = frame_groups.decode(raw,{},lambda:None)
        prefix = world_journal.recover(body,{},lambda:None)['checkpoint']['prefix']
        graph = prefix['graph']; hidden = prefix['hidden']; old = prefix['raw']['KEEP']
        scores, _, logits = vg.strict_scores(base,hidden)
        assert scores.tobytes() == old['scores'].tobytes()
        assert all(mask[0] and mask[4] and mask[5] for mask in graph['masks'])
        values, qs, _ = exact_dp(graph,old['actions']); occupancy = occupied(graph,old['actions'])
        start = len(lower); offsets.append(start)
        for i, action in enumerate(old['actions']):
            action = int(action); m = max([0.]+[float(scores[i,a]) for a in (1,2,3) if graph['masks'][i][a]])
            z0 = float(logits[i,3])
            if m >= 1:
                assert action in (0,1,2,3); lo,hi = -np.inf,np.inf
            else:
                t = math.log1p(m)-math.log1p(-m)
                if action in (0,1,2,3):
                    assert -t-1e-12 <= z0 <= t+1e-12
                    lo = -t+max(0.,min(tau,(z0+t)/2))
                    hi = t-max(0.,min(tau,(t-z0)/2))
                elif action == 4:
                    assert -z0 >= t-1e-12
                    lo,hi = -np.inf,-t-max(0.,min(tau,(-z0-t)/2))
                else:
                    assert z0 >= t-1e-12
                    lo,hi = t+max(0.,min(tau,(z0-t)/2)),np.inf
            lower.append(lo); upper.append(hi); all_old.append(action)
            if action in (4,5) and occupancy[i] > 0 and qs[i][9-action] > values[i]:
                targets.append({'domain':domain,'state':i,'global_state':start+i,'desired':9-action,
                    'm':m,'advantage':qs[i][9-action]-values[i],'occupancy':occupancy[i]})
        all_h.extend(hidden)
        contexts.append((domain,graph,hidden,old,values,qs))
    H = np.asarray(all_h); baseline = base[3]; low = np.asarray(lower); high = np.asarray(upper)
    assert H.shape == (980,49) and len(targets) == 1 and targets[0]['domain'] == 'OOD' and targets[0]['state'] == 435
    results = []
    for target in targets:
        lo,hi = low.copy(),high.copy(); index=target['global_state']; m=target['m']
        assert m < 1
        t = math.log1p(m)-math.log1p(-m)
        if target['desired'] == 4:lo[index],hi[index] = -np.inf,-t-tau
        else:lo[index],hi[index] = t+tau,np.inf
        rows = np.r_[H[np.isfinite(hi)],-H[np.isfinite(lo)]]
        bounds = np.r_[hi[np.isfinite(hi)],-lo[np.isfinite(lo)]]
        feasible = linprog(np.zeros(49),A_ub=rows,b_ub=bounds,bounds=[(None,None)]*49,method='highs')
        record = {'target':{k:v for k,v in target.items() if k not in ('advantage','occupancy')},
            'target_exact_advantage':str(target['advantage']),'target_exact_occupancy':str(target['occupancy']),
            'linear_feasibility_success':bool(feasible.success),'linear_feasibility_status':int(feasible.status),
            'linear_feasibility_message':str(feasible.message),'linear_halfspaces':len(bounds)}
        if feasible.success:
            solution = minimize(lambda x:.5*np.dot(x-baseline,x-baseline),feasible.x,
                jac=lambda x:x-baseline,method='SLSQP',constraints=LinearConstraint(H,lo,hi),
                options={'maxiter':512,'ftol':1e-13})
            head=base.copy();head[3]=solution.x
            norm=dc.exact_radius(base,head);violations=0;changed=[];gains={};all_noninferior=True
            for domain,graph,hidden,old,values,qs in contexts:
                scores,_,_=vg.strict_scores(head,hidden)
                actions=np.where(graph['masks'],scores,-np.inf).argmax(1)
                for i,a in enumerate(actions):
                    violations+=int(qs[i][int(a)]<values[i])
                    if a!=old['actions'][i]:changed.append({'domain':domain,'state':i,'old':int(old['actions'][i]),'new':int(a)})
                new,_,_=exact_dp(graph,actions)
                all_noninferior &= all(a>=b for a,b in zip(new,values))
                gains[domain]=str(new[graph['initial']]-values[graph['initial']])
            expected=[{'domain':target['domain'],'state':target['state'],'old':9-target['desired'],'new':target['desired']}]
            safe=bool(norm['within_shared_ball'] and violations==0 and changed==expected and all_noninferior and F(gains[target['domain']])>0)
            exact_slacks=[F(float(b))-sum((F(float(v))*F(float(w)) for v,w in zip(row,head[3])),F(0)) for row,b in zip(rows,bounds)]
            record.update(solver_success=bool(solution.success),solver_iterations=int(solution.nit),solver_message=str(solution.message),
                numeric_delta_norm=norm['numeric_delta_norm'],exact_radius=norm,actual_changed_actions=changed,
                harmful_exact_advantages=int(violations),all_state_noninferiority=bool(all_noninferior),
                exact_root_gains=gains,minimum_exact_dyadic_halfspace_slack=str(min(exact_slacks)),accepted_finite_calibration_edit=safe)
            np.savez_compressed(output/'OPTIMIZATION.private.npz',H=H,lower=lo,upper=hi,base=base,candidate=head)
            if safe:
                candidate,radius=dc.model_with_head(model,head,'B')
                packed=gzip.compress((dc.canonical(candidate)+'\n').encode(),mtime=0)
                (output/'B49_ACTION_REPAIR.MODEL.json.gz').write_bytes(packed)
                record['checkpoint']={'bytes':len(packed),'sha256':hashlib.sha256(packed).hexdigest()}
        results.append(record)
    result={'status':'FINITE_CALIBRATION_DIAGNOSTIC_COMPLETE','states':980,'targets':len(targets),
        'results':results,'new_random_worlds':0,'neural_backward_steps':0,'unchanged_Q147_and_body':True,
        'new_cloud_confirmation_used':False,'new_population_quality_claim':False,'cpu_seconds':time.process_time()-started,
        'protocol_sha256':hashlib.sha256((code/'PROTOCOL.json').read_bytes()).hexdigest()}
    (output/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
