"""Create the final one-execution plan without compiling or evaluating a graph."""
from pathlib import Path
import hashlib
import json


def pin(path):
    raw = path.read_bytes()
    return {'path': path.name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    root = Path(__file__).parent
    remote = '/home/qian-qi/.local/state/wsp-cost-aware-cpwl-20261205-v1'
    pre = json.loads((root / 'PREFLIGHT.json').read_bytes())
    require = lambda condition: None if condition else (_ for _ in ()).throw(ValueError('fixed preflight differs'))
    require(pre['closure_terminal']['state'] == 'succeeded' and pre['closure_terminal']['exit_code'] == 0)
    require(pre['closure']['reachable_count'] == 62 and pre['closure']['complete_world_count'] == 312)
    source_names = ['THEOREM.md', 'PLAN.md', 'cpwl.py', 'run_once.py', 'controls.py',
                    'CONTROL_RESULT.json', 'prepare_plan.py', 'PREFLIGHT.json',
                    'independent_all_cost.py', 'independent_finite_primitives.py', 'COST_CONFLICT.json']
    sources = [pin(root / name) for name in source_names]
    base = '/home/qian-qi/.local/state/wsp-train64-joint-safe-native-20261205-v1/output/'
    bellman = '/home/qian-qi/.local/state/wsp-ndu-bellman-envelope-20261205-v1/output/'
    local_bellman = Path('/tmp/wsp_ndu_bellman_envelope_20261205_v1/output/RESULT.json')
    bp = pin(local_bellman); bp['path'] = bellman + 'RESULT.json'
    conflict = pin(root / 'COST_CONFLICT.json'); conflict['path'] = remote + '/COST_CONFLICT.json'
    plan = {
        'schema': 'hepta.train-cost-cpwl-prospective-plan.v1',
        'phase': 'FROZEN_BEFORE_ONE_SCIENTIFIC_CONSTRUCTION',
        'owned_root': remote,
        'science_key': 'wsp-cost-aware-cpwl-ord3-state6-science-20261205-v1',
        'world_id': 'train_fit53_0003', 'ordinal': 3, 'target_native_state_index': 6,
        'input_native_states': 312, 'reachable_native_indices': pre['closure']['reachable_sorted'],
        'target_state_sha256': '0d24fe274b9d64987b8befe3f3c2e55c2c39b504e013489f1daf2601047c0918',
        'public_sha256': '0827af39c2c6c787cc97f5d0ce9081bbdb33551e03103f7ab95c18e99660ba9e',
        'environment_graph_sha256': 'f4f0e3f1b6b2bee1dd584206184ac555fa8ecc0e1210bc7df11f47adbfc8e03a',
        'original_sha256': '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937',
        'candidate_sha256': '1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead',
        'environment_reference_sha256': '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7',
        'reader_implementation_sha256': '67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b',
        'sources': sources,
        'inputs': {
            'request': {'path': base + '01.linear.request.json', 'bytes': 1222471,
                        'sha256': '40f8bfe6c75f763310d5822b0677c7538709427b6741131aaf29bf09507e2716'},
            'response': {'path': base + '01.linear.response.json', 'bytes': 1448515,
                         'sha256': 'f7f441b66a07628ea544b405262fb1d893f28651ff4eb28b7bb6052cac1c84db'},
            'prior_native_result': {'path': base + 'RESULT.json', 'bytes': 780935,
                                    'sha256': '71fa3d4f2cf6638cdf159a0f0c9ade65f633e760d1ce024b593e9ea0d285f9c9'},
            'finite_bellman_result': bp,
            'finite_certificate': {'path': bellman + '03.certificate.jsonl.gz', 'bytes': 82632,
                                   'sha256': 'ac850237da7e57d9749cf49f4331fd2707ed75320dc8e39e1cc2122d4c4852a1'},
            'cost_conflict': conflict,
        },
        'finite_certificate_expanded': {'bytes': 523533,
                                        'sha256': 'd218ac0ea3fc0d6e943300370a9ff0d02c49f1e79a215ad1114f671bfe13610d'},
        'resources': {'memory_bytes': 1073741824, 'minimum_mem_available_bytes': 2147483648,
                      'minimum_disk_free_bytes': 268435456, 'cpu_quota_percent': 100, 'nice': 19,
                      'scientific_cpu_seconds': 120, 'cpu_hard_seconds': 135,
                      'scientific_wall_seconds': 150, 'cleanup_wall_seconds': 20, 'outer_seconds': 200,
                      'rational_bits': 4096, 'curve_segments': 8192,
                      'generated_segments': 250000, 'candidate_intervals': 1000000,
                      'owned_scope_bytes': 67108864, 'final_reserve_bytes': 8388608},
        'cost_domain': 'all real C>=0; exact partition [0,2], analytic saturated tail',
        'observation': 'exact one-hot full native State from 62-state successor closure plus additional C',
        'no_new_native_forward': True, 'no_gradient': True, 'no_draw': True, 'no_LP': True,
        'policy_optimization_performed': 'exact lower/upper cost-aware Bellman CPWL',
        'original_neural_words_edited': 0, 'floating_point_model_qualified': False,
        'native_owner_qualified': False, 'fresh_holdout': False, 'market_profit_claimed': False,
        'failure_rule': 'retain partial evidence; no truncation/retry/reselection after a scientific attempt',
    }
    raw = (json.dumps(plan, sort_keys=True, indent=2) + '\n').encode()
    with (root / 'PLAN.json').open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'plan_bytes': len(raw), 'plan_sha256': hashlib.sha256(raw).hexdigest(),
                      'source_count': len(sources), 'input_count': len(plan['inputs']),
                      'science_calls': 0, 'model_forwards': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
