"""Closed saved-qualification admission before numerical imports or updates."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

FILES = {'train.py', 'training_identity.py', 'training_math.py', 'training_records.py',
         'fit_training.py', 'TRAINING_PROTOCOL_ZH.md'}
COUNTS = dict(forward_attempts=1799, forward_completed=1799, reverse_attempts=6,
              reverse_completed=6, body_steps=5397, coordinate_comparisons=840,
              state_direction_comparisons=54, structural_cases=3, zero_v_faces=3,
              aliasing_forwards=4, shift_forwards=1)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'ordinary pinned file')
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def pinned(path, row):
    actual = identity(path)
    require(actual == {k: row[k] for k in ('bytes', 'sha256')}, 'fixed bytes differ: '+str(path))
    return actual


def closed(root, rows, extra=()):
    require(root.is_dir() and not root.is_symlink(), 'ordinary source/output root')
    for name in (*rows, *extra):
        require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'relative closed member')
    paths = list(root.rglob('*'))
    require(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths), 'no links or special members')
    require({str(p.relative_to(root)) for p in paths if p.is_file()} == set(rows) | set(extra), 'exact member set')
    return {str(root/name): pinned(root/name, row) for name, row in rows.items()}


def tool(path):
    outer = json.loads(path.read_text())
    require(outer.get('isError') is not True, 'actual tool observation not an error')
    return json.loads(outer['content'][0]['text'])


def qualification_gate(binding, identities, qualified_identities):
    run, execution = Path(binding['run']), Path(binding['execution'])
    for path, row in ((run, binding['run_manifest']), (execution, binding['execution_manifest'])):
        manifest = path/'MANIFEST.json'
        identities[str(manifest)] = pinned(manifest, row)
        identities.update(closed(path, json.loads(manifest.read_text())['files'], ('MANIFEST.json',)))
    receipt = json.loads((execution/'ACTUAL_EXIT_RECEIPT.json').read_text())
    terminal, streams = tool(execution/'TOOL_TERMINAL.json'), tool(execution/'TOOL_READ_FINAL.json')
    require(receipt['schema'] == 'hepta.ndu.direct-preference.actual-exit.v1'
            and receipt['actual_exit_code'] == receipt['actual_popen_wait'] == 0
            and receipt['terminal_state'] == 'succeeded' and receipt['final_waitid'] == 'ECHILD'
            and receipt['timed_out'] is False and receipt['cancelled'] is False
            and receipt['difference_comparisons'] == 894 and receipt['optimizer_updates'] == 0
            and receipt['source_publication'] == binding['publication']
            and receipt['source_freeze_sha256'] == binding['freeze_sha256'], 'new qualification exit receipt')
    require(terminal['job_id'] == receipt['job_id'] == streams['job_id']
            and terminal['state'] == 'succeeded' and terminal['exit_code'] == 0
            and terminal['timed_out'] is False and terminal['cancelled'] is False
            and all(terminal[k] is True and receipt[k] is True for k in
                    ('output_complete', 'output_durable', 'terminal_publication_confirmed')),
            'actual H terminal, distinct from internal RESULT')
    aliases = {'tool_terminal': execution/'TOOL_TERMINAL.json', 'tool_read': execution/'TOOL_READ_FINAL.json',
               'run_manifest': run/'MANIFEST.json', 'outer_result': run/'RESULT.json',
               'science_manifest': run/'science/MANIFEST.json', 'science_result': run/'science/RESULT.json'}
    for key, path in aliases.items():
        pinned(path, receipt[key])
    for name in ('stdout', 'stderr'):
        saved = execution/(name+'.log')
        raw, stream = saved.read_bytes(), streams[name]
        require(stream['offset'] == 0 and stream['eof'] is True
                and stream['size'] == stream['next_offset'] == len(raw)
                and bytes.fromhex(stream['bytes_hex']) == raw
                and terminal['log_bytes'][name] == dict(seen=len(raw), stored=len(raw))
                and terminal['log_synced'][name] is True and terminal['log_truncated'][name] is False
                and terminal['log_errors'][name] is None, 'complete preserved H stream')
        pinned(saved, receipt[name])
    outer = json.loads((run/'RESULT.json').read_text())
    result = json.loads((run/'science/RESULT.json').read_text())
    require(outer['schema'] == 'hepta.ndu.direct-preference.execution.v1'
            and outer['passed'] is True and outer['actual_popen_wait'] == outer['kernel_terminal_code'] == 0
            and outer['timed_out'] is False and not outer['errors'] and not outer['io_failures']
            and outer['source_before_after_equal'] is True
            and outer['source_freeze_sha256'] == receipt['execution_freeze_sha256']
            and outer['source_publication'] == receipt['execution_publication']
            and outer['adopted']['complete'] is True and outer['adopted']['observed'] == []
            and outer['adopted']['final_waitid'] == 'ECHILD' and outer['science_result'] == result,
            'owned actual child wait and empty final ECHILD')
    require(result['schema'] == 'hepta.ndu.direct-preference.qualification.v1'
            and result['passed'] is True and result['counts'] == COUNTS
            and not result['errors'] and not result['io_failures'] and not result['failed_checks']
            and result['source_identity_before_after_equal'] is True and result['old_model_reruns'] == 0
            and result['optimizer_updates'] == result['training_updates'] == 0
            and result['planned_difference_comparisons'] == 894
            and result['source_publication'] == binding['publication']
            and result['source_freeze_sha256'] == binding['freeze_sha256'], 'full fixed new qualification')
    before = json.loads((run/'science/IDENTITY_BEFORE.json').read_text())
    require(before == json.loads((run/'science/IDENTITY_AFTER.json').read_text()) == qualified_identities,
            'training consumes exactly the qualified source/runtime/prior identities')
    inner = run/'science'
    identities.update(closed(inner, json.loads((inner/'MANIFEST.json').read_text())['files'], ('MANIFEST.json',)))
    return dict(job_id=receipt['job_id'], difference_comparisons=894,
                run_manifest=identity(run/'MANIFEST.json'), actual_exit=identity(execution/'ACTUAL_EXIT_RECEIPT.json'))


def verify(args, here):
    require(args.freeze.resolve() == here/'SOURCE_FREEZE.json'
            and identity(args.freeze)['sha256'] == args.freeze_sha256, 'local fixed training freeze')
    frozen = json.loads(args.freeze.read_text())
    require(frozen['schema'] == 'hepta.ndu.direct-preference.training-freeze.v1'
            and set(frozen['files']) == FILES, 'fixed training schema/inventory')
    identities = closed(here, frozen['files'], ('SOURCE_FREEZE.json',))
    identities[str(args.freeze)] = identity(args.freeze)
    require(identity(args.publication_receipt)['sha256'] == args.publication_receipt_sha256, 'training publication SHA')
    publication = json.loads(args.publication_receipt.read_text())
    require(publication['schema'] == 'hepta.ndu.direct-preference.training-publication.v1'
            and publication['commit'] == args.publication == publication['observed_commit']
            and publication['source_freeze_sha256'] == args.freeze_sha256
            and publication['all_content_equal'] is True and publication['all_git_blob_equal'] is True
            and publication['actual_ref_exit_code'] == 0, 'training actually published/read back')
    identities[str(args.publication_receipt)] = identity(args.publication_receipt)
    binding = frozen['qualification']
    names = ('adapter', 'base_core', 'upstream', 'prior_run', 'prior_execution', 'prior_freeze', 'publication_receipt')
    require(all(Path(binding[k]).is_absolute() for k in (*names, 'source', 'run', 'execution')), 'absolute admitted roots')
    qroot = Path(binding['source'])
    qfreeze = qroot/'SOURCE_FREEZE.json'
    require(identity(qfreeze)['sha256'] == binding['freeze_sha256'], 'qualified scientific freeze')
    sf = json.loads(qfreeze.read_text())
    closed(qroot, sf['qualification'], ('SOURCE_FREEZE.json',))
    verifier_name = 'direct_preference_training_qualified_identity'
    if verifier_name not in sys.modules:
        spec = importlib.util.spec_from_file_location(verifier_name, qroot/'qualification_identity.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[verifier_name] = module
        spec.loader.exec_module(module)
    module = sys.modules[verifier_name]
    require(Path(module.__file__).resolve() == qroot/'qualification_identity.py', 'fixed pure provenance verifier')
    qargs = SimpleNamespace(**{k: Path(binding[k]) for k in names}, freeze=qfreeze,
                            freeze_sha256=binding['freeze_sha256'], publication=binding['publication'],
                            publication_receipt_sha256=binding['publication_receipt_sha256'])
    science, qualified_identities = module.verify(qargs, qroot)
    identities.update(qualified_identities)
    gate = qualification_gate(binding, identities, qualified_identities)
    return frozen, identities, science, gate
