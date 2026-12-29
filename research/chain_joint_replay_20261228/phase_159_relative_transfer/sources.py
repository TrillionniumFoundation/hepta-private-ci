"""Check original files when available. No subprocess, network, or model execution."""
from base64 import b64encode, b64decode
from hashlib import sha256
import json
from pathlib import Path
import re
import zlib

HERE = Path(__file__).resolve().parent
HOSTS = ('desktop', 'rog')
ROLES = ('manifest', 'body', 'offset')
NAMES = ['rog-s156relative'] + [
    host + '-' + tag for host in HOSTS
    for tag in ('s156fixed', 's159seed', 's159manifest', 's159body', 's159offset')]
H = lambda b: sha256(b).hexdigest()
FLAT = {'offset156/README.md': 'DESIGN.md', 'cloud/relative156.py': 'relative156.py',
        'relative156/original/journal.jsonl': 'journal.jsonl'}
for group, names in [('offset156', 'receiver.py test_receiver.py bounds.py bounds.json'),
                     ('relative156', 'receiver.py use.py schedule.py rog.json desktop.json fetch0.json fetch1.json fetch2.json')]:
    for item in names.split():
        FLAT[group + '/' + item] = item
RAW = ['offset156/SHA256SUMS'] + ['relative156/' + f for f in (
    'features.json', 'original/current.sqlite', 'execute.py', 'seed.py', 'serve.py', 'frames.js')]
RAW += [f'logs/{name}-succeeded.json' for name in NAMES] + [f'runs/{name}.job' for name in NAMES]


def check(ok, description):
    if not ok:
        raise ValueError(description)


def bundle(raw):
    items = {k: b64encode(v).decode() for k, v in raw.items()}
    stream = json.dumps(items, sort_keys=True, separators=(',', ':')).encode()
    return b64encode(zlib.compress(stream, level=9)) + b'\n'


def unbundle(data):
    items = json.loads(zlib.decompress(b64decode(data.rstrip(b'\n'), validate=True)))
    check(set(items) == set(RAW), 'archived names')
    return {k: b64decode(v, validate=True) for k, v in items.items()}


def metadata(src):
    return dict(bytes=len(src), sha256=H(src))


def project(root):
    """Read original stage96, binding every runner to its common prefix and exact payload."""
    files = {k: (root / k).read_bytes() for k in RAW + list(FLAT)}
    for path, flat in FLAT.items():
        check(files[path] == (HERE / flat).read_bytes(), 'changed copy ' + flat)
    for path in RAW:
        check(not re.search(rb'/(?:home|Users|workspace|mnt|tmp|var)/', files[path]), 'unexpected local path')
    scripts = {}
    preambles = set()
    for key in NAMES:
        script = (root / 'runs' / (key + '.py')).read_bytes()
        head = b''.join(script.splitlines(keepends=True)[:10])
        preambles.add(H(head))
        payload = script[len(head):]
        host, tag = key.split('-')
        binding = {}
        if tag in ('s156relative', 's156fixed'):
            literal, = re.findall(rb"^raw=zlib.decompress\(base64.b64decode\('([a-zA-Z0-9+/=]+)'\)\)$", payload, re.M)
            source = zlib.decompress(b64decode(literal, validate=True))
            check(files['cloud/relative156.py'] == source, 'same compute source')
            binding['source'] = H(source)
            if tag == 's156fixed':
                check(payload == files['relative156/execute.py'], 'two flags runner')
            else:
                check(all(piece in payload for piece in (
                    b"workers.map(do,['colab','kaggle'])", b"call(provider,'plan'",
                    b"if ok:return call(provider,'execute',[])", b"'--accelerator','cpu'",
                    b"'--artifact','relative156.json'", b"'--source',str(src)")), 'plan procedure')
                binding['providers'] = ['colab', 'kaggle']
        else:
            arg, rest = payload.split(b'\n', 1)
            if tag == 's159seed':
                check(arg == b'target=' + str(HOSTS.index(host)).encode()
                      and rest == files['relative156/seed.py'], 'seed command')
                binding['target'] = HOSTS.index(host)
            else:
                check(arg.startswith(b'batch=') and rest == files['relative156/serve.py'], 'GET1 command')
                binding['batch'] = json.loads(arg[6:])
        scripts[key] = dict(whole=metadata(script), payload=metadata(payload), binding=binding)
    check(len(preambles) == 1, 'runner prelude')
    projected = dict(roots={k: metadata(v) for k, v in files.items()},
                     prelude_sha256=preambles.pop(), runner=scripts)
    return projected, {k: files[k] for k in RAW}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('stage96', type=Path)
    parser.add_argument('--create', action='store_true')
    args = parser.parse_args()
    summary, records = project(args.stage96)
    if args.create:
        with (HERE/'provenance.json').open('x') as f:
            f.write(json.dumps(summary, indent=2, sort_keys=True) + '\n')
        with (HERE/'receipts.zb64').open('xb') as f:
            f.write(bundle(records))
    else:
        check(summary == json.loads((HERE/'provenance.json').read_bytes()), 'source bindings')
        check(records == unbundle((HERE/'receipts.zb64').read_bytes()), 'raw originals')
        print('OK source bindings and exact bytes')
