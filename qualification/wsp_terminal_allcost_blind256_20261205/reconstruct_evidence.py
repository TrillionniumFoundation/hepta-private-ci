"""Restore every retained original byte from bounded whole-object records."""
from pathlib import Path
import gzip
import hashlib
import json
import sys


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def checked(raw, identity):
    assert len(raw) == identity['bytes'] and hashlib.sha256(raw).hexdigest() == identity['sha256']
    return raw


def safe(name):
    p = Path(name)
    assert not p.is_absolute() and '..' not in p.parts
    return p


def reconstruct(records, output):
    records, output = Path(records), Path(output)
    manifest = json.loads((records / 'MANIFEST.json').read_bytes())
    assert manifest['schema'] == 'hepta.terminal-allcost-blind.semantic-files.v1'
    loaded = {name: checked((records / safe(name)).read_bytes(), identity) for name, identity in manifest['records'].items()}

    def array(description):
        values = [value for name in description['records'] for value in json.loads(loaded[name])]
        assert len(values) == description['count']
        return values

    originals = {}
    for name, identity in manifest['files'].items():
        if identity['mode'] == 'copy':
            raw = loaded[identity['record']]
        elif identity['mode'] == 'gzip':
            raw = gzip.decompress(loaded[identity['record']])
        elif identity['mode'] == 'array':
            raw = encode(array(identity))
        else:
            assert identity['mode'] == 'object'
            value = json.loads(loaded[identity['metadata']])
            for key, description in identity['arrays'].items():
                assert key not in value
                value[key] = array(description)
            raw = encode(value)
        originals[name] = checked(raw, identity)
    output.mkdir(exist_ok=False)
    for name, raw in originals.items():
        p = output / safe(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f:
            f.write(raw)
    return {'status': 'PASS_ALL_ORIGINAL_BYTES', 'files': len(originals), 'bytes': sum(map(len, originals.values())),
            'records': len(loaded), 'new_model_calls': 0, 'new_fits': 0, 'new_entropy': 0}


if __name__ == '__main__':
    print(json.dumps(reconstruct(sys.argv[1], sys.argv[2]), sort_keys=True))
