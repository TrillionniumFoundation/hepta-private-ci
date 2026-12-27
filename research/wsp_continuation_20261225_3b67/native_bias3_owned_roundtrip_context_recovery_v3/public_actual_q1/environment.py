"""Original qualified ROG source/dependency closure checks, no Hepta import."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def checked_file(path, expected, maximum=8 << 20):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and
         stat.S_ISREG(before.st_mode) and before.st_uid in (0, os.getuid())
         and before.st_nlink == 1 and not before.st_mode & 0o022
         and before.st_size <= maximum, 'ordinary pinned file: ' + str(path))
    raw = path.read_bytes()
    fields = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns,
                        x.st_mode, x.st_nlink)
    need(fields(before) == fields(path.lstat()) and pin(raw) == expected,
         'stable original identity: ' + str(path))
    return raw


def package_identity(root):
    hashes, total = {}, 0
    package = root / 'hepta'
    need(package.is_dir() and package.resolve(strict=True) == package, 'original source directory')
    for path in sorted(package.rglob('*')):
        need(not path.is_symlink() and '__pycache__' not in path.parts and path.suffix != '.pyc',
             'source bytecode or symlink')
        if path.is_dir():
            continue
        before = path.stat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'ordinary source file')
        raw = path.read_bytes()
        after = path.stat()
        need((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             'stable package source')
        total += len(raw)
        need(len(hashes) < 2048 and total <= 64 << 20, 'bounded source extent')
        hashes[str(path.relative_to(root))] = hashlib.sha256(raw).hexdigest()
    return {'sha256': hashlib.sha256(canonical(hashes)).hexdigest(),
            'file_count': len(hashes), 'total_bytes': total}


def verify(qualified, inventory, expected_python):
    need(not any(name.startswith('HEPTA_HIA_') for name in os.environ),
         'no ambient replacement of qualified backend')
    need(sys.executable == '/usr/bin/python3' and sys.version == inventory['python'],
         'original qualified interpreter profile')
    python = checked_file(Path(sys.executable).resolve(strict=True), expected_python)
    source = Path(qualified['hepta_source'])
    package = package_identity(source)
    need(package['sha256'] == qualified['hepta_package_sha256'] and
         package['file_count'] == qualified['hepta_package_file_count'] == 311,
         'qualified 311-file research package')
    support = qualified['hepta_support_sources']
    need(len(support) == 204, 'exact qualified support closure')
    for name, identity in support.items():
        checked_file(source / name, identity)
    dependencies = qualified['dependencies']
    root = Path(dependencies['root'])
    expected = set(dependencies['active_files'])
    need(len(expected) == 121, 'original exact active dependency subset')
    found = set()
    for path in root.rglob('*'):
        info = path.lstat()
        need(path.resolve(strict=True) == path and info.st_uid == os.getuid()
             and (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)),
             'original private dependency root')
        if path.is_file():
            found.add(str(path.relative_to(root)))
    need(found == expected, 'no missing or extra dependency file')
    for name in sorted(expected):
        identity = {k: inventory['files'][name][k] for k in ('bytes', 'sha256')}
        checked_file(root / name, identity)
        checked_file(Path(inventory['base']) / name, identity)
    return {'package': package, 'support_files': 204, 'active_dependencies': 121,
            'coordinator_and_original_child_system_dependency_bytes_checked': True,
            'python': pin(python), 'installation': qualified['expected_research_installation']}
