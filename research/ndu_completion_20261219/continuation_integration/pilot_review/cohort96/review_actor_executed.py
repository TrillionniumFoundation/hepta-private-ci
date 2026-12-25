"""Review only new actor-adaptation boundaries; never run a model or cloud task."""
import ast
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile

REPO = Path('/workspace/scratch/ec2b5fce1984/hepta-ndu-continuation')
ROOT = REPO/'research/ndu_completion_20261219'
ACTOR = ROOT/'generative_controller/new_cohort/generation_v1'
OUT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


raw = {row['path']: (ACTOR/row['path']).read_bytes()
       for row in json.loads((ACTOR/'SOURCE_MANIFEST.json').read_text())['files']}
manifest = json.loads((ACTOR/'SOURCE_MANIFEST.json').read_text())
for row in manifest['files']:
    assert len(raw[row['path']]) == row['bytes'] and sha(raw[row['path']]) == row['sha256']
assert sha(raw['cloud_task.py']) == 'b494cf7ab366a8c2c129628bc16f77f177c2fcc5f0e33ede9ee2d734d27e7cab'
plan, inputs = json.loads(raw['PLAN.json']), json.loads(raw['INPUTS.json'])
source = raw['run_cloud.py'].decode()
assert set(inputs) == {'schema', 'source_license', 'target_content_included', 'packets'}
assert inputs['target_content_included'] is False
expected_packets = []
for split, identity in zip(plan['cohort']['split_order'], plan['cohort']['actor_input_identities']):
    path = ROOT/'generative_controller/new_cohort/runtime_v2/selection/actor_inputs'/identity['name']
    packet_raw = path.read_bytes()
    assert sha(packet_raw) == identity['sha256'] and len(packet_raw) == identity['bytes']
    split_input = json.loads(packet_raw)
    assert split_input['experimental_split'] == split
    assert split_input['target_content_included'] is False
    for row in split_input['packets']:
        assert set(row) == {'packet_index', 'damaged_text', 'input_bytes', 'input_sha256'}
        expected_packets.append(dict(row, experimental_split=split))
assert inputs['packets'] == expected_packets and len(expected_packets) == 96
bundle = ("import hashlib,json\n"+
          "PLAN=json.loads("+repr(json.dumps(plan, sort_keys=True))+")\n"+
          "INPUTS=json.loads("+repr(json.dumps(inputs, sort_keys=True))+")\n"+
          "SOURCE="+repr(source)+"\n"+
          "SOURCE_SHA256="+repr(sha(raw['run_cloud.py']))+"\n"+
          "assert hashlib.sha256(SOURCE.encode()).hexdigest()==SOURCE_SHA256\n"+
          "exec(compile(SOURCE,'frozen_ndu_text_cohort.py','exec'))\n")
assert bundle.encode() == raw['cloud_task.py'] and len(raw['cloud_task.py']) <= 262144

# Execute only the exact admission statements preceding the first dependencies checkpoint.
# No source imports, dependency installation, decoder call, or cloud request are executed.
tree = ast.parse(source)
body = next(node for node in tree.body if isinstance(node, ast.Try)).body
admission = []
for node in body:
    if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name) and node.value.func.id == 'checkpoint'):
        assert ast.literal_eval(node.value.args[0]) == 'dependencies'
        break
    admission.append(node)
admission_code = compile(ast.fix_missing_locations(ast.Module(body=admission, type_ignores=[])),
                         'exact_actor_admission', 'exec')


def admit(value):
    writes = []
    exec(admission_code, {'INPUTS': value, 'PLAN': plan, 'sha': sha,
                         'write': lambda name, data: writes.append(name)})
    assert writes == ['INPUTS.json', 'PLAN.json']


admit(inputs)
cases = []
for name, mutate in [
    ('unexpected_target_field', lambda x: x['packets'][0].update(target_text='not allowed')),
    ('duplicate_packet_identity', lambda x: x['packets'][1].update(packet_index=0)),
    ('incorrect_split', lambda x: x['packets'][32].update(experimental_split='train')),
    ('changed_input_identity', lambda x: x['packets'][0].update(input_sha256='0'*64)),
    ('length_above_contract', lambda x: x['packets'][0].update(damaged_text='x'*64)),
]:
    value = copy.deepcopy(inputs)
    mutate(value)
    try:
        admit(value)
    except AssertionError:
        cases.append({'case': name, 'rejected': True})
    else:
        raise AssertionError(name+' admitted')

# Execute only the new archive block against known fixture bytes and a cache sentinel.
functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name in ('sha', 'write')]
archive_index = next(i for i, node in enumerate(tree.body) if isinstance(node, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == 'original_names'
                             for target in node.targets))
archive_nodes = tree.body[archive_index:archive_index+3]
assert isinstance(archive_nodes[-1], ast.With)
archive_code = compile(ast.fix_missing_locations(ast.Module(body=functions+archive_nodes,
                                                          type_ignores=[])), 'exact_actor_archive', 'exec')
with tempfile.TemporaryDirectory() as directory:
    fixture = Path(directory)
    names = ('INPUTS.json', 'PLAN.json', 'dependencies.log', 'MODEL_MANIFEST.json',
             'OUTPUTS.json', 'RUN_MANIFEST.json', 'PREDICTIONS_FIXED_BEFORE_SCORING.json')
    originals = {name: ('original byte fixture: '+name+'\n').encode() for name in names}
    for name, content in originals.items():
        (fixture/name).write_bytes(content)
    (fixture/'model_cache').mkdir()
    (fixture/'model_cache'/'must_not_transfer.bin').write_bytes(b'cache sentinel')
    exec(archive_code, {'OUT': fixture, 'hashlib': hashlib, 'json': json, 'os': os, 'tarfile': tarfile})
    with tarfile.open(fixture/'ORIGINAL_ARTIFACTS.tar.gz', 'r:gz') as archive:
        members = archive.getmembers()
        expected_names = [*names, 'ORIGINAL_ARTIFACT_MANIFEST.json']
        assert [member.name for member in members] == expected_names
        assert all(member.isfile() for member in members)
        for name, content in originals.items():
            assert archive.extractfile(name).read() == content
        index = json.loads(archive.extractfile('ORIGINAL_ARTIFACT_MANIFEST.json').read())
        assert index['files'] == [{'name': name, 'bytes': len(originals[name]),
                                  'sha256': sha(originals[name])} for name in names]

pilot = ROOT/'continuation_runtime/generative_text_pilot_v2'
pilot_manifest = json.loads((pilot/'RUN_MANIFEST.json').read_text())
pilot_outputs = json.loads((pilot/'OUTPUTS.json').read_text())
pilot_plan = json.loads((pilot/'PLAN.json').read_text())
assert pilot_manifest['passed'] is True
assert pilot_manifest['dispatch_intents'] == pilot_manifest['synchronized_completed_calls'] == 32
assert pilot_manifest['output_retained_calls'] == len(pilot_outputs['records']) == 32
assert plan['model'] == pilot_plan['model'] and plan['libraries'] == pilot_plan['libraries']
for key in ('do_sample', 'temperature', 'top_p', 'top_k', 'max_new_tokens', 'enable_thinking'):
    assert plan['generation'][key] == pilot_plan['generation'][key]
assert plan['transport']['weight'] == pilot_plan['transport']['weight']
assert plan['runtime']['timeout_seconds'] == pilot_plan['runtime']['timeout_seconds'] == 600
schedule = [(row['packet_index'], row['experimental_split'], action, base+row['packet_index'])
            for row in inputs['packets'] for action, base in
            [('initial', plan['generation']['initial_seed_base']),
             ('refine', plan['generation']['refinement_seed_base'])]]
assert len(schedule) == len(set(schedule)) == 192 and len({r[-1] for r in schedule}) == 192
call_seconds = sum(row['generation_call_wall_seconds'] for row in pilot_outputs['records'])
result = {'schema': 'hepta.ndu.cohort-actor-adaptation-review.v1',
          'source_manifest_sha256': sha((ACTOR/'SOURCE_MANIFEST.json').read_bytes()),
          'actor_source_sha256': sha(raw['run_cloud.py']), 'bundle_sha256': sha(raw['cloud_task.py']),
          'all_five_frozen_file_identities_verified': True, 'unchanged_actor_input_packets_verified': 96,
          'scoring_target_files_opened': 0, 'cloud_or_model_calls_by_review': 0,
          'valid_admission_passed': True, 'rejection_cases': cases,
          'archive_fixture_members': expected_names, 'all_original_bytes_preserved': True,
          'archive_manifest_member_hashes_verified': 7, 'model_cache_excluded': True,
          'unique_predeclared_packet_action_split_seed_tuples': len(schedule),
          'all_192_seed_values_unique': True,
          'pilot_observed_seconds': {'total': pilot_manifest['wall_seconds'], 'calls': call_seconds,
                                     'max_call': max(row['generation_call_wall_seconds']
                                                     for row in pilot_outputs['records'])},
          'mean_rate_planning_seconds_for_192_calls': pilot_manifest['wall_seconds']+5*call_seconds,
          'planning_is_not_a_completion_guarantee': True,
          'execution_preblocking_findings': []}
(OUT/'REVIEW_RESULT.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
print(json.dumps(result, indent=2, sort_keys=True))
