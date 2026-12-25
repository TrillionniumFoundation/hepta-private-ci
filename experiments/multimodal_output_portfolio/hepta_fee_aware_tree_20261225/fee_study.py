"""One exploratory calibration choice from eleven fixed candidates, then report."""
import hashlib
import json
from pathlib import Path
import time
from fee_dependencies import prior_io, sha, source_identity, write_json
from fee_evaluation import CANDIDATES, combine, evaluate, select
from fee_originals import admit_manifest, load_bank, references
from fee_training import fit_models


def execute(parameters, mean, cohort, prior, run_identity, output, inputs_path, generator_path):
    output = Path(output)
    started = time.perf_counter()
    parameter_words = {key: hashlib.sha256(value.tobytes()).hexdigest() for key, value in parameters.items()}
    if len(cohort['observed']) != 512 or mean.tobytes() != cohort['mean'].tobytes():
        raise ValueError('The fixed source normalizer or critic cohort differs')
    bank = load_bank(prior, cohort['indices'])
    models, fit_summary = fit_models(bank, run_identity, output/'fit')
    calibration = {key: (value if key == 'mean' else value[384:]) for key, value in cohort.items()}
    old_calibration, uniforms = references(prior, 'calibration', 128)
    new_calibration = evaluate(parameters, mean, calibration, models, output/'calibration', uniforms)
    calibration_candidates = combine(old_calibration, new_calibration)
    selected = select(calibration_candidates)
    selection = {'schema': 'hepta.fee-aware-tree.calibration-selection.v1',
                 'run_identity': run_identity, 'candidate_order': list(CANDIDATES),
                 'calibration_rows': 128, 'selected_index': selected,
                 'selected_candidate': CANDIDATES[selected], 'candidates': calibration_candidates,
                 'selection_count': 1, 'validation_scoring_performed': False,
                 'prior_results_known_when_designing_this_study': True}
    selection_path = output/'SELECTION.json'
    write_json(selection_path, selection)
    selection_sha = sha(selection_path)
    # Validation metrics/arrays are used only after the new complete panel has a sealed choice.
    if sha(selection_path) != selection_sha or json.loads(selection_path.read_text()) != selection:
        raise ValueError('The new calibration choice changed before validation')
    old_validation, uniforms = references(prior, 'validation', 256)
    validation_batch = prior_io.load_split(inputs_path, 'validation')
    if mean.tobytes() != validation_batch['mean'].tobytes():
        raise ValueError('Validation changed the original normalizer')
    new_validation = evaluate(parameters, mean, validation_batch, models, output/'validation', uniforms)
    validation_candidates = combine(old_validation, new_validation)
    chosen = validation_candidates[selected]
    if (parameter_words != {key: hashlib.sha256(value.tobytes()).hexdigest() for key, value in parameters.items()}
            or source_identity() != run_identity['source_identity']
            or sha(selection_path) != selection_sha
            or sha(inputs_path) != run_identity['inputs_sha256']
            or sha(generator_path) != run_identity['generator_sha256']):
        raise ValueError('The source, generator, inputs or sealed choice changed')
    admit_manifest(prior['root'], prior['pin']['file_manifest_sha256'])
    old_result = json.loads((prior['root']/'RESULT.json').read_text())
    costs = [candidate['cost'] for candidate in new_calibration+new_validation]
    result = {'schema': 'hepta.fee-aware-tree.completed-study.v1', 'run_identity': run_identity,
              'selected_on_calibration': selection['selected_candidate'], 'selection_sha256': selection_sha,
              'validation_candidates': validation_candidates, 'selected_validation': chosen,
              'selected_minus_static_emit_ce': chosen['metrics']['root_ce_eta4']-
                  validation_candidates[0]['metrics']['root_ce_eta4'],
              'risk_tree_minus_mean_loss_tree_ce_diagnostic': new_validation[0]['metrics']['root_ce_eta4']-
                  new_validation[1]['metrics']['root_ce_eta4'],
              'selected_minus_best_validation_static_ce_diagnostic': chosen['metrics']['root_ce_eta4']-
                  max(c['metrics']['root_ce_eta4'] for c in validation_candidates[:7]),
              'new_candidate_selection_count': 1, 'validation_reselection': False,
              'development_data_with_prior_use': True, 'population_improvement_proven': False,
              'generator_parameter_words_unchanged': True, 'new_generator_updates': 0,
              'confirmation_forward_examples': 0, 'new_training_bank_forward_examples': 0,
              'fit_summary_sha256': sha(output/'fit/FIT_SUMMARY.json'),
              'cost_accounting': {
                  'prior_study_complete_cost_counted_once_as_existing_source': old_result['cost'],
                  'prior_counterfactual_detail_already_in_prior_total': prior['fit_summary']['cost'],
                  'source_generator_lineage': old_result['generator_lineage'],
                  'new_incremental': {
                      'tree_fits': 2, 'tree_fit_seconds': sum(s['fit_seconds'] for s in fit_summary['statistics'].values()),
                      'evaluated_tree_contexts': 2*(128+256),
                      'qvi_tick_examples': sum(c['qvi_tick_examples'] for c in costs),
                      'tree_tests': sum(c['tree_tests'] for c in costs),
                      'physical_pngs': sum(c['physical_pngs'] for c in costs),
                      'physical_tokens': sum(c['physical_tokens'] for c in costs),
                      'new_counterfactual_forwards': 0, 'old_candidate_reexecutions': 0,
                      'wall_seconds_before_manifest': time.perf_counter()-started},
                  'prior_counterfactual_detail_is_not_an_additional_charge': True,
                  'abstract_tariff_is_not_hardware_time': True}}
    write_json(output/'RESULT.json', result)
    return result
