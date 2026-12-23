"""Prospective standard-library solver qualification; never reads real outcomes."""
import argparse
import json
from pathlib import Path
import sys
import time
import traceback

from qualify_solver_cases import qualify
from solver_sources import POSTERIOR, ROOT, load, load_math, postcheck, read, source_words
from solver_types import canonical, digest, need, sha


def observe(path):
    names = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    before = path.lstat()
    raw = read(path)
    after = path.lstat()
    stamp = lambda value: tuple(getattr(value, name) for name in names)
    need(stamp(before) == stamp(after), 'Original source identity stable through the whole observation')
    return raw, dict(bytes=len(raw), sha256=sha(raw), stat=stamp(before))


def own_sources(expected):
    need(digest(expected), 'External candidate manifest SHA is required')
    raw = read(ROOT/'SOURCE_MANIFEST.json')
    need(sha(raw) == expected, 'Exact newly frozen solver source manifest')
    manifest = json.loads(raw)
    need(manifest['schema'] == 'fixed-generator-public-floor-count-source-v1'
         and type(manifest['files']) is dict and 8 <= len(manifest['files']) <= 16,
         'Bounded exact solver source closure')
    paths = {'solver/SOURCE_MANIFEST.json': ROOT/'SOURCE_MANIFEST.json'}
    for name, item in manifest['files'].items():
        need(type(name) is str and '/' not in name and name not in ('.', '..'),
             'Complete frozen candidate basename')
        raw = read(ROOT/name)
        need(item == dict(bytes=len(raw), sha256=sha(raw)), 'Every own frozen source/protocol word')
        paths['solver/'+name] = ROOT/name
    return paths


class Runner:
    def __init__(self, output):
        self.output = output
        self.rows = []
        self.negative_count = 0

    def save(self, name, value):
        self.output.json(name, value)

    def check(self, name, function):
        value = function()
        self.save('checks/%02d_%s.json' % (len(self.rows)+1, name), value)
        self.rows.append(dict(case=name, passed=True))
        return value

    def reject(self, name, function):
        try:
            function()
        except (ValueError, TypeError) as error:
            raw = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
                max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format()).encode()
            self.negative_count += 1
            path = 'expected_rejections/%02d_%s.txt' % (self.negative_count, name)
            self.output.write(path, raw)
            return dict(rejected=True, type=type(error).__name__, original_trace=path, sha256=sha(raw))
        raise AssertionError('Expected typed rejection did not occur: '+name)


def run(args):
    started = time.monotonic_ns()
    words = source_words()
    io = load('_portfolio_qualification_io', POSTERIOR/'qualification_io.py',
              words['posterior/qualification_io.py'])
    destination = Path(args.output).absolute()
    need(destination.resolve() == destination and not destination.is_relative_to(ROOT.parent)
         and not destination.exists(), 'New private qualification output outside all research sources')

    class BoundedOutput(io.Output):
        def write(self, name, raw):
            need(type(raw) is bytes and len(raw) <= 16*1024**2
                 and len(self.intentions) < 512
                 and sum(row['bytes'] for row in self.intentions.values())+len(raw) <= 64*1024**2,
                 'Prospective synthetic output byte/file cap; preserve partial originals on failure')
            return super().write(name, raw)

        def json(self, name, value):
            return self.write(name, canonical(value))

    output = BoundedOutput(destination)
    runner = Runner(output)
    modules = fixture = None
    before, paths = {}, {}
    failure = None
    try:
        paths.update(own_sources(args.source_manifest_sha256))
        modules = load_math()
        for name in words:
            paths[name] = POSTERIOR/name.split('/', 1)[1] if name.startswith('posterior/') else \
                          ROOT.parent/'ndu_natural_phase_20261223'/'audit_v1'/'audit_interval.py'
        source = modules['posterior_sources']
        for name, _size, _digest in source.CORE_IDENTITIES:
            paths['core/'+name] = source.CORE_ROOT/name
        fixture = load('posterior_fixture', POSTERIOR/'posterior_fixture.py',
                       words['posterior/posterior_fixture.py'])
        for name, _size, _digest in fixture.HELPER_IDENTITIES:
            paths['fixture_reader/'+name] = fixture.READER/name
        paths['fixture_reader/NATURAL_AUDIT_SOURCE_MANIFEST.json'] = \
            fixture.READER/'NATURAL_AUDIT_SOURCE_MANIFEST.json'
        for name, path in sorted(paths.items()):
            raw, before[name] = observe(path)
            output.write('source/'+name, raw)
        output.json('SOURCE_IDENTITIES_BEFORE.json', before)
        output.json('REQUEST.json', dict(source_manifest_sha256=args.source_manifest_sha256,
            real_bank_or_posterior_or_outcomes_read=False, ML_imported=False,
            new_quality_experiment=False, first_execution_must_not_be_relabelled_or_automatically_retried=True))
        fixture = qualify(runner, modules)
        need(len(runner.rows) == 18 and all(row['passed'] for row in runner.rows),
             'All eighteen prospective functional cases complete')
    except BaseException as error:
        failure = dict(type=type(error).__name__, message=str(error))
        try:
            output.failure(error)
        except BaseException:
            traceback.print_exc()
    finally:
        try:
            if modules is not None:
                postcheck(modules)
            if fixture is not None:
                fixture.helper_postcheck()
            after = {}
            for name in before:
                _raw, after[name] = observe(paths[name])
            need(after == before, 'Every admitted source original remains byte/stat identical')
            output.json('SOURCE_IDENTITIES_AFTER.json', after)
        except BaseException as error:
            failure = dict(type=type(error).__name__, message=str(error), stage='source-postcheck')
            try:
                output.failure(error, 'SOURCE_POSTCHECK_FAILURE.txt')
            except BaseException:
                traceback.print_exc()
    result = dict(schema='fixed-generator-public-floor-count-synthetic-qualification-v1',
        tests_passed=failure is None and len(runner.rows) == 18, source_manifest_sha256=args.source_manifest_sha256,
        completed_cases=len(runner.rows), prospective_cases=18, cases=tuple(runner.rows),
        expected_rejections=runner.negative_count, failure=failure, wall_nanoseconds=time.monotonic_ns()-started,
        scope=dict(only_synthetic_model_laws=True, actual_natural_data_read=False, ML_imported=False,
            original_archive_checkpoint_runtime_full_audit_attestations_in_fixture='explicitly mocked',
            original_neural_or_general_NDU_qualification=False, LP_optimizer_or_integer_search_implemented=False,
            physical_posterior_kernel_never_rounded=True, new_NN_quality_gain_claimed=False,
            real_59df_outer_artifact_admission_not_exercised=True))
    try:
        terminal = output.finish(result)
    except BaseException as error:
        try:
            output.finalization_failure(error)
        except BaseException:
            traceback.print_exc()
        return 1
    print(json.dumps({key: terminal[key] for key in ('schema', 'passed', 'completed_cases', 'source_manifest_sha256')},
                     sort_keys=True))
    return 0 if terminal['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    return run(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
