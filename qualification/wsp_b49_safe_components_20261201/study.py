"""One deterministic B49 minimum-L1 proposal in disclosed safe action components."""
import copy
from fractions import Fraction as F
import gzip
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
from scipy import sparse
from scipy.optimize import linprog

GRAPH_SHA = '5466a067bad6f75bbbf8e877461b56632fbcaffe6fa2af9dd3248842428e2dca'
KEEP_SHA = 'b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def values(graph, actions):
    result = [None]*len(actions)
    for i in sorted(range(len(actions)), key=lambda j: (-graph['states'][j]['tick'], -j)):
        a = int(actions[i])
        assert graph['masks'][i][a]
        result[i] = F(graph['terminal'][i][a]) if a in (0, 4, 5) else sum(
            (F(p)*(result[j]-F(fee)) for p, j, fee in graph['edges'][i][a-1]), F(0))
    return result


def action_values(graph, baseline, i):
    return [(F(graph['terminal'][i][a]) if a in (0, 4, 5) else sum(
        (F(p)*(baseline[j]-F(fee)) for p, j, fee in graph['edges'][i][a-1]), F(0)))
        if graph['masks'][i][a] else None for a in range(6)]


def occupancy(graph, actions):
    out = [F(0)]*len(actions)
    out[graph['initial']] = F(1)
    for i in sorted(range(len(actions)), key=lambda j: (graph['states'][j]['tick'], j)):
        a = int(actions[i])
        if a in (1, 2, 3):
            for p, j, _ in graph['edges'][i][a-1]:
                out[j] += out[i]*F(p)
    return out


def exact_dot(row, coefficients):
    # Integer accumulation avoids repeated Fraction normalization at each multiply/add.
    products = []
    for h, (n, e) in zip(row, coefficients):
        hn, hd = float(h).as_integer_ratio()
        products.append((hn*n, hd.bit_length()-1+e))
    exponent = max(e for _, e in products)
    return F(sum(n << (exponent-e) for n, e in products), 1 << exponent)


def outward(value, direction):
    result = float(value)
    if (direction < 0 and F(result) > value) or (direction > 0 and F(result) < value):
        result = math.nextafter(result, -math.inf if direction < 0 else math.inf)
    return result


def component(safe, selected):
    assert safe[selected]
    left = right = selected
    while left and safe[left-1]:
        left -= 1
    while right < 2 and safe[right+1]:
        right += 1
    return left, right


def run(original, checkpoint, archive, output):
    start_cpu, start_wall = time.process_time(), time.monotonic()
    output.mkdir(exist_ok=False)
    protocol_raw = (Path(__file__).parent/'PROTOCOL.json').read_bytes()
    assert digest(archive.read_bytes()) == GRAPH_SHA and digest(checkpoint.read_bytes()) == KEEP_SHA
    sys.path.insert(0, str(original/'authenticated_v1/044/outer/source/reference'))
    import value_graph as vg
    model = json.loads(gzip.decompress(checkpoint.read_bytes()))
    base = np.column_stack((np.asarray(model['network']['w2']), np.asarray(model['network']['b2'])))
    coeff = [(n, d.bit_length()-1) for n, d in map(float.as_integer_ratio, base[3])]
    contexts, targets, hidden, lower, upper = [], [], [], [], []
    expansions, inverse_deviations, safe_counts = [], [], {}
    keep_min_slack = None
    with zipfile.ZipFile(archive) as z:
        inventory = [json.loads(line) for line in z.read('repair/confirmation/OBSERVATIONS.jsonl').decode().splitlines()]
        assert len(inventory) == 128
        for meta in inventory:
            ordinal = meta['ordinal']; prefix = f'repair/confirmation/world_{ordinal:03}/'
            raw = gzip.decompress(z.read(prefix+'graph.private.json.gz'))
            assert digest(raw) == meta['graph_sha256']
            graph = json.loads(raw)
            with np.load(BytesIO(z.read(prefix+'arrays.private.npz')), allow_pickle=False) as a:
                H, old, captured = a['hidden'].copy(), a['KEEP_actions'].copy(), a['KEEP_scores'].copy()
            scores, _, logits = vg.strict_scores(base, H)
            assert scores.tobytes() == captured.tobytes()
            assert np.where(graph['masks'], scores, -np.inf).argmax(1).tobytes() == old.tobytes()
            baseline = values(graph, old); qs = [action_values(graph, baseline, i) for i in range(len(old))]
            occ = occupancy(graph, old); offset = len(lower)
            for i, a in enumerate(old):
                a = int(a); assert all(graph['masks'][i][j] for j in (0, 4, 5))
                c = max((j for j in range(4) if graph['masks'][i][j]), key=lambda j: (scores[i,j], -j))
                m = float(scores[i,c]); assert m >= 0 and qs[i][a] == baseline[i]
                exact_z = exact_dot(H[i], coeff)
                if m >= 1:
                    assert a == c
                    lo, hi, t, cell = -math.inf, math.inf, None, [0, 2]
                    safe = [qs[i][4] >= baseline[i], True, qs[i][5] >= baseline[i]]
                else:
                    t = math.log1p(m)-math.log1p(-m)
                    region = 0 if a == 4 else 2 if a == 5 else 1
                    safe = [qs[i][4] >= baseline[i], qs[i][c] >= baseline[i], qs[i][5] >= baseline[i]]
                    left, right = component(safe, region); cell = [left, right]
                    lo = -math.inf if left == 0 else -t if left == 1 else t
                    hi = math.inf if right == 2 else t if right == 1 else -t
                    if left == 2:
                        lo += max(0., min(2.**-30, float(exact_z-F(lo))/2))
                    if right == 0:
                        hi -= max(0., min(2.**-30, float(F(hi)-exact_z)/2))
                    ideal_side = -1 if region == 0 else 1 if region == 2 else 0
                    outside = (ideal_side < 0 and exact_z > F(-t)) or (ideal_side > 0 and exact_z < F(t)) or (ideal_side == 0 and not -F(t) <= exact_z <= F(t))
                    if outside:
                        inverse_deviations.append({'world':ordinal,'state':i,'old_action':a,'t':t,'exact_affine':str(exact_z),'executed_logit':float(logits[i,3])})
                    old_lo, old_hi = lo, hi
                    if math.isfinite(lo) and F(lo) > exact_z: lo = outward(exact_z, -1)
                    if math.isfinite(hi) and F(hi) < exact_z: hi = outward(exact_z, 1)
                    if lo != old_lo or hi != old_hi:
                        expansions.append({'world':ordinal,'state':i,'old_bounds':[old_lo if math.isfinite(old_lo) else None,old_hi if math.isfinite(old_hi) else None],'new_bounds':[lo if math.isfinite(lo) else None,hi if math.isfinite(hi) else None]})
                for slack in ([exact_z-F(lo)] if math.isfinite(lo) else [])+([F(hi)-exact_z] if math.isfinite(hi) else []):
                    assert slack >= 0
                    keep_min_slack = slack if keep_min_slack is None else min(keep_min_slack, slack)
                pattern = ''.join(str(int(x)) for x in safe)
                safe_counts[pattern] = safe_counts.get(pattern, 0)+1
                lower.append(lo); upper.append(hi)
                if a in (4, 5) and occ[i] > 0 and qs[i][9-a] > baseline[i]:
                    assert t is not None
                    advantage = qs[i][9-a]-baseline[i]
                    targets.append({'ordinal':ordinal,'domain':meta['domain'],'state':i,'global_state':offset+i,'old':a,'desired':9-a,'t':t,'m':m,'occupancy':occ[i],'advantage':advantage,'gain_weight':occ[i]*advantage})
            hidden.append(H)
            contexts.append((meta, graph, H, old, scores, baseline, qs))
    assert len(lower) == 59256 and targets
    target = max(targets, key=lambda q: (q['gain_weight'], -q['ordinal'], -q['state']))
    low, high, H = np.asarray(lower), np.asarray(upper), np.concatenate(hidden)
    target_i = target['global_state']
    if target['desired'] == 4: low[target_i], high[target_i] = -math.inf, -target['t']-2.**-20
    else: low[target_i], high[target_i] = target['t']+2.**-20, math.inf
    target_record = {k: str(v) if isinstance(v, F) else v for k, v in target.items()}
    preparation = {'schema':'hepta-B49-safe-components-preparation-v1','protocol_sha256':digest(protocol_raw),'source_sha256':digest(Path(__file__).read_bytes()),'target_rule_eligible_count':len(targets),'target':target_record,'safe_region_patterns':safe_counts,'old_exact_affine_minimum_slack_before_target':str(keep_min_slack),'threshold_inverse_deviations':inverse_deviations,'KEEP_containment_expansions':expansions,'worlds':128,'states':len(H),'new_worlds':0,'cloud512_used':False}
    write_json(output/'PREPARATION.private.json', preparation)
    np.savez_compressed(output/'CONSTRAINTS.private.npz', H=H, lower=low, upper=high, original_head=base)
    # Save the unique constructed target and proposal before the single optimization call.
    for path in (output/'PREPARATION.private.json', output/'CONSTRAINTS.private.npz'):
        with path.open('rb') as f:
            import os
            os.fsync(f.fileno())
    finite_hi, finite_lo = np.isfinite(high), np.isfinite(low)
    A = sparse.vstack((sparse.csr_matrix(H[finite_hi]), sparse.csr_matrix(-H[finite_lo])), format='csr')
    bounds = np.r_[high[finite_hi], -low[finite_lo]]
    zero = sparse.csr_matrix((A.shape[0], 49)); eye = sparse.eye(49, format='csr')
    matrix = sparse.vstack((sparse.hstack((A,zero)), sparse.hstack((eye,-eye)), sparse.hstack((-eye,-eye))), format='csr')
    rhs = np.r_[bounds, base[3], -base[3]]
    solve_start = time.process_time()
    proposal = linprog(np.r_[np.zeros(49),np.ones(49)], A_ub=matrix, b_ub=rhs,
        bounds=[(None,None)]*49+[(0,None)]*49, method='highs-ds',
        options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9,'time_limit':120.})
    solve_cpu = time.process_time()-solve_start
    result = {'status':'DISCLOSED_SAFE_COMPONENT_SINGLE_PROPOSAL_COMPLETE','worlds':128,'states':len(H),'target':target_record,'solver_success':bool(proposal.success),'solver_status':int(proposal.status),'solver_message':str(proposal.message),'solver_iterations':int(proposal.nit),'solver_cpu_seconds':solve_cpu,'constraint_rows':matrix.shape[0],'new_random_worlds':0,'neural_backward_steps':0,'cloud512_used':False,'accepted_finite_domain_weight_edit':False,'population_or_market_guarantee':False,'protocol_sha256':digest(protocol_raw),'source_sha256':digest(Path(__file__).read_bytes())}
    observations = []
    if proposal.x is not None:
        head = base.copy(); head[3] = proposal.x[:49]
        candidate = copy.deepcopy(model)
        candidate['network']['w2'][3] = head[3,:48].tolist()
        candidate['network']['b2'][3] = float(head[3,48])
        packed = gzip.compress((json.dumps(candidate,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode(),mtime=0)
        path = output/'PROPOSED_B49.MODEL.json.gz'; path.write_bytes(packed)
        # From here onward the reloaded stored checkpoint, not the optimizer array, is evaluated.
        candidate = json.loads(gzip.decompress(path.read_bytes()))
        head = np.column_stack((candidate['network']['w2'],candidate['network']['b2']))
        radius2 = sum((F(float(v))**2 for v in base[:3].flat),F(0))/4
        delta2 = sum(((F(float(v))-F(float(w)))**2 for v,w in zip(head.flat,base.flat)),F(0))
        all_ni, all_adv, changed, target_met = True, True, 0, False
        for meta, graph, h, old, old_scores, baseline, qs in contexts:
            scores = vg.strict_scores(head,h)[0]
            assert scores[:,:4].tobytes() == old_scores[:,:4].tobytes()
            actions = np.where(graph['masks'],scores,-np.inf).argmax(1)
            new = values(graph,actions)
            harmful = [i for i,a in enumerate(actions) if qs[i][int(a)] < baseline[i]]
            worse = [i for i,(v,b) in enumerate(zip(new,baseline)) if v < b]
            all_ni &= not worse; all_adv &= not harmful
            changed_here = int(np.sum(actions != old)); changed += changed_here
            if meta['ordinal'] == target['ordinal']: target_met = int(actions[target['state']]) == target['desired']
            gain = new[graph['initial']]-baseline[graph['initial']]
            observations.append({'ordinal':meta['ordinal'],'domain':meta['domain'],'states':len(h),'graph_sha256':meta['graph_sha256'],'root_gain_exact':str(gain),'root_gain':float(gain),'changed_actions':changed_here,'negative_KEEP_advantage_states':len(harmful),'worse_value_states':len(worse),'negative_advantage_witnesses':[{'state':i,'old':int(old[i]),'new':int(actions[i]),'exact_advantage':str(qs[i][int(actions[i])]-baseline[i])} for i in harmful[:8]]})
            np.savez_compressed(output/f'world_{meta["ordinal"]:03}.actions.private.npz', KEEP=old, PROPOSAL=actions)
        stats = {}
        for domain in ('IID','OOD'):
            rows = [r for r in observations if r['domain'] == domain]; assert len(rows) == 64
            gains = [F(r['root_gain_exact']) for r in rows]
            stats[domain] = {'mean_gain':float(sum(gains,F(0))/64),'exact_mean_gain':str(sum(gains,F(0))/64),'wins':sum(g>0 for g in gains),'ties':sum(g==0 for g in gains),'losses':sum(g<0 for g in gains),'minimum_gain':float(min(gains)),'maximum_gain':float(max(gains)),'changed_actions':sum(r['changed_actions'] for r in rows),'negative_KEEP_advantage_states':sum(r['negative_KEEP_advantage_states'] for r in rows),'worse_value_states':sum(r['worse_value_states'] for r in rows)}
        accepted = bool(proposal.success and 0 < delta2 <= radius2 and all_ni and all_adv and target_met and any(F(r['root_gain_exact'])>0 for r in observations))
        result.update(checkpoint={'path':path.name,'sha256':digest(packed),'bytes':len(packed)},exact_delta_squared=str(delta2),exact_radius_squared=str(radius2),delta_norm_display=math.sqrt(float(delta2)),within_exact_shared_radius=bool(delta2<=radius2),target_action_met=target_met,changed_actions=changed,all_state_exact_value_noninferiority=all_ni,all_state_exact_KEEP_advantage_nonnegative=all_adv,accepted_finite_domain_weight_edit=accepted,statistics=stats,lp_numeric_maximum_violation=float(np.max(matrix@proposal.x-rhs)),lp_l1_objective=float(proposal.fun))
        np.savez_compressed(output/'LP_SOLUTION.private.npz',solution=proposal.x,head=head,inequality_marginals=proposal.ineqlin.marginals)
    else:
        result['no_checkpoint_produced'] = True
        result['infeasibility_certificate'] = False
    result.update(cpu_seconds=time.process_time()-start_cpu,wall_seconds=time.monotonic()-start_wall)
    write_json(output/'OBSERVATIONS.private.json',observations)
    write_json(output/'RESULT.json',result)
    print(json.dumps(result),flush=True)


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:]))
