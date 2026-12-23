"""Independent new complete proposal artifact audit; no producer/ML execution."""
import argparse
from pathlib import Path
import sys
import time
import traceback

from audit_proposal_sources import (IO_PATH, IO_SHA, READER_SHA, RESEARCH, ROOT,
    activate, admit_reader, bootstrap, need, original, own_sources, postcheck, sha)


def run(args):
    started = time.monotonic()
    io = bootstrap()
    destination = Path(args.output).absolute()
    need(destination.resolve() == destination and not destination.exists()
         and not destination.is_symlink(), 'New canonical output before any directory creation')
    need(not destination.is_relative_to(Path(args.bank_root).resolve()),
         'Audit output cannot be within the immutable original bank directory')
    need(not destination.is_relative_to(RESEARCH), 'Complete private audit originals stay outside public research tree')
    output = io.PrivateOutput(destination, (args.archive, args.config, args.build, args.bank_root))
    result = dict(schema='natural-proposal-independent-complete-artifact-audit-v1', passed=False,
        source_manifest_sha256=args.source_manifest_sha256, inherited_reader_manifest_sha256=READER_SHA,
        original_archive=dict(sha256=args.archive_sha256), private_originals_and_outputs=True,
        producer_or_ML_imported=False, science_replayed_by_auditor=False,
        old_b86_complete_pass_relabelled=False, outer_native_collection_verification_separate=True)
    source_paths = source_before = bundle = bank = None
    external, errors = {}, []
    stage = 'new-reader-source-admission'
    def failed(error, where):
        rendered = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        row = dict(stage=where, type=type(error).__name__, complete_traceback_retained=False)
        errors.append(row)
        try:
            row['traceback'] = output.write('FAILURE_%02d_TRACEBACK.txt' % (len(errors)-1),
                                            rendered, 8*1024**2)
            row['complete_traceback_retained'] = True
        except BaseException as retention_error:
            sys.stderr.write(rendered.decode())
            sys.stderr.write(''.join(traceback.TracebackException.from_exception(retention_error,
                capture_locals=False, max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()))
    try:
        output.json('REQUEST.private.json', dict(source_manifest_sha256=args.source_manifest_sha256,
            archive_sha256=args.archive_sha256, build_receipt_sha256=args.build_sha256,
            output_mode='create-only-complete-private-audit'))
        words, source_before, source_paths = own_sources(args.source_manifest_sha256)
        inherited_words, inherited_identity, inherited_paths = admit_reader()
        words.update(inherited_words)
        source_before.update(inherited_identity)
        source_paths.update(inherited_paths)
        io_raw, io_identity = original(IO_PATH, 262144)
        need(io_identity['sha256'] == IO_SHA, 'Original preservation helper still unchanged')
        words['preservation/law_driver_io.py'] = io_raw
        source_before['preservation/law_driver_io.py'] = io_identity
        source_paths['preservation/law_driver_io.py'] = IO_PATH
        for name, raw in words.items():
            output.write('source/'+name, raw, 262144)
        output.json('SOURCE_IDENTITIES_BEFORE.json', source_before, 262144)
        result['protocol_sha256'] = sha(words['auditor/PROTOCOL.json'])
        modules = activate(words)
        raw_external = {}
        for name, path in (('config', args.config), ('build', args.build)):
            raw, identity = original(path, 262144)
            raw_external[name], external[name] = raw, dict(path=Path(path).absolute(), identity=identity)
            output.write('original/'+name.upper()+'.private.json', raw, 262144)
        output.json('EXTERNAL_IDENTITIES_BEFORE.json',
                    {name:row['identity'] for name, row in external.items()}, 65536)
        stage = 'whole-original-ZIP-CRC-hash-and-manifest'
        bundle = modules['audit_bundle'].Bundle(args.archive, args.archive_sha256)
        report = bundle.complete_manifest()
        result['original_archive']['bytes'] = bundle.before[4]
        stage = 'new-source-configuration-and-environment-binding'
        config, binding = modules['audit_proposal_bindings'].bind_sources(
            bundle, raw_external['config'], raw_external['build'],
            args.build_sha256, args.source_manifest_sha256)
        execution = modules['audit_proposal_execution'].verify_execution(bundle, config, report, binding)
        result.update(mode=config['mode'], source_binding=binding, execution=execution)
        stage = 'all295-original-bank-hashes-before-train-only-semantics'
        bank = modules['audit_bank'].BankAudit(args.bank_root, mode='pilot')
        result['bank_admission'] = dict(bank.admission)
        stage = 'new-complete-schedule-and-stored-arithmetic'
        schedule = modules['audit_proposal_schedule'].run_schedule(bundle, config, report, bank,
            modules['audit_proposal_qualification'].verify_qualification)
        fields = set(schedule['report_fields_checked']) | set(execution['report_fields_checked'])
        need(set(report) == fields, 'Every complete verification metadata field is accounted for; no extras')
        need(bundle.read_names == set(bundle.files),
             'Every original artifact is semantically or source/schema accounted for; no omitted or extra files')
        result.update(schedule=schedule, complete_original_namespace_checked=True,
            original_files=len(bundle.files), original_bytes=bundle.original_bytes,
            all_original_files_accounted=True, all_295_bank_hashes_checked=True,
            evaluation_payload_reads=0, source_snapshots=len(words),
            scientific_raw_namespace=sorted(bundle.files))
        if config['mode'] == 'qualify-only':
            result['qualified_case_counts'] = schedule['loss_qualification']['qualified_case_counts']
            result['optimizer_updates'] = 0
    except BaseException as error:
        failed(error, stage)
    finally:
        if bank is not None:
            try:
                result['bank_postcheck'] = bank.postcheck()
            except BaseException as error:
                failed(error, 'final-all295-bank-rehash')
        if bundle is not None:
            try:
                bundle.close_checked()
                result['original_archive_unchanged'] = True
            except BaseException as error:
                failed(error, 'final-original-archive-identity')
                bundle.close()
        for name, row in external.items():
            try:
                _raw, after = original(row['path'], 262144)
                need(after == row['identity'], 'External frozen config/build original unchanged')
                output.json('EXTERNAL_'+name.upper()+'_IDENTITY_AFTER.json', after, 65536)
            except BaseException as error:
                failed(error, 'final-external-'+name)
        if source_paths is not None:
            try:
                output.json('SOURCE_IDENTITIES_AFTER.json', postcheck(source_paths, source_before), 262144)
                result['all_auditor_and_inherited_sources_unchanged'] = True
            except BaseException as error:
                failed(error, 'final-all-reader-source-identities')

    result.update(passed=False, verification_passed=not errors, finalization_pending=True,
                  failures=errors, audit_wall_seconds=time.monotonic()-started)
    try:
        content = output.json('AUDIT_CONTENT.private.json', result, 4*1024**2)
        listing = output.finish(require_complete=not errors)
        final = dict(result, passed=not errors, finalization_pending=False, finalization_complete=True,
            content_record=content, output_manifest=listing,
            failure_override_must_be_absent='FINALIZATION_FAILURE.private.json',
            successful_original_process_exit_required=True)
        item = output.json('TERMINAL.private.json', final, 4*1024**2)
        return dict(final, audit_result_file=item)
    except BaseException as error:
        failed(error, 'audit-output-finalization')
        failure = dict(schema='natural-proposal-audit-finalization-failure-v1', passed=False,
            finalization_complete=False, overrides_any_terminal_success=True,
            failures=errors, complete_prefix_preserved=True)
        try:
            inventory = output.inventory()
            failure['directory_inventory'] = output.json('FAILED_OUTPUT_INVENTORY.json',
                dict(schema='natural-proposal-audit-failed-inventory-v1', **inventory), 4*1024**2)
        except BaseException as retention_error:
            failed(retention_error, 'audit-failure-inventory')
        try:
            output.json('FINALIZATION_FAILURE.private.json', failure, 4*1024**2)
        except BaseException as retention_error:
            failed(retention_error, 'audit-failure-terminal')
        return dict(result, passed=False, finalization_pending=False, finalization_complete=False,
                    failures=errors, finalization_failure=failure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive', 'config', 'build', 'bank-root', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('archive-sha256', 'build-sha256', 'source-manifest-sha256'):
        parser.add_argument('--'+name, required=True)
    result = run(parser.parse_args())
    print(__import__('json').dumps({key:result[key] for key in
        ('schema', 'passed', 'mode', 'original_files', 'all_original_files_accounted')
        if key in result}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
