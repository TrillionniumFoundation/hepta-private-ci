"""Development-only conservative ray editing with exact policy rechecks."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import os
import resource
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / 'neuron_root_policy_r2_20261222_a467'
sys.path.insert(0, str(PRIOR))
import numpy as np
import common as c
import root_eval as re


def ident(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, value):
    path = HERE / path
    raw = value if isinstance(value, bytes) else c.encoded(value)
    if path.suffix == '.gz':
        raw = gzip.compress(raw, mtime=0)
    if sum(x.stat().st_size for x in HERE.rglob('*') if x.is_file()) + len(raw) > 8*1024**2:
        raise ValueError('pre-write output budget exceeded')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return ident(path)


def norm2(theta, parent):
    return sum(((F(float(a))-F(float(b)))**2
                for a, b in zip(theta.ravel(), parent.ravel())), F(0))


def classify(data, p, index, counts):
    """Signs use rational canonical Q, never rounded stored Q signs."""
    bad = {name: np.zeros((len(data['H']), 6), dtype=bool)
           for name in ('learned', 'independent')}
    reader = data['mc'].Reader(p['archive_path'], index)
    offset = 0
    try:
        for case in index['cases']:
            reader.clear_world_cache()
            world = reader.json(case['world'])
            n = case['states']
            parent = data['actions'][offset:offset+n]
            assert parent.tobytes() == reader.raw(case['baselines']['e6']['actions'])
            for name in bad:
                rawlaw = world['raw_laws'][name]
                law = data['core'].parse_law(rawlaw, world['states'], world['masks'])
                law = data['graph'].posterior_canonical(law, list(map(F, rawlaw['posterior'])))
                old = list(map(F, reader.json(case['baselines']['e6']['canonical'][name])['values_exact']))
                for i in range(n):
                    for a in range(6):
                        if not law['masks'][i][a]:
                            continue
                        q = re.q_value(law, old, i, a, data['core'].bounded)
                        if a == parent[i]:
                            assert q == old[i]
                        if name == 'learned':
                            assert float(q) == data['q'][offset+i, a]
                        bad[name][offset+i, a] = q < old[i]
                        counts['exact_legal_Q_classifications'] += 1
                counts['classified_laws'] += 1
            offset += n
        assert offset == len(data['H'])
        reader.assert_stable()
        save('run_v1/CLASSIFICATION_READS.json', sorted(reader.read_files))
    finally:
        reader.close()
    for name, mask in bad.items():
        assert not mask[np.arange(offset), data['actions']].any()
        save('run_v1/BAD_'+name+'.u8.gz', mask.astype('u1').tobytes())
    return bad


def proposals(data, protocol, bad, counts):
    parent = np.frombuffer((PRIOR/'fit_v1/PARENT_THETA147.f64le').read_bytes(), dtype='<f8').reshape(3,49)
    n, parent_actions = len(data['H']), data['actions']
    z0 = c.scores(data['out'])
    row = np.arange(n)
    g0 = z0[row, parent_actions, None] - z0
    earlier = np.arange(6)[None, :] < parent_actions[:, None]
    gamma = np.where(earlier, np.minimum(protocol['tie_margin'], g0/2), 0.)
    policies = {'e6': parent_actions.tobytes()}
    records = {}
    for source in protocol['directions']:
        theta = np.frombuffer((PRIOR/'fit_v1'/source/'THETA147.f64le').read_bytes(), dtype='<f8').reshape(3,49)
        original = gzip.decompress((PRIOR/'fit_v1'/source/'ACTIONS.u8.gz').read_bytes())
        policies['original__'+source] = original
        dz = np.zeros((n,6))
        dz[:,1:4] = data['H'] @ (theta-parent).T
        dg = dz[row,parent_actions,None] - dz
        source_norm = norm2(theta, parent)
        for mode in protocol['constraint_modes']:
            mask = bad['learned'].copy()
            if mode == 'both':
                mask |= bad['independent']
            assert np.all(g0[mask] >= gamma[mask])
            tightening = mask & (dg < 0)
            limits = np.full((n,6), np.inf)
            limits[tightening] = (g0[tightening]-gamma[tightening]) / -dg[tightening]
            bound = float(min(1., np.min(limits)))
            assert np.isfinite(bound) and 0 <= bound <= 1
            first_index = np.unravel_index(int(np.argmin(limits)), limits.shape)
            tau = float(np.nextafter(bound, 0.)) if 0 < bound < 1 else bound
            trial_records, final = [], None
            for attempt in range(protocol['maximum_backoffs']+1):
                candidate = theta.copy() if tau == 1 else parent + tau*(theta-parent)
                delta_norm = norm2(candidate, parent)
                if tau == 0:
                    action = parent_actions.copy()
                else:
                    counts['cached_head_forward_rows_started'] += n
                    _, action = c.actual_forward(data, candidate)
                    counts['cached_head_forward_rows_completed'] += n
                violations = int(mask[row,action].sum())
                trial_records.append(dict(attempt=attempt, tau=tau,
                    negative_advantage_states=violations, actual_norm_squared=str(delta_norm)))
                if not violations and delta_norm <= source_norm:
                    final = candidate, action, tau
                    break
                tau *= .5
            fallback = final is None
            if fallback:
                final = parent.copy(), parent_actions.copy(), 0.
            candidate, action, tau = final
            assert not mask[row,action].any()
            assert norm2(candidate,parent) <= source_norm
            label = mode+'__'+source
            policies[label] = action.tobytes()
            records[label] = dict(source=source, mode=mode, proposal_ray_upper_float=bound,
                final_tau=tau, first_tightening_state=int(first_index[0]),
                first_tightening_bad_action=int(first_index[1]),
                constraints=int(mask.sum()), fallback_to_parent=fallback,
                trials=trial_records, changed_all_states=int(np.sum(action!=parent_actions)),
                negative_advantage_all_states={law:int(b[row,action].sum()) for law,b in bad.items()},
                actual_norm_squared=str(norm2(candidate,parent)), source_norm_squared=str(source_norm),
                theta=save('run_v1/'+label+'/THETA147.f64le', candidate.astype('<f8').tobytes()),
                actions=save('run_v1/'+label+'/ACTIONS.u8.gz', action.tobytes()))
    save('run_v1/PROPOSALS.json', records)
    return policies, records


def assess(data, p, index, policies, records, counts):
    rows, mixes = [], {law:defaultdict(lambda:defaultdict(F)) for law in ('learned','independent')}
    reader = data['mc'].Reader(p['archive_path'], index)
    offset = 0
    try:
        for wi, case in enumerate(index['cases']):
            reader.clear_world_cache()
            world = reader.json(case['world'])
            n = case['states']
            prior = c.load(PRIOR/'audit_v1/worlds'/(case['name']+'.json.gz'))['laws']
            record = {'name':case['name'],'split':case['split'],'laws':{}}
            for lawname in ('learned','independent'):
                rawlaw = world['raw_laws'][lawname]
                posterior = list(map(F,rawlaw['posterior']))
                law = data['core'].parse_law(rawlaw, world['states'], world['masks'])
                canonical = data['graph'].posterior_canonical(law, posterior)
                old = list(map(F,reader.json(case['baselines']['e6']['canonical'][lawname])['values_exact']))
                base = policies['e6'][offset:offset+n]
                assert old[0] == F(prior[lawname]['e6']['value'])
                cache = {base:prior[lawname]['e6']}
                for label, actions in policies.items():
                    if label.startswith('original__'):
                        cache[actions[offset:offset+n]] = prior[lawname][label[len('original__'):]]
                lawrows = {'r3':prior[lawname]['r3']}
                for label, all_actions in policies.items():
                    actions = all_actions[offset:offset+n]
                    if actions in cache:
                        result = dict(cache[actions])
                        counts['exact_complete_policy_reuses'] += 1
                    else:
                        changed = {i for i,(a,b) in enumerate(zip(actions,base)) if a!=b}
                        result = re.evaluate(canonical,actions,base,old,counts,data['core'].bounded)
                        pmf = data['graph'].complete_pmf(law,posterior,actions,changed)
                        assert pmf['mean'] == F(result['value'])
                        assert pmf['calls'] == F(result['calls'])
                        assert sum(pmf['firsthit'].values(),F(0)) == F(result['first_mass'])
                        result.update(cvar95=str(pmf['cvar95']),
                            payoff=[{'payoff':str(v),'mass':str(m)} for v,m in sorted(pmf['payoff'].items())])
                        cache[actions] = result
                        counts['new_complete_PMFs'] += 1
                        counts['independent_PMF_checks'] += 3
                    if label in records and (records[label]['mode']=='both' or lawname=='learned'):
                        assert F(result['gain']) >= 0, 'exact root improvement must follow all-state gate'
                    lawrows[label] = result
                for label, result in lawrows.items():
                    for bucket in result['payoff']:
                        mixes[lawname][label][F(bucket['payoff'])] += F(bucket['mass'])/177
                record['laws'][lawname] = lawrows
            save('run_v1/worlds/'+case['name']+'.json.gz',record)
            rows.append(record)
            offset += n
            if (wi+1)%30==0:
                print('paired development worlds completed',wi+1,flush=True)
        reader.assert_stable()
        save('run_v1/EVALUATION_READS.json', sorted(reader.read_files))
    finally:
        reader.close()
    summary = {}
    for law in mixes:
        summary[law] = {}
        base_pooled = data['core'].cvar_loss(mixes[law]['e6'],F(95,100))
        for label, distribution in mixes[law].items():
            assert sum(distribution.values(),F(0)) == 1
            gains = [F(r['laws'][law][label]['value'])-F(r['laws'][law]['e6']['value']) for r in rows]
            calls = [F(r['laws'][law][label]['calls'])-F(r['laws'][law]['e6']['calls']) for r in rows]
            risk = [F(r['laws'][law][label]['cvar95'])-F(r['laws'][law]['e6']['cvar95']) for r in rows]
            pooled = data['core'].cvar_loss(distribution,F(95,100))
            summary[law][label] = dict(mean_gain=re.record_mean(gains),mean_calls_delta=re.record_mean(calls),
                mean_world_loss_CVaR95_delta=re.record_mean(risk),pooled_loss_CVaR95_delta=str(pooled-base_pooled),
                pooled_loss_CVaR95_delta_display=float(pooled-base_pooled),
                positive_roots=sum(x>0 for x in gains),negative_roots=sum(x<0 for x in gains),
                zero_roots=sum(x==0 for x in gains),worst_root_gain=str(min(gains)))
    save('run_v1/MIXTURE_PAYOFFS.json.gz', {law:{label:[{'payoff':str(v),'mass':str(m)}
        for v,m in sorted(d.items())] for label,d in models.items()} for law,models in mixes.items()})
    return summary


def main(expected):
    wall,cpu = time.monotonic(),time.process_time()
    protocol = c.load(HERE/'PROTOCOL.json')
    assert ident(HERE/'PROTOCOL.json')['sha256']==expected
    for path, identity in protocol['inputs'].items():
        assert ident(path)==identity,path
    c.bounds(protocol['CPU_seconds'],protocol['wall_seconds'])
    sys.set_int_max_str_digits(200000)
    save('run_v1/START.json',{'protocol_sha256':expected,'status':'started'})
    counts = defaultdict(int)
    result = dict(schema='hepta.development.safe-ray.v1',completed=False,
        protocol_sha256=expected,new_worlds=0,gradient_updates=0,production_adoption=False,
        all_laws_used_as_development=True,global_CVaR_guarantee=False)
    try:
        p=c.load(PRIOR/'PROTOCOL.json')
        counts['cached_head_forward_rows_started'] += p['states']
        data=c.load_inputs(p)
        counts['cached_head_forward_rows_completed'] += p['states']
        index=c.load(PRIOR/'AUDIT_INPUT_MANIFEST.json')
        bad=classify(data,p,index,counts)
        policies,records=proposals(data,protocol,bad,counts)
        result['summary']=assess(data,p,index,policies,records,counts)
        result['proposal_summary']=records
        result['completed']=True
    except BaseException as exc:
        result['error'],result['traceback']=repr(exc),traceback.format_exc()
        raise
    finally:
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-cpu,
            wall_seconds=time.monotonic()-wall,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save('run_v1/RESULT.json',result)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--protocol-sha256',required=True)
    main(parser.parse_args().protocol_sha256)
