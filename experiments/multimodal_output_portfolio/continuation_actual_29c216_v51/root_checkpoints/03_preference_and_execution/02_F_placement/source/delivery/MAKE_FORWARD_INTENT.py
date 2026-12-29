"""Root-only fresh-F metadata; no model or service invocation."""
import os
import time
START = time.monotonic()
import argparse
import hashlib
import json
from pathlib import Path
import resource
import signal
import sys
import traceback

ROOT = Path('/data/HeptaRuntimeTasks/ndu-live-encoder-forward-29c21622-placement-v2')
SOURCE = ROOT / 'source'
SOURCE_SHA = 'ee4d9633a5504408e843b47915bc0b73a009027d7decd21b66a068ca851923c5'
PACKETS = {
    '02': 'd5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
    '03': '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406',
}


def main():
    os.umask(0o077); sys.dont_write_bytecode = True
    # Cover even source-bootstrap I/O; the inherited Budget below uses the
    # same START and cannot extend this 90-second absolute metadata envelope.
    signal.signal(signal.SIGALRM, lambda *unused: os._exit(124))
    signal.setitimer(signal.ITIMER_REAL, max(.000001, START + 90 - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (80, 85))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    # Metadata controls only, admitted before import from the exact new source.
    with (SOURCE / 'SOURCE_MANIFEST.json').open('rb') as handle:
        mf_raw = handle.read((2 << 20) + 1)
    if len(mf_raw) > 2 << 20:
        raise ValueError('Bounded complete source manifest')
    if hashlib.sha256(mf_raw).hexdigest() != SOURCE_SHA:
        raise ValueError('Externally pinned complete fresh-forward source')
    manifest = json.loads(mf_raw)
    for name in ('desktop_io', 'desktop_placement', 'desktop_contract'):
        p = SOURCE / 'controls' / (name + '.py')
        with p.open('rb') as handle:
            raw = handle.read((1 << 20) + 1)
        if (p.is_symlink() or p.resolve() != p or
                {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} !=
                manifest['files']['controls/' + name + '.py']):
            raise ValueError('Exact metadata-only source before import')
    sys.path.insert(0, str(SOURCE / 'controls'))
    import desktop_io as io
    import desktop_contract as dc
    budget = io.Budget(60, 30, start=START)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (80, 85))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    output = None; claimed = False; passed = False; result = {'passed': False}
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument('--unit', choices=('02', '03'), required=True)
        parser.add_argument('--authorize-forward', action='store_true', required=True)
        parser.add_argument('--placement', required=True)
        parser.add_argument('--placement-sha256', required=True)
        args = parser.parse_args()
        io.need(args.authorize_forward and Path.cwd() == ROOT and dc.SOURCE == SOURCE,
                'Explicit root fresh-F intent and actual distinct cwd')
        before = io.source(SOURCE, SOURCE_SHA, budget.work_check)
        placement_raw=io.read(args.placement,65536,check=budget.work_check)
        io.need(io.pin(placement_raw)['sha256']==args.placement_sha256,'Exact root placement selection')
        placement=io.parse(placement_raw);dc.placement_shape(placement)
        observation_raw=io.external(placement['observation'],1 << 20,budget.work_check)
        observation=io.parse(observation_raw)
        io.need(observation['schema']=='ndu.encoder.cpu-placement-observation.v2'
                and observation['source_manifest_sha256']==SOURCE_SHA and observation['passed'] is True
                and placement['cpu_id'] in observation['allowed_affinity'],
                'Genuine finite source-bound CPU sampling-window original')
        prep, prep_raw = dc.fixed_preparation_origin(budget.work_check)
        observed = io.parse(io.read(SOURCE / 'OBSERVED_INPUT_PINS.json', 65536,
                                   check=budget.work_check))['units'][args.unit]
        intent = {'schema': 'ndu.desktop-projection.unit-intent.v1',
            'execution_authorized': True, 'stage': 'forward', 'unit_id': args.unit,
            'column': None, 'preparation': prep, 'forward_actual': None, 'placement':placement,
            'input': {'model_root': str(dc.MODEL), 'packet_identity': PACKETS[args.unit],
                      'observed': observed}}
        output = ROOT / ('metadata_forward_' + args.unit + '_v2')
        io.mkdir(output)
        claimed = True
        io.write(output/'PLACEMENT_SELECTION.original.json',placement_raw,65536,budget.work_check)
        io.write(output/'PLACEMENT_OBSERVATION.original.json',observation_raw,1 << 20,budget.work_check)
        source = io.write(output / 'FORWARD_INTENT.json', io.canonical(intent), 1 << 20, budget.work_check)
        request = {'host': 'desktop', 'executable': '/usr/bin/python3', 'cwd': str(ROOT),
            'args': ['-I', '-B', '-u', str(SOURCE / 'CONTROL.py'), '--action', 'unit',
                '--source-sha256', SOURCE_SHA, '--input', source['path'],
                '--input-sha256', source['sha256'], '--output', str(ROOT / ('control_forward' + args.unit + '_first'))],
            'idempotency_key': 'ndu-live-encoder-forward-29c21622-placement-v2-control-' + args.unit + '-first',
            'timeout_seconds': 120, 'memory_max_bytes': 1 << 30, 'cpu_quota_percent': 100, 'nice': 15}
        control = io.write(output / 'CONTROL.NORMAL_REQUEST.json', io.canonical(request), 1 << 20, budget.work_check)
        io.write(output / 'PREPARATION_BINDING.original.json', prep_raw, 1 << 20, budget.work_check)
        io.need(io.source(SOURCE, SOURCE_SHA, budget.work_check) == before, 'Complete source before/after')
        result = {'passed': True, 'source_manifest': before['manifest'], 'forward_intent': source,
            'control_request': control, 'new_model_calls': 0, 'service_calls': 0,
            'preparation_pass_inferred_here': False, 'forward_pass_inferred_here': False,
            'root_still_must_execute_control_then_actual_forward': True}
        passed = True
    except BaseException as exc:
        budget.close(); passed = False
        result.update(passed=False, error={'type': type(exc).__name__, 'message': str(exc),
                                           'traceback': traceback.format_exc()})
    budget.close(); passed = bool(passed and result.get('passed') and not result.get('error') and not budget.expired)
    result['passed'] = passed
    if claimed:
        io.write(output / 'RESULT.json', io.canonical(result), 2 << 20, budget.check)
    budget.check(); print(io.canonical(result).decode(), flush=True); budget.check()
    os._exit(0 if passed else 1)


if __name__ == '__main__':
    main()
