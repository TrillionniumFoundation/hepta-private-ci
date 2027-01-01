"""Verify frozen sources and resource limits before importing actual model code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback


def verify_sources(repo, path, expected):
    raw = Path(path).read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('exact bounded source freeze required')
    record = json.loads(raw)
    if record['schema'] != 'hepta.joint-real-forward-source-freeze.v1':
        raise ValueError('joint real source freeze profile')
    for relative, row in record['files'].items():
        target = repo/relative
        if Path(relative).is_absolute() or '..' in Path(relative).parts or target.is_symlink():
            raise ValueError('frozen source path')
        data = target.read_bytes()
        if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('source identity changed: '+relative)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('full', 'crash', 'resume'), default='full')
    for name in ('repo', 'private-inputs', 'manifest-sha256', 'output', 'source-freeze',
                 'freeze-sha256', 'core-sha256', 'native'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--request')
    parser.add_argument('--request-sha256')
    args = parser.parse_args()
    began = time.monotonic()
    os.umask(0o077)
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    affinity = sorted(os.sched_getaffinity(0))
    if len(affinity) < 2:
        raise ValueError('declared two-CPU profile unavailable')
    os.sched_setaffinity(0, set(affinity[:2]))
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
    output = Path(args.output).absolute()
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    try:
        repo = Path(args.repo).resolve()
        if repo != Path(__file__).resolve().parents[4]:
            raise ValueError('explicit repository root differs from scientific entry')
        before = verify_sources(repo, args.source_freeze, args.freeze_sha256)
        core = Path(__file__).with_name('CANDIDATE_CORE_V1.json').read_bytes()
        if hashlib.sha256(core).hexdigest() != args.core_sha256:
            raise ValueError('immutable controller source binding')
        source = repo/'research/ndu_portfolio_continuation_20261229/natural_inputs'
        for path in (repo, source, source/'forward_process_interface_v1', source/'completion_ndu_control_v1'):
            sys.path.insert(0, str(path))
        import torch
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        args.rng_before = torch.get_rng_state().clone()
        from model_store import ModelStore
        from contract import INPUT_MANIFEST_SHA256
        from joint_real_forward_v1.qualification_common import FailureContext, write_json
        args.failure_context = FailureContext(args.mode)
        if args.manifest_sha256 != INPUT_MANIFEST_SHA256:
            raise ValueError('original private input manifest required')
        store = ModelStore(repo, args.private_inputs, args.manifest_sha256)
        if args.mode == 'full':
            from joint_real_forward_v1.qualify_full import run
            report = run(args, store, output)
        else:
            from joint_real_forward_v1.child_actions import crash, resume
            report = (crash if args.mode == 'crash' else resume)(args, store, output)
        report['checks'].update(source_identity_unchanged=verify_sources(repo, args.source_freeze, args.freeze_sha256) == before,
            global_cpu_rng_unchanged=torch.equal(args.rng_before, torch.get_rng_state()),
            within_scientific_deadline=time.monotonic()-began < 180)
        report['passed'] = report['passed'] and all(report['checks'].values())
        report['environment'] = dict(python=sys.version, torch=torch.__version__,
            cpu_affinity=sorted(os.sched_getaffinity(0)), threads=torch.get_num_threads(),
            interop_threads=torch.get_num_interop_threads(),
            per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall_seconds=time.monotonic()-began, scientific_deadline_seconds=180)
        write_json(output/'QUALIFICATION.json', report)
        print(json.dumps(dict(passed=report['passed'], mode=args.mode, checks=report['checks'])), flush=True)
        return 0 if report['passed'] else 1
    except BaseException as error:
        record = dict(schema='hepta.joint-real-failure.v1', mode=args.mode,
            error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
            elapsed_seconds=time.monotonic()-began)
        context = getattr(args, 'failure_context', None)
        if context is None:
            record['failure_context_unavailable'] = 'source/import stage before context installation'
        else:
            try:
                record['failure_context'] = context.capture()
            except BaseException as capture_error:
                record['failure_context_error'] = dict(error_type=type(capture_error).__name__,
                                                       error=str(capture_error)[:512])
        try:
            with (output/'FAILED.json').open('x') as handle:
                json.dump(record, handle, sort_keys=True, separators=(',', ':'), allow_nan=False)
                handle.write('\n')
        except BaseException as record_error:
            try:
                print(json.dumps(dict(failure_record_error=type(record_error).__name__,
                    original_error_type=record['error_type'], original_error=record['error']),
                    allow_nan=False), file=sys.stderr, flush=True)
            except BaseException:
                pass
        raise


if __name__ == '__main__':
    raise SystemExit(main())
