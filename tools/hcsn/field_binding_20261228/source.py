"""Capture the fixed numeric descriptors for a portable offline trial. No executable metadata."""
import argparse
import ast
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

INDEX = "89e9b0d01910e30a4a2319c0bb5ab65d79b415f58b0d56f7dbc99800e8fe39ab"
WORDS = "cf632776bbc860cd47a7c5a59ca8b56a170b1fb38891e2d4ac262cfb8c37d91d"
DECODER = "5bdde288be71e9c9f93d3a44b3771dd52d931473b5ee07e184c1b79bfe6b78ea"


def require(test, reason):
    if not test:
        raise ValueError(reason)


def canon(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def digest(blob):
    return sha256(blob).hexdigest()


def read(path, pin):
    require(path.is_file() and not path.is_symlink(), path)
    raw = path.read_bytes()
    require(digest(raw) == pin, 'pin ' + path.name)
    return raw


def dataset(lexicon):
    domains = ['BANK', 'FOOD', 'AUTO', 'TRAVEL']
    vals = {}
    for x in ast.parse(read(lexicon, WORDS)).body:
        if isinstance(x, ast.Assign) and x.targets[0].id in domains + ['SEED']:
            vals[x.targets[0].id] = ast.literal_eval(x.value)
    changes = defaultdict(lambda: [0] * 4)
    for i, name in enumerate(domains):
        for row in [('seed', vals['SEED'][i], '', ''), *vals[name]]:
            seen = set()
            for terms, value in zip(row[1:], (2, 1, -6), strict=True):
                for phrase in filter(None, terms.split('|')):
                    key = ' '.join(re.findall('[a-z0-9]+', phrase.casefold()))
                    require(key and key not in seen, 'duplicate')
                    seen.add(key)
                    changes[key][i] += value
    names = sorted(changes)
    coeff = b''.join(struct.pack('<4f', *[v / 2 for v in changes[k]]) for k in names)
    require(len(names) == 733, 'vocabulary')
    return names, coeff


def capture(root, lexicon):
    index = json.loads(read(root/'INDEX.json', INDEX))
    require(index['decoder_sha256'] == DECODER, 'decoder')
    names, coeff = dataset(lexicon)
    profiles = {}
    for size, profile in index['profiles'].items():
        sub = root/size
        p = {}
        for kind in ['stem', 'event']:
            obj = json.loads(read(sub/(kind+'.json'), profile[kind+'_sha256']))
            spec = obj['spec']
            require(digest(canon(spec)) == obj['spec_sha256'], 'graph')
            require(digest(canon(spec['numerical_parts'])) == spec['layout_sha256'], 'layout')
            p[kind] = dict(graph=obj['spec_sha256'], layout=spec['layout_sha256'])
            for item, field in zip(profile[kind+'_parts'], spec['numerical_parts'], strict=True):
                require(digest(canon(field['layout'])) == item['layout_sha256'], 'local layout')
                val = read(sub/item['file'], item['payload_sha256'])
                if kind == 'event':
                    item['raw'] = val.hex()
                elif item['index'] == 0:
                    d = spec['width']
                    p['clock'] = val[-d*8:][:16*8].hex()
            if kind == 'event':
                p['probe'] = obj['probe']
            else:
                p['parent'] = spec['parent_manifest_sha256']
                p['width'] = spec['width']
                base = json.loads(read(sub/'parent.json', p['parent']))
                body = json.loads(read(sub/'drive.json', spec['phrase_manifest_sha256']))
                require(body['vocabulary'] == names and digest(coeff) == body['lexicon_sha256'], 'input')
                p['first'] = {t['name']: t['payload_sha256'] for t in base['tensors']
                              if t['name'] in ('blocks.0.drive.weight', 'blocks.0.time.weight')}
        profiles[size] = dict(**profile, **p)
    return dict(data=dict(lexicon=WORDS, vocabulary=digest(canon(names)), values=coeff.hex()),
                index=INDEX, decoder=DECODER, models=profiles)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ['archive', 'lexicon', 'destination']:
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    raw = canon(capture(args.archive, args.lexicon))
    with args.destination.open('xb') as out:
        out.write(raw)
    print(digest(raw))

