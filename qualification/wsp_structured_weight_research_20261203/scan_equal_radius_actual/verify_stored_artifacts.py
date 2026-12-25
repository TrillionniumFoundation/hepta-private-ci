"""Independent stored-artifact verification: no model, gradient or optimizer calls."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(path.read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as data:
        return {name: data[name] for name in data.files}


def words(array):
    assert array.dtype == np.dtype('<f4') and np.isfinite(array).all()
    return array.reshape(-1).view('<u4').tolist()


def units(word):
    sign = -1 if word >> 31 else 1
    exponent = (word >> 23) & 255
    mantissa = word & 0x7fffff
    assert exponent < 255
    return sign * (mantissa if exponent == 0 else (0x800000 + mantissa) << (exponent - 1))


def squared_units(array, anchor_units):
    return sum((units(word) - center) ** 2 for word, center in zip(words(array), anchor_units, strict=True))


def fraction(value):
    return Fraction(int(value['numerator']), int(value['denominator']))


def score(prediction, reference, target):
    values = {}
    for label, start, end in [('new', 0, 2568), ('old', 2568, 3568)]:
        valid = target[start:end] >= 0
        errors = (prediction[start:end] != target[start:end]) & valid
        old_errors = (reference[start:end] != target[start:end]) & valid
        correct = errors.sum(axis=1) == 0
        old_correct = old_errors.sum(axis=1) == 0
        values[label] = {'n': end-start, 'correct': int(correct.sum()),
            'fixed_vs_reference': int((correct & ~old_correct).sum()),
            'broken_vs_reference': int((~correct & old_correct).sum()),
            'wrong_tokens': int(errors.sum())}
    return values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    plan = load_json(args.protocol)
    assert plan['status'] == 'FROZEN_BEFORE_VERIFICATION'
    assert digest(Path(__file__)) == plan['verifier_sha256']
    root, actual = Path(plan['frozen_science_root']), Path(plan['actual_root'])
    begin_cpu, begin_wall = time.process_time(), time.monotonic()
    verified_files = 0
    for pin in plan['binding_pins']:
        path = Path(pin['path'])
        assert path.is_file() and not path.is_symlink()
        assert path.stat().st_size == pin['bytes'] and digest(path) == pin['sha256']
        verified_files += 1
    science = load_json(root/'PROTOCOL_FROZEN.json')
    for pin in science['source_pins'] + science['input_pins']:
        path = root/pin['path']
        assert path.stat().st_size == pin['bytes'] and digest(path) == pin['sha256']
        verified_files += 1
    result = load_json(actual/'RESULT.json')
    owner = load_json(actual/'COMPLETE_COST.json')
    commit = load_json(actual/'CANDIDATE_COMMIT.json')
    assert owner['status'] == 'COMPLETE_WITHIN_BUDGET' and all(owner['completion_checks'].values())
    assert owner['result_sha256'] == digest(actual/'RESULT.json')
    assert result['candidate_commit_sha256'] == digest(actual/'CANDIDATE_COMMIT.json')
    assert commit['selection'] == result['selected_before_test']
    assert commit['metadata'] == result['metadata']
    assert commit['test_decodes_before_commit'] == result['counts']['test_decodes_before_commit'] == 0
    assert commit['candidate_heads']['sha256'] == digest(actual/'CANDIDATE_HEADS.npz')
    manifest = load_json(actual/'OUTPUT_MANIFEST_BEFORE_OWNER_RECEIPT.json')
    assert len({item['path'] for item in manifest}) == len(manifest)
    for pin in manifest:
        assert Path(pin['path']).name == pin['path']
        path = actual/pin['path']
        assert path.stat().st_size == pin['bytes'] and digest(path) == pin['sha256']
        verified_files += 1
    base = arrays(root/'inputs/model.npz')
    anchor = np.concatenate([base['head.weight'][3], base['head.bias'][3:4]])
    anchor_units = [units(word) for word in words(anchor)]
    heads = arrays(actual/'CANDIDATE_HEADS.npz')
    metadata = result['metadata']
    assert len(heads) == 19 and set(heads) == set(metadata)
    assert words(heads['E1_KEEP']) == words(anchor)
    for label, head in heads.items():
        assert head.shape == (129,)
        raw_sha = hashlib.sha256(head.tobytes()).hexdigest()
        assert raw_sha == metadata[label]['head_raw_sha256']
        assert words(np.load(actual/(label+'.head.npy'), allow_pickle=False)) == words(head)
        norm = squared_units(head, anchor_units)
        assert norm == int(metadata[label]['exact_head_squared_units'])
        assert Fraction(norm, 1 << 298) == fraction(metadata[label]['exact_head_squared_norm'])
        if metadata[label]['radius']:
            assert norm <= int(science['radii'][metadata[label]['radius']]['squared_units_2pow_minus298'])
    trajectories = arrays(actual/'ALL_TRAINING_TRAJECTORIES.npz')
    trajectory_rows = 0
    for radius in ('R_ADAM', 'R_DIRECT'):
        bound = int(science['radii'][radius]['squared_units_2pow_minus298'])
        for rate in ('0.001', '0.01'):
            prefix = radius+'_ADAM_LR'+rate
            stored = arrays(actual/(prefix+'.trajectory.npz'))
            theta = trajectories[prefix+'__theta']
            assert theta.shape == (301, 129) and words(theta[0]) == words(anchor)
            for key in ('theta', 'm', 'v'):
                value = trajectories[prefix+'__'+key]
                assert value.shape == (301, 129) and np.isfinite(value).all()
                assert value.dtype == stored[key].dtype and value.tobytes() == stored[key].tobytes()
                if key != 'theta':
                    assert np.count_nonzero(value[0]) == 0
                if key == 'v':
                    assert np.all(value >= 0)
            for row in theta:
                assert squared_units(row, anchor_units) <= bound
                trajectory_rows += 1
            for step in (10, 30, 100, 300):
                assert words(theta[step]) == words(heads[prefix+'_S'+str(step)])
    identical_cross_radius_trajectories = {}
    for rate in ('0.001', '0.01'):
        for key in ('theta', 'm', 'v'):
            a = trajectories['R_ADAM_ADAM_LR'+rate+'__'+key]
            b = trajectories['R_DIRECT_ADAM_LR'+rate+'__'+key]
            identical_cross_radius_trajectories[rate+'_'+key] = a.dtype == b.dtype and a.tobytes() == b.tobytes()
    train = arrays(root/'inputs/train65.npz')
    train_pred = arrays(actual/'TRAIN_PREDICTIONS.npz')
    valid = train['y'] >= 0
    baseline_correct = (((train_pred['E1_KEEP'] == train['y']) | ~valid).all(axis=1))
    for label in heads:
        pred = train_pred[label]
        assert pred.shape == (65, 59) and pred.dtype == np.dtype('<i2')
        errors = (pred != train['y']) & valid
        correct = errors.sum(axis=1) == 0
        broken = int((baseline_correct[1:] & ~correct[1:]).sum())
        assert metadata[label]['old_train_broken_sequences'] == broken
        assert metadata[label]['old_train_no_new_sequence_errors'] == (broken == 0)
        assert metadata[label]['old_train_correct'] == int(correct[1:].sum())
        assert metadata[label]['primitive_train_correct'] == bool(correct[0])
        assert metadata[label]['train_token_errors'] == int(errors.sum())
        assert math.isfinite(metadata[label]['train_ce'])
    for radius in ('R_ADAM', 'R_DIRECT'):
        choices = [k for k, v in metadata.items() if v['radius'] == radius and v['method'] == 'ADAM_STORAGE_PROJECTED' and v['old_train_no_new_sequence_errors']]
        chosen = min(choices, key=lambda k:(metadata[k]['train_ce'], metadata[k]['steps'], metadata[k]['lr'])) if choices else 'E1_KEEP'
        assert chosen == commit['selection'][radius]['adam']
        direct = radius+'_DIRECT64'
        assert commit['selection'][radius]['direct'] == (direct if metadata[direct]['old_train_no_new_sequence_errors'] else 'E1_KEEP')
    original_test = arrays(root/'inputs/test_inputs.npz')
    predictions = arrays(actual/'ALL_TEST_PREDICTIONS.npz')
    for key in ('x', 'y', 'idx'):
        assert predictions[key].dtype == original_test[key].dtype
        assert predictions[key].tobytes() == original_test[key].tobytes()
    checked_metrics = {}
    for label in heads:
        pred = predictions[label]
        assert pred.shape == (3568, 59) and pred.dtype == np.dtype('<i2')
        checked_metrics[label] = score(pred, predictions['E1_KEEP'], original_test['y'])
    assert checked_metrics == result['metrics_against_current_E1_KEEP']
    output = {'schema':'hepta.public-scan.independent-stored-artifact-check.v1', 'status':'PASS',
        'source_sha256':digest(Path(__file__)), 'protocol_sha256':digest(args.protocol),
        'actual_result_sha256':digest(actual/'RESULT.json'), 'bound_files_checked':verified_files,
        'original_model_anchor_checked':True, 'stored_candidate_norms_checked':len(heads),
        'stored_trajectory_norms_checked_including_four_initial_rows':trajectory_rows,
        'stored_train_sequence_metric_sets_checked':len(heads), 'stored_test_split_metric_sets_checked':2*len(heads),
        'selection_reconstructed_from_stored_train_metadata':True,
        'identical_cross_radius_trajectories':identical_cross_radius_trajectories,
        'independent_forward_replay':False, 'gradient_replay':False, 'optimizer_replay':False,
        'candidate_commit_wall_time_independently_attested':False,
        'scope':'Checks original bound model/data and stored bytes, integer norms, metric aggregation and fixed selection. Does not replay inference/Adam or independently attest pretest execution order.',
        'verification_cpu_seconds_after_imports':time.process_time()-begin_cpu,
        'verification_wall_seconds_after_imports':time.monotonic()-begin_wall}
    with args.out.open('x') as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps({'status':output['status'], 'result_sha256':digest(args.out)}), flush=True)


if __name__ == '__main__':
    main()
