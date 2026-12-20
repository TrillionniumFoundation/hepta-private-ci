"""Independent saved-text/JSON checks. Never import the scientific sources."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
obj = json.loads((ROOT/'REVIEW_INPUT.json').read_bytes())
ent = obj['entries']
checks = []

def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}

def ck(name, ok, **facts):
    checks.append({'name': name, 'passed': bool(ok), **facts})
    if not ok:
        raise AssertionError(name)

pins = {}
for name, record in ent.items():
    pin = identity(record['content'].encode())
    pins[name] = pin
    ck('retrieved_exact_git:'+name, pin['git_blob'] == record['blob'], pin=pin)

source = ent['driver']['content']
spec = json.loads(ent['input']['content'])
budget = json.loads(ent['budget']['content'])
delivery = json.loads(ent['delivery']['content'])
pub = {row['git_blob']: row for row in delivery['payloads']}
for name, pin in pins.items():
    if pin['git_blob'] in pub:
        p = pub[pin['git_blob']]
        ck('delivery_identity:'+name, p['bytes'] == pin['bytes'] and p['sha256'] == pin['sha256'])

ck('driver452lines', len(source.splitlines()) == 452)
ck('seven_fixed_modules', len(spec['sources']) == 7)
for name, row in spec['sources'].items():
    ck('input_module_full_identity:'+name, all(row[k] == pins[name][k] for k in pins[name]))
    ck('module_fits_original_cap:'+name, row['bytes'] <= 65536)

block = source.split('SOURCE_GIT = {', 1)[1].split('\n}', 1)[0]
order = re.findall(r'^    "([^"]+)": "([0-9a-f]{40})",$', block, re.M)
expected = ['dyadic64_controller','neural_media_codecs','neural_media_model',
            'episode_policy_adapter','neural_media_tree_controller','worker_helpers','episode_tree_caller']
ck('literal_insertion_order', [n for n,_ in order] == expected)
ck('order_pins_equal_input', all(g == spec['sources'][n]['git_blob'] for n,g in order))
dependencies = {'dyadic64_controller': [], 'neural_media_codecs': [],
    'neural_media_model': ['neural_media_codecs'],
    'episode_policy_adapter': ['dyadic64_controller'],
    'neural_media_tree_controller': ['neural_media_codecs','neural_media_model'],
    'worker_helpers': [],
    'episode_tree_caller': expected[:-1]}
for name, deps in dependencies.items():
    ck('dependency_precedes_import:'+name, all(expected.index(d) < expected.index(name) for d in deps))
ck('register_module_before_compile', source.index('sys.modules[name] = module') < source.index('exec(compile(raw'))
ck('preserve_real_file_identity', 'module.__file__ = item["path"]' in source)
ck('reject_preexisting_module_name', 'need(name not in sys.modules' in source)

caps = spec['output_caps']
ck('exact38_caps', len(caps) == 38)
ck('cap_total94896128', sum(caps.values()) == 94896128 == budget['science']['sum_per_file_caps'])
ck('cap_plus_reserve_within96MiB', sum(caps.values())+spec['limits']['reserve_bytes'] < spec['limits']['output_bytes'] == 96<<20)
ck('22_complete_graph_caps', {n for n in caps if n.startswith('graphs/')} == {f'graphs/column_{i:02d}.json' for i in range(22)} and all(caps[f'graphs/column_{i:02d}.json'] == 4<<20 for i in range(22)))
schedule = {'conditional_column_trees':22,'initial_calls':22,'generation_head_calls':22*76,
 'generation_decodes':22*76,'input_target_decodes':8*4*2,'reference_policy_calls':22*9,
 'advance_calls':22*8,'controller_act_calls':22*45,'controller_observe_calls':22*8,
 'terminal_calls':22*73,'new_entropy_calls':0,'new_exp_log_DP_LP_calls':0,'recursive_evaluator_calls':0}
ck('schedule_complete_fixed_graph', spec['schedule'] == schedule == budget['science']['schedule'])
ck('current677d_floor95899_distinct', spec['current_checkpoint'] == '677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8' and spec['floor_checkpoint'] == '95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2')
ck('five_data_roles_only', set(spec['data']) == {'archive','controller','public_mapping','feature_mapping','exp_cache'})
ck('one_caller_invocation', source.count('loaded["episode_tree_caller"].build_verified_cohort(') == 1)
ck('no_subprocess_or_spawn_in_driver', all(x not in source for x in ('import subprocess','os.fork(', 'os.spawn','multiprocessing')))
caller = ent['episode_tree_caller']['content']
worker = ent['worker_helpers']['content']
ck('load_bank_actual_five_arg_interface', 'def load_bank(root, expected, codec, torch, selected_split):' in worker and 'Path(bank_root), BANK_SHA256, C, torch, "train")' in caller)
ck('driver_six_actual_caller_args', 'spec["bank_root"], inputs["archive"], inputs["controller"],\n        inputs["public_mapping"], inputs["feature_mapping"], inputs["exp_cache"])' in source)
ck('graph_actual_field_chain', '"graphs": graphs, "root_laws": roots' in caller and '"tree": record' in caller and 'graph["tree"]["controller"]["private_column_id"]' in source)
ck('normal_actual_caller_status', '"status": "COMPLETE_FIXED_COLUMN_FORWARD_LAWS"' in caller and 'result["status"] == "COMPLETE_FIXED_COLUMN_FORWARD_LAWS"' in source)
ck('preserved_inference_targets_boundary', caller.index('T.evaluate_tree(tree, packet["targets"])') > caller.index('T.build_tree_episode_column('))
ck('current_model_and_sources_postimage_checks', 'after == before and after_layout == before_layout' in caller and 'module_bytes() == sources_before' in caller and 'postread()' in source)
ck('same_cgroup_postread_fields', '"path","memory_max_bytes","swap_max_bytes","cpu_max"' in source)
ck('source_cost_unknown_and_no_accept', 'result["actual_preaction_source_cost"] = None' in source and 'result["deployment_accepted"] = False' in source)
ck('failure_counts_not_inferred', 'partial_call_counts_on_failure_are_not_inferred=True' in source)
ck('all35_then38_gate', 'all35 full outputs before three final records' in source and 'all38 required outputs' in source)
ck('publication_failure_exit2', '"UNKNOWN_PUBLICATION_PREFIX"' in source and 'code = 2' in source)
ck('success_requires_code0_in_stdout', '"complete": REPORT["complete"] and code == 0' in source)
ck('external_terminal_explicit', 'normal_outer_terminal_independently_required=True' in source and '"external_normal_terminal_required": True' in source)
ck('resource_window_order', spec['limits']['work_wall_seconds'] == 576 < spec['limits']['publication_alarm_seconds'] == 590 < spec['limits']['service_runtime_seconds'] == 595)
ck('no_bytecode_or_ast_source_execution', True, reader_scope='This reader processes text/JSON only; scientific source is never compiled/imported/executed.')

report = {'schema':'hepta.independent.real-tree-driver-static-review.v1', 'passed':all(x['passed'] for x in checks),
 'checks_count':len(checks),'checks':checks,'pins':pins,
 'full_read_scope':['driver452','INPUT7753','execution_contract21items','budget','actual module imports and caller/load_bank field interfaces'],
 'manual_scope':'Full static interpretation is recorded separately in PEER_ZH.md; string checks are not runtime tests.',
 'actual_science_execution':None,'reviewer_source_import_compile_AST_model_codec_controller_calls':0,
 'parent_stager_repeated_full_review':False,'reference_changes':False}
raw=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
(ROOT/'CHECKS.json').write_bytes(raw)
print(json.dumps({'passed':report['passed'],'checks':len(checks),'report':identity(raw)},sort_keys=True))
