"""One original arm per process: complete input gate, five fixed training graphs."""
import argparse
from pathlib import Path
import sys
import time
import traceback

from portfolio_driver_graphs import solve_five
from portfolio_driver_inputs import bind_inputs, recheck_inputs, specification
from portfolio_driver_sources import (POSTERIOR_DRIVER_SHA, POSTERIOR_SHA, READER_SHA,
    SOLVER_SHA, TRAIN_PREFIXES, activate, admit, bootstrap, digest, need, new_output, postcheck, sha)


def run(args):
    sys.dont_write_bytecode = True
    started = time.monotonic_ns()
    old, io, bootstrap_words = bootstrap()
    spec, spec_raw, spec_identity = specification(args.inputs, args.inputs_sha256, io)
    input_paths = [args.inputs] + [spec[name]['path'] for name in ('archive', 'audit', 'process', 'stdout', 'stderr')]
    output = new_output(io, args.output, input_paths, spec['posterior_root'])
    progress = dict(stage='source-admission', pending=None, original_trees_preserved=0,
                    posterior_graphs_reconstructed=0, solver_results_preserved=0, graphs_completed=0)
    result = dict(schema='fixed-generator-original-portfolio-driver-v1', passed=False,
        driver_source_manifest_sha256=args.source_manifest_sha256, solver_source_manifest_sha256=SOLVER_SHA,
        original_posterior_driver_source_manifest_sha256=POSTERIOR_DRIVER_SHA,
        posterior_source_manifest_sha256=POSTERIOR_SHA, inherited_reader_source_manifest_sha256=READER_SHA,
        input_specification_sha256=args.inputs_sha256, original_archive_sha256=spec['archive']['sha256'],
        original_audit_sha256=spec['audit']['sha256'], arm=spec['arm'],
        mode='five-training-graphs-one-original-arm', fixed_prefixes=list(TRAIN_PREFIXES),
        fixed_contracts=['free_CE', 'hard_failure_zero'], private_originals_and_outputs=True,
        actual_natural_model_or_codec_executed=False, optimizer_or_training_executed=False,
        evaluated_or_optimized_eval_graphs=0, outcome_based_model_selection=False,
        deployed_actor=False, shared_neural_actor_realizability_proved=False,
        new_proposal_a16_schedule_admitted=False, source_and_inputs_fully_rechecked=False)
    errors = []
    paths = identities = modules = bundle = input_identities = prior_gate = None
    graphs = []

    def failed(error, stage):
        output.finalizing = True
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        sys.stderr.write(full.decode())
        name = 'FAILURE_%02d_TRACEBACK.txt' % len(errors)
        entry = dict(stage=stage, type=type(error).__name__, traceback=name, traceback_write_completed=False)
        errors.append(entry)
        try:
            output.write(name, full, 8 * 1024**2)
            entry['traceback_write_completed'] = True
        except BaseException as retention_error:
            entry['retention_error_type'] = type(retention_error).__name__
            traceback.print_exception(retention_error, file=sys.stderr)

    try:
        output.write('INPUT_SPECIFICATION.private.json', spec_raw, 65536)
        output.json('INPUT_SPECIFICATION_IDENTITY_BEFORE.json', spec_identity)
        output.json('REQUEST.json', dict(driver_source_manifest_sha256=args.source_manifest_sha256,
            input_specification_sha256=args.inputs_sha256, arm=spec['arm'],
            fixed_prefixes=list(TRAIN_PREFIXES), fixed_contracts=['free_CE', 'hard_failure_zero']))
        for name, raw in bootstrap_words.items():
            output.write('bootstrap/' + name, raw, 262144)
        words, identities, paths, old_words, old_manifests = admit(args.source_manifest_sha256, old)
        for name, raw in words.items():
            output.write('source/' + name, raw, 262144)
        output.json('SOURCE_IDENTITIES_BEFORE.json', identities, 262144)
        modules = activate(old, old_words, words)
        need(modules['io'] is io, 'The exact already admitted original output retainer is reused')
        progress['stage'] = 'complete-seven-batch-original-posterior-admission'
        originals, input_identities, posterior_result, prior_gate = bind_inputs(spec, io, modules, output)
        audit = io.parse(originals['audit'], 4 * 1024**2)
        progress['stage'] = 'complete-science-ZIP-audit-and-checkpoint-binding'
        bundle = modules['reader'].Bundle(spec['archive']['path'], spec['archive']['sha256'])
        need(bundle.before[4] == spec['archive']['bytes'], 'Externally sealed complete original ZIP size')
        output.json('INPUT_ARCHIVE_IDENTITY_BEFORE.json',
            dict(bytes=bundle.before[4], sha256=bundle.expected, stat=list(bundle.before)))
        report = bundle.complete_manifest()
        prefixes = modules['binding'].bind_originals(audit, bundle, report, old_manifests['reader']['files'])
        checkpoints, retained = modules['binding'].bind_checkpoints(audit, bundle, report)
        need(audit['schedule']['mode'] == 'train' and audit['schedule']['arm'] == spec['arm']
             and tuple(prefixes) == TRAIN_PREFIXES + ('eval_initial', 'eval_final'),
             'Exact original b86 formal schedule; no proposal/a16 substitution')
        need(posterior_result['arm'] == spec['arm'] and posterior_result['mode'] == 'train'
             and posterior_result['checkpoints'] == checkpoints
             and posterior_result['retained_checkpoint_index'] == retained,
             'Retained posterior conversion agrees with all original checkpoint bytes and the acceptance chain')
        output.json('CHECKPOINT_BINDING.json', dict(checkpoints=checkpoints,
            retained_checkpoint_index=retained, graph_checkpoint_indices=[0, 1, 2, 3, 4],
            checkpoint_numeric_finiteness_and_boxes_inherited_from_b86=True,
            all_original_checkpoint_words_rebound=True))
        result.update(original_archive_bytes=bundle.before[4], original_members=len(bundle.files),
            complete_original_posterior_batches=7, original_checkpoints_rebound=5)
        progress['stage'] = 'five-fixed-training-graph-reconstruction-and-solving'
        graphs = solve_five(spec, originals['audit'], spec['audit']['sha256'], bundle,
                            checkpoints, posterior_result, modules, output, progress)
        need(progress['graphs_completed'] == 5 and progress['original_trees_preserved'] == 40
             and progress['posterior_graphs_reconstructed'] == 5
             and progress['solver_results_preserved'] == 10, 'Complete one-arm fixed work schedule')
    except BaseException as error:
        failed(error, progress['stage'])
    finally:
        output.finalizing = True
        progress['stage'] = 'final-complete-original-and-source-rechecks'
        if bundle is not None:
            try:
                bundle.close_checked()
                output.json('INPUT_ARCHIVE_IDENTITY_AFTER.json',
                    dict(bytes=bundle.before[4], sha256=bundle.expected,
                         stat=list(io.stamp(Path(spec['archive']['path']).lstat())),
                         whole_sha256_rechecked=True))
                result['original_archive_unchanged'] = True
            except BaseException as error:
                failed(error, 'final-original-science-ZIP')
                bundle.close()
        try:
            raw, after = io.read_original(args.inputs, 65536)
            need(raw == spec_raw and after == spec_identity, 'Complete input specification remains identical')
            output.json('INPUT_SPECIFICATION_IDENTITY_AFTER.json', after)
            result['input_specification_unchanged'] = True
        except BaseException as error:
            failed(error, 'final-input-specification')
        if input_identities is not None:
            try:
                after, gate = recheck_inputs(spec, io, modules, input_identities, prior_gate)
                output.json('INPUT_IDENTITIES_AFTER.json', after, 262144)
                output.json('ORIGINAL_POSTERIOR_GATE_AFTER.json', gate)
                result['all_original_process_and_posterior_inputs_unchanged'] = True
            except BaseException as error:
                failed(error, 'final-original-process-and-complete-posterior-gate')
        if paths is not None:
            try:
                after = postcheck(old, paths, identities, modules)
                output.json('SOURCE_IDENTITIES_AFTER.json', after, 262144)
                result['all_source_identities_unchanged'] = True
            except BaseException as error:
                failed(error, 'final-all-source-identities')
    checked = ('original_archive_unchanged', 'input_specification_unchanged',
               'all_original_process_and_posterior_inputs_unchanged', 'all_source_identities_unchanged')
    result['source_and_inputs_fully_rechecked'] = all(result.get(key) is True for key in checked)
    if not errors and not result['source_and_inputs_fully_rechecked']:
        failed(ValueError('Incomplete original/source identity rechecks'), 'final-identity-coverage')
    progress['stage'] = 'failed' if errors else 'complete'
    result.update(passed=False, arithmetic_completed=not errors, finalization_pending=True,
        graphs=graphs, failures=errors, progress=dict(progress),
        wall_nanoseconds=time.monotonic_ns() - started,
        complete_three_arm_fifteen_graph_run_claimed=False)
    try:
        content = output.json('RESULT.private.json', result, 4 * 1024**2)
        listing = output.finish(require_complete=not errors)
        terminal = dict(schema='fixed-generator-original-portfolio-driver-terminal-v1',
            passed=not errors, finalization_complete=True, content_record=content, output_manifest=listing,
            failure_override_must_be_absent='FINALIZATION_FAILURE.private.json',
            all_current_files_in_manifest_except_manifest_and_this_terminal=True,
            requires_actual_successful_process_exit=True, private_originals_and_outputs=True)
        marker = output.json('TERMINAL.private.json', terminal)
        return dict(result, passed=terminal['passed'], finalization_pending=False,
                    finalization_complete=True, terminal_record=marker, output_manifest=listing)
    except BaseException as error:
        failed(error, 'finalization')
        failure = dict(schema='fixed-generator-original-portfolio-finalization-failure-v1', passed=False,
            finalization_complete=False, failures=errors, progress=dict(progress))
        try:
            output.json('FINALIZATION_FAILURE.private.json', failure, 4 * 1024**2)
            output.json('FAILED_OUTPUT_INVENTORY.private.json', output.inventory(), 4 * 1024**2)
        except BaseException:
            traceback.print_exc(file=sys.stderr)
        return dict(result, passed=False, finalization_complete=False,
                    failures=errors, finalization_failure=failure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--inputs-sha256', required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    result = run(parser.parse_args())
    print(__import__('json').dumps({key: result[key] for key in ('passed', 'arm', 'progress')}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
