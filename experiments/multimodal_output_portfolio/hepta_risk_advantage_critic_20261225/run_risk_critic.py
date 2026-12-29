"""One fixed fit/calibration/validation study, with no adaptive experiment loop."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import time
import numpy as np
import critic_io as io
from critic_evaluation import CANDIDATES, evaluate
from critic_training import fit_and_select
from frozen_dependencies import HERE, sha, source_identity

ENVIRONMENTS = {
    'colab_cpu_v1': {'python': '3.13.18', 'numpy': '2.4.6', 'pillow': '13.0.0'},
    'local_cpu_fallback_v1': {'python': '3.12.16', 'numpy': '2.3.5', 'pillow': '13.0.0'}}
UNAVAILABLE_SHA = '27622d1b3bf90a7fe4fa253e5f2974efe58c1a09f668c76f9c11aef43dc9dc27'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--generator', type=Path, required=True)
    parser.add_argument('--seed', type=int, choices=(17, 71), required=True)
    parser.add_argument('--qualification', type=Path, required=True)
    parser.add_argument('--qualification-sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--runtime-profile', choices=tuple(ENVIRONMENTS), default='colab_cpu_v1')
    args = parser.parse_args()
    started = time.perf_counter()
    environment = {'python': platform.python_version(),
                   **{n: importlib.metadata.version(n) for n in ('numpy', 'pillow')}}
    if environment != ENVIRONMENTS[args.runtime_profile]:
        raise ValueError('Prospectively fixed real execution environment differs')
    if (args.runtime_profile == 'local_cpu_fallback_v1'
            and sha(HERE/'CLOUD_RESOURCE_UNAVAILABILITY.json') != UNAVAILABLE_SHA):
        raise ValueError('The explicit local fallback lacks its original cloud refusal record')
    thread_names = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')
    if any(os.environ.get(n) != '1' for n in thread_names):
        raise ValueError('All declared compute thread limits must be one')
    qualification_sha = io.qualification(args.qualification, args.qualification_sha256)
    run_identity = io.identity(args.seed)
    run_identity['runtime_profile'] = args.runtime_profile
    parameters, mean, generator = io.generator(args.generator, args.seed)
    parameter_words = {k: hashlib.sha256(v.tobytes()).hexdigest() for k, v in parameters.items()}
    args.out.mkdir(parents=True, exist_ok=False)
    io.write_json(args.out/'ADMISSION.json', {'run_identity': run_identity,
        'qualification_sha256': qualification_sha, 'environment': environment,
        'thread_limits': {n: os.environ[n] for n in thread_names},
        'affinity_cpus': len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None})
    batch = io.load_split(args.inputs, 'critic')
    models, selection, fit_summary = fit_and_select(parameters, mean, batch, run_identity,
                                                   args.out/'fit', args.seed)
    del batch
    selection_path = args.out/'fit/SELECTION.json'
    if sha(selection_path) != fit_summary['selection_sha256']:
        raise ValueError('Frozen calibration choice changed before validation')
    if (selection['candidate_order'] != list(CANDIDATES)
            or selection['selected_candidate'] != CANDIDATES[selection['selected_index']]):
        raise ValueError('Frozen candidate order differs')
    # Slice validation rows only after the choice exists; the archive was already decompressed.
    validation_batch = io.load_split(args.inputs, 'validation')
    if mean.tobytes() != validation_batch['mean'].tobytes():
        raise ValueError('Validation changed the original model-fit normalizer')
    validation_candidates = evaluate(parameters, mean, validation_batch, models,
                                     args.out/'validation', args.seed)
    chosen = validation_candidates[selection['selected_index']]
    static_max = max(c['metrics']['root_ce_eta4'] for c in validation_candidates[:7])
    if (parameter_words != {k: hashlib.sha256(v.tobytes()).hexdigest() for k, v in parameters.items()}
            or source_identity() != run_identity['source_identity']
            or sha(selection_path) != fit_summary['selection_sha256']
            or sha(args.inputs) != run_identity['inputs_sha256']
            or sha(args.generator) != run_identity['generator_sha256']):
        raise ValueError('Source, input, frozen generator or choice changed during execution')
    costs = [c['cost'] for c in selection['candidates']+validation_candidates]
    summary = {'schema': 'hepta.risk-advantage.completed-study.v1', 'seed': args.seed,
        'run_identity': run_identity, 'generator_lineage': generator, 'environment': environment,
        'selected_on_calibration': selection['selected_candidate'],
        'selection_sha256': fit_summary['selection_sha256'],
        'validation_candidates': validation_candidates, 'selected_validation': chosen,
        'selected_minus_static_emit_ce': chosen['metrics']['root_ce_eta4']-
            validation_candidates[0]['metrics']['root_ce_eta4'],
        'selected_minus_best_static_validation_ce_diagnostic': chosen['metrics']['root_ce_eta4']-static_max,
        'risk_minus_mean_loss_validation_ce_diagnostic': validation_candidates[7]['metrics']['root_ce_eta4']-
            validation_candidates[8]['metrics']['root_ce_eta4'],
        'no_new_selection_from_validation': True, 'independent_generalization_claim': False,
        'confirmation_forward_examples': 0, 'new_generator_updates': 0,
        'generator_parameter_words_unchanged': True,
        'cost': {'counterfactual_qvi_tick_examples': 512*96,
            'evaluation_qvi_tick_examples': sum(c['qvi_tick_examples'] for c in costs),
            'evaluation_controller_examples': sum(c['controller_examples'] for c in costs),
            'counterfactual_physical_pngs': 512*7,
            'evaluation_physical_pngs': sum(c['physical_pngs'] for c in costs),
            'evaluation_physical_tokens': sum(c['physical_tokens'] for c in costs),
            'fit_statistics': fit_summary['fit_statistics'],
            'counterfactual_seconds': fit_summary['cost']['counterfactual_seconds'],
            'wall_seconds_before_manifest': time.perf_counter()-started},
        'abstract_tariff_is_not_hardware_time': True}
    io.write_json(args.out/'RESULT.json', summary)
    manifest = io.archive_manifest(args.out)
    print(json.dumps({'status': 'completed', 'seed': args.seed, 'manifest_sha256': manifest,
                      'selected': summary['selected_on_calibration'],
                      'selected_ce': chosen['metrics']['root_ce_eta4']}))


if __name__ == '__main__':
    main()
