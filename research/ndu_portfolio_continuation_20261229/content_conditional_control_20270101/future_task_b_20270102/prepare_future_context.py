"""Train-only observed-frame preparation with no model or future reader."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

PINS = {
    'POLICY_MANIFEST.json': (46960, '6b8d30c02d3b8ad80f307cb9ca59364d4b2a7903cf06f3dead9a08120eee0a5c'),
    'PAST.train.u8': (258048, '503264f98d33a0ee8237f141af82588e7daccd1496e16798ac7c8be5eea541d6'),
}
INVENTORY_PIN = (41010, '0015301f3ed338a837a800daab61f8120449d0304c143166c3e7149fb3576d4c')
CANDIDATE = {
    '__init__.py': 'f4f11a04937ed011b2daa70ad0086a9ae948475c84dd950815900369e72876cb',
    'future_contract.py': 'f8c229314afae21e8f65219f1bd2e117c0183b735ebfaccd6fa22ccf1729d94a',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, pin=None):
    if path.is_symlink() or not path.is_file():
        raise ValueError('regular frozen source or input')
    a = path.stat()
    raw = path.read_bytes()
    b = path.stat()
    if (a.st_ino, a.st_size, a.st_mtime_ns) != (b.st_ino, b.st_size, b.st_mtime_ns):
        raise ValueError('changed during read')
    observed = (len(raw), sha(raw))
    if pin is not None and observed != tuple(pin):
        raise ValueError('fixed identity mismatch')
    return raw, observed


def main():
    parser = argparse.ArgumentParser()
    for name in ('original_root', 'candidate_root', 'policy_root', 'inventory', 'output'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    root, candidate, policy = [Path(x).resolve() for x in
                               (args.original_root, args.candidate_root, args.policy_root)]
    output = Path(args.output).resolve()
    output.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS, (256*1024*1024, 256*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024*1024, 1024*1024))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.alarm(20)
    started = time.perf_counter()
    inventory_raw, _ = read(Path(args.inventory), INVENTORY_PIN)
    inventory = json.loads(inventory_raw)
    before = {str((root/r['path']).resolve()): (r['bytes'], r['sha256']) for r in inventory['files']}
    if len(before) != 165:
        raise ValueError('complete original source inventory')
    for path, pin in before.items():
        read(Path(path), pin)
    for name, expected in CANDIDATE.items():
        path = candidate/'shared_future_portfolio_v1'/name
        _, pin = read(path)
        if pin[1] != expected:
            raise ValueError('frozen pure view implementation')
        before[str(path)] = pin
    before[str(Path(__file__).resolve())] = read(Path(__file__).resolve())[1]
    inputs = {name: read(policy/name, pin)[0] for name, pin in PINS.items()}
    sys.path[:0] = [str(candidate), str(root/'research/ndu_portfolio_continuation_20261229/natural_inputs')]
    from shared_future_portfolio_v1.future_contract import past_last_tensor_digest, image_from_frame
    from shared_capture_conditional_selector_v1.return_contract import features_from_past
    from shared_capture_conditional_data_v1.bank_contract import requests
    manifest = json.loads(inputs['POLICY_MANIFEST.json'])
    expected = [r for r in requests() if r['split'] == 'train']
    rows = [r for r in manifest['requests'] if r['split'] == 'train']
    if len(rows) != 21 or [{k: r[k] for k in e} for r, e in zip(rows, expected)] != expected:
        raise ValueError('original 21 training captures in unchanged window0 order')
    records = []
    for row in rows:
        start = row['capture_index']*12288
        past = inputs['PAST.train.u8'][start:start+12288]
        if (len(past) != 12288 or sha(past) != row['past_sha256'] or
                [sha(past[t*3072:(t+1)*3072]) for t in range(4)] != row['past_frame_sha256'] or
                features_from_past(past) != row['features'] or
                sha(image_from_frame(past[9216:])) != row['image_sha256']):
            raise ValueError('same-capture past, ordered frames, feature or observed image mismatch')
        records.append(dict(request_id=row['request_id'], capture_id=row['capture_id'],
            past_sha256=row['past_sha256'], observed_frame=3,
            last_frame_tensor_digest=past_last_tensor_digest(past)))
    imported = {}
    for module in list(sys.modules.values()):
        location = getattr(module, '__file__', None)
        if not location:
            continue
        path = Path(location).resolve()
        if path.is_relative_to(root) or path.is_relative_to(candidate):
            if str(path) not in before:
                raise ValueError('unfrozen imported scientific source')
            imported[str(path)] = before[str(path)]
    if 'torch' in sys.modules or 'numpy' in sys.modules:
        raise ValueError('byte preparation cannot import model runtimes')
    for path, pin in before.items():
        read(Path(path), pin)
    for name, pin in PINS.items():
        if read(policy/name, pin)[0] != inputs[name]:
            raise ValueError('past input changed')
    read(Path(args.inventory), INVENTORY_PIN)
    result = dict(schema='hepta.future-training-past-context.v1', records=records,
        validated_captures=21, same_source_before_after=True, imported_sources=imported,
        complete_source_count=len(before), original_input_reads=4,
        original_input_read_bytes=2*sum(v[0] for v in PINS.values()),
        last_frame_digest_calls=21, model_constructions=0, neural_calls=0, owner_calls=0,
        future_bytes_read=0, loss_evaluations=0, inverse_solves=0,
        preparation_seconds=time.perf_counter()-started,
        source_sha256=before[str(Path(__file__).resolve())][1],
        inventory_identity=dict(bytes=INVENTORY_PIN[0], sha256=INVENTORY_PIN[1]),
        original_input_identities=PINS, not_a_free_owner_action=True,
        tensor_adapter_runtime_verification_pending=True)
    with (output/'CONTEXT.json').open('x') as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2)+'\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('records', 'imported_sources')}))


if __name__ == '__main__':
    main()
