"""Bounded entrypoint; verify every frozen source before importing model code."""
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
        raise ValueError('exact scientific source freeze required')
    manifest = json.loads(raw)
    if manifest['schema'] != 'hepta.durable-real-forward-source-freeze.v1':
        raise ValueError('source freeze schema')
    for relative, row in manifest['files'].items():
        target = repo/relative
        if Path(relative).is_absolute() or '..' in Path(relative).parts or target.is_symlink():
            raise ValueError('frozen source path')
        data = target.read_bytes()
        if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('frozen source changed: '+relative)
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('full','crash','resume'), default='full')
    for name in ('repo','private-inputs','manifest-sha256','output','source-freeze','freeze-sha256'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--request')
    parser.add_argument('--request-sha256')
    args = parser.parse_args()
    began = time.monotonic()
    os.umask(0o077)
    affinity = sorted(os.sched_getaffinity(0))
    if len(affinity) < 2:
        raise ValueError('frozen two CPU profile unavailable')
    os.sched_setaffinity(0, set(affinity[:2]))
    resource.setrlimit(resource.RLIMIT_AS, (2147483648,2147483648))
    output = Path(args.output).absolute()
    output.mkdir(parents=True, mode=0o700)
    try:
        repo = Path(args.repo).resolve()
        if repo != Path(__file__).resolve().parents[4]:
            raise ValueError('candidate source root must match the explicit repo')
        before = verify_sources(repo,args.source_freeze,args.freeze_sha256)
        source = repo/'research/ndu_portfolio_continuation_20261229/natural_inputs'
        for path in (repo,source,source/'forward_process_interface_v1'):
            sys.path.insert(0,str(path))
        import torch
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        args.rng_before = torch.get_rng_state().clone()
        from model_store import ModelStore
        from durable_real_forward_v1.qualification_common import MANIFEST_SHA256, write_json
        if args.manifest_sha256 != MANIFEST_SHA256:
            raise ValueError('original real input manifest required')
        store = ModelStore(repo,args.private_inputs,args.manifest_sha256)
        if args.mode == 'full':
            from durable_real_forward_v1.qualify_full import run
            report = run(args,store,output)
        else:
            from durable_real_forward_v1.child_actions import crash, resume
            report = (crash if args.mode == 'crash' else resume)(args,store,output)
        source_unchanged = verify_sources(repo,args.source_freeze,args.freeze_sha256) == before
        rng_unchanged = torch.equal(args.rng_before,torch.get_rng_state())
        within_deadline = time.monotonic()-began < 120
        report['checks'].update(source_identity_unchanged=source_unchanged,
            global_cpu_rng_unchanged=rng_unchanged,within_scientific_deadline=within_deadline)
        report['passed'] = report['passed'] and all(report['checks'].values())
        report['environment'] = dict(python=sys.version,torch=torch.__version__,
            cpu_affinity=sorted(os.sched_getaffinity(0)),threads=torch.get_num_threads(),
            interop_threads=torch.get_num_interop_threads(),
            per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall_seconds=time.monotonic()-began,scientific_deadline_seconds=120)
        write_json(output/'QUALIFICATION.json',report)
        print(json.dumps(dict(passed=report['passed'],mode=args.mode,checks=report['checks'])),flush=True)
        return 0 if report['passed'] else 1
    except BaseException as exc:
        record=dict(schema='hepta.durable-real-forward-failure.v1',mode=args.mode,
            error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc(),
            elapsed_seconds=time.monotonic()-began)
        with (output/'FAILED.json').open('x') as handle:
            json.dump(record,handle,sort_keys=True,indent=2)
            handle.write('\n')
        raise


if __name__ == '__main__':
    raise SystemExit(main())
