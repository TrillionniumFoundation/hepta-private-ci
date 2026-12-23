"""Convert every already audited natural tree to a complete private typed law."""
import argparse
from pathlib import Path
import re
import sys
import time
import traceback

from law_driver_io import (ROOT,READER,CORE_SHA,READER_SHA,PrivateOutput,canonical,digest,
    load_pinned,need,parse,read_original,sha,source_admission,source_postcheck,stamp)

TRAIN_PREFIXES = ('train_initial','round_01/actual','round_02/actual','round_03/actual',
                  'round_04/actual','eval_initial','eval_final')
PILOT_PREFIXES = ('pilot/train_actual',)


def bind_originals(audit, bundle, report, reader_files):
    need(audit['schema'] == 'natural-phase-independent-complete-artifact-audit-v1'
         and audit['passed'] is True and audit['source_manifest_sha256'] == READER_SHA
         and audit['reader_sources'] == reader_files and audit['private_originals_and_audit'] is True
         and audit['actual_model_training_or_reexecution'] is False and audit['original_bytes_modified'] is False,
         'Externally pinned passed complete independent audit')
    need(audit['original_archive_sha256'] == bundle.expected
         and type(audit['original_archive_bytes']) is int and audit['original_archive_bytes'] == bundle.before[4]
         and type(audit['original_members']) is int and audit['original_members'] == len(bundle.files)
         and type(audit['original_member_bytes']) is int and audit['original_member_bytes'] == bundle.original_bytes,
         'The same complete original science ZIP, not a derived selection')
    schedule = audit['schedule']
    mode,arm = schedule['mode'],schedule['arm']
    need(mode in ('pilot','train') and arm in ('plain','phase_fixed','phase_trainable')
         and (mode != 'pilot' or arm == 'phase_trainable') and report['mode'] == mode and report['arm'] == arm,
         'Inherited original scientific mode and arm')
    prefixes = PILOT_PREFIXES if mode == 'pilot' else TRAIN_PREFIXES
    need(type(schedule['batches']) is list and tuple(row['prefix'] for row in schedule['batches']) == prefixes,
         'All original batches, with fixed order and no outcome-based selection')
    names = {prefix+'/tree_%02d.json'%i for prefix in prefixes for i in range(8)}
    need({name for name in bundle.files if re.fullmatch(r'.*/tree_[0-9]+\.json',name)} == names,
         'Complete original eight-tree coverage at every scheduled batch')
    need(all(type(report[key]) is int and report[key] == value for key,value in
         {'actual_batches':len(prefixes),'actual_tree_count':8*len(prefixes),'actual_trees':8*len(prefixes)}.items()),
         'Original report work counts agree with whole typed-law coverage')
    config = bundle.json('evidence/execution_binding.json',65536)
    need(config['schema'] == 'natural-private600-execution-v2' and config['mode'] == mode and config['arm'] == arm,
         'Retained original execution binding')
    sources = bundle.json('evidence/source_identities.json',65536)
    binding = audit['source_binding']
    need(type(sources) is dict and 1 <= len(sources) <= 48 and len(sources) == binding['source_files'],
         'Bounded complete original scientific source closure')
    for name,item in sources.items():
        need(type(name) is str and set(item) == {'bytes','sha256'} and type(item['bytes']) is int
             and 0 < item['bytes'] <= 262144 and digest(item['sha256']), 'Original source descriptor')
        actual = bundle.files.get('evidence/source/'+name)
        need(actual == dict(name='evidence/source/'+name,**item), 'Each original scientific source byte identity')
    entry = bundle.files['evidence/source/ENTRY.py']
    need(entry['sha256'] == binding['entry_sha256'] and binding['scientific_core_files'] == 21
         and binding['scientific_core_bytes'] == 182756, 'Original generator entry and complete science identity')
    snapshot = bundle.read('evidence/source/adapter/CORE_SOURCE_SNAPSHOT.json',65536)
    need(sha(snapshot) == 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64',
         'Original unchanged 21-file science snapshot')
    snapshot_value = parse(snapshot)
    need(len(snapshot_value['files']) == 21
         and all(sources.get('core/'+name) == item for name,item in snapshot_value['files'].items()),
         'Full original generator core bytes, without executing them')
    return prefixes


def bind_checkpoints(audit, bundle, report):
    """Rebind whole stored words/layouts; inherit the earlier finite/box audit."""
    schedule,arm = audit['schedule'],audit['schedule']['arm']
    prefixes = ('checkpoints/initial',) + (() if schedule['mode'] == 'pilot' else
                tuple('checkpoints/proposal_%02d'%i for i in range(1,5)))
    need(len(schedule['checkpoints']) == len(prefixes), 'All initial/proposal checkpoint identities')
    result = []
    for prefix,checked in zip(prefixes,schedule['checkpoints']):
        name = prefix+'.f32le'
        raw,layout = bundle.read(name),bundle.json(prefix+'.layout.json',16384)
        item = bundle.files[name]
        need(checked['arm'] == arm and checked['whole_sha256'] == sha(raw) == item['sha256']
             and checked['bytes'] == len(raw) == 4*(827123 if arm == 'plain' else 827147)
             and checked['base_sha256'] == sha(raw[:4*827123])
             and checked['body_sha256'] == (None if arm == 'plain' else sha(raw[4*827123:])),
             'Exact complete original checkpoint, base and phase-body words')
        need(layout['schema'] == 'natural-phase-complete-f32-checkpoint-v1' and layout['arm'] == arm
             and layout['sha256'] == item['sha256'] and layout['parameters'] == checked['parameters']
             and layout['active_parameters'] == checked['active_parameters']
             and checked['all_stored_words_finite'] is True and checked['all_declared_parameter_boxes_checked'] is True,
             'Checkpoint layout is paired with the earlier whole-word audit')
        fields = ('name','shape','offset','bytes','requires_grad')
        need(layout['layout'] == [{key:row[key] for key in fields} for row in checked['blocks']],
             'All original checkpoint block layouts bind to the passed audit')
        result.append(dict(descriptor=dict(item),layout_descriptor=dict(bundle.files[prefix+'.layout.json']),
                           base_sha256=checked['base_sha256'],body_sha256=checked['body_sha256']))
    need(report['initial_checkpoint'] == result[0]['descriptor']
         and schedule['initialization']['initial_sha256'] == result[0]['descriptor']['sha256'],
         'Original initial checkpoint is the audited initialization')
    retained = 0
    if schedule['mode'] == 'train':
        need(len(report['rounds']) == len(schedule['decisions']) == 4, 'Complete original retained-decision chain')
        for i,(original,decision) in enumerate(zip(report['rounds'],schedule['decisions']),1):
            need(original == bundle.json('round_%02d/decision.json'%i,16384)
                 and original['candidate_checkpoint'] == result[i]['descriptor']
                 and original['old_checkpoint_sha256'] == result[retained]['descriptor']['sha256']
                 and decision['round'] == i and original['round'] == i
                 and type(original['committed']) is bool and original['committed'] is decision['strictly_accepted']
                 and original['selection_uses_evaluation'] is False, 'Inherited audited training-only acceptance record')
            if original['committed']:
                retained = i
            need(original['retained_checkpoint_sha256'] == decision['retained_checkpoint_sha256']
                 == result[retained]['descriptor']['sha256'], 'Original retained model version at every round')
        need(report['final_checkpoint'] == result[retained]['descriptor']
             and schedule['final_checkpoint_sha256'] == result[retained]['descriptor']['sha256'],
             'Final evaluated model is the original retained checkpoint')
    return result,retained


def convert_all(audit_raw, audit_sha, audit, bundle, checkpoints, retained, adapter, output, progress):
    batches = []
    for index,batch in enumerate(audit['schedule']['batches']):
        prefix = batch['prefix']
        model = retained if prefix == 'eval_final' else index if prefix.startswith('round_') else 0
        checkpoint = checkpoints[model]['descriptor']['sha256']
        laws,files = [],[]
        progress['pending'] = prefix
        for position in range(8):
            raw = bundle.read(prefix+'/tree_%02d.json'%position,131072)
            law = adapter.from_audited_tree(audit_raw,audit_sha,raw,prefix,position,checkpoint)
            name = 'typed_laws/batch_%02d/tree_%02d.json'%(index,position)
            body = canonical(law.to_record())
            descriptor = output.write(name,body)
            files.append(dict(**descriptor,law_digest=law.law_digest,original_tree_sha256=sha(raw),
                              context_index=law.source.context_index,model_scope=law.model_scope))
            laws.append(law)
            progress['laws_written'] += 1
        groups = adapter.verify_public_groups(tuple(laws))
        need(sum(len(group['occurrence_ids']) for group in groups) == 72,
             'All per-batch decision occurrences retain original public-actor consistency')
        row = dict(prefix=prefix,checkpoint=checkpoints[model],trees=files,public_groups=groups,
                   decision_occurrences=72,conditional_action_laws=360,conditional_atoms=648,
                   terminal_occurrences=584,model_mass_units_per_tree=1024,empirical_observations=None)
        output.json('typed_laws/batch_%02d/GROUPS_AND_IDENTITIES.json'%index,row)
        batches.append(row)
        progress['batches_completed'] += 1
    progress['pending'] = None
    return batches


def run(args):
    sys.dont_write_bytecode = True
    started = time.monotonic()
    output = PrivateOutput(args.output,(args.audit,args.archive))
    progress = dict(stage='source-admission',pending=None,laws_written=0,batches_completed=0)
    result = dict(schema='natural-model-law-original-artifact-postprocessing-v2',passed=False,
        driver_source_manifest_sha256=args.source_manifest_sha256,frozen_model_law_source_manifest_sha256=CORE_SHA,
        inherited_complete_reader_manifest_sha256=READER_SHA,original_audit_sha256=args.audit_sha256,
        original_archive_sha256=args.archive_sha256,private_originals_and_outputs=True,
        science_or_ML_executed=False,natural_bank_read=False,codec_interval_optimizer_reexecuted=False,
        production_Rust_consumer_executed=False,empirical_iid_samples_created=False,
        observable_posterior_quotient_constructed=False,free_occurrence_optimum_claimed=False,
        neural_head_provenance_independently_replayed=False,authority='DENY_ALL')
    sources = paths = audit_identity = bundle = None
    errors = []
    def failed(error, stage):
        full = ''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode('utf-8')
        name = 'FAILURE_%02d_TRACEBACK.txt'%len(errors)
        item = dict(stage=stage,type=type(error).__name__,traceback=name,traceback_write_completed=False)
        errors.append(item)
        try:
            output.write(name,full,8*1024**2)
            item['traceback_write_completed'] = True
        except BaseException as retention_error:
            item['retention_error_type'] = type(retention_error).__name__
            sys.stderr.write(full.decode('utf-8'))
            sys.stderr.write(''.join(traceback.TracebackException.from_exception(retention_error,
                capture_locals=False,max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()))
    try:
        output.json('REQUEST.json',dict(audit_sha256=args.audit_sha256,archive_sha256=args.archive_sha256,
            source_manifest_sha256=args.source_manifest_sha256,output_mode='create-only-private'))
        raw_sources,sources,paths,manifests = source_admission(args.source_manifest_sha256)
        for name,raw in raw_sources.items():
            output.write('source/'+name,raw,262144)
        output.json('SOURCE_IDENTITIES_BEFORE.json',sources)
        audit_raw,audit_identity = read_original(args.audit,4*1024**2)
        output.write('original/AUDIT_RESULT.private.json',audit_raw,4*1024**2)
        output.json('INPUT_AUDIT_IDENTITY_BEFORE.json',audit_identity)
        need(digest(args.audit_sha256) and sha(audit_raw) == args.audit_sha256, 'Externally fixed original audit SHA')
        audit = parse(audit_raw)
        load_pinned('typed_law',ROOT/'typed_law.py',raw_sources['core/typed_law.py'])
        adapter = load_pinned('natural_tree_adapter',ROOT/'natural_tree_adapter.py',raw_sources['core/natural_tree_adapter.py'])
        reader = load_pinned('natural_law_audit_bundle',READER/'audit_bundle.py',raw_sources['reader/audit_bundle.py'])
        progress['stage'] = 'original-archive-and-checkpoint-binding'
        bundle = reader.Bundle(args.archive,args.archive_sha256)
        output.json('INPUT_IDENTITIES_BEFORE.json',dict(audit=audit_identity,
            archive=dict(bytes=bundle.before[4],sha256=bundle.expected,stat=list(bundle.before))))
        report = bundle.complete_manifest()
        prefixes = bind_originals(audit,bundle,report,manifests['reader']['files'])
        checkpoints,retained = bind_checkpoints(audit,bundle,report)
        progress['stage'] = 'complete-typed-law-conversion'
        batches = convert_all(audit_raw,args.audit_sha256,audit,bundle,checkpoints,retained,adapter,output,progress)
        need(progress['laws_written'] == 8*len(prefixes) and progress['batches_completed'] == len(prefixes),
             'No complete original batch or tree omitted')
        result.update(mode=audit['schedule']['mode'],arm=audit['schedule']['arm'],batches=batches,
            checkpoints=checkpoints,original_archive_bytes=bundle.before[4],original_members=len(bundle.files),
            inherited_audit_scope=audit.get('scope'),full_original_checkpoint_words_rebound=True,
            checkpoint_finiteness_and_box_audit_inherited=True)
    except BaseException as error:
        failed(error,progress['stage'])
    finally:
        progress['stage'] = 'final-source-and-original-identities'
        if bundle is not None:
            try:
                bundle.close_checked()
                output.json('INPUT_ARCHIVE_IDENTITY_AFTER.json',dict(bytes=bundle.before[4],
                    sha256=bundle.expected,stat=list(stamp(Path(args.archive).lstat())),whole_sha256_rechecked=True))
                result['original_archive_unchanged'] = True
            except BaseException as error:
                failed(error,'final-original-archive')
                bundle.close()
        if audit_identity is not None:
            try:
                _raw,after = read_original(args.audit,4*1024**2)
                need(after == audit_identity, 'Original complete audit unchanged')
                output.json('INPUT_AUDIT_IDENTITY_AFTER.json',after)
                result['original_audit_unchanged'] = True
            except BaseException as error:
                failed(error,'final-original-audit')
        if paths is not None:
            try:
                after = source_postcheck(paths,sources)
                output.json('SOURCE_IDENTITIES_AFTER.json',after)
                result['all_source_identities_unchanged'] = True
            except BaseException as error:
                failed(error,'final-source-identities')
    progress['stage'] = 'conversion-failed' if errors else 'conversion-complete'
    result.update(passed=False,conversion_passed=not errors,finalization_pending=True,
        failures=errors,progress=dict(progress),wall_seconds=time.monotonic()-started)
    try:
        content = output.json('RESULT.private.json',result,4*1024**2)
        listing = output.finish(require_complete=not errors)
        terminal = dict(schema='natural-model-law-driver-terminal-v2',passed=not errors,
            finalization_complete=True,content_record=content,output_manifest=listing,
            failure_override_must_be_absent='FINALIZATION_FAILURE.private.json',
            all_current_files_in_manifest_except_manifest_and_this_terminal=True,
            private_originals_and_outputs=True)
        marker = output.json('TERMINAL.private.json',terminal)
        progress['stage'] = 'failed' if errors else 'complete'
        return dict(result,passed=terminal['passed'],finalization_pending=False,finalization_complete=True,
                    progress=dict(progress),terminal_record=marker,output_manifest=listing)
    except BaseException as error:
        failed(error,'finalization')
        failure = dict(schema='natural-model-law-driver-finalization-failure-v2',passed=False,
            finalization_complete=False,overrides_any_RESULT_or_TERMINAL_success=True,
            complete_directory_preserved=True,failures=errors,full_directory_inventory=None)
        try:
            inventory = output.inventory()
            failure['full_directory_inventory'] = output.json('FAILED_OUTPUT_INVENTORY.json',
                dict(schema='natural-model-law-driver-failed-directory-inventory-v2',**inventory,
                     excludes_this_inventory_and_later_failure_terminal=True),4*1024**2)
        except BaseException as retention_error:
            failed(retention_error,'failure-directory-inventory')
        try:
            output.json('FINALIZATION_FAILURE.private.json',failure,4*1024**2)
        except BaseException as retention_error:
            failed(retention_error,'failure-terminal-retention')
        progress['stage'] = 'failed-finalization'
        return dict(result,passed=False,finalization_pending=False,finalization_complete=False,
                    failures=errors,progress=dict(progress),finalization_failure=failure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',type=Path,required=True)
    parser.add_argument('--audit-sha256',required=True)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--archive-sha256',required=True)
    parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    result = run(parser.parse_args())
    print(canonical({key:result[key] for key in ('passed','mode','arm','progress') if key in result}).decode(),end='')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
