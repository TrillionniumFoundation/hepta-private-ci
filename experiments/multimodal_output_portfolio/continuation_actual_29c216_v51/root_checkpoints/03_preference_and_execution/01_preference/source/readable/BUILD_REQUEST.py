"""Create-only root metadata serializer. Does not construct cuts or evaluate."""
import argparse
from pathlib import Path
import os
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'source'))
import pc_contract as C
import pc_io as io
from pc_admission import admit

def main():
    deadline = time.monotonic() + 60
    def stop(*_):
        os._exit(124)
    def guard():
        if time.monotonic() >= deadline:
            stop()
    signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, 60)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (45, 55))
    p = argparse.ArgumentParser()
    for k in ('source-sha', 'review', 'review-sha', 'output'):
        p.add_argument('--' + k, required=True)
    a = p.parse_args()
    io.need(str(ROOT) == C.SOURCE and a.output == C.ROOT + '/metadata_once_v1', 'Fixed source and fresh metadata namespace')
    before = io.source(ROOT, a.source_sha, guard)
    review_path = Path(a.review); raw = io.read(review_path, 65536, guard)
    io.need(io.pin(raw)['sha256'] == io.sha(a.review_sha), 'Genuine root-written review original')
    binding = {'schema': C.PROFILE + '.binding', 'key': C.KEY + '-first',
        'source_manifest_sha256': a.source_sha, 'root': C.ROOT, 'output': C.OUTPUT,
        'root_review': io.pin(raw), 'baseline': C.BASELINE, 'trial': C.TRIAL,
        'cut_order': list(C.CUTS), 'new_evaluator_calls': 2, 'old_corner_calls': 0}
    binding_raw = io.encode(binding)
    refs = admit(a.source_sha, binding_raw, raw)
    ref_pins = []
    for r in refs:
        observed, _, _ = io.scan(Path(r['path']), 1 << 20, guard)
        io.need(observed == {k: r[k] for k in ('bytes', 'sha256')}, 'Root review evidence is a full current original')
        ref_pins.append(dict(role=r['role'], **observed))
    out = Path(a.output)
    io.need(not out.exists() and out.parent.resolve(strict=True) == out.parent, 'Create-only canonical metadata output')
    out.mkdir(mode=0o700); io.sync(out.parent, guard)
    bp = io.write(out / 'BINDING.original.json', binding_raw, 65536, guard)
    rp = io.write(out / 'ROOT_REVIEW.original.json', raw, 65536, guard)
    req = C.normal(a.source_sha, str(out / 'BINDING.original.json'), bp['sha256'],
                   str(out / 'ROOT_REVIEW.original.json'), rp['sha256'])
    np = io.write(out / 'NORMAL_REQUEST.json', io.encode(req), 65536, guard)
    io.need(io.source(ROOT, a.source_sha, guard) == before and io.read(review_path, 65536, guard) == raw,
            'Source and actual review unchanged throughout metadata preparation')
    result = {'schema': C.PROFILE + '.metadata-prepared', 'source_manifest_sha256': a.source_sha,
        'binding': bp, 'review': rp, 'normal_request': np, 'origin_originals': ref_pins,
        'new_evaluator_calls': 0, 'new_input_construction_calls': 0,
        'new_strict_results': None, 'new_normal_result': None, 'caller_authority_generated': False}
    io.write(out / 'RESULT.json', io.encode(result), 65536, guard)
    guard(); sys.stdout.buffer.write(io.encode(result)); sys.stdout.buffer.flush()
    guard(); os._exit(0)

if __name__ == '__main__':
    main()
