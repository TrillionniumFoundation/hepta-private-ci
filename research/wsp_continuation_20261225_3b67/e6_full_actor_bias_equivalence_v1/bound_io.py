"""Same-byte reads and version-stable after gates for this isolated verifier."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types
from evidence_io import require, pin, json_bytes


def document(raw):
    require(type(raw) is bytes and len(raw) <= 8 << 20, 'BOUNDED_JSON_BYTES')
    def pairs(values):
        result = {}
        for key, value in values:
            require(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    def bad(_):
        raise ValueError('NONFINITE_JSON_TOKEN')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def identity(value, maximum):
    require(type(value) is dict and set(value) == {'bytes', 'sha256'}
            and type(value['bytes']) is int and 0 <= value['bytes'] <= maximum
            and type(value['sha256']) is str and len(value['sha256']) == 64
            and all(c in '0123456789abcdef' for c in value['sha256']), 'PIN_SCHEMA')
    return value


def version(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            s.st_mode, s.st_nlink)


def snapshot(path, maximum):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, 'CANONICAL_REGULAR_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= maximum, 'BOUNDED_SINGLE_LINK_SOURCE')
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    require(version(before) == version(after) == version(path.lstat())
            and len(raw) == before.st_size <= maximum, 'STABLE_FILE_SNAPSHOT')
    return raw, version(before)


class Guard:
    require = staticmethod(require)
    pin = staticmethod(pin)
    json_bytes = staticmethod(json_bytes)

    def __init__(self):
        self.records = {}
        self.reads = 0
        self.bytes_hashed = 0

    def checked_file(self, path, expected, maximum=16 << 20):
        identity(expected, maximum)
        path = Path(path)
        raw, observed = snapshot(path, maximum)
        require(pin(raw) == expected, 'SOURCE_BYTE_IDENTITY:' + path.name)
        record = {'identity': expected, 'version': list(observed), 'cap': maximum}
        key = str(path)
        if key in self.records:
            prior = self.records[key]
            require(prior['identity'] == expected and prior['version'] == list(observed),
                    'ORIGINAL_FILE_VERSION_RETAINED:' + path.name)
        else:
            self.records[key] = record
        self.reads += 1
        self.bytes_hashed += len(raw)
        return raw

    def remember(self, path, raw, observed, maximum):
        """Record the exact bootstrap bytes already parsed, without reopening."""
        key = str(path)
        require(key not in self.records and type(raw) is bytes and len(raw) <= maximum,
                'ONE_BOOTSTRAP_SNAPSHOT')
        self.records[key] = {'identity': pin(raw), 'version': list(observed), 'cap': maximum}
        self.reads += 1
        self.bytes_hashed += len(raw)

    def load_checked_module(self, name, raw, path):
        path = Path(path)
        require(name not in sys.modules and type(raw) is bytes
                and str(path) in self.records
                and pin(raw) == self.records[str(path)]['identity'], 'SAME_VERIFIED_SOURCE_MODULE')
        module = types.ModuleType(name)
        module.__file__ = str(path)
        sys.modules[name] = module
        exec(compile(raw, str(path), 'exec'), module.__dict__)
        return module

    def after(self):
        records, errors = {}, []
        for path, before in sorted(self.records.items()):
            try:
                raw, observed = snapshot(Path(path), before['cap'])
                require(pin(raw) == before['identity'] and list(observed) == before['version'],
                        'FINAL_FILE_IDENTITY_AND_VERSION')
                records[path] = {'identity': pin(raw), 'version': list(observed), 'cap': before['cap']}
                self.reads += 1
                self.bytes_hashed += len(raw)
            except BaseException as exc:
                errors.append({'path': path, 'type': type(exc).__name__, 'message': str(exc)[:2048]})
        return records, errors


def source_tree(guard, here, freeze):
    require(type(freeze) is dict and freeze['schema'] == 'hepta.e6.full-actor-bias.source-freeze.v1'
            and type(freeze['members']) is list and 1 <= len(freeze['members']) <= 80,
            'FIXED_SOURCE_FREEZE')
    raw = {}
    for record in freeze['members']:
        require(type(record) is dict and set(record) == {'path', 'bytes', 'sha256'}, 'FREEZE_RECORD')
        name = record['path']
        require(type(name) is str and name and not Path(name).is_absolute()
                and '..' not in Path(name).parts and str(Path(name)) == name
                and name not in raw, 'UNIQUE_SAFE_FROZEN_PATH')
        raw[name] = guard.checked_file(here / name, {k: record[k] for k in ('bytes', 'sha256')}, 2 << 20)
    return raw


def input_tree(guard, root, binding, names):
    require(isinstance(root, Path) and root.is_absolute() and root.resolve(strict=True) == root
            and root.is_dir(), 'EXPLICIT_PRIVATE_INPUT_DIRECTORY')
    require(type(binding) is dict and type(binding.get('files')) is dict
            and set(binding['files']) == names, 'EXACT_CLOSED_INPUT_FILE_SET')
    # Extra files are forbidden; in particular the input directory is not a study
    # root containing TEST, TRAIN output siblings, or an unbounded model library.
    actual = set()
    for path in root.rglob('*'):
        require(not path.is_symlink(), 'NO_INPUT_TREE_SYMLINK')
        if path.is_file():
            actual.add(str(path.relative_to(root)))
    require(actual == names, 'NO_UNDECLARED_INPUT_FILE')
    raw, total = {}, 0
    for name in sorted(names):
        blob = guard.checked_file(root / name, binding['files'][name], 16 << 20)
        total += len(blob)
        require(total <= 64 << 20, 'COMPLETE_INPUT_BYTE_BUDGET')
        raw[name] = blob
    return raw
