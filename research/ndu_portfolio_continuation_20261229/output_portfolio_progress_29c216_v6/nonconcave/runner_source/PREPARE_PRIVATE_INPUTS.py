"""Create-only metadata preparation; prints formal CLI argv, never invokes it."""
import argparse
import os
from pathlib import Path
import sys
from ng_io import Clock, Writer, TASK, META, need, read, pin, encode, same, separate, source_snapshot, sync_dir
from ng_owner import review_check
from ng_archive import validate_package


def main():
    clock, writer = None, None
    passed, error = False, None
    try:
        clock = Clock.__new__(Clock)
        Clock.__init__(clock, 20, 10, 30, cpu=(25, 28))
        p = argparse.ArgumentParser()
        for key in ('out', 'review', 'review-sha', 'source-archive', 'source-sha'):
            p.add_argument('--' + key, required=True)
        a = p.parse_args()
        source, out = Path(__file__).resolve().parent, Path(a.out)
        need(out.is_absolute() and out == out.resolve() and not out.exists(), 'NEW_PRIVATE_INPUT_DIRECTORY')
        separate(out, source)
        need(out not in Path(a.review).parents and out not in Path(a.source_archive).parents, 'PREPARATION_INPUTS_OUTSIDE_OUT')
        review_raw, review_token = read(Path(a.review), META)
        need(pin(review_raw)['sha256'] == a.review_sha, 'EXACT_REVIEW_SHA')
        plan = review_check(review_raw, source, a.source_sha)
        need(plan['route'] == 'colab_private_cpu600', 'EXPLICIT_CLOUD_PREPARATION')
        archive, archive_token = read(Path(a.source_archive), 1 << 20)
        need(same(pin(archive), plan['source_archive']), 'EXACT_SOURCE_ZIP')
        validate_package(archive, a.source_sha)
        before = source_snapshot(source, a.source_sha)
        out.mkdir(mode=0o700)
        sync_dir(out.parent)
        writer = Writer(out, 3 << 20, 1 << 20, names=8)
        writer.put('SOURCE.zip', archive, cap=1 << 20)
        writer.put('ROOT_REVIEW.json', review_raw)
        files = [{'name': n, 'path': str(out / n), **pin(b)} for n, b in
                 [('SOURCE.zip', archive), ('ROOT_REVIEW.json', review_raw)]]
        declaration = {'schema': 'hepta-private-input-manifest-v1', 'owning_task': TASK, 'is_private': True,
                       'license_name': 'PrivateResearch', 'total_bytes': len(archive)+len(review_raw), 'files': files}
        writer.json('PRIVATE_INPUT_MANIFEST.json', declaration)
        argv = ['/home/qian-qi/.local/bin/hepta-compute', 'plan', '--request-id', TASK,
                '--source', str(source / 'COLAB_ENTRY.py'), '--provider', 'colab', '--account', plan['account'],
                '--accelerator', 'cpu', '--timeout', '600', '--colab-resource-profile',
                'private-ml-cpu600-as16g-art96m-v1', '--colab-private-inputs-cpu600-v1',
                '--private-input-manifest', str(out / 'PRIVATE_INPUT_MANIFEST.json')]
        artifacts = ['ORIGINALS.part%02d' % i for i in range(14)] + ['ORIGINALS.manifest.json', 'STATE.json']
        for name in artifacts:
            argv += ['--artifact', name]
        writer.json('PLAN_ARGV.json', {'argv': argv, 'dispatched': False, 'actual': None})
        need(read(Path(a.review), META) == (review_raw, review_token)
             and read(Path(a.source_archive), 1 << 20) == (archive, archive_token)
             and source_snapshot(source, a.source_sha) == before, 'ALL_PREPARATION_INPUTS_UNCHANGED')
        passed = True
    except BaseException as exc:
        if clock is None or not hasattr(clock, 'signals'):
            os._exit(124)
        clock.close()
        error = {'type': type(exc).__name__, 'message': str(exc)[:4096]}
    finally:
        if clock is not None and hasattr(clock, 'signals'):
            clock.close()
        if writer is not None:
            writer.json('PREPARE_RESULT.json', {'passed': passed, 'task': TASK, 'error': error,
                        'cloud_calls': 0, 'mathematical_calls': 0, 'actual': None}, closing=True)
            writer.finish()
    print(encode({'passed': passed, 'error': error, 'cloud_calls': 0}).decode(), end='', flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
