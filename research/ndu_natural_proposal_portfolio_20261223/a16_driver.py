"""Create-only complete a16 proposal to public portfolio postprocessing."""
import argparse
from pathlib import Path
import sys
import time
import traceback

from a16_sources import (RESEARCH, admit, activate, digest, need,
                         postcheck_current, read_file, sha)


def new_output(io, destination, spec, input_specification):
    destination = Path(destination).absolute()
    need(destination.resolve() == destination and not destination.exists() and not destination.is_symlink(),
         'New canonical output before any directory creation')
    need(not destination.is_relative_to(RESEARCH)
         and not destination.is_relative_to(Path(spec['audit_root'])),
         'No derived output within frozen sources or the original a16 audit directory')
    inputs = [input_specification, spec['audit_root'], spec['archive']['path']]
    inputs += [value['path'] for value in spec.values() if type(value) is dict and 'path' in value]
    class Output(io.PrivateOutput):
        finalizing = False

        def write(self, name, raw, cap=1048576):
            if not self.finalizing:
                need(self.total+len(raw) <= 120*1024**2 and len(self.attempts) < 176,
                     'Reserve eight MiB/sixteen file attempts for complete failure/finalization records')
            return super().write(name,raw,cap)
    return Output(destination,inputs)


def preserve_result(output, result, modules):
    """Write the production result with the same exact codec as its graph records."""
    return output.write('RESULT.private.json',
                        modules['a16_model_types'].canonical(result),4*1024**2)


def run(args):
    sys.dont_write_bytecode = True
    started = time.monotonic_ns()
    context = admit(args.source_manifest_sha256)
    modules = activate(context)
    admission = modules['a16_admission']
    spec, spec_raw, spec_identity = admission.specification(args.inputs,args.inputs_sha256)
    output = new_output(context['io'],args.output,spec,args.inputs)
    timing = dict(source_admission_and_specification=time.monotonic_ns()-started)
    errors, graphs, session = [], [], {}
    progress = dict(stage='source-preservation',pending=None,original_trees_preserved=0,
        typed_laws_preserved=0,fresh_posterior_graphs_built=0,solver_results_preserved=0,graphs_completed=0)
    result = dict(schema='a16-proposal-portfolio-driver-content-v1',passed=False,
        source_manifest_sha256=args.source_manifest_sha256,input_specification_sha256=args.inputs_sha256,
        original_archive_sha256=spec['archive']['sha256'],original_audit_terminal_sha256=spec['audit_terminal']['sha256'],
        mode=spec['mode'],arm='phase_trainable',private_originals_and_outputs=True,
        old_b86_complete_pass_relabelled=False,original_ML_codec_encoder_or_HCSN_reexecuted=False,
        optimizer_or_loss_reexecuted=False,natural_bank_read=False,
        new_mathematical_portfolio_arithmetic=True,original_checkpoint_selection_changed=False,
        general_recursive_NDU_solved=False,shared_neural_actor_global_optimum_claimed=False,
        actor_table_deployed=False,empirical_iid_observations_created=False)
    def failed(error, stage):
        output.finalizing = True
        full = ''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
        name = 'FAILURE_%02d_TRACEBACK.txt' % len(errors)
        row = dict(stage=stage,type=type(error).__name__,traceback=name,traceback_write_completed=False)
        errors.append(row)
        try:
            output.write(name,full,8*1024**2)
            row['traceback_write_completed'] = True
        except BaseException as retention_error:
            sys.stderr.write(full.decode())
            sys.stderr.write(''.join(traceback.TracebackException.from_exception(retention_error,capture_locals=False,
                max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()))
    try:
        phase_started = time.monotonic_ns()
        output.write('INPUT_SPECIFICATION.private.json',spec_raw,65536)
        output.json('REQUEST.private.json',dict(schema='a16-proposal-portfolio-driver-request-v1',
            source_manifest_sha256=args.source_manifest_sha256,input_specification_sha256=args.inputs_sha256,
            mode=spec['mode'],archive_sha256=spec['archive']['sha256'],
            audit_terminal_sha256=spec['audit_terminal']['sha256'],output_mode='create-only-private'))
        for name, raw in context['words'].items():
            output.write('source/'+name,raw,262144)
        output.json('SOURCE_IDENTITIES_BEFORE.json',context['identities'],262144)
        timing['source_and_request_preservation'] = time.monotonic_ns()-phase_started
        progress['stage'] = 'original-a16-complete-gate-and-checkpoints'
        phase_started = time.monotonic_ns()
        binding = admission.admit_proposal_originals(spec,args.inputs_sha256,context,output,session)
        timing['original_a16_admission_and_checkpoint_binding'] = time.monotonic_ns()-phase_started
        result.update(expected_graphs=len(binding.batches),expected_solver_results=2*len(binding.batches),
            artifact_binding_sha256=binding.identity,complete_original_1_3_5_schedule=True)
        progress['stage'] = 'fresh-law-posterior-portfolio-for-every-candidate'
        phase_started = time.monotonic_ns()
        graphs = modules['a16_graphs'].convert_all(session,modules,output,progress)
        timing['all_graph_arithmetic_and_record_preservation'] = time.monotonic_ns()-phase_started
    except BaseException as error:
        failed(error,progress['stage'])
    finally:
        phase_started = time.monotonic_ns()
        progress['stage'] = 'final-original-and-source-identities'
        try:
            raw, after = read_file(args.inputs,65536)
            need(raw == spec_raw and after == spec_identity, 'Complete external input request unchanged')
            output.json('INPUT_SPECIFICATION_IDENTITY_AFTER.json',after,65536)
            result['input_specification_unchanged'] = True
        except BaseException as error:
            failed(error,'final-input-specification')
        try:
            result['original_postcheck'] = admission.recheck_originals(session,context,output)
            result['all_original_inputs_rechecked'] = True
        except BaseException as error:
            failed(error,'final-original-inputs-and-a16-complete-gate')
        try:
            output.json('SOURCE_IDENTITIES_AFTER.json',postcheck_current(),262144)
            result['all_source_identities_unchanged'] = True
        except BaseException as error:
            failed(error,'final-source-identities')
        timing['complete_original_and_source_postchecks'] = time.monotonic_ns()-phase_started
    checked = ('input_specification_unchanged','all_original_inputs_rechecked','all_source_identities_unchanged')
    result['source_and_inputs_fully_rechecked'] = all(result.get(k) is True for k in checked)
    if not errors and not result['source_and_inputs_fully_rechecked']:
        failed(ValueError('Incomplete original/source postcheck coverage'),'final-identity-coverage')
    progress['stage'] = 'failed' if errors else 'complete'
    result.update(passed=False,arithmetic_completed=not errors,finalization_pending=True,
        graphs=graphs,progress=dict(progress),failures=errors,stage_nanoseconds=timing,
        pre_finalization_wall_nanoseconds=time.monotonic_ns()-started,
        timing_scope='source admission through final input checks; excludes result/manifest/terminal writes')
    output.finalizing = True
    try:
        content = preserve_result(output,result,modules)
        listing = output.finish(require_complete=not errors)
        terminal = dict(schema='a16-proposal-portfolio-driver-terminal-v1',passed=not errors,
            finalization_complete=True,content_record=content,output_manifest=listing,
            source_manifest_sha256=args.source_manifest_sha256,input_specification_sha256=args.inputs_sha256,
            failure_override_must_be_absent='FINALIZATION_FAILURE.private.json',
            all_current_files_in_manifest_except_manifest_and_this_terminal=True,
            requires_actual_successful_process_exit=True,private_originals_and_outputs=True)
        marker = output.json('TERMINAL.private.json',terminal,65536)
        return dict(result,passed=terminal['passed'],finalization_pending=False,
                    finalization_complete=True,terminal_record=marker,output_manifest=listing)
    except BaseException as error:
        failed(error,'output-finalization')
        failure = dict(schema='a16-proposal-portfolio-finalization-failure-v1',passed=False,
            finalization_complete=False,overrides_any_terminal_success=True,failures=errors,progress=dict(progress))
        try:
            output.json('FINALIZATION_FAILURE.private.json',failure,4*1024**2)
            output.json('FAILED_OUTPUT_INVENTORY.private.json',output.inventory(),4*1024**2)
        except BaseException as retention_error:
            sys.stderr.write(''.join(traceback.TracebackException.from_exception(retention_error,capture_locals=False,
                max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()))
        return dict(result,passed=False,finalization_complete=False,failures=errors,finalization_failure=failure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--inputs-sha256',required=True)
    parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    need(digest(args.inputs_sha256) and digest(args.source_manifest_sha256),'External exact source/input pins')
    result = run(args)
    print(__import__('json').dumps({k:result[k] for k in ('passed','mode','arm','progress')},sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
