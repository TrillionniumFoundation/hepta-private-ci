"""Independent whole-package and saved-certificate readback; no source contractions."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import time
import zipfile

ROOT = Path(__file__).parent
T0, C0 = time.monotonic(), time.process_time()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def frac(value):
    if set(value) != {'numerator', 'denominator'}:
        raise ValueError('exact saved pair')
    n, d = int(value['numerator']), int(value['denominator'])
    if d <= 0 or max(abs(n).bit_length(), d.bit_length()) > 16384:
        raise ValueError('bounded exact saved pair')
    return F(n, d)


actual = ROOT / 'actual_v1'
owner = json.loads((actual / 'owner/OWNED_FINAL.json').read_bytes())
external = json.loads((actual / 'EXTERNAL_TERMINAL.json').read_bytes())
request_raw = (actual / 'REQUEST.json').read_bytes()
protocol_raw = (ROOT / 'source/PROTOCOL.json').read_bytes()
assert pin(request_raw)['sha256'] == 'b07984fd94ad03dd6f6418dfcdfcc4895890d63f697863d8a570b6477543ae62'
assert pin(protocol_raw)['sha256'] == '01ea57ec9e787231eb0d1a16639ea0a9e389941a549e23ada5ba1bff16a1817f'
assert owner['request_sha256'] == external['request_sha256'] == pin(request_raw)['sha256']
assert owner['protocol_sha256'] == pin(protocol_raw)['sha256']
assert external['reaped'] and external['exit_code'] == 0 and external['error'] is None
assert owner['terminal'] == 'SUCCEEDED' and owner['scientific_complete'] and owner['readback_error'] is None
process = owner['process']
assert process['cleanup_certain'] and process['all_children_absent_echild']
assert process['child_reaped'] and process['child_exit_code'] == 0 and process['scientific_cost_complete']
assert not process['unexpected_descendants'] and not process['errors'] and not process['timed_out']
protocol = json.loads(protocol_raw)
for name, expected in protocol['source_files'].items():
    assert pin((ROOT / 'source' / name).read_bytes()) == expected
archive = actual / 'owner/RESULTS.zip'
assert pin(archive.read_bytes()) == {k: owner['archive'][k] for k in ('bytes', 'sha256')}
files = {}
with zipfile.ZipFile(archive) as z:
    manifest = json.loads(z.read('ARTIFACT_MEMBERS.json'))
    assert len(z.namelist()) == len(set(z.namelist())) == 16
    assert set(z.namelist()) == set(manifest) | {'ARTIFACT_MEMBERS.json'}
    for name, expected in manifest.items():
        raw = z.read(name)
        assert pin(raw) == expected
        assert raw == (actual / 'owner/science' / name).read_bytes()
        files[name] = raw
selection = json.loads(files['INPUT_selection.original'])
result = json.loads(files['RESULT.json'])
assert result['status'] == 'COMPLETE' and result['stage'] == 'COMPLETE' and result['error'] is None
assert result['post_outcome_diagnostic'] and not result['quality_claim']
for key, expected in protocol['input_files'].items():
    assert pin(files['INPUT_' + key + '.original']) == expected
checked_rows = checked_terms = checked_margins = 0
for domain, n in [('IID', 431), ('OOD', 549)]:
    detail = json.loads(files['CASE_' + domain + '.private.json'])
    accounting = json.loads(files['ACCOUNTING_' + domain + '.private.json'])
    assert detail['all_node_accounting'] == accounting
    assert len(accounting['rows']) == n
    assert [r['node'] for r in accounting['rows']] == list(range(n))
    sums = {k: F(0) for k in ('action_contribution', 'bellman_correction', 'flow_correction')}
    for row in accounting['rows']:
        assert frac(row['action_contribution']) == frac(row['occupancy']) * frac(row['local_action_contrast'])
        assert frac(row['bellman_correction']) == frac(row['occupancy']) * (frac(row['old_bellman_residual']) - frac(row['new_bellman_residual']))
        assert frac(row['flow_correction']) == -frac(row['flow_residual']) * frac(row['saved_value_difference'])
        for key in sums:
            sums[key] += frac(row[key])
        checked_rows += 1
    assert sums['action_contribution'] == frac(accounting['action_sum'])
    assert sums['bellman_correction'] == frac(accounting['bellman_correction'])
    assert sums['flow_correction'] == frac(accounting['flow_correction'])
    observed = F(struct.unpack('<d', bytes.fromhex(selection['cases'][domain]['observation']['differences_f64_le_hex']['EDIT']))[0])
    assert sum(sums.values(), F(0)) + frac(accounting['subtraction_correction']) == observed
    assert frac(accounting['observed_difference']) == observed
    assert frac(accounting['exact_identity_residual']) == 0
    flips = detail['all_reached_flip_margin_contributions']
    expected_nodes = [r['node'] for r in accounting['rows'] if r['old_action'] != r['new_action'] and frac(r['occupancy']) > 0]
    assert [r['node'] for r in flips] == expected_nodes
    for flip in flips:
        m = flip['margin']; terms = m['terms']
        assert [r['coordinate'] for r in terms] == list(range(49))
        values = [frac(r['contribution']) for r in terms]
        assert sum(values, F(0)) == frac(m['exact_coordinate_sum'])
        assert frac(m['new_margin']) - frac(m['old_margin']) == frac(m['actual_margin_change'])
        assert sum(values, F(0)) + frac(m['recorded_floating_residual']) == frac(m['actual_margin_change'])
        assert m['ranking'] == sorted(range(49), key=lambda j: (-abs(values[j]), j))
        checked_terms += 49; checked_margins += 1
    assert result['cases'][domain]['detail'] == pin(files['CASE_' + domain + '.private.json'])
receipt = {'schema': 'hepta-two-worst-saved-attribution-independent-readback-v1',
    'status': 'PASS', 'source_commit': '4b7cbc3bcbc2b52338727d5d7a96187f6b7db7b5',
    'request': pin(request_raw), 'protocol': pin(protocol_raw), 'result': pin(files['RESULT.json']),
    'archive': pin(archive.read_bytes()), 'members_fully_authenticated': 16,
    'rows_checked': checked_rows, 'delta_terms_checked': checked_terms, 'margins_checked': checked_margins,
    'new_work': 'Exact sums/products of saved certificate rows only; no graph/value/occupancy/head reconstruction.',
    'new_DP_head_model_graph_solver_or_gradient': 0,
    'owner_reaped_exit0_echild': True, 'whole_source_pins': True,
    'self_cpu_before_receipt': time.process_time() - C0,
    'wall_before_receipt': time.monotonic() - T0}
raw = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()
with (ROOT / 'INDEPENDENT_READBACK.json').open('xb') as f:
    f.write(raw)
print(json.dumps(receipt, sort_keys=True))
