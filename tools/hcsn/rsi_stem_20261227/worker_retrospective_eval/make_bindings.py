"""Collect exact identities after all worker arms materialize; no TEST read."""
import argparse
import json
from pathlib import Path
from retrospective_core import ARMS, BASELINES, PHASE_HASHES, PLAN_SHA, checked_json, file_binding, sha_file, timestamp, write_json
from evaluate import source_references


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('phase-root', 'phase-source', 'model-source', 'baseline-source', 'output'):
        p.add_argument('--' + key, required=True)
    p.add_argument('--require-predefined-baselines', action='store_true')
    args = p.parse_args()
    root = Path(args.phase_root).resolve()
    phase_source = Path(args.phase_source).resolve()
    model_source = Path(args.model_source).resolve()
    if sha_file(root / 'plan.json') != PLAN_SHA:
        raise ValueError('wrong original plan')
    plan = json.loads((root / 'plan.json').read_text())
    if plan['sources'] != PHASE_HASHES or plan['worker_test_targets_materialized']:
        raise ValueError('wrong plan or already opened TEST in preparation')
    source_index = {}
    for path in list(phase_source.glob('*.py')) + [Path(args.baseline_source)]:
        binding = file_binding(path)
        source_index[binding['sha256']] = binding
    arms = {}
    for name in ARMS:
        folder = root / 'fit' / name
        item = {key: file_binding(path) for key, path in {
            'artifact': folder / 'worker_cost_model.pt', 'selection': folder / 'selection.json',
            'head_patch': folder / 'head_patch.npz', 'fit_report': folder / 'report.json',
            'feature_receipt': root / 'features' / (name + '.json'), 'materialization': folder / 'materialization.json',
        }.items()}
        selection = checked_json(item['selection'])
        feature = checked_json(item['feature_receipt'])
        qualification = checked_json(item['materialization'])
        if selection['arm'] != name or not qualification.get('qualified') or selection['worker_test_used']:
            raise ValueError('all six arms must be selected and qualified before binding')
        lineage_path = folder / 'execution_lineage.json'
        item['training_lineage'] = [file_binding(lineage_path)] if lineage_path.is_file() else []
        required = source_references(selection)
        for b in item['training_lineage']:
            required |= source_references(checked_json(b))
        extra = required - set(PHASE_HASHES.values()) - set(feature['parent_sources'].values())
        if not extra <= set(source_index):
            raise ValueError('executed fitting helper absent from available locked source paths')
        item['training_auxiliary_sources'] = [source_index[h] for h in sorted(extra)]
        arms[name] = item
    selection_binding = file_binding(root / 'fit' / 'metadata' / 'selection.json')
    baselines = {'metadata': dict(status='available', head_patch=file_binding(root / 'fit' / 'metadata' / 'head_patch.npz'), selection=selection_binding)}
    folder = root / 'frozen_predefined_baselines_v1'
    for name in BASELINES[1:]:
        patch_path = folder / (name + '.npz')
        if not patch_path.is_file() or not (folder / 'materialization.json').is_file():
            if args.require_predefined_baselines:
                raise FileNotFoundError('predefined TRAIN baseline not yet serialized')
            baselines[name] = dict(status='unavailable', reason='predefined TRAIN formula had no complete parameter serialization at this pretest binding capture')
            continue
        mat_binding = file_binding(folder / 'materialization.json')
        refs = source_references(checked_json(mat_binding)) - set(PHASE_HASHES.values())
        if not refs <= set(source_index):
            raise ValueError('baseline serialization source identity unresolved')
        baselines[name] = dict(status='available', head_patch=file_binding(patch_path), selection=selection_binding,
                               parameter_materialization=mat_binding, training_auxiliary_sources=[source_index[h] for h in sorted(refs)])
    dataset_path = Path(plan['dataset_path'])
    result = dict(schema='hepta.worker.pretest-binding-spec.v1', created_utc=timestamp(), builder_source_sha256=sha_file(__file__),
                  phase_source=str(phase_source), model_source=str(model_source), normalization_plan=file_binding(root / 'plan.json'),
                  dataset_path=str(dataset_path), dataset_manifest=file_binding(dataset_path.with_suffix('.manifest.json')),
                  arms=arms, baselines=baselines, test_archive_opened=False, model_gpu_used=False, selection_changed=False, parameters_fitted=False)
    write_json(args.output, result)
    print(json.dumps(dict(event='six_arm_pretest_bindings_ready', path=str(Path(args.output).resolve()), sha256=sha_file(args.output), test_archive_opened=False)))


if __name__ == '__main__':
    main()
