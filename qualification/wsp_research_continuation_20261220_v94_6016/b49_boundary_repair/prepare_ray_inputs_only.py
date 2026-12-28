"""Copy already sealed bytes and freeze one new source; no numerical decoding."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
archive = HERE / 'recovered_archive/Hepta_B49_Shared_Head_Realization_Attempt_20261222_0b80.private.zip'
assert len(archive.read_bytes()) == 2304519
assert hashlib.sha256(archive.read_bytes()).hexdigest() == '75766784f77978dbc604bb7697548d8aba79bfec43156ff572a570f3785507b0'
selected = [
 ('prepare/LINEAR_SYSTEM.private.json', 685126, 'cd16caee7a92708aedcaad8a8ee236fa2576ecfaa3627062dabcecb230e5d73a'),
 ('prepare/SUPPORTED_H48.f64le', 474624, '4cc2b59d04708f75723c26972b8aa664d8d8ebc0deecad071d64eddf731bf54f'),
 ('prepare/PARENT_BODY196.f64le', 1568, 'f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033'),
 ('solve/CANDIDATE_BODY196.f64le', 1568, '7a4919bc25811c1a33f0a2ed8921c2c67c968a83177937a0ed5aba3cf8da8e82'),
 ('solve/SOLE_PROPOSAL.private.json', 5436, '7c7c86a88bd4916d38925868cee632e54351c9638c70d0a92cd9494cd9482d11'),
 ('solve/EXACT_INNER_ROWS.private.json', 1257, '51aae2e170035e5c6bb92950e7772acc3c6ad31157d84d9ba65903eb9581ae27'),
 ('prepare/REFERENCE_PROVENANCE_GEOMETRY.private.json', 2802, '08262d4b558be8bd3ddaf35af25c676dff0e24762cd248ff78dfc63ba6ceac19'),
]
inputs = HERE / 'inputs'
inputs.mkdir(mode=0o700)
rows = []
with zipfile.ZipFile(archive) as z:
    for path, size, sha in selected:
        member = 'remote_event/real_once/' + path
        raw = z.read(member)
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == sha
        name = Path(path).name
        with (inputs / name).open('xb') as f: f.write(raw)
        rows.append({'name': name, 'bytes': size, 'sha256': sha, 'archive_member': member})


def identity(path):
    b = path.read_bytes()
    return {'name': path.name, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


source = HERE / 'repair_one_ray_v1.py'
ast.parse(source.read_bytes())
freeze = {'schema': 'root-b49-exact-single-ray-freeze-v1',
          'source': identity(source), 'method': identity(HERE / 'METHOD_ZH.md'),
          'archive_sha256': '75766784f77978dbc604bb7697548d8aba79bfec43156ff572a570f3785507b0',
          'main_commit': '8455623b8101e9f020da609f739656f8edd58899',
          'inputs': rows, 'input_bytes': sum(r['bytes'] for r in rows),
          'epsilon': '1/4294967296', 'grid_denominator': 1 << 48,
          'max_ray_t': 1, 'max_exact_solves': 1, 'max_serializations': 1,
          'new_candidate_selection_or_retry_after_result': False,
          'CPU_soft_hard': [30, 31], 'AS_bytes': 384 * 1024**2,
          'alarm_seconds': 40, 'external_timeout_seconds': 45,
          'external_kill_grace_seconds': 2, 'output_file_bytes': 4 * 1024**2,
          'output_total_bytes': 8 * 1024**2, 'rational_value_bits': 8192,
          'counted_arithmetic_calls': 1000000, 'model_or_gradient_or_PMF_or_world_calls': 0,
          'stage_B_separate_actual_parent_and_candidate_producer_required': True,
          'client_calendar_date': '2026-12-20', 'original_producer_dates_preserved': True}
for name, d in [('FREEZE_RAY_V1.json', freeze), ('EXECUTION_REQUEST.json', {
    'schema': 'root-b49-exact-ray-local-small-arithmetic-request-v1',
    'source_only_preparation': True,
    'command': '/usr/bin/timeout --signal=TERM --kill-after=2s 45s python -I -S -B root_wsp_v94_continuation/b49_boundary_repair/repair_one_ray_v1.py',
    'single_invocation': True, 'no_remote_GPU_or_training': True,
    'scope': 'Small exact rational correction on already retained input; actual model qualification separately uses pinned runtime profile.'})]:
    with (HERE / name).open('x') as f: json.dump(d, f, sort_keys=True, indent=2); f.write('\n')
print(json.dumps({'freeze': identity(HERE / 'FREEZE_RAY_V1.json'), 'source': identity(source),
                  'inputs': len(rows), 'input_bytes': freeze['input_bytes'],
                  'numerical_payload_decodes': 0, 'source_parsed_only': True}, sort_keys=True))
