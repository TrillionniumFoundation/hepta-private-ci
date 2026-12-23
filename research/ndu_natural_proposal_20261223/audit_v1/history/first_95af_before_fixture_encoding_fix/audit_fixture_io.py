"""Create-only stdlib fixture originals; explicit mappings retain every mutation."""
import hashlib
import json
import os
from pathlib import Path


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def put(path, raw):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        if stream.write(raw) != len(raw):
            raise OSError('Short synthetic original write')
        stream.flush()
        os.fsync(stream.fileno())
    return dict(name=path.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class FixtureBundle:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.files, self.paths, self.read_names = {}, {}, set()

    def write(self, name, raw):
        if name in self.files:
            raise ValueError('Create-only synthetic original namespace')
        item = put(self.root/name, raw)
        item['name'] = name
        self.files[name], self.paths[name] = item, self.root/name
        return item

    def save(self, name, value):
        return self.write(name, canonical(value))

    def read(self, name, cap=4194304):
        raw = self.paths[name].read_bytes()
        row = self.files[name]
        if len(raw) > cap or len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('Synthetic original identity differs')
        self.read_names.add(name)
        return raw

    def json(self, name, cap=4194304):
        return json.loads(self.read(name, cap))

    def overlay(self, root, name, raw):
        clone = FixtureBundle(root)
        clone.files, clone.paths = dict(self.files), dict(self.paths)
        clone.files.pop(name, None)
        clone.paths.pop(name, None)
        clone.write(name, raw)
        clone.save('MUTATION_BINDING.private.json', dict(
            schema='explicit-synthetic-overlay-v1', changed_name=name,
            old_identity=self.files.get(name), new_identity=clone.files[name],
            inherited_original_files=self.files))
        return clone
