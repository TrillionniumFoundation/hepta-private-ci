"""Offline exact consistency verifier. No fitting, model forward, or remote access."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import math
import struct
import subprocess
import sys
import tempfile
from reconstruct_artifacts import artifact_bytes

HERE = Path(__file__).resolve().parent
ALLOW = set(range(4128, 4272)) | {4320, 4321, 4322}
ORIGINAL = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
CANDIDATE = '325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'
REFERENCE = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
HEAD_PINS = {
    'wait_only': (40, 574, 118, 1663, 354),
    'read_only': (29, 457, 104, 315, 207),
    'repair_only': (10, 28, 0, 173, 31),
    'without_wait': (39, 484, 101, 488, 238),
    'without_read': (50, 531, 113, 1753, 316),
    'without_repair': (69, 47, 5, 1041, 38),
}
checks = 0


def check(condition):
    global checks
    assert condition
    checks += 1


def read(name):
    return json.loads(artifact_bytes(name))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def interval(x):
    return (F(x['lo']), F(x['hi'])) if isinstance(x, dict) else tuple(map(F, x))


def mean(bands):
    return tuple(sum((b[k] for b in bands), F()) / len(bands) for k in range(2))


def contained(inner, outer):
    return outer[0] <= inner[0] <= inner[1] <= outer[1]


def patch_check(patch, count):
    check(patch['original']['sha256'] == ORIGINAL and patch['original']['bytes'] == 384440)
    check(set(patch['allowed_indices']) == ALLOW and patch['protected_words'] == 4177)
    rows = patch['changes']; ids = [r['index'] for r in rows]
    check(ids == sorted(set(ids)) and set(ids) <= ALLOW)
    check(len(rows) == patch['changed_words'] == count)
    ds = []
    for row in rows:
        old, new = (bytes.fromhex(row[k]) for k in ('expected_hex', 'replacement_hex'))
        check(len(old) == len(new) == 8 and old != new)
        a, b = struct.unpack('<d', old)[0], struct.unpack('<d', new)[0]
        check(math.isfinite(a) and math.isfinite(b))
        ds.append(F(b) - F(a))
    check(sum(abs(d) for d in ds) == F(patch['delta_l1_exact']) <= 128)
    check(max(abs(d) for d in ds) == F(patch['delta_linf_exact']) <= 16)
    check(sum(d * d for d in ds) == F(patch['delta_l2_squared_exact']))
    return {r['index']: r for r in rows}


def archive_check(name, files, size):
    manifest = read(name)
    rows = manifest['files']
    check(len(rows) == files and sum(r['bytes'] for r in rows) == size)
    check(len({(r['root'], r['relative_path']) for r in rows}) == files)
    check(all(len(r['sha256']) == 64 and r['bytes'] >= 0 for r in rows))


def main():
    manifest = read('MANIFEST.json')
    expected = {r['path']: r for r in manifest['files']}
    actual = {str(p.relative_to(HERE)) for p in HERE.rglob('*') if p.is_file()
              and '__pycache__' not in p.parts
              and str(p.relative_to(HERE)) not in ('MANIFEST.json', 'VERIFICATION_RESULT.json')}
    check(actual == set(expected))
    for rel, pin in expected.items():
        raw = (HERE / rel).read_bytes()
        check(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'])
        check(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == pin['git_blob_sha1'])

    p = read('readback/EXACT_PARAMETER_PATCH.json')
    full_changes = patch_check(p, 79)
    check(p['candidate']['sha256'] == CANDIDATE)
    c = read('compiler/RESULT.json')
    check(c['status'] == 'EXACT_PROPOSAL_REQUIRES_NATIVE' and c['final_exact_gate']['pass'])
    check(c['optimizer_calls'] == 1 and c['new_model_calls'] == c['new_draws'] == 0)
    check(c['states'] == 29215 and c['action_rows'] == 31040 and c['inputs_unchanged'])
    check(c['plan_sha256'] == sha((HERE / 'compiler/PLAN.json').read_bytes()))

    native = read('native/RESULT.json'); owner = read('owner/RESULT.json')
    receipt = read('owner/OWNER_RECEIPT.json')
    check(native['native_quality_qualified'] and native['external_safe_policy_certificate'])
    check(native['original_sha256'] == ORIGINAL and native['candidate_sha256'] == CANDIDATE)
    check(native['environment_reference_sha256'] == REFERENCE)
    check(native['native_model_calls'] == 32 and len(native['worlds']) == 64)
    check([w['ordinal'] for w in native['worlds']] == list(range(64)))
    check(sum(w['states'] for w in native['worlds']) == 29215)
    check(sum(w['actual_changed_actions'] for w in native['worlds']) == 1131)
    nband = []; iband = []
    for i, w in enumerate(native['worlds']):
        q = w['native_quality']; b = interval(q['root_gross_gain']); z = interval(w['independent_root_gain'])
        check(q == owner['quality']['worlds'][i] == receipt['quality']['worlds'][i])
        check(q['accepted'] and q['all_state_gross_noninferiority'])
        check(q['certified_negative_states'] == q['unresolved_states'] == 0)
        check(w['independent_state_signs']['negative'] == w['independent_state_signs']['unresolved'] == 0)
        check(contained(z, b)); check(not w['semantic_failures'])
        check(not q['external_environment_authenticated'] and not q['market_noninferiority'])
        check(not q['population_decoder_authenticated'] and not q['all_state_net_noninferiority_claimed'])
        nband.append(b); iband.append(z)
    check(sum(b[0] > 0 for b in nband) == 20 and sum(b == (0, 0) for b in nband) == 44)
    check(mean(nband) == interval(native['native_mean_gain']))
    check(mean(iband) == interval(native['independent_mean_gain']))
    check(mean(nband) == interval(owner['exact_mean_of_native_world_bounds']))
    check(contained(mean(nband), interval(owner['quality']['uniform_cohort_mean_gross_gain'])))
    check(sum(native['checks'].values()) == native['check_count'] == 411210)
    for i, call in enumerate(native['calls']):
        check(call['ordinals'] == [2*i, 2*i+1])
        check(call['cleanup']['reaped'] and call['cleanup']['returncode'] == 0 and call['first_error'] is None)
        check(Path(call['response']['path']).name == f'{i:02}.response.json')
    check(owner['status'] == 'ROUNDTRIP_COMPLETED' and owner['accepted'] and owner['reference_guard_qualified'])
    check(owner['worlds_requested'] == 64 and owner['expected_states'] == 29215)
    check(len(owner['checks']) == 158 and all(x['passed'] for x in owner['checks']))
    check(owner['owner_tool_calls'] == 1 and owner['rpc_count'] == 3)
    check(receipt['restored_original_bytes'] and receipt['external_source_unchanged_verified'])
    for flag in ('source_modified', 'active_model_modified', 'incumbent_adoption', 'production_eligible',
                 'interruption_recovery_verified', 'process_crash_compensation_claimed', 'independent_holdout_verified'):
        check(receipt[flag] is False)
    check(receipt['checkpoint_sha256'] == ORIGINAL and receipt['candidate_checkpoint_sha256'] == CANDIDATE)
    forward = read('readback/CANDIDATE_ARTIFACT_MANIFEST.json')
    inverse = read('readback/RESTORATION_ARTIFACT_MANIFEST.json')
    check(forward['source_sha256'] == inverse['target_sha256'] == owner['restored_overlay_sha256'])
    check(forward['target_sha256'] == inverse['source_sha256'] == owner['candidate_artifact_sha256'])
    check(inverse['parent_artifact_id'] == forward['artifact_id'])
    for row, rev in zip(forward['patch']['changes'], inverse['patch']['changes'], strict=True):
        r = full_changes[row['index']]
        check(row['index'] == rev['index'] and row['file_offset'] == rev['file_offset'] == 384872 + 8*row['index'])
        check(row['expected_hex'] == rev['replacement_hex'] == r['expected_hex'])
        check(row['replacement_hex'] == rev['expected_hex'] == r['replacement_hex'])
    check(len(forward['patch']['changes']) == 79)
    changed_bytes = sum(sum(a != b for a, b in zip(bytes.fromhex(r['expected_hex']), bytes.fromhex(r['replacement_hex']), strict=True)) for r in full_changes.values())
    check(changed_bytes == forward['changed_bytes'] == inverse['changed_bytes'] == 569)
    check(forward['patch']['source_size_bytes'] == 419464 and forward['patch']['tensor_byte_length'] == 34592)

    gradient = read('gradient/native_evidence/RESULT.json')
    training = read('gradient/training_evidence/RESULT.json')
    for name in ('fista', 'adam'):
        gp = read(f'gradient_readback/{name.upper()}_EXACT_PATCH.json')
        patch_check(gp, 147)
        check(gp['candidate_reconstructed_byte_exact'] and not gp['native_all_state_retention'])
        check(gp['candidate']['sha256'] == training['methods'][name]['serialized_exact_check']['candidate']['sha256'])
    # The frozen gradient verifier and all four of its inputs retain their
    # original bytes. Reconstruct the publication split in an isolated tree.
    with tempfile.TemporaryDirectory(prefix='hepta-safe-q-records-') as temporary:
        root = Path(temporary)
        names = ('verify_results.py', 'training_evidence/PLAN.json',
                 'training_evidence/RESULT.json', 'native_evidence/PLAN.json',
                 'native_evidence/RESULT.json')
        for name in names:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(artifact_bytes('gradient/' + name))
        subprocess.run([sys.executable, '-B', str(root / 'verify_results.py')], check=True, capture_output=True, text=True)
    check(True)

    raw = gzip.decompress((HERE / 'head_readback/COMPLETE_RESULT.json.gz').read_bytes())
    check(len(raw) == 2149162 and sha(raw) == '0852babf898640066947e3edbbbf2af3be46a54ffec2371044bad288fd25b24d')
    head = json.loads(raw); failed = read('head_primary_failed/RESULT.json')
    check(failed['status'] == 'FAIL' and failed['native_calls'] == 2 and failed['inputs_unchanged'])
    check(head['status'] == 'COMPLETE_ALL_SIX_FIXED_ABLATIONS_2_REUSED_190_NEW')
    check(head['native_calls'] == 190 and head['reused_native_calls'] == 2 and head['evaluations_reconstructed'] == 192)
    check(head['inputs_unchanged'] and head['evidence_cap_satisfied'])
    check(head['new_draws'] == head['new_optimizer_calls'] == 0 and not head['fresh64_accessed'])
    check(head['plan_sha256'] == sha((HERE / 'head_successor/PLAN.json').read_bytes()))
    hp = read('head_readback/EXACT_PATCHES.json'); reused = []
    for name, expected_counts in HEAD_PINS.items():
        count, negative, unresolved, changed, outside = expected_counts
        sub = patch_check(hp[name], count)
        check(all(full_changes[i] == row for i, row in sub.items()))
        method = head['methods'][name]; worlds = method['worlds']; s = method['summary']
        check(len(worlds) == 64 and [w['ordinal'] for w in worlds] == list(range(64)))
        check(sum(w['states'] for w in worlds) == 29215 and len(method['calls']) == 32)
        check(sum(w['native']['certified_negative_states'] for w in worlds) == s['native_negative_states'] == negative)
        check(sum(w['native']['unresolved_states'] for w in worlds) == s['native_unresolved_states'] == unresolved)
        check(sum(w['independent_negative_states'] for w in worlds) == s['independent_negative_states'] == negative)
        check(sum(w['independent_unresolved_states'] for w in worlds) == s['independent_unresolved_states'] == unresolved)
        check(sum(w['changed_actions'] for w in worlds) == s['changed_actions'] == changed)
        check(sum(w['actions_outside_baseline_certified_safe_set'] for w in worlds) == s['actions_outside_baseline_certified_safe_set'] == outside)
        check(not s['all_state_retention'])
        for source, target in [('native', 'native_mean_root_gain'), ('independent', 'independent_mean_root_gain'), ('full', 'versus_full_edit_mean_root_gain')]:
            bands = [interval(w['native']['root_gross_gain'] if source == 'native' else w['independent_root_gain'] if source == 'independent' else w['versus_full_edit_root_gain']) for w in worlds]
            check(mean(bands) == interval(s[target]))
        for w in worlds:
            check(w['native']['public_sha256'] == native['worlds'][w['ordinal']]['public_sha256'])
            check(w['native']['environment_graph_sha256'] == native['worlds'][w['ordinal']]['native_quality']['environment_graph_sha256'])
            check(contained(interval(w['independent_root_gain']), interval(w['native']['root_gross_gain'])))
        for i, call in enumerate(method['calls']):
            check(call['ordinals'] == [2*i, 2*i+1] and call['exit_code'] == 0 and call['child_reaped'])
            if call.get('reused_from_primary_failure'):
                check(name == 'wait_only' and i < 2 and call['reconstructed_request_byte_identical'])
                old = failed['methods']['wait_only']['calls'][i]
                check(all(call[k] == old[k] for k in ('ordinals', 'request', 'response', 'stderr', 'exit_code', 'child_reaped')))
                reused.append((name, i))
    check(reused == [('wait_only', 0), ('wait_only', 1)])

    reconstruction = read('RECONSTRUCTION_VERIFICATION.json')
    check(reconstruction['status'] == 'PASS_ALL_NINE_BYTE_EXACT_RECONSTRUCTIONS')
    check(reconstruction['input_unchanged'] and reconstruction['original']['sha256'] == ORIGINAL)
    check(reconstruction['reconstructor_sha256'] == sha((HERE / 'reconstruct_patch.py').read_bytes()))
    patches = {'safe79': p, **hp,
               'fista': read('gradient_readback/FISTA_EXACT_PATCH.json'),
               'adam': read('gradient_readback/ADAM_EXACT_PATCH.json')}
    check(len(reconstruction['candidates']) == len(patches) == 9)
    for row in reconstruction['candidates']:
        patch = patches[row['name']]
        check(all(row[k] == patch['candidate'][k] for k in ('bytes', 'sha256')))
        check(row['changed_words'] == patch['changed_words'])

    attribution = read('head_interactions/RESULT.json')
    check(attribution['status'] == 'PASS_EXACT_FIXED_COALITION_AGGREGATION')
    check(attribution['input_and_source_bytes_unchanged'] and not attribution['blind256_accessed'])
    check(attribution['new_forward_calls'] == attribution['new_fits'] == attribution['new_draws'] == 0)
    check(attribution['plan_sha256'] == sha((HERE / 'head_interactions/PLAN.json').read_bytes()))
    names = {0: 'empty', 1: 'wait_only', 2: 'read_only', 4: 'repair_only',
             3: 'without_repair', 5: 'without_read', 6: 'without_wait', 7: 'full'}
    coeffs = {}
    for mask in range(1, 8):
        coeffs[f'dividend_{mask}'] = {i: F((-1) ** (mask.bit_count() - i.bit_count()))
                                     for i in range(1, 8) if i & mask == i}
    for player, name in [(1, 'WAIT'), (2, 'READ'), (4, 'REPAIR')]:
        out = Counter()
        for previous in range(8):
            if previous & player:
                continue
            k = previous.bit_count()
            weight = F(math.factorial(k) * math.factorial(2-k), 6)
            out[previous | player] += weight
            if previous:
                out[previous] -= weight
        coeffs[f'shapley_{name}'] = {i: c for i, c in out.items() if c}
    for label, coeff in coeffs.items():
        check({int(k): F(v) for k, v in attribution['coefficient_maps'][label].items()} == coeff)
    efficiency = {i: sum(coeffs[f'shapley_{name}'].get(i, F()) for name in ('WAIT', 'READ', 'REPAIR')) for i in range(1, 8)}
    check(efficiency == {i: F(i == 7) for i in range(1, 8)})
    def linear_interval(coeff, values):
        return (sum((c * values[i][0 if c > 0 else 1] for i, c in coeff.items()), F()),
                sum((c * values[i][1 if c > 0 else 0] for i, c in coeff.items()), F()))
    check(len(attribution['worlds']) == 64)
    for i, world in enumerate(attribution['worlds']):
        check(world['ordinal'] == i and world['public_sha256'] == native['worlds'][i]['public_sha256'])
        values = {0: (F(), F()), 7: interval(native['worlds'][i]['independent_root_gain'])}
        values.update({mask: interval(head['methods'][names[mask]]['worlds'][i]['independent_root_gain']) for mask in range(1, 7)})
        for mask, name in names.items():
            check(interval(world['coalition_gains'][name]) == values[mask])
        for label, coeff in coeffs.items():
            check(interval(world['attributions'][label]) == linear_interval(coeff, values))
    for label in coeffs:
        check(mean([interval(w['attributions'][label]) for w in attribution['worlds']]) == interval(attribution['mean_attributions'][label]))
        check(sum(attribution['attribution_world_sign_counts'][label].values()) == 64)
    check(attribution['full_all_state_summary']['native_all_state_accepted'])
    check(attribution['preserved_all_state_summary'] == {n: head['methods'][n]['summary'] for n in HEAD_PINS})

    ndu = read('ndu_scope/SUMMARY.json'); ndu_pin = read('ndu_scope/EVIDENCE_POINTER.json')
    check(sha((HERE / 'ndu_scope/SUMMARY.json').read_bytes()) == ndu_pin['summary']['sha256'])
    check(ndu_pin['candidate_sha256'] == CANDIDATE and ndu_pin['original_checkpoint_sha256'] == ORIGINAL)
    check(not ndu_pin['candidate_ndu_qualified'] and not ndu_pin['fullowner_qualification_in_this_package'])
    a = ndu['aggregate']
    check(a['native_states'] == 29215 and a['augmented_states'] == 199931 and a['world_count'] == 64)
    check(a['all_augmented_states']['strict_negative'] == 27 and a['zero_cost_states']['strict_negative'] == 8)
    check(a['worlds_with_certified_negative'] == 4 and a['worlds_with_unresolved'] == 0)
    check(not a['cost_only_ndu_qualified'] and interval(a['uniform_train64_root_mean_gain_exact'])[0] > 0)

    archive_check('readback/RAW_EVIDENCE_MANIFEST.json', 288, 116573168)
    archive_check('gradient_readback/RAW_EVIDENCE_MANIFEST.json', 293, 42602563)
    archive_check('head_readback/RAW_EVIDENCE_MANIFEST.json', 794, 125343424)
    print(json.dumps({'status': 'PASS_OFFLINE_COMPACT_EVIDENCE', 'checks': checks,
                      'manifest_sha256': sha((HERE / 'MANIFEST.json').read_bytes()),
                      'fixed_parameter_patches': 9, 'heads': 6, 'head_evaluations': 192,
                      'model_calls': 0, 'optimizer_calls': 0, 'remote_reads': 0,
                      'raw_graph_reexecution_claimed': False,
                      'live_pointer_restore_claimed': False}, sort_keys=True))


if __name__ == '__main__':
    main()
