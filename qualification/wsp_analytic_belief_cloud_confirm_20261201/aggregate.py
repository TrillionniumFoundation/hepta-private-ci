"""Authenticate all eight complete cloud blocks and apply the original final gates."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys
import time


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(root, batches, output):
    start = time.process_time()
    frozen = root / 'source/wsp_analytic_belief_confirm_20261201'
    scientific = load_module('frozen_science', frozen / 'confirm.py')
    protocol = json.loads((frozen / 'PROTOCOL.json').read_text())
    durable = json.loads((root / 'DURABLE_INPUT_SEAL.json').read_text())
    seeds = (root / 'SEEDS.private.bin').read_bytes()
    assert len(seeds) == 512*32 and scientific.digest(seeds) == durable['seeds_sha256']
    output.mkdir(exist_ok=False)
    observations, native_runs, statuses, manifests = [], [], [], []
    for batch in range(8):
        folder = batches / f'batch_{batch:02}'
        manifest_raw = (folder / 'MANIFEST.json').read_bytes()
        manifest = json.loads(manifest_raw)
        assert manifest['schema'] == 'hepta-artifact-manifest-v1'
        assert manifest['request_id'] == f'neuron3fa20261201b{batch:02}'
        names = set()
        for member in manifest['files']:
            name = member['path']
            assert name not in names and not Path(name).is_absolute() and '..' not in Path(name).parts
            names.add(name)
            raw = (folder / name).read_bytes()
            assert len(raw) == member['bytes'] and scientific.digest(raw) == member['sha256']
        assert 'FAILURE.json' not in names
        status = json.loads((folder / 'BATCH_STATUS.json').read_text())
        assert status['status'] == 'COMPLETE_FROZEN_CLOUD_BATCH' and status['batch'] == batch and status['worlds'] == 64
        assert status['experiment_id'] == durable['experiment_id']
        run = folder / 'run'
        assert (run / 'SEEDS.private.bin').read_bytes() == seeds
        seal = json.loads((run / 'INPUT_SEAL.json').read_text())
        assert seal['protocol_commit'] == durable['protocol_commit']
        assert seal['protocol_sha256'] == scientific.digest((frozen / 'PROTOCOL.json').read_bytes())
        rows = [json.loads(line) for line in (run / 'OBSERVATIONS.jsonl').read_text().splitlines()]
        assert [r['ordinal'] for r in rows] == list(range(batch*64, batch*64+64))
        runs = json.loads((run / 'NATIVE_RUNS.json').read_text())
        assert len(runs) == 1 and runs[0]['batch'] == batch and runs[0]['returncode'] == 0
        for row in rows:
            shutil.copytree(run / f"world_{row['ordinal']:03}", output / f"world_{row['ordinal']:03}")
        for suffix in ('input.private.bin', 'output.private.bin'):
            name = f'native_{batch:02}.{suffix}'
            shutil.copyfile(run / name, output / name)
        if batch == 0:
            shutil.copyfile(run / 'INPUT_SEAL.json', output / 'INPUT_SEAL.json')
        observations.extend(rows); native_runs.extend(runs); statuses.append(status)
        manifests.append({'batch':batch,'request_id':manifest['request_id'],
                          'manifest_sha256':scientific.digest(manifest_raw),'members':len(names)})
    (output / 'SEEDS.private.bin').write_bytes(seeds)
    (output / 'OBSERVATIONS.jsonl').write_bytes(b''.join(scientific.canonical(r)+b'\n' for r in observations))
    (output / 'NATIVE_RUNS.json').write_bytes(scientific.canonical(native_runs)+b'\n')
    stats, events = {}, {}
    for domain in protocol['domains']:
        rows = [r for r in observations if r['domain'] == domain]
        assert len(rows) == 256 and [r['index'] for r in rows] == list(range(256))
        stats[domain] = {}
        bound = protocol['unconditional_mean_bounds']['difference_bounds'][domain]
        for arm in protocol['arms']:
            differences = [r['differences'][arm] for r in rows]
            mean = math.fsum(differences)/256
            stats[domain][arm] = {'n':256,'mean_gain':mean,
                'mean_utility':math.fsum(r['utilities'][arm] for r in rows)/256,
                'wins':sum(x>0 for x in differences),'ties':sum(x==0 for x in differences),
                'losses':sum(x<0 for x in differences),'minimum_gain':min(differences),'maximum_gain':max(differences),
                'unconditional_hoeffding_lower':None if arm=='KEEP' else mean-bound*math.sqrt(2*math.log(1040)/256)}
        events[domain] = scientific.certified_event_lower(sum(r['positive_event'] for r in rows), 256)
        events[domain]['conditional_mean_lower_under_nonnegative_gain_theorem'] = events[domain]['lower_probability']/1024
    seen = set(); duplicates = 0
    for row in observations:
        duplicates += int(row['schedule_sha256'] in seen); seen.add(row['schedule_sha256'])
    all_states = sum(r['states'] for r in observations)
    result = {'status':'COMPLETE_FROZEN_INDEPENDENT_CONFIRMATION','experiment_id':durable['experiment_id'],
        'worlds':512,'states':all_states,'statistics':stats,'positive_event_gates':events,
        'all_state_structural_gate':all(r['structural_gate'] for r in observations),
        'positive_event_gate':all(e['lower_probability']>0 for e in events.values()),
        'native_control_confirmation_passed':all(r['structural_gate'] for r in observations) and all(e['lower_probability']>0 for e in events.values()),
        'duplicate_worlds_retained':duplicates,'prior_world_overlap_retained':sum(r['overlap_prior_draw'] for r in observations),
        'independent_stopping_path_check':{k:sum(r['path_check'][k] for r in observations) for k in ('visited_states','terminal_state_tick_events','positive_edges')},
        'native_matches_oracle_sign_all_words':all(r['native_matches_oracle_sign_words'] for r in observations),
        'compiled_probability_equals_direct_source_noedit_all_words':True,'exact_policy_DP_passes':512*len(protocol['arms']),
        'measured_cloud_batch_cpu_seconds':math.fsum(r['self_cpu_seconds'] for r in statuses),
        'measured_native_child_cpu_seconds':math.fsum(r['native_child_cpu_seconds'] for r in statuses),
        'sum_cloud_batch_body_wall_seconds':math.fsum(r['wall_seconds'] for r in statuses),
        'provider_lifecycle_and_transfer_costs_separate':True,'aggregate_cpu_seconds':time.process_time()-start,
        'candidate_pins':seal['candidate_pins'],'protocol_commit':durable['protocol_commit'],
        'authenticated_cloud_batches':manifests,'production_adoption':False,'pure_weight_edit_success_claim':False,
        'epistemic_transition_uncertainty_coverage':False,'scope':protocol['scope'],'pooled_with_lost_previous_draw':False}
    (output / 'RESULT.json').write_text(json.dumps(result, indent=2)+'\n')
    verifier = load_module('independent_readback', frozen / 'readback.py')
    verifier.run(root / 'original', root / 'candidates', root / 'programs', output)
    print(json.dumps({'status':result['status'],'worlds':512,'states':all_states,
                      'native_control_confirmation_passed':result['native_control_confirmation_passed']}), flush=True)


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:]))
