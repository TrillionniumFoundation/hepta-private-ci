"""Reconstruct every archived original byte from bounded semantic components."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Archive:
    def __init__(self, root=HERE):
        self.root = Path(root)
        self.index_raw = (self.root / 'PACKAGING.json').read_bytes()
        self.index = json.loads(self.index_raw)
        assert self.index['schema'] == 'hepta.terminal61.semantic-publication.v1'
        self.artifacts, self.originals, self.stored = {}, {}, {}
        self.cache, self.active = {}, set()
        for item in self.index['catalogs']:
            raw = self.file(item['path'], item)
            catalog = json.loads(raw)
            for label, target in [('artifacts', self.artifacts), ('originals', self.originals), ('stored_components', self.stored)]:
                assert not set(catalog[label]) & set(target)
                target.update(catalog[label])

    def file(self, name, pin):
        path = Path(name)
        assert not path.is_absolute() and '..' not in path.parts
        raw = (self.root / path).read_bytes()
        assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], name
        assert len(raw) <= self.index['blob_limit_bytes'], name
        return raw

    def read(self, name):
        if name in self.cache:
            return self.cache[name]
        assert name not in self.active, ('cyclic reconstruction', name)
        self.active.add(name)
        item = self.artifacts[name]
        kind = item['kind']
        if kind == 'direct':
            raw = self.file(item['path'], item)
        elif kind == 'alias':
            raw = self.read(item['dependency'])
        elif kind == 'gzip_file':
            raw = gzip.decompress(self.read(item['dependency']))
            pattern = rb'\b' + bytes.fromhex(item['old_identifier_hex']) + rb'\b'
            view = item['view_header'].encode() + re.sub(pattern, item['new_identifier'].encode(), raw)
            assert view == self.file(item['readable_view'], self.stored[item['readable_view']])
        elif kind == 'json_string_fields':
            raw = self.file(item['skeleton'], self.stored[item['skeleton']])
            for field in item['substitutions']:
                source = self.read(field['dependency'])
                if field['codec'] == 'base64':
                    text = base64.b64encode(source).decode()
                else:
                    assert field['codec'] == 'utf8'
                    text = source.decode()
                needle = json.dumps(field['marker']).encode()
                token = json.dumps(text, ensure_ascii=field['ensure_ascii']).encode()
                assert raw.count(needle) == field['occurrences']
                raw = raw.replace(needle, token)
        elif kind == 'json_records':
            obj = json.loads(self.file(item['summary'], self.stored[item['summary']]))
            for group in item['groups']:
                parent = obj
                for key in group['path'][:-1]:
                    parent = parent[key]
                assert (parent[group['path'][-1]] if group['path'] else obj) is None
                values = []
                for part in group['parts']:
                    assert len(values) == part['start']
                    chunk = json.loads(self.read(part['dependency']))
                    assert len(chunk) == part['stop'] - part['start']
                    values.extend(chunk)
                assert len(values) == group['count']
                if group['path']:
                    parent[group['path'][-1]] = values
                else:
                    obj = values
            options = dict(item['serializer'])
            newline = options.pop('newline')
            raw = json.dumps(obj, **options).encode() + (b'\n' if newline else b'')
        elif kind == 'gzip_payload':
            plain = self.read(item['dependency'])
            raw = bytes.fromhex(item['gzip_header_hex']) + gzip.compress(plain, compresslevel=item['compresslevel'], mtime=0)[10:]
        else:
            assert kind == 'gzip_tar'
            chunks = []
            for member in item['members']:
                chunks.extend([bytes.fromhex(member['prefix_hex']), self.read(member['dependency'])])
            chunks.append(bytes.fromhex(item['tail_hex']))
            plain = b''.join(chunks)
            assert len(plain) == item['plain']['bytes'] and sha(plain) == item['plain']['sha256']
            compressed = gzip.compress(plain, mtime=0)
            raw = bytes.fromhex(item['gzip_header_hex']) + compressed[10:]
        assert len(raw) == item['bytes'] and sha(raw) == item['sha256'], (name, kind)
        self.active.remove(name)
        self.cache[name] = raw
        return raw

    def json(self, name):
        return json.loads(self.read(name))

    def verify(self, destination=None):
        for name, pin in self.stored.items():
            self.file(name, pin)
        records = []
        for name, pin in sorted(self.originals.items()):
            raw = self.read(name)
            assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256']
            if destination is not None:
                path = Path(destination) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as stream:
                    stream.write(raw)
            records.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})
        assert (self.root / 'PACKAGING.json').read_bytes() == self.index_raw
        return {'status': 'ALL_ORIGINAL_BYTES_RECONSTRUCTED', 'original_files': len(records),
                'original_bytes': sum(row['bytes'] for row in records), 'stored_components': len(self.stored),
                'maximum_blob_bytes': max(row['bytes'] for row in self.stored.values()), 'records': records,
                'model_calls': 0, 'optimizer_calls': 0, 'entropy_draws': 0}


if __name__ == '__main__':
    print(json.dumps(Archive().verify(sys.argv[1] if len(sys.argv) > 1 else None), sort_keys=True))
