#!/usr/bin/env python3
"""Pinned E6 TRAIN readout audit; structural decoder arms are not weight edits."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import time
import zipfile
import numpy as np

ARMS = ('E6', 'analytic_terminal', 'analytic_full', 'reversed_terminal')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + '\n')


def wire(values):
    return {k: {'exact': str(v), 'display': float(v)} for k, v in values.items()}


def cdf_margin(parent, child):
    atoms = sorted({r for r, _ in parent} | {r for r, _ in child})
    fp = fc = F()
    differences = []
    for reward in atoms:
        fp += sum((p for (r, _), p in parent.items() if r == reward), F())
        fc += sum((p for (r, _), p in child.items() if r == reward), F())
        differences.append(fp - fc)
    return min(differences)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('archive', 'original', 'train_root', 'source_root', 'shared_tools', 'outdir'):
        parser.add_argument('--' + key.replace('_', '-'), type=Path, required=True)
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=False)
    cpu, wall = time.process_time(), time.perf_counter()
    sys.path.insert(0, str(args.shared_tools))
    verify = module('belief_saved_verifier', args.shared_tools / 'verify_actor_and_pmf.py')
    shared = verify.m
    bank, targets, archive_pin = shared.load(args.archive)
    with zipfile.ZipFile(io.BytesIO(args.archive.read_bytes())) as archive:
        names = [n for n in archive.namelist() if n.endswith('reference/ORIGINAL_INPUT_INDEX.private.json')]
        assert len(names) == 1
        index = json.loads(archive.read(names[0]))
    raw = args.original.read_bytes()
    assert pin(raw) == {'bytes':172222,'sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'}
    artifact = json.loads(gzip.decompress(raw))
    counts = Counter()
    loader = module('belief_actor_loader', args.source_root / 'actor_loader.py')
    source_raw = {k:(args.source_root/'reference'/k).read_bytes() for k in loader.PINS}
    Policy, legal, argmax, source_receipt = loader.load(np, source_raw, counts)
    actor = Policy(artifact)
    gm = module('belief_graph_parser', args.source_root/'reference/source_graph.py')
    source_pins = {'script':pin(Path(__file__).read_bytes()),'checkpoint':pin(raw),'archive':archive_pin,
                   'actor_loader':pin((args.source_root/'actor_loader.py').read_bytes()),
                   'graph_parser':pin((args.source_root/'reference/source_graph.py').read_bytes()),
                   'shared_loader':pin((args.shared_tools/'shared147_recovery_v2.py').read_bytes()),
                   'saved_verifier':pin((args.shared_tools/'verify_actor_and_pmf.py').read_bytes())}
    protocol = {'schema':'hepta.wsp.belief-train-diagnostic-protocol.v1','arms':list(ARMS),'source_pins':source_pins,
                'worlds':128,'world_source':'pinned old TRAIN only','law':'saved learned law with exact rational row normalization',
                'actor_execution':'complete pinned predict at every reached state independently in each arm; no cross-arm prediction cache',
                'analytic_terminal':'change only side of parent SUBMIT using bank[7]',
                'analytic_full':'replace both terminal scores at every reached state with 1-2*bank[7] and 2*bank[7]-1',
                'reversed_terminal':'less likely bank[7] side at parent SUBMIT states',
                'weight_mutations':0,'heldout_reads':0,'new_worlds':0,'quality_adoption':False,'full_actor_call_cap':40000}
    save(args.outdir/'PROTOCOL.public.json',protocol)
    pooled = {arm:defaultdict(F) for arm in ARMS}
    records, rows, input_pins, per_world = [], [], {}, []
    max_bank_error = F(); side_disagreement = 0
    for number in range(128):
        world = f'{number:04d}'
        wp, npz = args.train_root/'worlds'/f'{world}.json.gz', args.train_root/'worlds'/f'{world}.npz'
        wr, nr = wp.read_bytes(), npz.read_bytes()
        for suffix, data, path in ((f'phases/train/worlds/{world}.json.gz',wr,wp),(f'phases/train/worlds/{world}.npz',nr,npz)):
            assert pin(data) == index['train_members'][suffix]
            input_pins[str(path)] = pin(data)
        obj = gm.strict_json(gzip.decompress(wr))
        actions = gm.read_actions(nr,len(obj['states']),counts)
        graph = gm.parse_world(obj,actions,counts)
        public, n = obj['public'], graph['n']
        outcomes = {}
        for arm in ARMS:
            levels = [defaultdict(F) for _ in range(n)]; levels[0][F()] = F(1)
            pmf, reached, selected = defaultdict(F), set(), {}
            for i, fees in enumerate(levels):
                reach = sum(fees.values(),F())
                if not reach: continue
                state, mask = obj['states'][i], obj['masks'][i]
                assert list(legal(public,state)) == mask
                y = actor.predict(public,state)
                counts['complete_Actor_calls'] += 1; counts[arm+'_Actor_calls'] += 1
                assert counts['complete_Actor_calls'] <= protocol['full_actor_call_cap']
                original = argmax(y,mask)
                p, oracle_p = F(float(y['bank'][7])), graph['posterior'][i]
                assert 0 <= p <= 1
                max_bank_error = max(max_bank_error,abs(p-oracle_p))
                side_disagreement += (p>F(1,2)) != (oracle_p>F(1,2))
                action = original
                if arm in ('analytic_terminal','reversed_terminal') and original in (4,5):
                    action = 5 if p>F(1,2) else 4
                    if arm == 'reversed_terminal': action = 9-action
                elif arm == 'analytic_full':
                    q = list(y['q']); q[4:6] = [1-2*float(p),2*float(p)-1]
                    action = min((j for j in range(6) if mask[j]),key=lambda j:(-q[j],j))
                assert mask[action]
                reached.add(i); selected[i] = action
                if arm == 'E6':
                    key = f'{world}:physical:{i}'
                    assert key in bank and original == actions[i] == bank[key]['original']
                    assert tuple(F(float(v)) for v in y['q']) == bank[key]['scores']
                    rows.append({'feature_ref':key,'world':world,'tick':state['tick'],'parent_action':original,
                                 'parent_reach':str(reach),'parent_logit':float(y['logit']),
                                 'parent_belief':float(y['belief']),'analytic_bank_p':float(p),'saved_law_p':str(oracle_p),
                                 'legal':[a for a,good in enumerate(mask) if good],
                                 'best_continuation_q':max((float(y['q'][a]) for a in (1,2,3) if mask[a]),default=None)})
                for fee,mass in fees.items():
                    if not mass: continue
                    counts['positive_state_fee_visits'] += 1; tick = graph['ticks'][i]
                    if action == 0: pmf[-fee,tick+1] += mass
                    elif action in (4,5):
                        correct = oracle_p if action==5 else 1-oracle_p
                        pmf[1-fee,tick+1] += mass*correct; pmf[-1-fee,tick+1] += mass*(1-correct)
                    else:
                        for probability,child,cost in graph['edges'][i][action]:
                            if probability: levels[child][fee+cost] += mass*probability
            pmf = {key:mass for key,mass in pmf.items() if mass}
            assert sum(pmf.values(),F()) == 1
            outcomes[arm] = (pmf,reached,selected)
            for key,value in pmf.items(): pooled[arm][key] += value/128
            counts['complete_world_PMFs'] += 1
        parent, reached, selected = outcomes['E6']
        assert reached == {int(k.split(':')[2]) for k in bank if k.startswith(world+':')}
        for arm in ('analytic_terminal','reversed_terminal'):
            assert outcomes[arm][1] == reached
            assert all(selected[i] in (4,5) or outcomes[arm][2][i] == selected[i] for i in reached)
            assert verify.metrics(outcomes[arm][0])['calls'] == verify.metrics(parent)['calls']
        per_world.append({'world':world,**{arm+'_fosd_margin':str(cdf_margin(parent,outcomes[arm][0])) for arm in ARMS[1:]}})
        records.append({'world':world,'arms':{arm:{'pmf':verify.encode(pmf),'reached':len(seen),'actions':{str(k):v for k,v in chosen.items()}} for arm,(pmf,seen,chosen) in outcomes.items()}})
    assert len(rows) == len(bank) == 1386
    for path,identity in input_pins.items(): assert pin(Path(path).read_bytes()) == identity
    before = verify.metrics(pooled['E6']); results = {}
    for arm in ARMS:
        value = verify.metrics(pooled[arm])
        delta = {'mean':value['mean']-before['mean'],'risk_reduction':before['risk']-value['risk'],
                 'calls_reduction':before['calls']-value['calls'],'J':value['J']-before['J']}
        results[arm] = {'metrics':wire(value),'improvement':wire(delta),'pooled_fosd_margin':str(cdf_margin(pooled['E6'],pooled[arm]))}
    for name,value in [('TRAIN_ROWS.private.json.gz',rows),('TRAIN_PMF.private.json.gz',records)]:
        data = (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
        (args.outdir/name).write_bytes(gzip.compress(data,mtime=0))
    save(args.outdir/'INPUT_IDENTITIES.private.json',input_pins); save(args.outdir/'PER_WORLD_CHECKS.private.json',per_world)
    result = {'schema':'hepta.wsp.belief-train-diagnostic-result.v1','source_pins':source_pins,'source_receipt':source_receipt,
              'counts':dict(counts),'arms':results,'parent_action_counts':dict(Counter(str(row['parent_action']) for row in rows)),
              'terminal_parent_states':sum(row['parent_action'] in (4,5) for row in rows),
              'wrong_terminal_side_states':sum(row['parent_action'] in (4,5) and row['parent_action'] != (5 if F(row['saved_law_p'])>F(1,2) else 4) for row in rows),
              'analytic_bank_saved_law_max_abs_error':str(max_bank_error),'analytic_bank_saved_law_side_disagreements':side_disagreement,
              'analytic_terminal_fosd_failed_worlds':sum(F(row['analytic_terminal_fosd_margin'])<0 for row in per_world),
              'inputs_unchanged':True,'heldout_reads':0,'new_world_generation':0,'weight_mutations':0,
              'raw_files':{name:pin((args.outdir/name).read_bytes()) for name in ('TRAIN_ROWS.private.json.gz','TRAIN_PMF.private.json.gz','INPUT_IDENTITIES.private.json','PER_WORLD_CHECKS.private.json')},
              'scope':'TRAIN model-law structural ablation; no heldout or production adoption',
              'internal_CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall}
    save(args.outdir/'RESULT.public.json',result)
    print(json.dumps({'passed':True,'counts':result['counts'],'wrong_terminal_side_states':result['wrong_terminal_side_states'],
                      'bank_saved_law_side_disagreements':side_disagreement,
                      'improvements':{arm:value['improvement'] for arm,value in results.items()},'CPU_seconds':result['internal_CPU_seconds']}),flush=True)


if __name__ == '__main__':
    main()
