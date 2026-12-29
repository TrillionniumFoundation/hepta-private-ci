"""Independent source/metadata inspection only. Never import the candidate."""
from pathlib import Path
from fractions import Fraction
import ast
import hashlib
import json
import os

ROOT = Path('/workspace/scratch/29c21622cfa1/ndu_modal4_prospective_pipeline_v2')
OUT = Path(__file__).resolve().parent
EXPECTED_MF = 'afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003'
BRIDGE_MF = '9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268'
CHECKS = []


def check(name, ok, details=None):
    CHECKS.append({'name': name, 'passed': bool(ok), 'details': details})


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def j(name):
    return json.loads((ROOT/name).read_bytes())


def write(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    path = OUT/name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as f:
            f.write(raw); f.flush(); os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError('Independent review artifact readback failed')
    return {'path': str(path), **pin(raw)}


raw_mf = (ROOT/'SOURCE_MANIFEST.json').read_bytes()
manifest = json.loads(raw_mf)
files = manifest['files']
check('exact_source_manifest', pin(raw_mf)['sha256'] == EXPECTED_MF, pin(raw_mf))
check('source_members_25', len(files) == 25)
read_list = []
trees = {}
for name, expected in sorted(files.items()):
    p = ROOT/name
    raw = p.read_bytes()
    actual = pin(raw)
    check('source_original:' + name, actual == expected, actual)
    if name.endswith('.py'):
        trees[name] = ast.parse(raw, filename=name)
        check('syntax_parse_only:' + name, True)
    read_list.append({'relative_path': name, 'absolute_path': str(p), **actual,
                     'semantic_review': 'complete_source_text_read',
                     'candidate_imported_or_called': False})
check('sixteen_python_sources', len(trees) == 16)
inherited = j('INHERITANCE.json')['files']
check('twelve_inherited_members', len(inherited) == 12)
for name, expected in inherited.items():
    check('inheritance_pin:' + name, files.get(name) == expected)
local_prior = j('LOCAL_VENDOR_SOURCE_PINS.json')
for row in local_prior:
    name = str(Path(row['destination']).relative_to(ROOT))
    raw = Path(row['source_path']).read_bytes()
    check('independent_local_original:' + name,
          raw == (ROOT/name).read_bytes() and pin(raw) == {k: row[k] for k in ('bytes', 'sha256')})
for row in j('WINDOW_SOURCE_READBACK_PINS.json')['files']:
    check('original_remote_source_pin:' + row['local_name'],
          files[row['local_name']] == {k: row[k] for k in ('bytes', 'sha256')})

delivery = j('DELIVERY_MANIFEST.json')['files']
for name, expected in sorted(delivery.items()):
    check('delivery_identity:' + name, pin((ROOT/name).read_bytes()) == expected)
check('delivery_contains_all_active_source', set(files) <= set(delivery))
check('inactive_encoder_not_in_active_source', not any('vendor_encoder/' in x for x in files))
static = j('STATIC_REPORT.json')
check('author_static_source_identity', static['source_manifest'] == pin(raw_mf))
check('author_static_exact_python_set', set(static['AST_compile_only_files']) == set(trees))
check('author_reports_no_import_or_calls', static['candidate_imports'] == 0
      and static['producer_function_calls'] == 0 and static['new_CSV_media_target_embedding_model_reads'] == 0)

plan = j('PLAN.json')
remote = plan['remote_root']
env = j('metadata/CODEC_ENVIRONMENT_PROJECTION.json')
old_input = j('source/vendor_window/CODEC_INPUT_original.json')['window_input']
check('exact_codec_python', plan['executable'] == env['invoked_python']
      and plan['executable_identity'] == env['python'])
check('actual_source_environment_pin', env['source'] == old_input['environment']['environment'])
check('no_implicit_gpu_environment', env['packages'] == {'av':'19.1.0','numpy':'2.4.6','pip':'24.0'})
check('installed_codec_plan_exact', old_input['environment']['install_plan_sha256']
      == pin((ROOT/'source/vendor_window/CODEC_INSTALL_PLAN.json').read_bytes())['sha256'])
check('native_extension_original_environment', j('source/vendor_window/NATIVE_EXTENSION.json')['original_codec_environment']
      == {k: env['source'][k] for k in ('bytes','sha256')})

metadata = j('metadata/SEVEN_VIDEO_METADATA.json')
episodes = ['P17_01','P17_02','P17_03','P17_04','P37_101','P37_102','P37_103']
participants = ['P17']*4+['P37']*3
check('all_seven_fixed_episodes', [r['episode_id'] for r in metadata['rows']] == episodes)
check('two_actual_participant_clusters', [r['participant_id'] for r in metadata['rows']] == participants)
check('exposure_history_not_unseen', metadata['whole_annotation_CSV_previous_access'] is True
      and metadata['never_labels_read_claim'] is False and metadata['population_IID_claim'] is False
      and metadata['encoder_pretraining_overlap'] == 'UNKNOWN')
check('equal_participant_weights_exact', 4*Fraction(1,8) == 3*Fraction(1,6) == Fraction(1,2))
check('metadata_identical_to_bridge', (ROOT/'metadata/SEVEN_VIDEO_METADATA.json').read_bytes()
      == Path('/workspace/scratch/29c21622cfa1/ndu_modal4_prospective_bridge_v2/metadata/SEVEN_VIDEO_METADATA.json').read_bytes())
check('total_predeclared_fixed_operations', plan['new_HEAD_requests'] == 7
      and plan['new_codec_decode_requests'] == 56 and plan['new_observed_payloads'] == 28
      and plan['new_private_target_payloads'] == 28 and plan['new_encoder_model_score_native_optimizer_calls'] == 0)

stages = [('select', None), ('head', None)] + [('window_%02d'%i, i) for i in range(7)] + [('collect', None)]
seen_keys, seen_outputs = set(), set()
template_records = []
for label, ordinal in stages:
    phase = 'window' if ordinal is not None else label
    nname = 'templates/PENDING_NORMAL_' + label + '.json'
    bname = 'templates/ROOT_BINDING_' + label + '.template.json'
    pname = 'templates/ROOT_PUBLICATION_' + label + '.template.json'
    req, bind, pub = j(nname), j(bname), j(pname)
    args = req['args']
    def arg(flag):
        return args[args.index(flag)+1]
    expected_key = 'ndu-prospective-seven-' + label + '-first-29c21622-20261226-v2'
    output = remote + '/first_' + label + '_v2'
    check(label+':normal_request_fixed_entry', req['host'] == 'desktop' and req['cwd'] == remote
          and req['executable'] == plan['executable'] and args[:3] == ['-I','-B',remote+'/source/run_prospective_windows.py'])
    check(label+':source_and_pending_publication', arg('--source-manifest') == EXPECTED_MF
          and arg('--published-commit') == 'PENDING_ROOT_PUBLICATION'
          and arg('--binding-sha256') == 'PENDING_ACTUAL_BINDING_SHA256'
          and arg('--publication-sha256') == 'PENDING_ACTUAL_PUBLICATION_SHA256')
    check(label+':all_paths_and_stage', arg('--phase') == phase and arg('--output') == output
          and arg('--binding') == remote+'/ROOT_BINDING_'+label+'.json'
          and arg('--publication') == remote+'/ROOT_PUBLICATION_'+label+'.json'
          and bind['phase'] == phase and bind['ordinal'] == ordinal)
    check(label+':ordinal_scope', (arg('--ordinal') == str(ordinal)) if ordinal is not None else '--ordinal' not in args)
    check(label+':unique_key_output', req['idempotency_key'] == expected_key
          and bind['normal_key'] == expected_key and pub['authorize_once'] == expected_key
          and expected_key not in seen_keys and output not in seen_outputs)
    seen_keys.add(expected_key);seen_outputs.add(output)
    check(label+':budgets', req['timeout_seconds'] == plan['phase_limits'][phase]['normal_seconds']
          and req['memory_max_bytes'] == 2**31 and req['cpu_quota_percent'] == 100 and req['nice'] == 15)
    check(label+':environment', req['env'] == {k:'1' for k in ('MKL_NUM_THREADS','NUMEXPR_NUM_THREADS',
          'OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','PYTHONDONTWRITEBYTECODE')})
    check(label+':authorization_unfilled', pub['source_manifest_sha256'] == EXPECTED_MF
          and pub['source_full_readback_passed'] is False and pub['actual_checkpoint_export_and_mode_freeze_verified'] is False
          and pub['scientific_evaluation_or_training_authorized'] is False and pub['commit'] is None
          and pub['binding_sha256'] is None and bind['model_freeze_identity'] is None)
    export = bind['checkpoint_export']
    check(label+':actual_export_unfilled', export['source_manifest_sha256'] == BRIDGE_MF
          and export['staged_root'] == remote+'/checkpoint_export_original'
          and all(export[k] is None for k in ('archive','job_id','model_freeze','normal_key','published_commit',
                                            'receipt','result','root','transport_receipt'))
          and export['normal_originals'] == dict.fromkeys(('logs','request','start','status')))
    if phase == 'select':
        check(label+':exact_annotation_descriptors', bind['annotations'] == old_input['annotations'])
    if phase == 'window':
        check(label+':exact_original_codec_environment', bind['codec_environment'] == old_input['environment'])
    if phase == 'collect':
        check(label+':all_seven_future_actual_sources', len(bind['windows']) == 7
              and all(v['result'] is None and v['archive'] is None and v['job_id'] is None for v in bind['windows']))
    template_records.append({'stage': label, 'phase': phase, 'ordinal': ordinal,
                             'normal_key': expected_key, 'output': output,
                             'normal_template': pin((ROOT/nname).read_bytes()),
                             'input_template': pin((ROOT/bname).read_bytes()),
                             'publication_template': pin((ROOT/pname).read_bytes())})
check('exact_ten_role_templates', len(template_records) == 10 and len(seen_keys) == len(seen_outputs) == 10)

# Call-order inspection uses parsed source positions only, never executes the entry.
main = next(n for n in trees['source/run_prospective_windows.py'].body if isinstance(n, ast.FunctionDef) and n.name == 'main')
calls = []
for n in ast.walk(main):
    if isinstance(n, ast.Call):
        calls.append({'function':ast.unparse(n.func),'line':n.lineno})
def first(fn):
    return min(v['line'] for v in calls if v['function'] == fn)
check('source_and_actual_export_before_new_private_or_network_operations',
      first('source') < first('admit_export') < first('external') < first('select')
      and first('admit_export') < first('head_sources') and first('admit_export') < first('run_window'))
check('post_source_before_final_preserve', max(v['line'] for v in calls if v['function'] == 'source') < first('preserve'))
check('archive_result_is_checked_before_receipt', first('preserve') < first('require_archive') < first('save'))
check('no_candidate_import_or_execution_by_this_reviewer', True)
check('all_reviewed_source_unchanged_at_end', all(pin((ROOT/n).read_bytes()) == p for n,p in files.items()))
result = {'schema':'repo_audit.modal4.prospective-pipeline-static-identity.v2',
          'passed': all(c['passed'] for c in CHECKS), 'checks':len(CHECKS), 'items':CHECKS,
          'source_manifest':pin(raw_mf),'source_members':25,'source_python_AST_parse_only':16,
          'normal_template_records':template_records,'candidate_imports':0,'candidate_calls':0,
          'new_target_media_CSV_F32_model_reads':0,'remote_STARTs':0,'Git_mutations':0,
          'scope':'Metadata/AST and exact original source identities; not execution qualification.'}
check_pin = write('IDENTITY_AND_TEMPLATE_CHECKS.json',result)
read_pin = write('READ_LIST.json',{'schema':'repo_audit.complete-source-read-list.v2','files':read_list,
    'other_full_text_read':['HANDOFF.json','DELIVERY_MANIFEST.json','STATIC_REPORT.json',
        'SOURCE_READBACK_PINS.json','WINDOW_SOURCE_READBACK_PINS.json','LOCAL_VENDOR_SOURCE_PINS.json',
        'templates/ROOT_BINDING_select.template.json','templates/ROOT_PUBLICATION_select.template.json',
        'templates/CHECKPOINT_TRANSPORT_RECEIPT.template.json','templates/ROOT_BINDING_window_00.template.json',
        'templates/ROOT_BINDING_collect.template.json','templates/PENDING_NORMAL_select.json'],
    'remaining_templates':'All exact parsed fields inspected by independent metadata checks; repetitive templates not claimed as separate full narrative reads.'})
print(json.dumps({'passed':result['passed'],'checks':len(CHECKS),'failed':[x for x in CHECKS if not x['passed']],
                  'identity_checks':check_pin,'read_list':read_pin},sort_keys=True))
