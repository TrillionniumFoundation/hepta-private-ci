"""Read-only complete gate for new independent proposal audit outputs."""
import argparse
from pathlib import Path
import os
import stat

from audit_proposal_sources import (IO_PATH, IO_SHA, READER_SHA, admit_reader, bootstrap,
                                   need, original, own_sources, postcheck, sha)


def verify(root, source_sha, archive_sha, process_exit_code):
    need(type(process_exit_code) is int and process_exit_code == 0,
         'Actual original auditor process must have exited zero')
    io = bootstrap()
    root = Path(root).absolute()
    need(root.resolve() == root and root.is_dir(), 'Canonical complete private audit directory')
    need(not (root/'FINALIZATION_FAILURE.private.json').exists(), 'Any finalization failure overrides success')
    files, bodies, count, total = {}, {}, 0, 0
    def walk_error(error):
        raise error
    for base, directories, names in os.walk(root, followlinks=False, onerror=walk_error):
        count += 1
        need(count <= 192, 'Bounded complete audit directory namespace')
        for name in directories:
            need(stat.S_ISDIR((Path(base)/name).lstat().st_mode), 'No output symlink/special directory')
        for name in names:
            path = Path(base)/name
            key = path.relative_to(root).as_posix()
            raw, identity = io.read_original(path, 128*1024**2)
            total += len(raw)
            need(total <= 128*1024**2 and len(files) < 192, 'Full private audit output cap')
            files[key] = {k:identity[k] for k in ('bytes', 'sha256')}
            bodies[key] = raw
    terminal = io.parse(bodies['TERMINAL.private.json'])
    need(terminal['schema'] == 'natural-proposal-independent-complete-artifact-audit-v1'
         and terminal['passed'] is True and terminal['verification_passed'] is True
         and terminal['finalization_complete'] is True and terminal['finalization_pending'] is False
         and terminal['source_manifest_sha256'] == source_sha
         and terminal['inherited_reader_manifest_sha256'] == READER_SHA
         and terminal['original_archive']['sha256'] == archive_sha
         and terminal['original_archive_unchanged'] is True
         and terminal['all_auditor_and_inherited_sources_unchanged'] is True
         and terminal['all_original_files_accounted'] is True
         and terminal['all_295_bank_hashes_checked'] is True
         and terminal['evaluation_payload_reads'] == 0
         and terminal['producer_or_ML_imported'] is False and terminal['science_replayed_by_auditor'] is False
         and terminal['old_b86_complete_pass_relabelled'] is False
         and terminal['failures'] == [] and terminal['successful_original_process_exit_required'] is True
         and terminal['failure_override_must_be_absent'] == 'FINALIZATION_FAILURE.private.json',
         'Final complete new audit result and all original-identity gates')
    listing_raw = bodies['OUTPUT_MANIFEST.json']
    need(terminal['output_manifest'] == dict(name='OUTPUT_MANIFEST.json', **files['OUTPUT_MANIFEST.json']),
         'Terminal binds exact complete output manifest')
    listing = io.parse(listing_raw)
    need(listing['schema'] == 'natural-model-law-driver-output-files-v2'
         and listing['all_attempts_complete_and_unchanged'] is True
         and listing['all_existing_directory_files_hashed'] is True
         and listing['absent_write_attempts'] == [] and listing['create_only'] is True
         and listing['private_originals'] is True
         and listing['excludes_this_manifest_and_later_completion_marker'] is True
         and listing['completion_marker'] == 'TERMINAL.private.json'
         and listing['failure_override'] == 'FINALIZATION_FAILURE.private.json',
         'Unchanged complete create-only retention contract')
    originals = listing['files']
    need(set(originals) == set(files)-{'OUTPUT_MANIFEST.json', 'TERMINAL.private.json'}
         and type(listing['actual_files']) is int and listing['actual_files'] == len(originals)
         and type(listing['actual_bytes']) is int
         and listing['actual_bytes'] == sum(files[name]['bytes'] for name in originals),
         'Every actual audit output accounted for, no untracked or omitted file')
    for name, row in originals.items():
        need(set(row) == {'bytes', 'sha256', 'write_status', 'write_attempt'}
             and {k:row[k] for k in ('bytes', 'sha256')} == files[name]
             and row['write_status'] == 'complete', 'Every complete original output byte')
        attempt = row['write_attempt']
        need(set(attempt) == {'intended', 'created', 'durability_confirmed'}
             and attempt['intended'] == files[name] and attempt['created'] is True
             and attempt['durability_confirmed'] is True, 'Original write intention and successful durability')
    content_name = 'AUDIT_CONTENT.private.json'
    need(terminal['content_record'] == dict(name=content_name, **files[content_name]),
         'Complete pending-content identity')
    content = io.parse(bodies[content_name])
    expected = dict(content, passed=True, finalization_pending=False, finalization_complete=True,
        content_record=terminal['content_record'], output_manifest=terminal['output_manifest'],
        failure_override_must_be_absent='FINALIZATION_FAILURE.private.json',
        successful_original_process_exit_required=True)
    need(content['passed'] is False and content['finalization_pending'] is True and terminal == expected,
         'Final success adds only the completed retention marker to the exact checked content')
    own, before, paths = own_sources(source_sha)
    inherited, inherited_before, inherited_paths = admit_reader()
    own.update(inherited);before.update(inherited_before);paths.update(inherited_paths)
    raw, identity = original(IO_PATH, 262144)
    need(identity['sha256'] == IO_SHA, 'Fixed private preservation helper')
    own['preservation/law_driver_io.py'] = raw
    before['preservation/law_driver_io.py'] = identity
    paths['preservation/law_driver_io.py'] = IO_PATH
    need({name for name in files if name.startswith('source/')} == {'source/'+name for name in own}
         and all(bodies['source/'+name] == raw for name, raw in own.items()),
         'Every auditor/helper frozen source snapshot is present and byte-identical')
    old, after = (io.parse(bodies[name]) for name in
                  ('SOURCE_IDENTITIES_BEFORE.json', 'SOURCE_IDENTITIES_AFTER.json'))
    need(old == after and set(old) == set(own)
         and all({k:old[name][k] for k in ('bytes', 'sha256')}
                 == dict(bytes=len(raw), sha256=sha(raw)) for name, raw in own.items()),
         'All original source snapshot observations unchanged')
    need(terminal['protocol_sha256'] == sha(own['auditor/PROTOCOL.json']), 'Exact prospective audit protocol')
    postcheck(paths, before)
    return dict(schema='natural-proposal-independent-audit-completion-gate-v1', passed=True,
        audit_result=dict(name='TERMINAL.private.json', **files['TERMINAL.private.json']),
        original_archive_sha256=archive_sha, source_manifest_sha256=source_sha,
        audit_output_files=len(files), audit_output_bytes=total,
        original_process_exit_code=process_exit_code, complete_actual_namespace=True,
        mathematical_audit_or_original_science_reexecuted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--archive-sha256', required=True)
    parser.add_argument('--original-process-exit-code', type=int, required=True)
    args = parser.parse_args()
    value = verify(args.output, args.source_manifest_sha256, args.archive_sha256, args.original_process_exit_code)
    print(__import__('json').dumps(value, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
