"""Compare exact numerical outputs. Rebuilding can change binaries, never the transcript."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, unpack_from, pack
import argparse
import ctypes as C
import json
import subprocess
import sys

from ordered import ERRORS, Rejected, evaluate
from panel import H, Q, cases, encode, products, wire

ROOT = Path(__file__).resolve().parent
PINS = {
    'recur.py': '4237a6209c136ef02327bbeb8d425a261255b388233746d15464177d130fddf4',
    'recbuild.py': '0a6e9a72e20aa945f7b7c68c9c374437886e7001e5ea86b5235752d87f22f21d',
    'recemit.py': '8aaf843a7697d46478415ebda6461b7ec8538c757b176304f5f5fdcfd6c4ee8c',
    'recur.hia': '93818835b09d171f35b23e4875b03e2b663397d8734688fb6d31a99ffce65ec7',
    'sources.json': 'b64ec02f52d561aabbcebe99032ae811546dc03124211b8ef23fad51e4b1e06f'
}
PROGRAM = 'e5837becb58aeeb74b13d61d32580981a98f12f2197d12df4d6cfcfc4f750be4'


def sha(data):
    return sha256(data).hexdigest()


def check(ok, name):
    if not ok:
        raise ValueError(name)


def digest(obj):
    return sha(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode())


def load(root, lib, binary):
    for p, pin in PINS.items():
        check(sha((root / p).read_bytes()) == pin, p)
    sys.path.insert(0, str(root.resolve()))
    import recur
    e = recur.Engine(lib or root, expected_binary=binary)
    check(e.receipt['program'] == PROGRAM, 'unexpected program')
    return e, recur


def direct(e, recur, p):
    data = encode(p)
    check(data == recur._encode(p), 'numeric encoding')
    n = len(p[0])
    size = 16 + 24 + 17*n
    buf = C.create_string_buffer(size)
    code = e._call(data, len(data), 0, buf, size)
    if code:
        check(code in (1, 2, 3), ('unexpected HIA refusal', code))
        return code, None
    check(unpack_from('<IIQ', buf.raw) == (1, 0, 0), 'batch header')
    return 0, recur._read(buf.raw, 16, p)


def scalars(e, pairs, expected):
    results = bytearray()
    for start in range(0, len(pairs), 65536):
        part = pairs[start:start+65536]
        src = b''.join(pack('<qq', *v) for v in part)
        dst = C.create_string_buffer(9*len(part))
        check(not e._product(src, len(src), dst, len(dst)), 'native product frame')
        results += dst.raw
    check(results == expected, 'product bytes')
    unpacked = [v if s == 0 else None for v, s in iter_unpack('<qB', expected)]
    check(e.products(pairs) == unpacked, 'public wrapper')
    return dict(n=len(pairs), overflow=unpacked.count(None), ties=sum(abs(x*y) % Q == H
                for x, y in pairs), transcript=sha(expected))


def paths(e, recur, records, output):
    idx = 0
    counts, cross, bygroup = Counter(), Counter(), {}
    valid = []
    covered = set()
    extremes = []
    for index, (group, path, ctx, ids) in enumerate(records):
        counts[group] += 1
        status = output[idx]
        idx += 1
        bare, value = direct(e, recur, path)
        try:
            result = evaluate(e, path, ctx, ids)
            ordered = 0
            check(value == result, 'ordered readback')
        except Rejected as err:
            ordered = err.code
        check(ordered == status, ('host vs Rust', group, index, ordered, status))
        entry = ERRORS[status] + ' / ' + ERRORS[bare]
        cross[entry] += 1
        bygroup.setdefault(group, Counter())[entry] += 1
        if bare != status:
            check(group in ('identity', 'precedence') and status in (7, 8, 9),
                  ('unexpected difference', group, index))
        if group == 'identity':
            check(status in (7, 8, 9) and bare == 0, 'metadata negative')
        if group == 'domain':
            check(status in (1, 2, 3) and bare == status, 'numerical negative')
        if status:
            check(group in ('identity', 'domain', 'precedence'), 'positive refused')
            continue
        n = len(path[0])
        m = 4 + 8*(2*n+1)
        pc, *words = unpack_from('<I' + str(2*n+1) + 'q', output, idx)
        idx += m
        check(value['projection_count'] == pc and value['values'] == words[:n+1]
              and value['continuations'] == words[n+1:], ('path bytes', group, index))
        covered.add(n)
        counts['steps'] += n
        counts['projections'] += pc
        counts['ties'] += sum(abs(x) == H for x in value['rounding_residuals'])
        counts['one_step_ok' if n == 1 else 'multi_step_ok'] += 1
        counts['ok'] += 1
        valid.append((path, words[0]))
        if group == 'wide':
            extremes.append(valid[-1])
    check(idx == len(output) and covered == set(range(1, 513)), 'transcript coverage')
    check(valid[0][1] == 5755256177 and valid[1][1] == -5755256177, 'directed example')
    gaps = []
    for a, b in [(extremes[0], extremes[1]), (extremes[1], extremes[0]), (valid[0], valid[0]),
                 *zip(valid[::2], valid[1::2])]:
        d = e.compare(a[0], b[0])['delta']
        check(d == b[1] - a[1], 'native difference')
        gaps.append(d)
    check(max(gaps) == 2**64-1 and min(gaps) == -(2**64-1), 'range')
    mismatch = {k: v for k, v in cross.items() if len(set(k.split(' / '))) == 2}
    return dict(rows=len(records), counts=counts, lengths=len(covered), ordered_errors=0,
                rust_vs_bare=cross, groups=bygroup, outside_bare_contract=sum(mismatch.values()),
                bare_accepts_rust_rejects=sum(v for k, v in mismatch.items() if k.endswith(' / Ok')),
                comparisons=dict(n=len(gaps), low=min(gaps), high=max(gaps), digest=digest(gaps)),
                transcript=sha(output))


def evaluate_all(args):
    e, recur = load(args.native, args.lib, args.expected_binary)
    build = json.loads((args.build / 'build.json').read_bytes())
    for name, pin in build['sources'].items():
        check(sha((ROOT / name).read_bytes()) == pin, 'adapter source')
    pairs, records = list(products()), list(cases())
    data = wire(pairs, records)
    previous = None
    outputs = {}
    for profile in ('debug', 'release'):
        exe = args.build.resolve() / 'target' / profile / 'suite'
        receipt = build['profiles'][profile]
        check(sha(exe.read_bytes()) == receipt['binary'] and len(receipt['tests']) == 13,
              'executable receipt')
        raw = subprocess.run([str(exe)], input=data, stdout=subprocess.PIPE, check=True,
                             timeout=90).stdout
        if previous is not None:
            check(raw == previous, 'profile disagreement')
        outputs[profile] = sha(raw)
        previous = raw
    n = len(pairs)*9
    facts = dict(input=sha(data), input_bytes=len(data), rust=outputs, output_bytes=len(previous),
                 products=scalars(e, pairs, previous[:n]), paths=paths(e, recur, records, previous[n:]))
    scripts = {p: sha((ROOT / p).read_bytes()) for p in ('compare.py', 'ordered.py', 'panel.py')}
    return dict(build=build, hia=e.receipt, scripts=scripts, facts=facts, semantic=digest(facts))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--native', type=Path, default=ROOT / 'ndu_recur')
    p.add_argument('--lib', type=Path)
    p.add_argument('--build', type=Path, default=ROOT / 'built')
    p.add_argument('--expected-binary')
    p.add_argument('--out', type=Path)
    p.add_argument('--compare', type=Path)
    args = p.parse_args()
    result = evaluate_all(args)
    if args.compare:
        other = json.loads(args.compare.read_bytes())
        check(other['semantic'] == result['semantic'] == digest(other['facts']), 'numerical repeat')
        check(result['scripts'] == other['scripts'] and result['hia']['pins'] == other['hia']['pins'],
              'script repeat')
        for key in ('sources', 'originals'):
            check(result['build'][key] == other['build'][key], 'build repeat')
    if args.out:
        with args.out.open('x') as f:
            f.write(json.dumps(result, sort_keys=True, indent=2) + '\n')
    print(result['semantic'])
    print(json.dumps(result['facts'], sort_keys=True))
