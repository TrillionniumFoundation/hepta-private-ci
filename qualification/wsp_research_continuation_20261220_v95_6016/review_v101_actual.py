"""Independently inspect already retained diagnostic evidence; no live probe."""
from pathlib import Path
import ast
import hashlib
import json
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / 'neuron_mapped_fd_v101'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def tool(name):
    outer = json.loads((ROOT / name).read_text())
    assert not outer.get('isError')
    return outer.get('structuredContent') or json.loads(outer['content'][0]['text'])


for name in ('actual_execute/STATUS_ORIGINAL.json', 'actual_collect/STATUS_ORIGINAL.json'):
    value = tool(name)
    assert value['state'] == 'succeeded' and value['exit_code'] == 0
    assert value['output_complete'] and value['output_durable'] and value['terminal_publication_confirmed']
collected_raw = (ROOT / 'actual_collect/STDOUT_EXACT.raw.json').read_bytes()
collected = json.loads(collected_raw)
assert collected['ok']
job = collected['result']
assert job['state'] == 'COLLECTED' and job['effects']['release']['status'] == 'confirmed'
assert job['receipts']['release']['phase'] == 'released'
assert job['receipts']['run']['state'] == 'succeeded' and job['receipts']['run']['submit_attempts'] == 1
assert job['receipts']['run']['cloud_execution_stopped'] and not job['outputs']['missing_expected_artifacts']
assert job['intent']['source_sha256'] == '63be5196772cbbde6687e7d4965274d1f14e0eab603bb782a3c0a85ec3409a4b'
expected = {'artifacts/' + x['name']: {k: x[k] for k in ('bytes', 'sha256')} for x in job['outputs']['files']}
for channel, item in job['outputs']['logs'].items():
    assert item['complete']
    expected['logs/' + channel + '.log'] = {k: item[k] for k in ('bytes', 'sha256')}
archive = ROOT / 'after_only_export/COLLECTED_ORIGINALS.private.zip'
assert pin(archive.read_bytes()) == {'bytes': 72501, 'sha256': '24986ce33e42635810512bda755c06c244d381b1cf769d5c5ce0da10c3a47b84'}
with zipfile.ZipFile(archive) as z:
    assert len(z.infolist()) == len(expected) == 18 and set(z.namelist()) == set(expected)
    for name, identity in expected.items():
        assert pin(z.read(name)) == identity
    prefix = 'artifacts/wsp601614-mapped-fd-identity-diagnostic-v101/'
    result_raw, rows_raw, final_raw = (z.read(prefix + n) for n in ('RESULT.json', 'FD_RECORDS.jsonl', 'FINALIZATION.json'))
    for name, raw in [('RESULT.json', result_raw), ('FD_RECORDS.jsonl', rows_raw), ('FINALIZATION.json', final_raw)]:
        assert raw == (ROOT / 'actual_small_originals' / name).read_bytes()
result, final = json.loads(result_raw), json.loads(final_raw)
assert final['result'] == pin(result_raw) and final['diagnostic_completed']
rows = [json.loads(x) for x in rows_raw.splitlines()]
good = [x for x in rows if x.get('content_and_stability_pass')]
bad = [x for x in rows if x.get('normal_kernel_or_file_error')]
assert len(rows) == 17 and len(good) == 16 and len(bad) == 1
assert bad[0]['normal_kernel_or_file_error']['errno'] == 2 and bad[0]['kind'] == 'map_files'
assert bad[0]['kernel_path'].endswith('/00400000-00420000')
for row in good:
    assert row['complete_streams'] and row['exact_stream_bytes_equal'] and row['stable_handles_and_selected_mapping']
    assert row['actual_image'] == row['named_file']
    assert row['image_fd_before'] == row['image_fd_after'] == row['named_fd_before'] == row['named_fd_after']
    assert row['EOF_probe_returned_bytes'] == {'actual_image': 0, 'named_file': 0}
    if row['kind'] == 'map_files':
        assert int(row['original_map_fields'][4]) == row['image_fd_before']['ino']
        assert [int(x, 16) for x in row['original_map_fields'][3].split(':')] == [8, 16]
        assert [row['image_fd_before'][k] for k in ('dev_major', 'dev_minor')] == [0, 49]
assert sum(2 * x['actual_image']['bytes'] for x in good) == result['counts']['content_bytes_read'] == 25513920
assert result['Actor_calls'] == result['LP_calls'] == result['scientific_inputs'] == 0
assert result['original_admission_gate_changed'] is False and result['full_runtime_image_qualification_claimed'] is False
map_raw = (ROOT / 'PUBLIC_WHITELIST.json').read_bytes()
mapping = json.loads(map_raw)
for row in mapping['files']:
    source = Path(row['local_path'])
    raw = source.read_bytes()
    assert pin(raw) == {k: row[k] for k in ('bytes', 'sha256')}
    raw.decode('utf-8')
    if source.suffix == '.py':
        ast.parse(raw)
report = {'schema': 'v101-root-actual-original-review-v1', 'source': job['intent']['source_sha256'],
    'archive': pin(archive.read_bytes()), 'original_files': len(expected),
    'original_bytes': sum(x['bytes'] for x in expected.values()), 'all_CRC_and_SHA_matched_official_collector': True,
    'normal_collect_release_confirmed': True, 'attempts': 17, 'complete_equal_stable_pairs': 16,
    'retained_normal_ENOENT': 1, 'map_fd_inode_agrees_but_device_differs': 15,
    'full_runtime_coverage_claimed': False, 'no_gate_changed_or_new_science': True,
    'final_CPU': final['CPU'], 'final_child_wall': final['child_wall'],
    'public_map': pin(map_raw), 'public_files_verified': len(mapping['files'])}
target = HERE / 'NEURON_V101_ACTUAL_ROOT_REVIEW.json'
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'result': target.name, **pin(target.read_bytes()), 'scientific_calls': 0}))
