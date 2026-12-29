"""Admit exact prior originals without recomputing their generator or physical bank."""
import copy
import json
import math
from pathlib import Path
import numpy as np
from fee_dependencies import HERE, RISK_MANIFEST, critic, sha
from fee_fit import admitted_targets
from fee_tree import features

PRIOR_NAMES = (*critic.NAMES, 'risk_advantage_critic', 'mean_loss_advantage_critic')


def admit_manifest(folder, expected_sha):
    folder = Path(folder).resolve()
    manifest = folder/'FILE_MANIFEST.json'
    if sha(manifest) != expected_sha:
        raise ValueError('Prior complete file manifest differs')
    records = json.loads(manifest.read_text())['files']
    actual = {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}
    if actual != set(records) | {'FILE_MANIFEST.json'}:
        raise ValueError('Prior file inventory is incomplete or has extra entries')
    for name, record in records.items():
        path = folder/name
        if (Path(name).is_absolute() or '..' in Path(name).parts or path.is_symlink()
                or not path.resolve().is_relative_to(folder)
                or path.stat().st_size != record['bytes'] or sha(path) != record['sha256']):
            raise ValueError('Prior artifact identity differs: '+name)
    return records


def admit_prior(folder, seed):
    pins = json.loads((HERE/'PINS.json').read_text())
    if type(seed) is not int or str(seed) not in pins['completed_risk_studies']:
        raise ValueError('Unknown retained source study')
    pin = pins['completed_risk_studies'][str(seed)]
    records = admit_manifest(folder, pin['file_manifest_sha256'])
    for name, key in [('RESULT.json', 'result_sha256'), ('fit/SELECTION.json', 'selection_sha256'),
                      ('fit/counterfactual_laws.npz', 'bank_sha256'), ('fit/FIT_SUMMARY.json', 'fit_summary_sha256')]:
        if records[name]['sha256'] != pin[key]:
            raise ValueError('Prior study record is not its fixed source: '+name)
    root = Path(folder)
    selection = json.loads((root/'fit/SELECTION.json').read_text())
    run = selection['run_identity']
    if (run['seed'] != seed or run['source_identity']['critic_source_manifest_sha256'] != RISK_MANIFEST
            or selection['candidate_order'] != list(PRIOR_NAMES)
            or selection['calibration_rows'] != 128 or selection['selection_count'] != 1):
        raise ValueError('Prior study profile or calibration contract differs')
    return {'root': root, 'pin': pin, 'records': records, 'run_identity': run,
            'fit_summary': json.loads((root/'fit/FIT_SUMMARY.json').read_text())}


def load_bank(prior, expected_indices):
    path = prior['root']/'fit/counterfactual_laws.npz'
    if sha(path) != prior['pin']['bank_sha256']:
        raise ValueError('Counterfactual bank changed after admission')
    with np.load(path, allow_pickle=False) as archive:
        bank = {name: archive[name].copy() for name in ('root_features', 'indices', 'static_moments',
                    'static_mean_loss', 'token_probabilities', 'quality_reward_atoms')}
    if (bank['indices'].shape != (512,) or bank['indices'].dtype.kind not in 'iu'
            or not np.array_equal(bank['indices'], expected_indices)
            or features(bank['root_features']).shape != (512, 15)):
        raise ValueError('Bank rows do not match the original fixed 512-context cohort')
    _, moment, loss = critic.paired_targets(bank['token_probabilities'], bank['quality_reward_atoms'])
    for name, kind, recomputed in [('static_moments', 'risk', moment), ('static_mean_loss', 'mean_loss', loss)]:
        admitted_targets(bank[name], 512, kind)
        if not np.allclose(bank[name], recomputed, rtol=0, atol=2e-14):
            raise ValueError('Stored static targets disagree with their complete physical law')
    # Fits consume the original stored target words; the arithmetic check does not replace them.
    for value in bank.values():
        value.flags.writeable = False
    return bank


def references(prior, phase, count):
    if phase == 'calibration':
        candidates = json.loads((prior['root']/'fit/SELECTION.json').read_text())['candidates']
        relative_root = 'fit/calibration'
    elif phase == 'validation':
        candidates = json.loads((prior['root']/'RESULT.json').read_text())['validation_candidates']
        relative_root = 'validation'
    else:
        raise ValueError('Unknown retained evaluation phase')
    if len(candidates) != 9:
        raise ValueError('Incomplete nine-candidate reference')
    result, common = [], None
    for index, original in enumerate(candidates):
        if (original['candidate_index'] != index or original['candidate_id'] != PRIOR_NAMES[index]
                or original['metrics']['contexts'] != count
                or not math.isfinite(original['metrics']['root_ce_eta4'])):
            raise ValueError('Retained candidate identity, extent or metric differs')
        path = prior['root']/relative_root/original['candidate_id']/'execution_arrays.npz'
        if sha(path) != original['execution_arrays_sha256']:
            raise ValueError('Retained common-uniform artifact changed')
        with np.load(path, allow_pickle=False) as arrays:
            uniforms = arrays['token_uniforms'].copy()
        if (uniforms.dtype != np.float64 or uniforms.shape != (count,)
                or not np.isfinite(uniforms).all() or np.any(uniforms < 0) or np.any(uniforms >= 1)):
            raise ValueError('Invalid retained common token uniforms')
        if common is not None and common.tobytes() != uniforms.tobytes():
            raise ValueError('Old candidates did not share the same token uniforms')
        common = uniforms
        item = copy.deepcopy(original)
        item['origin'] = {'kind': 'retained_prior_execution', 'relative_root': relative_root,
                          'prior_file_manifest_sha256': prior['pin']['file_manifest_sha256'],
                          'prior_result_sha256': prior['pin']['result_sha256']}
        result.append(item)
    return result, common
