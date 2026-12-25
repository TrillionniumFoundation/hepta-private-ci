"""Pure I/O catalog of already frozen inputs. No NumPy, model, compiler or optimizer imports."""
from pathlib import Path
import hashlib, json, os, sys

ROOT = Path(__file__).resolve().parents[1]
OLD = Path('/home/agent/wsp_literature_deliveries_20261220/inherited_inputs/quantization_event_recovered/event')
FRESH = Path('/home/agent/wsp_literature_deliveries_20261220/inherited_inputs/fresh5_completed_recovered/event')
R3 = Path('/workspace/scratch/4e1fca64878e/ndu_edit_theory/joint196_reference_value_v3_ray_20261220_r3')
F64 = Path('/workspace/scratch/4e1fca64878e/ndu_edit_theory/validation_recovery_20261220_r2/recovered/event')
ALIAS = Path('/workspace/scratch/4e1fca64878e/fresh5_alias_precheck_20261220_r1')


def canonical(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)+'\n').encode()


def main():
    pins = {}
    def add(name, path, expected=None):
        path = Path(path).resolve()
        assert path.is_file() and path.stat().st_nlink == 1 and name not in pins
        before = path.stat(); raw = path.read_bytes(); after = path.stat()
        assert (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
        p = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        if expected:
            assert all(p[k] == expected[k] for k in ('bytes', 'sha256')), name
        pins[name] = p
        return name
    roots = {'r3': R3, 'diagnostic': OLD/'private/inputs/diagnostic', 'screen': OLD/'private/inputs/screen'}
    old_manifest = json.loads((OLD/'public/INPUT_MANIFEST.json').read_text())
    assert len(old_manifest['files']) == 137
    for row in old_manifest['files']:
        add('inherited/'+row['root']+'/'+row['path'], roots[row['root']]/row['path'], row)
    freeze = json.loads((OLD/'public/SOURCE_FREEZE.json').read_text())
    for name, expected in freeze['files'].items():
        add('old_frozen_public/'+name, OLD/'public'/name, expected)
    logical = {
        'old_protocol': OLD/'public/PROTOCOL.json', 'old_source_freeze': OLD/'public/SOURCE_FREEZE.json',
        'old_runtime_bindings': OLD/'public/RUNTIME_BINDINGS.json',
        'old_design_receipt': R3/'inputs/base/results/design33/PRE_SOLVER_RECEIPT.json',
        'original_source_pins': R3/'inputs/base/private/source/original_sources/ORIGINAL_SOURCE_PINS.json',
        'old_value_core': OLD/'public/frozen_value_core.py',
        'fresh_value_core': FRESH/'inputs/vendor/fixed_value_core.py',
        'modelR3': R3/'candidate/CANDIDATE_FROZEN_PRIVATE.json.gz',
        'model576': OLD/'private/CANDIDATE_FROZEN.private.json.gz',
        'model326b': F64/'private/inputs/lp/private/CANDIDATE_FROZEN.private.json.gz',
        'old576_result': OLD/'public/RESULT.json', 'oldF64_result': F64/'public/RESULT.json',
        'inherited_RN_qualification': OLD/'private/inputs/INHERITED_RN_BOUNDARY_QUALIFICATION.private.json',
        'inherited_domain_qualification': OLD/'private/preparation/DOMAIN_BOUND_QUALIFICATION.private.json',
        'fresh5_result': FRESH/'run/RESULT.json', 'fresh5_supervisor': FRESH/'SUPERVISOR_RESULT.json',
        'fresh5_outer': FRESH/'OUTER_RESULT.json',
        'fresh5_input_manifest': FRESH/'preparation/INPUT_MANIFEST.private.json',
        'alias_result': ALIAS/'run/RESULT.json', 'alias_outer': ALIAS/'OUTER_RESULT.json',
        'alias_selected': ALIAS/'run/SELECTED_TARGET.private.json',
        'alias_groups': ALIAS/'run/COMPLETE_ALIAS_GROUPS.private.json.gz',
        'alias_saved_safe_and_advantages': ALIAS/'run/FRESH_SAFE_ADVANTAGES.private.json.gz',
        'alias_all44_conditions': ALIAS/'run/ALL_44_TARGET_CONDITIONS.private.json.gz',
        'original_reachable_targets': ALIAS/'recovered/target_scan/event/run/ALL_REACHABLE_TARGETS.private.json.gz',
        'fresh_H49': ALIAS/'recovered/tail_capture/run/FRESH5_R3_H49.private.npz',
        'fresh_H49_qualification': ALIAS/'recovered/tail_capture/run/RESULT.json',
        'fresh_H49_numeric_profile': ALIAS/'recovered/tail_capture/run/OBSERVED_NUMERIC_PROFILE.json',
        'acceptance_amendment_R2': ROOT/'PRECONSTRUCTION_ACCEPTANCE_AMENDMENT_R2.json',
        'mathematical_contract_R2': ROOT/'MATHEMATICAL_CONTRACT_R2_ZH.md',
        'old_quantization_recovery': ROOT/'OLD_QUANTIZATION_RECOVERY_RECEIPT.private.json',
        'fresh5_recovery': ROOT/'FRESH5_COMPLETED_RECOVERY_RECEIPT.private.json',
    }
    for name, path in logical.items():
        add(name, path)
    for row in json.loads((OLD/'public/RUNTIME_BINDINGS.json').read_text())['files']:
        add('solver_snapshot/'+row['module'], OLD/row['snapshot_relative_to_event'], row)
    fm = json.loads((FRESH/'preparation/INPUT_MANIFEST.private.json').read_text())
    for row in fm['files']:
        rel = Path(row['path']).relative_to('/home/agent/joint196_fresh16_fivearm_20261220_r1')
        assert rel.parts[0] in ('inputs', 'preparation')
        add('fresh_preparation/'+str(rel), FRESH/rel, row)
    old_source_pins = json.loads((R3/'inputs/base/private/source/original_sources/ORIGINAL_SOURCE_PINS.json').read_text())
    for name, expected in old_source_pins.items():
        add('fresh_original/'+name, FRESH/'inputs/original_sources'/name, expected)
    old_worlds, fresh_worlds = [], []
    prior = json.loads((R3/'inputs/base/results/design33/PRE_SOLVER_RECEIPT.json').read_text())
    assert len(prior['inputs']) == 33 and prior['states'] == 13452
    for wi, item in enumerate(prior['inputs']):
        short = f"{item['phase']}_{item['index']:02d}"
        prefix = f'{wi:02d}_{short}'
        row = {'world_index': wi, 'phase': item['phase'], 'index': item['index'], 'name': 'old33_'+prefix}
        for role, path in {
            'world': R3/f'inputs/base/private/worlds/{short}_inputs.json.gz',
            'r3_forward': R3/f'replay/{prefix}_forward.npz',
            'r3_values': R3/f'replay/{prefix}_values_PRIVATE.json.gz',
            'f32_forward': OLD/f'private/replay/{prefix}_forward.private.npz',
            'f32_values': OLD/f'private/replay/{prefix}_values.private.json.gz',
            'f64_values': F64/f'private/replay/{prefix}_values.private.json.gz',
        }.items():
            row[role] = add(f'old_world/{wi:02d}/'+role, path)
        old_worlds.append(row)
    for wi in range(16):
        base = FRESH/f'run/private/world_{wi:02d}'
        row = {'world': wi, 'split': 'iid' if wi < 8 else 'ood'}
        for role, filename in {'world_input': 'INPUTS.json.gz', 'r3_forward': 'r3_ORIGINAL_FORWARD.npz',
                               'f32_forward': 'f32_q147_ORIGINAL_FORWARD.npz', 'all_values': 'ALL_EXACT_VALUES.json.gz'}.items():
            row[role] = add(f'fresh_world/{wi:02d}/'+role, base/filename)
        fresh_worlds.append(row)
    assert pins['modelR3']['sha256'] == '90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff'
    assert pins['model576']['sha256'] == '57645267cdc92df5504804a9bfde44fe4debc46688fd70a45c58b8c591624156'
    assert pins['model326b']['sha256'] == '326b49f09f9703e3d15744550abaa09258159da21b1cbb47934777b201d49588'
    assert pins['old_value_core']['sha256'] == pins['fresh_value_core']['sha256']
    catalog = {'schema': 'wsp.fresh5-q147-lp.input-catalog.v1', 'old_event_root': str(OLD),
        'old_public_root': str(OLD/'public'), 'inherited_roots': {k: str(v) for k, v in roots.items()},
        'old_original_source_root': str(R3/'inputs/base/private/source/original_sources'),
        'old_worlds': old_worlds, 'fresh_worlds': fresh_worlds,
        'selection_is_fixed_not_newly_ranked': True, 'scientific_calls': 0}
    manifest = {'schema': 'wsp.fresh5-q147-lp.inputs.v1', 'files': pins,
                'role_count': len(pins), 'unique_file_count': len({p['path'] for p in pins.values()}),
                'scientific_calls_during_preparation': 0}
    for name, value in [('INPUT_CATALOG.private.json', catalog), ('INPUT_MANIFEST.private.json', manifest)]:
        p = ROOT/'preparation'/name
        b = canonical(value)
        with p.open('xb') as f:
            f.write(b); f.flush(); os.fsync(f.fileno())
        assert p.read_bytes() == b
        print(json.dumps({'file': str(p), 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}))
    unique = {p['path']: p for p in pins.values()}
    print(json.dumps({'status': 'PREPARED_ONLY', 'logical_roles': len(pins), 'unique_files': len(unique),
                      'unique_bytes': sum(p['bytes'] for p in unique.values()), 'new_model_or_solver_calls': 0}))


if __name__ == '__main__':
    main()
