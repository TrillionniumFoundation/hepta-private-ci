"""Same finite source for root-local execution or the registered private CPU600 entry."""
import argparse
import os
from pathlib import Path
import resource
import sys
import time
from ng_io import (TASK, META, Clock, Writer, need, same, pin, parse, encode, read,
                   separate, source_snapshot, sync_dir)
from ng_owner import review_check, child, role_gate, kill_owned
from ng_archive import validate_package, close_archive


def args_parser():
    p = argparse.ArgumentParser()
    p.add_argument('--out', required=True)
    p.add_argument('--review', required=True)
    p.add_argument('--review-sha', required=True)
    p.add_argument('--source-sha', required=True)
    p.add_argument('--source-archive', required=True)
    return p.parse_args()


def execute(writer, clock, source, review_path, review_raw, mf_sha):
    results, binding = {}, None
    for mode in ('producer', 'reader'):
        request = {'schema': 'ng.role-request.v1', 'task': TASK, 'mode': mode,
                   'source_manifest_sha256': mf_sha,
                   'root_review': {'path': str(review_path), 'pin': pin(review_raw)},
                   'producer': binding, 'authorization': 'root_preapproved_exact_mechanical_rule'}
        raw = encode(request)
        name = 'meta/' + mode + '.REQUEST.json'
        writer.put(name, raw)
        out = writer.root / mode
        life = child(writer, clock, mode, source, out, writer.root / name, raw)
        gate = role_gate(out, source, mode, life, mf_sha)
        writer.json('meta/' + mode + '.GATE.json', gate)
        results[mode] = {'gate': gate, 'pid': life['pid']}
        binding = {'path': str(out), 'index': gate['index'], 'receipt': gate['receipt'],
                   'lifecycle': {'path': str(writer.root / ('meta/' + mode + '.LIFECYCLE.json')),
                                 'pin': pin(encode(life))}}
    need(results['producer']['pid'] != results['reader']['pid'], 'TWO_FRESH_PIDS')
    return results


def main(*, admitted_cloud=None, started_ns=None):
    clock, writer, before, out = None, None, None, None
    errors, roles, manifest, passed = [], None, None, False
    source = Path(__file__).resolve().parent
    try:
        clock = Clock.__new__(Clock)
        Clock.__init__(clock, 480, 60, 540, started=started_ns, cpu=(500, 540))
        clock.kill = kill_owned
        args = args_parser()
        out, review_path, archive_path = Path(args.out), Path(args.review), Path(args.source_archive)
        need(out.is_absolute() and out == out.resolve(), 'CANONICAL_OUTPUT')
        separate(source, out)
        need(out != review_path and out not in review_path.parents
             and out != archive_path and out not in archive_path.parents, 'INPUTS_OUTSIDE_OUTPUT')
        review_raw, review_token = read(review_path, META)
        need(pin(review_raw)['sha256'] == args.review_sha, 'ROOT_REVIEW_PIN')
        review = review_check(review_raw, source, args.source_sha)
        need((admitted_cloud is None) == (review['route'] == 'root_local_process'), 'ROUTE_NOT_RELABELLED')
        archive_raw, archive_token = read(archive_path, 1 << 20)
        need(same(pin(archive_raw), review['source_archive']), 'SOURCE_ZIP_REVIEW')
        bodies = validate_package(archive_raw, args.source_sha)
        before = source_snapshot(source, args.source_sha)
        need(all(read(source / name, 1 << 20)[0] == body for name, body in bodies.items()), 'SOURCE_ZIP_DIRECTORY_EQUAL')
        if admitted_cloud is None:
            need(not out.exists(), 'NEW_LOCAL_OUTPUT')
            out.mkdir(mode=0o700)
            sync_dir(out.parent)
        else:
            need(out == Path.cwd() and str(out).startswith('/content/'), 'EXACT_CLOUD_WORK')
            need(not any((out / n).exists() for n in ('raw', 'STATE.json', 'ORIGINALS.manifest.json')),
                 'NEW_CLOUD_NAMESPACE')
        raw_root = out / 'raw'
        raw_root.mkdir(mode=0o700)
        sync_dir(out)
        writer = Writer(raw_root, 3 << 20, 1 << 20)
        writer.put('inputs/SOURCE.zip', archive_raw, cap=1 << 20)
        writer.put('inputs/ROOT_REVIEW.original.json', review_raw)
        for name, body in sorted(bodies.items()):
            writer.put('source/' + name, body, cap=1 << 20)
        writer.json('meta/SOURCE_BEFORE.json', before)
        writer.json('meta/OWNER_START.json', {'task': TASK, 'route': review['route'], 'account': review['account'],
                    'profile': review['profile'], 'source_manifest_sha256': args.source_sha,
                    'pid': os.getpid(), 'hostname': os.uname().nodename, 'python': sys.version,
                    'started_ns': clock.started, 'argv': list(sys.argv), 'cwd': str(Path.cwd()),
                    'actual_limits': {n: list(resource.getrlimit(k)) for n, k in
                        [('CPU', resource.RLIMIT_CPU), ('AS', resource.RLIMIT_AS), ('FSIZE', resource.RLIMIT_FSIZE)]},
                    'external_execution_evidence_required': True, 'cloud': admitted_cloud,
                    'root_actual_admission': None})
        roles = execute(writer, clock, source, review_path, review_raw, args.source_sha)
        need(read(review_path, META) == (review_raw, review_token)
             and read(archive_path, 1 << 20) == (archive_raw, archive_token), 'ORIGINAL_INPUTS_UNCHANGED')
        passed = True
    except BaseException as exc:
        if clock is None or not hasattr(clock, 'signals'):
            kill_owned()
            os._exit(124)
        clock.close()
        kill_owned()
        errors.append({'stage': 'work', 'type': type(exc).__name__, 'message': str(exc)[:4096],
                       'message_truncated': len(str(exc)) > 4096})
    finally:
        if clock is not None and hasattr(clock, 'signals'):
            clock.close()
        kill_owned()
        if writer is not None:
            try:
                after = source_snapshot(source, args.source_sha)
                writer.json('meta/SOURCE_AFTER.json', after, closing=True)
                need(same(before, after), 'OWNER_ALL_SOURCE_BEFORE_AFTER')
            except BaseException as exc:
                passed = False
                errors.append({'stage': 'source_after', 'type': type(exc).__name__, 'message': str(exc)[:4096]})
            try:
                writer.json('meta/OWNER_CLOSE.json', {'task': TASK, 'passed': passed, 'roles': roles,
                            'errors': errors, 'alarm': clock.alarm, 'started_ns': clock.started,
                            'ended_ns': time.monotonic_ns(), 'absolute_end_ns': clock.absolute_end,
                            'close_deadline_ns': clock.state[1], 'reservation_refunds': 0,
                            'root_actual_admission': None}, closing=True)
                writer.finish()
                manifest = close_archive(out)
                need(manifest['complete'] is True, 'ARCHIVE_PREFIX_ONLY')
            except BaseException as exc:
                passed = False
                errors.append({'stage': 'archive', 'type': type(exc).__name__, 'message': str(exc)[:4096]})
            try:
                state = {'schema': 'ng.finite-state.v1', 'task': TASK, 'passed': passed,
                         'route': review['route'], 'profile': review['profile'],
                         'source_manifest_sha256': args.source_sha,
                         'archive': None if manifest is None else pin(encode(manifest)),
                         'errors': errors, 'root_actual_admission': None, 'cloud_release_claimed': False,
                         'scope': 'four finite jump-risk bounds, six diagnostics and twenty independent saved rejections; no CTMC/model/train'}
                terminal = Writer(out, 0, META, names=1)
                raw = encode(state)
                terminal.put('STATE.json', raw, closing=True)
                terminal.finish()
                sys.stdout.buffer.write(raw)
                sys.stdout.buffer.flush()
            except BaseException as exc:
                passed = False
                print('OWNER_CLOSE_FAILURE:' + type(exc).__name__ + ':' + str(exc)[:4096], file=sys.stderr, flush=True)
        else:
            print(encode({'passed': False, 'errors': errors, 'no_output_admitted': True}).decode(),
                  file=sys.stderr, flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
