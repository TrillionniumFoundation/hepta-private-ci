"""One exact, training-only content diagnostic over saved bytes.
Execution requires an externally frozen source manifest and exact request SHA.
"""
import argparse
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import time
import traceback

sys.dont_write_bytecode = True
from pairing_inputs import (CHECKPOINTS, FILES, FORBIDDEN, ROOT, Inputs, canonical,
    enable_helpers, guard_output, identity, need, parse, read_original, source_snapshot)
from pairing_scores import METRICS, ScoreCache, score_checkpoint


class Store:
    def __init__(self, root, protected, byte_cap=32 * 1024**2, file_cap=512):
        self.root = guard_output(root, protected)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.attempts, self.intended_bytes = {}, 0
        self.byte_cap, self.file_cap = byte_cap, file_cap

    def write(self, name, raw, cap=4 * 1024**2):
        need(type(name) is str and name.isascii() and not name.startswith('/')
             and '\\' not in name and all(p not in ('', '.', '..') for p in name.split('/')),
             'Canonical complete evidence name')
        need(type(raw) is bytes and len(raw) <= cap and name not in self.attempts,
             'Bounded create-only whole evidence')
        need(self.intended_bytes + len(raw) <= self.byte_cap
             and len(self.attempts) < self.file_cap, 'Complete finite output bound')
        expected = identity(raw)
        self.attempts[name] = {'intended': expected, 'complete': False, 'durability_confirmed': False}
        self.intended_bytes += len(raw)
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        need(path.parent.resolve() == path.parent, 'No output parent symlink')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            need(stream.write(raw) == len(raw), 'Complete evidence write')
            stream.flush()
            os.fsync(stream.fileno())
        self.attempts[name].update(complete=True, durability_confirmed=True)
        return dict(name=name, **expected)

    def json(self, name, value, cap=4 * 1024**2):
        return self.write(name, canonical(value), cap)

    def inventory(self):
        files, directories, total = {}, 0, 0
        def onerror(error):
            raise error
        for parent, children, names in os.walk(self.root, followlinks=False, onerror=onerror):
            parent = Path(parent)
            need(stat.S_ISDIR(parent.lstat().st_mode), 'No directory symlink')
            directories += 1
            need(directories <= self.file_cap, 'Bounded complete directory walk')
            for child in children:
                need(stat.S_ISDIR((parent / child).lstat().st_mode), 'No child directory symlink')
            for name in names:
                path = parent / name
                raw, _ = read_original(path, self.byte_cap)
                key = path.relative_to(self.root).as_posix()
                files[key] = dict(identity(raw), attempt=self.attempts.get(key))
                total += len(raw)
                need(total <= self.byte_cap and len(files) <= self.file_cap, 'Full raw output cap')
        return {'files': files, 'bytes': total, 'files_count': len(files),
                'absent_attempts': sorted(set(self.attempts) - set(files))}

    def finish(self, require_complete):
        listing = self.inventory()
        if require_complete:
            need(listing['absent_attempts'] == [] and set(listing['files']) == set(self.attempts),
                 'Every intended original file exists and no extras')
            for row in listing['files'].values():
                attempt = row['attempt']
                need(attempt is not None and attempt['complete'] is True
                     and attempt['durability_confirmed'] is True
                     and attempt['intended'] == {k: row[k] for k in ('bytes', 'sha256')},
                     'Every original write is complete, durable and unchanged')
        return self.json('OUTPUT_MANIFEST.json',
                         dict(schema='saved-content-pairing-complete-output-v1', **listing))


def after_sources(store, before_words, before_ids):
    words, observed, errors = {}, {}, []
    for name in sorted(FILES | {'SOURCE_MANIFEST.json'}):
        try:
            words[name], observed[name] = read_original(ROOT / name, 262144)
            store.write('source_after/' + name, words[name], 262144)
        except BaseException:
            errors.append({'name': name, 'trace': traceback.format_exc()})
    store.json('SOURCE_IDENTITIES_AFTER.json', {'identities': observed, 'errors': errors})
    need(not errors and words == before_words and observed == before_ids,
         'Every declared source word and stat unchanged')
    return observed


def run(args):
    os.umask(0o077)
    started = time.monotonic_ns()
    usage_before = resource.getrusage(resource.RUSAGE_SELF)
    source_words, source_ids, protocol = source_snapshot(args.source_manifest_sha256)
    request_raw, request_id = read_original(args.request, 65536)
    need(identity(request_raw)['sha256'] == args.request_sha256, 'Fixed whole original request')
    request = parse(request_raw)
    need(type(request) is dict and set(request) == {'schema', 'archive', 'bank_root',
         'audit_terminal', 'audit_control'}
         and request['schema'] == 'saved-training-content-pairing-request-v1',
         'No selectable checkpoint, split, target list or model settings')
    protected = [ROOT, Path(args.request).parent, request['archive'], request['bank_root'],
                 request['audit_terminal'], request['audit_control']]
    store = Store(args.output, protected)
    errors, results, inputs, cache = [], [], None, None

    def failure(error, stage):
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
        sys.stderr.buffer.write(full)
        row = {'stage': stage, 'type': type(error).__name__, 'trace_retained': False}
        errors.append(row)
        try:
            store.write('FAILURE_%02d.original.txt' % len(errors), full, 8 * 1024**2)
            row['trace_retained'] = True
        except BaseException:
            traceback.print_exc(file=sys.stderr)

    try:
        store.write('REQUEST.private.json', request_raw, 65536)
        store.json('REQUEST_IDENTITY_BEFORE.json', request_id)
        for name, raw in source_words.items():
            store.write('source/' + name, raw, 262144)
        store.json('SOURCE_IDENTITIES_BEFORE.json', {'identities': source_ids, 'errors': []})
        store.json('ENVIRONMENT.json', {
            'python_version': sys.version, 'implementation': platform.python_implementation(),
            'machine': platform.machine(), 'executable_basename': Path(sys.executable).name,
            'standard_library_only': True, 'model_or_optimizer_execution': False,
            'new_qualifying_Torch_environment_claim': False,
        })
        bank_api, bundle_api, codec = enable_helpers()
        inputs = Inputs(protocol, codec, lambda name, raw: store.write(name, raw, 1048576))
        inputs.load(request, bank_api, bundle_api)
        store.json('INPUT_IDENTITIES_BEFORE.private.json', {
            'opened_originals': inputs.opened, 'target_accesses': inputs.accesses,
            'archive': inputs.archive_before, 'train_target_files': 32, 'bank_metadata_files': 2,
            'evaluation_files_opened': 0, 'original295bank_verification_inherited_not_reexecuted': True,
        })
        cache = ScoreCache(inputs.bundle.read, codec, inputs.targets, inputs.target_ids)
        for slot in CHECKPOINTS:
            result = score_checkpoint(inputs, slot, cache, store)
            results.append(result)
            store.json('matrices/' + slot[0] + '.private.json', result)
        need(len(results) == 5 and cache.occurrences == 3040
             and sum(len(row['diagonal_checks']) for row in results) == 40,
             'All five predeclared checkpoints and forty original trees')
        need(all(set(row['metrics']) == set(METRICS)
                 and all(len(v['matrix']) == 8 and all(len(r) == 8 for r in v['matrix'])
                         for v in row['metrics'].values()) for row in results),
             'Complete1600exact matrix cells without filtering')
    except BaseException as error:
        failure(error, 'source-bound-train-only-content-pairing')
    finally:
        if cache is not None:
            try:
                store.json('SCORE_CACHE.private.json', cache.record(require_complete=not errors))
            except BaseException as error:
                failure(error, 'cache-retention')
        if inputs is not None:
            try:
                checked = inputs.postcheck()
                store.json('INPUT_IDENTITIES_AFTER.private.json', checked)
            except BaseException as error:
                failure(error, 'input-postcheck')
                try:
                    store.json('INPUT_POSTCHECK_FAILED.private.json',
                               {'opened_before': inputs.opened, 'observed_after': inputs.after_opened,
                                'target_accesses': inputs.accesses, 'passed': False})
                except BaseException:
                    traceback.print_exc(file=sys.stderr)
            finally:
                inputs.close()
        try:
            raw, observed = read_original(args.request, 65536)
            store.write('REQUEST_AFTER.original.json', raw, 65536)
            store.json('REQUEST_IDENTITY_AFTER.json', observed)
            need(raw == request_raw and observed == request_id, 'Original request unchanged')
        except BaseException as error:
            failure(error, 'request-postcheck')
        try:
            after_sources(store, source_words, source_ids)
        except BaseException as error:
            failure(error, 'complete-source-postcheck')
    need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules),
         'No model, solver, optimizer or neural packages imported')
    usage_after = resource.getrusage(resource.RUSAGE_SELF)
    content = {
        'schema': 'saved-training-content-pairing-content-v1',
        'passed': False, 'finalization_pending': True,
        'arithmetic_completed': not errors, 'failures': errors,
        'source_manifest_sha256': args.source_manifest_sha256, 'request_sha256': args.request_sha256,
        'checkpoint_order': [v[0] for v in CHECKPOINTS], 'completed_checkpoints': len(results),
        'matrix_metrics': list(METRICS), 'split': 'train', 'context_indices': list(range(8, 16)),
        'matrix_count': 5 * len(results), 'matrix_cells': 320 * len(results),
        'payload_occurrences': cache.occurrences if cache is not None else 0,
        'complete_original_leaf_sources': sum(73 * len(row['diagonal_checks']) for row in results),
        'results': results, 'all_negative_and_zero_results_retained': True,
        'target_to_generator_or_actor_connection_added': False,
        'feedback_or_actor_reexecuted_for_changed_targets': False,
        'unsaved_heads_or_neural_tensors_reconstructed': False,
        'training_or_checkpoint_selection_changed': False, 'evaluation_files_opened': 0,
        'semantic_generalization_or_IID_inference_claimed': False,
        'original_full_a16_audit_reexecuted': False,
        'original295bank_verification_inherited_not_reexecuted': True,
        'external_original_archive_and_target_identity_required_for_reproduction': True,
        'wall_nanoseconds_before_output_finalization': time.monotonic_ns() - started,
        'process_cpu_seconds_delta_before_output_finalization':
            (usage_after.ru_utime + usage_after.ru_stime) - (usage_before.ru_utime + usage_before.ru_stime),
        'peak_RSS_recorded_raw': usage_after.ru_maxrss,
        'peak_RSS_units': 'KiB on Linux; bytes on macOS; process maximum, not delta',
    }
    try:
        content_id = store.json('PAIRING_CONTENT.private.json', content)
        manifest_id = store.finish(require_complete=not errors)
        terminal = {
            'schema': 'saved-training-content-pairing-terminal-v1',
            'passed': not errors and len(results) == 5,
            'finalization_complete': True, 'content': content_id, 'manifest': manifest_id,
            'actual_process_exit0_required': True, 'private_originals': True,
            'failure_override_must_be_absent': 'FINALIZATION_FAILURE.json',
            'model_or_media_generation_reexecuted': False, 'saved_media_decoding_performed': True,
        }
        store.json('TERMINAL.json', terminal)
        return terminal
    except BaseException as error:
        failure(error, 'complete-output-finalization')
        try:
            store.json('FINALIZATION_FAILURE.json', {'passed': False, 'failures': errors})
            store.json('FAILED_INVENTORY.json', store.inventory())
        except BaseException:
            traceback.print_exc(file=sys.stderr)
        return {'passed': False, 'finalization_complete': False,
                'prefix_retention_must_be_checked_from_actual_files': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--request-sha256', required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = run(args)
    print(canonical(result).decode(), end='')
    return 0 if result.get('passed') is True and result.get('finalization_complete') is True else 1


if __name__ == '__main__':
    raise SystemExit(main())
