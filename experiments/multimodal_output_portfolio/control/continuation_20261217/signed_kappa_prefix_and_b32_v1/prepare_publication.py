import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac')
OUT = Path(__file__).resolve().parent
PREFIX = 'experiments/multimodal_output_portfolio/control/continuation_20261217/signed_kappa_prefix_and_b32_v1/'
FILES = {}

def pin(path):
    data = path.read_bytes()
    data.decode('utf-8')
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()}

def add(path, expected=None, existing=False):
    path = path.resolve()
    relative = str(path.relative_to(BASE))
    actual = pin(path)
    if expected:
        for key in actual:
            assert actual[key] == expected[key], (relative, key)
    row = {'source': str(path), 'relative_source': relative, 'repository_path': PREFIX + relative,
           **actual, 'normal_git_blob_previously_retained': existing}
    if relative in FILES:
        assert all(FILES[relative][k] == row[k] for k in actual)
        FILES[relative]['normal_git_blob_previously_retained'] |= existing
    else:
        FILES[relative] = row

def package(dirname, delivery_name='DELIVERY.json'):
    directory = BASE / dirname
    delivery_path = directory / delivery_name
    delivery = json.loads(delivery_path.read_text())
    rows = delivery.get('payloads', delivery.get('payload_files'))
    assert isinstance(rows, list)
    for row in rows:
        name = row.get('name', row.get('file', row.get('path')))
        path = Path(name)
        add(path if path.is_absolute() else directory / path, row, True)
    add(delivery_path, existing=True)

for dirname, delivery in [
    ('full_theta_phase1_signed_kappa_restoration_v1', 'DELIVERY.json'),
    ('full_theta_signed_kappa_source_peer_v1', 'DELIVERY.json'),
    ('full_theta_phase1_signed_kappa_control_v1', 'DELIVERY.json'),
    ('full_theta_phase1_signed_kappa_receiver_v1', 'PREFIX_DELIVERY.json'),
    ('full_theta_signed_kappa_prefix_peer_v1', 'DELIVERY.json'),
    ('main_bbe2_remaining_source_audit_v1/batch_32_provider_evidence_handoff_consumers_9b849', 'DELIVERY.json'),
    ('batch32_independent_reception_peer_v1', 'DELIVERY.json'),
    ('full_theta_phase1_signed_kappa_norm2d_design_v1', 'DELIVERY.json'),
    ('signed_kappa_norm2d_static_peer_v1', 'DELIVERY.json'),
    ('qualification_branch_ownership_v1', 'DELIVERY.json')]:
    package(dirname, delivery)

audit = BASE / 'main_bbe2_remaining_source_audit_v1/batch_32_provider_evidence_handoff_consumers_9b849'
coverage = json.loads((audit / 'CURRENT_COVERAGE.json').read_text())
for row in coverage['new_full_read_files']:
    add(Path(row['local_path']), row, True)
for name in ['ROOT_REVIEW.json', 'ROOT_DD25_TRANSFER_REVIEW.json', 'ROOT_CURRENT_COVERAGE_DD25.json']:
    add(audit / name, existing=True)
for name in ['root_acceptance_v1.py', 'ROOT_ACCEPTANCE_EXECUTION.json', 'ROOT_GIT_PUBLICATION.json']:
    add(audit / name)

control = BASE / 'full_theta_phase1_signed_kappa_control_v1'
for name in ['ROOT_STAGE.json', 'ROOT_STAGE_STATUS.json', 'ROOT_STAGE_STDOUT.txt', 'ROOT_STAGE_START.json',
             'ROOT_SCIENCE_START.json', 'ROOT_RUN_V3_SCIENCE_STATUS.json', 'ROOT_RUN_V3_SCIENCE_READ.json',
             'ROOT_ORIGINAL_PREFIX_TRANSPORT.json', 'ROOT_READONLY_CPU_OBSERVATION.py',
             'ROOT_READONLY_CPU_OBSERVATION_REQUEST.json', 'ROOT_READONLY_CPU_OBSERVATION_START.json',
             'ROOT_READONLY_CPU_OBSERVATION_STATUS.json', 'ROOT_READONLY_CPU_OBSERVATION_READ.json']:
    add(control / name)
for folder in ['actual_one', 'root_stage_preparation', 'root_launch_preparation']:
    for path in (control / folder).iterdir():
        if path.is_file():
            add(path)
receiver = BASE / 'full_theta_phase1_signed_kappa_receiver_v1'
for name in ['ROOT_PREFIX_SOURCE_REVIEW.json', 'ROOT_PREFIX_EXECUTION.json',
             'prefix_actual_one/RESULT.json', 'prefix_actual_one/MANIFEST.json']:
    add(receiver / name)
add(BASE / 'full_theta_phase1_signed_kappa_restoration_v1/ROOT_SOURCE_REVIEW.json')

fmt = BASE / 'fleet_diagnostic_hmi_closeout_v1'
for name in ['ROOT_FMT_LINT_REQUEST.json', 'ROOT_FMT_LINT_START.json', 'ROOT_FMT_LINT_STATUS_V5.json',
             'ROOT_FMT_LINT_COMPLETE.json', 'ROOT_FMT_LINT_COMPLETE_STDOUT.txt', 'ROOT_FMT_LINT_COMPLETE_STDERR.txt',
             'ROOT_ORIGINAL_TEST_GATES.py', 'ROOT_ORIGINAL_TEST_GATES_REQUEST.json', 'ROOT_ORIGINAL_TEST_GATES_START.json']:
    add(fmt / name)
for row in json.loads((fmt / 'ROOT_FMT_LINT_COMPLETE.json').read_text())['post_format_sources']:
    add(fmt / 'postformat' / row['path'], row)

cloud = BASE / 'full_theta_phase1_quality_cloud_v1'
for name in ['ORIGINAL_PHASE_JOURNAL.jsonl', 'ROOT_PHASE_RECEPTION.json', 'ROOT_STAGE_OBSERVE_REQUEST.json',
             'ROOT_STAGE_OBSERVE_START.json', 'ROOT_STAGE_OBSERVE_STATUS.json', 'ROOT_STAGE_OBSERVE_READ.json']:
    add(cloud / name)
hia = BASE / 'hia_control_contract_v2'
for name in ['ROOT_HIA_MANIFEST_CURRENT.json', 'ROOT_CURRENT_MANIFEST_READ.json',
             'ROOT_CURRENT_BACKEND.json', 'ROOT_CURRENT_TARGET.json', 'ROOT_CURRENT_VALIDATION.json',
             'ROOT_WORKLOAD_SAME_KEY_OBSERVATION_CURRENT.json', 'ROOT_WORKLOAD_ORIGINAL_STATUS_CURRENT.json',
             'ROOT_WORKLOAD_INVENTORY_FIRST_CURRENT.json', 'ROOT_WORKLOAD_INVENTORY_CONTINUE_1.json']:
    add(hia / name)

rows = sorted(FILES.values(), key=lambda row: row['repository_path'])
plan = {'schema': 'root.signed-kappa-prefix-b32-publication-plan.v1',
        'repository': 'TrillionniumFoundation/hepta-private-ci',
        'branch': 'research/ndu-controlled-generation-20261213',
        'expected_head': 'c343909b8c92350864ed2a650cd0e08242fab343',
        'base_tree': '6d3410b0e474f64b81015f7e458d49614e75dd8b',
        'prefix': PREFIX, 'files': rows, 'file_count': len(rows),
        'total_bytes': sum(row['bytes'] for row in rows),
        'new_blob_candidates': sum(not row['normal_git_blob_previously_retained'] for row in rows),
        'scientific_result': 'Original signed-kappa v1 incomplete; complete failure prefix independently received. No feasible candidate, actual endpoint or new scientific success is claimed.',
        'audit_formal_fixed': 1593, 'audit_formal_dd25': 1595,
        'F30_test_gates': 'original job 1a2962520e7-d253-15f3 in progress at plan freeze; fmt/lint/example/CLI complete',
        'HIA': 'current describe/read completed; original workload identity remains UNKNOWN',
        'all_uncompleted_and_failed_attempts_preserved': True}
data = (json.dumps(plan, ensure_ascii=False, indent=2) + '\n').encode()
path = OUT / 'PUBLICATION_FILE_PLAN.json'
if path.exists():
    assert path.read_bytes() == data
else:
    path.write_bytes(data)
print(json.dumps({key: plan[key] for key in ['file_count', 'total_bytes', 'new_blob_candidates', 'audit_formal_fixed', 'audit_formal_dd25']}))
