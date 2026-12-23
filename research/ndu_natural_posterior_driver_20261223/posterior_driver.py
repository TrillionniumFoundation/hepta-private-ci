"""Private read-only complete original ZIP to typed laws and public posteriors."""
import argparse
from pathlib import Path
import sys
import time
import traceback

from posterior_driver_sources import (ROOT,POSTERIOR,BINDING,READER,POSTERIOR_SHA,
    BINDING_SHA,CORE_SHA,READER_SHA,activate,admit,bootstrap_io,digest,need,postcheck,sha,stamp)


def convert_batches(audit_raw,audit_sha,audit,bundle,checkpoints,retained,modules,output,progress):
    io,adapter,typed=modules['io'],modules['source'].adapter,modules['source'].typed
    batches=[]
    for index,batch in enumerate(audit['schedule']['batches']):
        prefix=batch['prefix'];progress['pending']=prefix
        selected=retained if prefix=='eval_final' else index if prefix.startswith('round_') else 0
        checkpoint=checkpoints[selected]['descriptor']['sha256']
        stem='batches/batch_%02d'%index
        laws,originals=[],[]
        for position in range(8):
            raw=bundle.read(prefix+'/tree_%02d.json'%position,131072)
            original=output.write(stem+'/original_trees/tree_%02d.json'%position,raw,131072)
            law=adapter.from_audited_tree(audit_raw,audit_sha,raw,prefix,position,checkpoint)
            need(law.source.original_archive_sha256==bundle.expected
                 and law.source.original_audit_sha256==audit_sha
                 and law.source.original_tree_sha256==original['sha256']
                 and law.source.generator_checkpoint_sha256==checkpoint,'One bound original source for each complete law')
            laws.append(law);originals.append(dict(original,law_digest=law.law_digest,
                context_index=law.source.context_index,model_scope=law.model_scope))
            progress['original_trees_written']+=1
        laws=tuple(laws)
        groups=adapter.verify_public_groups(laws)
        typed_file=output.json(stem+'/TYPED_LAWS.private.json',dict(
            schema='natural-original-eight-typed-laws-for-posterior-v1',original_archive_sha256=bundle.expected,
            original_audit_sha256=audit_sha,checkpoint_sha256=checkpoint,batch_prefix=prefix,
            original_trees=originals,source_laws=[law.to_record() for law in laws]),16*1024**2)
        progress['typed_laws_written']+=8
        model=modules['constructor'].build_posterior(laws)
        need(model.source_laws==laws and model.cohort.source_bindings==tuple(law.source for law in laws)
             and all(source.original_archive_sha256==bundle.expected and source.original_audit_sha256==audit_sha
                     and source.generator_checkpoint_sha256==checkpoint for source in model.cohort.source_bindings),
             'Typed and public-posterior models share the same complete original archive/audit/checkpoint')
        posterior_file=output.json(stem+'/POSTERIOR.private.json',model.to_private_record(),16*1024**2)
        projection_file=output.json(stem+'/FIXED_ACTOR_PROJECTION.private.json',dict(
            schema='natural-original-fixed-actor-posterior-projection-v1',model_identity=model.model_identity,
            source_law_digests=list(model.cohort.law_digests),
            projection=typed.record(model.fixed_actor_projection),
            original_leaves=584,exact_mass_units=8192,empirical_iid_observations=None,
            every_original_leaf_checked_by_constructor=True),2*1024**2)
        row=dict(prefix=prefix,selected_checkpoint_index=selected,checkpoint=checkpoints[selected],
            original_trees=originals,typed_laws=typed_file,posterior=posterior_file,projection=projection_file,
            model_identity=model.model_identity,cohort_prior_identity=model.cohort.identity,
            original_public_groups=groups,source_decision_occurrences=72,source_conditional_atoms=648,
            original_terminal_leaves=584,exact_batch_mass_units=8192,
            public_decision_states=len(model.decision_states),public_conditional_laws=len(model.conditional_laws),
            all_five_actions_retained=True,public_actor_inputs_exclude_private_source_labels=True)
        output.json(stem+'/BINDING_AND_COVERAGE.private.json',row,1048576)
        batches.append(row);progress['batches_completed']+=1
    progress['pending']=None
    return batches


def run(args):
    sys.dont_write_bytecode=True
    started=time.monotonic()
    io,bootstrap=bootstrap_io()
    destination=Path(args.output).absolute()
    need(all(not destination.is_relative_to(root) for root in (ROOT,POSTERIOR,BINDING,READER)),
         'Private outputs must stay outside every frozen source directory')
    output=io.PrivateOutput(destination,(args.audit,args.archive))
    progress=dict(stage='source-admission',pending=None,original_trees_written=0,typed_laws_written=0,batches_completed=0)
    result=dict(schema='natural-observable-posterior-original-driver-v1',passed=False,
        driver_source_manifest_sha256=args.source_manifest_sha256,posterior_source_manifest_sha256=POSTERIOR_SHA,
        binding_driver_source_manifest_sha256=BINDING_SHA,frozen_core_source_manifest_sha256=CORE_SHA,
        inherited_complete_reader_manifest_sha256=READER_SHA,original_audit_sha256=args.audit_sha256,
        original_archive_sha256=args.archive_sha256,private_originals_and_outputs=True,
        science_or_ML_executed=False,natural_bank_read=False,codec_interval_optimizer_reexecuted=False,
        production_Rust_consumer_executed=False,empirical_iid_samples_created=False,
        numerical_Bellman_or_policy_optimization_executed=False,
        held_out_target_informed_model_is_deployed_control=False,
        original_neural_head_provenance_independently_replayed=False,authority='DENY_ALL')
    sources=paths=audit_identity=bundle=None
    errors=[]
    def failed(error,stage):
        full=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
        name='FAILURE_%02d_TRACEBACK.txt'%len(errors)
        entry=dict(stage=stage,type=type(error).__name__,traceback=name,traceback_write_completed=False)
        errors.append(entry)
        try:
            output.write(name,full,8*1024**2);entry['traceback_write_completed']=True
        except BaseException as retention_error:
            entry['retention_error_type']=type(retention_error).__name__
            sys.stderr.write(full.decode())
            sys.stderr.write(''.join(traceback.TracebackException.from_exception(retention_error,
                capture_locals=False,max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()))
    try:
        output.json('REQUEST.json',dict(audit_sha256=args.audit_sha256,archive_sha256=args.archive_sha256,
            source_manifest_sha256=args.source_manifest_sha256,output_mode='create-only-private'))
        for name,raw in bootstrap.items():
            output.write('bootstrap/'+name,raw,262144)
        words,sources,paths,manifests=admit(args.source_manifest_sha256)
        for name,raw in words.items():
            output.write('source/'+name,raw,262144)
        output.json('SOURCE_IDENTITIES_BEFORE.json',sources)
        modules=activate(words)
        need(modules['io'] is io,'Exactly the already admitted frozen output retainer')
        audit_raw,audit_identity=io.read_original(args.audit,4*1024**2)
        output.write('original/AUDIT_RESULT.private.json',audit_raw,4*1024**2)
        output.json('INPUT_AUDIT_IDENTITY_BEFORE.json',audit_identity)
        need(digest(args.audit_sha256) and sha(audit_raw)==args.audit_sha256,'Externally pinned complete original audit')
        audit=io.parse(audit_raw)
        progress['stage']='complete-original-and-checkpoint-binding'
        bundle=modules['reader'].Bundle(args.archive,args.archive_sha256)
        output.json('INPUT_IDENTITIES_BEFORE.json',dict(audit=audit_identity,
            archive=dict(bytes=bundle.before[4],sha256=bundle.expected,stat=list(bundle.before))))
        report=bundle.complete_manifest()
        prefixes=modules['binding'].bind_originals(audit,bundle,report,manifests['reader']['files'])
        checkpoints,retained=modules['binding'].bind_checkpoints(audit,bundle,report)
        progress['stage']='complete-observable-posterior-construction'
        batches=convert_batches(audit_raw,args.audit_sha256,audit,bundle,checkpoints,retained,modules,output,progress)
        need(progress['original_trees_written']==progress['typed_laws_written']==8*len(prefixes)
             and progress['batches_completed']==len(prefixes),'Every scheduled complete batch and source tree preserved')
        result.update(mode=audit['schedule']['mode'],arm=audit['schedule']['arm'],batches=batches,
            checkpoints=checkpoints,retained_checkpoint_index=retained,original_archive_bytes=bundle.before[4],
            original_members=len(bundle.files),full_original_checkpoint_words_rebound=True,
            checkpoint_finiteness_and_box_audit_inherited=True,
            observable_posterior_constructed=True,all_original_leaves_projected_exactly=True,
            posterior_ordinary_Bayes_scope='zero intermediate reward; full reward and fee at terminal')
    except BaseException as error:
        failed(error,progress['stage'])
    finally:
        progress['stage']='final-source-and-original-identities'
        if bundle is not None:
            try:
                bundle.close_checked()
                output.json('INPUT_ARCHIVE_IDENTITY_AFTER.json',dict(bytes=bundle.before[4],sha256=bundle.expected,
                    stat=list(stamp(Path(args.archive).lstat())),whole_sha256_rechecked=True))
                result['original_archive_unchanged']=True
            except BaseException as error:
                failed(error,'final-original-archive');bundle.close()
        if audit_identity is not None:
            try:
                _raw,after=io.read_original(args.audit,4*1024**2)
                need(after==audit_identity,'Original complete audit unchanged')
                output.json('INPUT_AUDIT_IDENTITY_AFTER.json',after);result['original_audit_unchanged']=True
            except BaseException as error:
                failed(error,'final-original-audit')
        if paths is not None:
            try:
                output.json('SOURCE_IDENTITIES_AFTER.json',postcheck(paths,sources));result['all_source_identities_unchanged']=True
            except BaseException as error:
                failed(error,'final-source-identities')
    progress['stage']='conversion-failed' if errors else 'conversion-complete'
    result.update(passed=False,conversion_passed=not errors,finalization_pending=True,
                  failures=errors,progress=dict(progress),wall_seconds=time.monotonic()-started)
    try:
        content=output.json('RESULT.private.json',result,4*1024**2)
        listing=output.finish(require_complete=not errors)
        terminal=dict(schema='natural-posterior-driver-terminal-v1',passed=not errors,finalization_complete=True,
            content_record=content,output_manifest=listing,failure_override_must_be_absent='FINALIZATION_FAILURE.private.json',
            all_current_files_in_manifest_except_manifest_and_this_terminal=True,private_originals_and_outputs=True)
        marker=output.json('TERMINAL.private.json',terminal)
        progress['stage']='failed' if errors else 'complete'
        return dict(result,passed=terminal['passed'],finalization_pending=False,finalization_complete=True,
                    progress=dict(progress),terminal_record=marker,output_manifest=listing)
    except BaseException as error:
        failed(error,'finalization')
        failure=dict(schema='natural-posterior-driver-finalization-failure-v1',passed=False,
            finalization_complete=False,overrides_any_RESULT_or_TERMINAL_success=True,
            complete_directory_preserved=True,failures=errors,full_directory_inventory=None)
        try:
            inventory=output.inventory()
            failure['full_directory_inventory']=output.json('FAILED_OUTPUT_INVENTORY.json',dict(
                schema='natural-posterior-driver-failed-output-inventory-v1',**inventory,
                excludes_this_inventory_and_later_failure_terminal=True),4*1024**2)
        except BaseException as retention_error:
            failed(retention_error,'failure-directory-inventory')
        try:
            output.json('FINALIZATION_FAILURE.private.json',failure,4*1024**2)
        except BaseException as retention_error:
            failed(retention_error,'failure-terminal-retention')
        progress['stage']='failed-finalization'
        return dict(result,passed=False,finalization_pending=False,finalization_complete=False,
                    failures=errors,progress=dict(progress),finalization_failure=failure)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',type=Path,required=True);parser.add_argument('--audit-sha256',required=True)
    parser.add_argument('--archive',type=Path,required=True);parser.add_argument('--archive-sha256',required=True)
    parser.add_argument('--source-manifest-sha256',required=True);parser.add_argument('--output',type=Path,required=True)
    result=run(parser.parse_args())
    print(__import__('json').dumps({key:result[key] for key in ('passed','mode','arm','progress') if key in result},sort_keys=True))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
