"""Independent saved-validation gates; no fitting, forward or test access."""
import copy
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
import zipfile
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from tools.hcsn.event_encoder_task_20261228 import evaluate, selection
from tools.hcsn.event_encoder_task_20261228.data import PROTOCOL, digest
from tools.hcsn.event_encoder_task_20261228.shared import source_identities


def main(data):
    data = Path(data)
    destination = HERE/'MATH_SELECTION_REVIEW.json'
    if destination.exists():
        raise FileExistsError(destination)
    started = time.perf_counter()
    directory = HERE/'results/cpu_pipeline_probe_raw_ridge_v2'
    record = json.loads((directory/'TRAIN.json').read_text())
    protocol = json.loads(PROTOCOL.read_text())
    source = source_identities()
    opened, outcomes = [], {}
    original_loader = evaluate.load_split
    def guarded_loader(path, name, device):
        if name != 'validation':
            raise AssertionError('review may only open the validation split')
        opened.append(name)
        return original_loader(path, name, device)
    evaluate.load_split = guarded_loader
    try:
        _, labels, subjects, manifest = guarded_loader(data, 'validation', 'cpu')
        selected = selection.validate_complete(record, directory, protocol, labels, subjects, manifest)
        outcomes['actual_saved_fit_passes'] = dict(passed=(selected == record['selected']['checkpoint']))
        def check(name, mutate, transform=None):
            candidate = copy.deepcopy(record)
            with tempfile.TemporaryDirectory(prefix='hcsn_encoder_gate_') as temporary:
                folder = Path(temporary)
                filenames = ['validation_outputs.npz', 'initial.npz']
                filenames += [row['checkpoint']['path'] for row in record['candidates']]
                for filename in filenames:
                    shutil.copyfile(directory/filename, folder/filename)
                mutate(candidate)
                if transform is not None:
                    transform(candidate, folder)
                try:
                    selection.validate_complete(candidate, folder, protocol, labels, subjects, manifest)
                    outcomes[name] = dict(passed=False, error='malformed candidate was accepted')
                except (ValueError, KeyError, TypeError, OSError) as failure:
                    outcomes[name] = dict(passed=True, rejection=type(failure).__name__, reason=str(failure))
        check('missing_candidate_rejected', lambda r: r['candidates'].pop())
        check('reordered_candidates_rejected', lambda r: r['candidates'].reverse())
        check('wrong_budget_rejected', lambda r: r.update(linear_solve_attempts=3))
        check('wrong_lambda_rejected', lambda r: r['candidates'][0].update(**{'lambda': .5}))
        check('wrong_metric_rejected', lambda r: r['candidates'][0]['validation'].update(accuracy=.999))
        check('wrong_selected_candidate_rejected', lambda r: r['selected'].update(candidate=1))
        check('out_of_grid_temperature_rejected', lambda r: r.update(selected_temperature=999.))
        check('wrong_temperature_history_rejected', lambda r: r['calibration'][0]['validation'].update(cross_entropy=9.))
        check('wrong_validation_identity_rejected', lambda r: r.update(validation_outputs_sha256='wrong'))
        check('wrong_parameters_rejected', lambda r: r['parameters'].update(total=999))
        check('wrong_source_completion_rejected', lambda r: r.update(source_unchanged=False))
        def bad_checkpoint(candidate, folder, index=0, wrong_shape=False):
            artifact = candidate['candidates'][index]['checkpoint']
            checkpoint = folder/artifact['path']
            if wrong_shape:
                np.savez_compressed(checkpoint, **{'head.weight': np.zeros((6, 28), dtype=np.float32),
                                                 'head.bias': np.zeros(6, dtype=np.float32)})
            else:
                checkpoint.write_bytes(b'synthetic invalid NPZ, no model execution')
            artifact.update(sha256=digest(checkpoint), bytes=checkpoint.stat().st_size)
            if index == candidate['selected']['candidate']:
                candidate['selected']['checkpoint'] = copy.deepcopy(artifact)
        check('invalid_checkpoint_bytes_rejected', lambda r: None, bad_checkpoint)
        check('invalid_checkpoint_schema_rejected', lambda r: None,
              lambda r, p: bad_checkpoint(r, p, wrong_shape=True))
        check('invalid_nonselected_checkpoint_rejected', lambda r: None,
              lambda r, p: bad_checkpoint(r, p, index=1))
        check('absent_nonselected_checkpoint_rejected', lambda r: None,
              lambda r, p: (p/r['candidates'][3]['checkpoint']['path']).unlink())
        def bad_labels(candidate, folder):
            path = folder/'validation_outputs.npz'
            with np.load(path, allow_pickle=False) as data:
                arrays = {k: data[k].copy() for k in data.files}
            arrays['validation_labels'][0] = (arrays['validation_labels'][0]+1) % 6
            np.savez_compressed(path, **arrays)
            candidate['validation_outputs_sha256'] = digest(path)
        check('changed_validation_labels_rejected', lambda r: None, bad_labels)
        with tempfile.TemporaryDirectory(prefix='hcsn_old_fake21_') as temporary:
            runs = Path(temporary)
            for seed in protocol['seeds']:
                for arm in protocol['arms']:
                    folder = runs/f'{arm}_seed{seed}'
                    folder.mkdir()
                    checkpoint = folder/'candidate_00.npz'
                    checkpoint.write_bytes(b'synthetic fixture, not a model checkpoint')
                    fake = dict(status='complete', arm=arm, seed=seed, source=source,
                        test_opened=False, profile=record['profile'], candidates=[], optimizer_steps=0,
                        body_backward_steps=0, selected=dict(candidate=0, checkpoint=dict(path=checkpoint.name,
                        sha256=digest(checkpoint), bytes=checkpoint.stat().st_size)), selected_temperature=999.,
                        data_manifest_sha256=digest(data/'DATA.json'))
                    (folder/'TRAIN.json').write_text(json.dumps(fake))
            try:
                evaluate.selection_records(runs, data)
                outcomes['old_fake21_rejected'] = dict(passed=False)
            except (ValueError, KeyError, TypeError, OSError) as failure:
                outcomes['old_fake21_rejected'] = dict(passed=True, rejection=type(failure).__name__, reason=str(failure))
    finally:
        evaluate.load_split = original_loader
    older = HERE/'results/cpu_pipeline_probe_raw_ridge'
    old_record = json.loads((older/'TRAIN.json').read_text())
    with zipfile.ZipFile(older/'SOURCE_SNAPSHOT.zip') as archive:
        old_source_match = all(hashlib.sha256(archive.read(name)).hexdigest() == expected
                               for name, expected in old_record['source'].items())
    outcomes['original_development_source_archive_preserved'] = dict(passed=old_source_match)
    result = dict(schema='hepta.hcsn.encoder.saved-selection-independent-review.v1',
        passed=all(r['passed'] for r in outcomes.values()), checks=outcomes,
        source_identities=source, sources_unchanged=source == source_identities(),
        actual_probe_source_matches_current=(record['source'] == source),
        probe_train_sha256=digest(directory/'TRAIN.json'),
        probe_validation_sha256=digest(directory/'validation_outputs.npz'),
        data_manifest_sha256=digest(data/'DATA.json'),
        reviewer_source_sha256=digest(Path(__file__)), split_loads=opened,
        new_fits=0, new_optimizer_steps=0, test_split_loads=0, model_forwards=0,
        scope='Saved validation metrics, checkpoint schema and malformed-artifact guards; not authenticated compute history.',
        elapsed_seconds=time.perf_counter()-started)
    destination.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', required=True)
    outcome = main(parser.parse_args().data)
    raise SystemExit(0 if outcome['passed'] and outcome['sources_unchanged'] else 1)
