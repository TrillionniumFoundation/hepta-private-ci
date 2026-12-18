"""Reconstruct the 22 edited research checkpoints in a new directory without refitting."""
from pathlib import Path
import base64
import argparse
import struct
import hashlib
import json
import math

HERE = Path(__file__).resolve().parent
GROUPS = {'fresh': ('results', 14), 'adjusted': ('offset', 15), 'compact': ('hull', 15)}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def entries(run):
    pins = dict(line.split()[::-1] for line in (HERE/'checkpoints.sha256').read_text().splitlines())
    for arm in ('candidate', 'parent'):
        name = arm+'-checkpoint/model.safetensors'
        raw = (run/name).read_bytes()
        if digest(raw) != pins[name]:
            raise ValueError(name)
        header = 8+struct.unpack_from('<Q', raw)[0]
        tensor = json.loads(raw[8:header])['transformer.wte.weight']
        if tensor['shape'] != [259, 32] or tensor['dtype'] != 'F32':
            raise ValueError('tensor')
        start = header+tensor['data_offsets'][0]+243*128
        for group, (archive, rows) in GROUPS.items():
            evidence = json.loads((HERE/(archive+'.json')).read_bytes())
            if group == 'fresh':
                evidence = evidence['transfers']
            for mode in ('basis', 'train205', 'random', 'white' if group == 'compact' else 'unprotected'):
                if group == 'adjusted' and mode == 'unprotected':
                    continue
                key = arm+'_'+mode
                if group == 'fresh' and key not in evidence:
                    raise ValueError(key)
                want = evidence[key]['sha256' if group == 'compact' else 'checkpoint_sha256']
                yield group+'/'+key+'.safetensors', raw, start, start+rows*128, want


def rebuild(run, source=None, target=None):
    deltas = {} if source else json.loads((HERE/'patches.json').read_bytes())
    outputs = {}
    for key, raw, left, right, want in entries(run):
        if source:
            updated = (source/key).read_bytes()
            deltas[key] = base64.b64encode(updated[left:right]).decode('ascii')
        patch = base64.b64decode(deltas[key], validate=True)
        if len(patch) != right-left or not all(math.isfinite(x) for x, in struct.iter_unpack('<f', patch)):
            raise ValueError(key)
        copy = raw[:left]+patch+raw[right:]
        if digest(copy) != want:
            raise ValueError('round trip '+key)
        outputs[key] = copy
    if len(outputs) != 22 or outputs.keys() != deltas.keys():
        raise ValueError('inventory')
    if target:
        target.mkdir(exist_ok=False)
        for name in GROUPS:
            (target/name).mkdir()
        for key, copy in outputs.items():
            with (target/key).open('xb') as f:
                f.write(copy)
    return deltas


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('run', type=Path)
    action = cli.add_mutually_exclusive_group()
    action.add_argument('--out', type=Path)
    action.add_argument('--pack', type=Path, help='Read fresh, adjusted, compact from this directory and print JSON')
    args = cli.parse_args()
    payload = rebuild(args.run, args.pack, args.out)
    if args.pack:
        print(json.dumps(payload, sort_keys=True, indent=2))
    else:
        print('validated 22 files with archived SHA-256 and two pinned parents')
