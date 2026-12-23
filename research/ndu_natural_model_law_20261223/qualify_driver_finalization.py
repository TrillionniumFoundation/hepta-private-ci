"""Focused stdlib fault injection for private output finalization; no science."""
import argparse
from pathlib import Path
import sys
import time
import traceback
from unittest.mock import patch

import law_driver as driver
import law_driver_io as io
from qualify_law_driver import fixture,changed_args,write


class ShortWrite:
    def __init__(self, stream):
        self.stream = stream

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.stream.close()

    def write(self, raw):
        return self.stream.write(raw[:17])

    def flush(self):
        self.stream.flush()

    def fileno(self):
        return self.stream.fileno()


def complete_gate(root):
    """Independent small result-consumer check; no driver finalizer is reused."""
    if (root/'FINALIZATION_FAILURE.private.json').exists():
        return False
    terminal = io.parse((root/'TERMINAL.private.json').read_bytes())
    listing_raw = (root/'OUTPUT_MANIFEST.json').read_bytes()
    if terminal['output_manifest'] != dict(name='OUTPUT_MANIFEST.json',bytes=len(listing_raw),sha256=io.sha(listing_raw)):
        return False
    listing = io.parse(listing_raw)
    actual = {path.relative_to(root).as_posix() for path in root.rglob('*') if path.is_file()}
    if actual != set(listing['files'])|{'OUTPUT_MANIFEST.json','TERMINAL.private.json'}:
        return False
    for name,item in listing['files'].items():
        raw = (root/name).read_bytes()
        if item['bytes'] != len(raw) or item['sha256'] != io.sha(raw):
            return False
    content = (root/'RESULT.private.json').read_bytes()
    if terminal['content_record'] != dict(name='RESULT.private.json',bytes=len(content),sha256=io.sha(content)):
        return False
    value = io.parse(content)
    return (terminal['passed'] is True and terminal['finalization_complete'] is True
            and listing['all_attempts_complete_and_unchanged'] is True
            and value['passed'] is False and value['conversion_passed'] is True
            and value['finalization_pending'] is True)


def checks(root, source_root, checks_done):
    def passed(name):
        checks_done.append(dict(case=name,passed=True))
    args,_audit,_files = fixture(root,'pilot',source_root)
    out = root/'normal_completion'
    result = driver.run(changed_args(args,out))
    assert result['passed'] and result['progress']['laws_written'] == 8 and complete_gate(out)
    assert io.parse((out/'RESULT.private.json').read_bytes())['passed'] is False
    passed('successful_completion_requires_terminal_hashes_full_namespace_and_pending_content')
    original_write = io.PrivateOutput.write
    original_fdopen = io.os.fdopen
    def short(name_target):
        def injected(self,name,raw,cap=1048576):
            if name == name_target:
                with patch.object(io.os,'fdopen',lambda *a,**k:ShortWrite(original_fdopen(*a,**k))):
                    return original_write(self,name,raw,cap)
            return original_write(self,name,raw,cap)
        return injected
    out = root/'short_law_write'
    with patch.object(io.PrivateOutput,'write',short('typed_laws/batch_00/tree_02.json')):
        result = driver.run(changed_args(args,out))
    listing = io.parse((out/'OUTPUT_MANIFEST.json').read_bytes())
    item = listing['files']['typed_laws/batch_00/tree_02.json']
    assert not result['passed'] and result['progress']['laws_written'] == 2
    assert item['bytes'] == 17 and item['write_status'] == 'partial_or_unconfirmed'
    assert not item['write_attempt']['durability_confirmed'] and not listing['all_attempts_complete_and_unchanged']
    assert not complete_gate(out) and (out/'FAILURE_00_TRACEBACK.txt').is_file()
    passed('created_short_write_prefix_fully_hashed_and_retained_in_failed_complete_inventory')
    def fsync_failure(target):
        def injected(self,name,raw,cap=1048576):
            if name == target:
                with patch.object(io.os,'fsync',side_effect=OSError('synthetic full-write fsync failure')):
                    return original_write(self,name,raw,cap)
            return original_write(self,name,raw,cap)
        return injected
    out = root/'full_law_fsync_failure'
    with patch.object(io.PrivateOutput,'write',fsync_failure('typed_laws/batch_00/tree_02.json')):
        result = driver.run(changed_args(args,out))
    listing = io.parse((out/'OUTPUT_MANIFEST.json').read_bytes())
    item = listing['files']['typed_laws/batch_00/tree_02.json']
    assert not result['passed'] and item['write_status'] == 'partial_or_unconfirmed'
    assert item['bytes'] == item['write_attempt']['intended']['bytes']
    assert item['sha256'] == item['write_attempt']['intended']['sha256'] and not complete_gate(out)
    passed('complete_bytes_without_successful_fsync_remain_unconfirmed_not_silently_admitted')
    original_finish = io.PrivateOutput.finish
    def changed_before_finish(self,require_complete):
        with (self.root/'REQUEST.json').open('ab') as stream:
            stream.write(b'\n')
        return original_finish(self,require_complete)
    out = root/'changed_at_finish'
    with patch.object(io.PrivateOutput,'finish',changed_before_finish):
        result = driver.run(changed_args(args,out))
    failure = io.parse((out/'FINALIZATION_FAILURE.private.json').read_bytes())
    listing = io.parse((out/'FAILED_OUTPUT_INVENTORY.json').read_bytes())
    assert not result['passed'] and not result['finalization_complete'] and failure['passed'] is False
    assert listing['files']['REQUEST.json']['write_status'] == 'changed_after_write'
    assert io.parse((out/'RESULT.private.json').read_bytes())['passed'] is False
    assert not (out/'TERMINAL.private.json').exists() and not complete_gate(out)
    passed('finish_identity_failure_has_false_terminal_full_trace_and_actual_changed_file_inventory')
    out = root/'short_result_write'
    with patch.object(io.PrivateOutput,'write',short('RESULT.private.json')):
        result = driver.run(changed_args(args,out))
    listing = io.parse((out/'FAILED_OUTPUT_INVENTORY.json').read_bytes())
    assert not result['passed'] and listing['files']['RESULT.private.json']['bytes'] == 17
    assert listing['files']['RESULT.private.json']['write_status'] == 'partial_or_unconfirmed'
    assert io.parse((out/'FINALIZATION_FAILURE.private.json').read_bytes())['passed'] is False
    assert not complete_gate(out)
    passed('result_creation_failure_keeps_its_original_prefix_and_separate_false_finalization_record')
    out = root/'terminal_fsync_failure'
    with patch.object(io.PrivateOutput,'write',fsync_failure('TERMINAL.private.json')):
        result = driver.run(changed_args(args,out))
    assert io.parse((out/'TERMINAL.private.json').read_bytes())['passed'] is True
    assert io.parse((out/'FINALIZATION_FAILURE.private.json').read_bytes())['passed'] is False
    assert not result['passed'] and not complete_gate(out)
    listing = io.parse((out/'FAILED_OUTPUT_INVENTORY.json').read_bytes())
    assert listing['files']['TERMINAL.private.json']['write_status'] == 'partial_or_unconfirmed'
    passed('failed_terminal_durability_cannot_override_explicit_false_finalization_and_full_inventory')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--core-snapshot',type=Path,required=True)
    args = parser.parse_args()
    root = args.output.absolute()
    io.need(root.resolve() == root and not root.exists() and not root.is_relative_to(io.ROOT),
            'New external private focused qualification directory')
    root.mkdir(parents=True,mode=0o700)
    manifest_sha = io.sha((io.ROOT/'DRIVER_SOURCE_MANIFEST.json').read_bytes())
    _raw,sources,paths,_manifests = io.source_admission(manifest_sha)
    helpers = {name:io.read_original(io.READER/name,262144)[1] for name in
               ('qualify_bundle.py','qualify_bank_state.py','qualify_codec_tree.py')}
    started,rows = time.monotonic(),[]
    result = dict(schema='natural-model-law-driver-finalization-fault-qualification-v2',passed=False,
        driver_source_manifest_sha256=manifest_sha,sources=sources,fixture_source_helpers=helpers,
        prior_driver_discovery='Two generic finalization gaps found by source peer after original pilot success.',
        real_natural_bank_or_outcomes_read=False,ML_or_scientific_execution=False,
        original_actual_pilot_or_old_eight_tests_reexecuted=False,
        prior_audit_and_runtime_metadata_mocked=True,full_synthetic_failure_directories_retained=True)
    try:
        checks(root,args.core_snapshot,rows)
        assert io.source_postcheck(paths,sources) == sources
        assert {name:io.read_original(io.READER/name,262144)[1] for name in helpers} == helpers
        assert not any(name in sys.modules for name in ('torch','numpy','scipy','mpmath','model_bridge','neural_media_model'))
        result['passed'] = True
    except BaseException as error:
        full = ''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        write(root/'QUALIFICATION_FAILURE_TRACEBACK.txt',full.encode('utf-8'))
        result.update(failure_type=type(error).__name__,failure=str(error))
    result.update(checks=rows,checks_completed=len(rows),wall_seconds=time.monotonic()-started)
    write(root/'QUALIFICATION.json',io.canonical(result))
    print(io.canonical({key:result[key] for key in ('passed','checks_completed','wall_seconds')}).decode(),end='')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
