"""Offline, no in-place patches. Input is the pinned codex-rs tree."""
from hashlib import sha1, sha256
from pathlib import Path
from io import BytesIO
import argparse
import json
import os
import re
import subprocess
import tarfile
import tomllib

ROOT = Path(__file__).resolve().parent
SOURCE = json.loads((ROOT / 'source.json').read_bytes())
NDU_LIB = '''#![forbid(unsafe_code)]
#[cfg(test)]
extern crate self as pretty_assertions;
#[cfg(test)]
pub use std::assert_eq;
mod error;
mod fixed;
mod recursive;
pub use error::NduError;
pub use fixed::mul_q32_ties_even;
pub use recursive::{RecursiveUtilityError, RecursiveUtilityPath, RecursiveUtilityReceipt,
                    UtilityEvent, evaluate_recursive_utility};
'''
TYPES_LIB = '''#![forbid(unsafe_code)]
mod bounded;
mod digest;
mod fixed;
mod identity;
pub use bounded::*;
pub use digest::*;
pub use fixed::*;
pub use identity::*;
'''
PACKAGE = '''[package]
name = "codex-{}"
version = "0.0.0"
edition = "2024"
publish = false

[lib]
path = "src/lib.rs"
doctest = false

[dependencies]
{}
'''
NDU = PACKAGE.format('hepta-ndu', 'codex-hepta-types = {path = "../hepta-types"}') + '''
[[bin]]
name = "suite"
path = "src/main.rs"
'''
TYPES = PACKAGE.format('hepta-types', 'sha2 = {version = "=0.10.9", features = ["asm"]}')
WORKSPACE = '''[workspace]
members = ["hepta-ndu", "hepta-types"]
resolver = "3"
'''
CONFIG = '''[source.crates-io]
replace-with = "local"

[source.local]
directory = "vendor"

[net]
offline = true
'''


def sha(data):
    return sha256(data).hexdigest()


def check(ok, why):
    if not ok:
        raise ValueError(why)


def copy_originals(upstream, target):
    stats = {}
    for name, blob in SOURCE['git_files'].items():
        data = (upstream / name).read_bytes()
        header = b'blob %d\0' % len(data)
        check(sha1(header + data).hexdigest() == blob, 'git blob: ' + name)
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        stats[name] = {'sha256': sha(data), 'bytes': len(data)}
    return stats


def vendor(cache, target):
    dest = target / 'vendor'
    dest.mkdir()
    for name, digest in SOURCE['crates'].items():
        filename = name + '.crate'
        choices = [cache / filename] + sorted(cache.glob('index.crates.io-*/' + filename))
        raw = next((p.read_bytes() for p in choices if p.is_file()), None)
        check(raw is not None and sha(raw) == digest, 'locked archive: ' + name)
        with tarfile.open(fileobj=BytesIO(raw), mode='r:gz') as archive:
            for member in archive.getmembers():
                check(member.name.startswith(name + '/') and (member.isfile() or member.isdir()),
                      'unexpected tar entry')
            archive.extractall(dest, filter='data')
        folder = dest / name
        manifest = tomllib.loads((folder / 'Cargo.toml').read_text())['package']
        check(manifest['name'] + '-' + manifest['version'] == name, 'crate name')
        hashes = {p.relative_to(folder).as_posix(): sha(p.read_bytes()) for p in folder.rglob('*')
                  if p.is_file() and p.name != '.cargo-checksum.json'}
        (folder / '.cargo-checksum.json').write_text(json.dumps(dict(package=digest, files=hashes)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--cache', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    build = args.out.resolve()
    build.mkdir()
    originals = copy_originals(args.source, build)
    vendor(args.cache, build)
    (build / '.cargo').mkdir()
    writes = {'hepta-types/src/lib.rs': TYPES_LIB, 'hepta-ndu/src/lib.rs': NDU_LIB,
              'hepta-types/Cargo.toml': TYPES, 'hepta-ndu/Cargo.toml': NDU,
              'Cargo.toml': WORKSPACE, '.cargo/config.toml': CONFIG}
    for path, data in writes.items():
        (build / path).write_text(data)
    (build / 'hepta-ndu/src/main.rs').write_bytes((ROOT / 'suite.rs').read_bytes())
    env = dict(PATH=os.environ['PATH'], HOME=str(build), CARGO_HOME=str(build / 'home'),
               CARGO_TARGET_DIR=str(build / 'target'), CARGO_NET_OFFLINE='true',
               CARGO_BUILD_JOBS='1', TMPDIR=str(build), RUST_TEST_THREADS='1', LC_ALL='C')
    def run(*args):
        return subprocess.run(args, cwd=build, env=env, check=True,
                              stdout=subprocess.PIPE, text=True).stdout

    compiler = run('rustc', '--version').strip()
    cargo = run('cargo', '--version').strip()
    run('cargo', 'generate-lockfile', '--offline')
    packages = tomllib.loads((build / 'Cargo.lock').read_text())['package']
    versions = {p['name'] + '-' + p['version']: p['checksum'] for p in packages if 'checksum' in p}
    check(versions == SOURCE['crates'], 'different dependency resolution')
    for path, info in originals.items():
        check(sha((build / path).read_bytes()) == info['sha256'], 'original changed')
    profiles = {}
    for name, args in [('debug', []), ('release', ['--release'])]:
        out = run('cargo', 'test', '-p', 'codex-hepta-ndu', '--lib', '--frozen', *args)
        names = re.findall(r'^test ((?:fixed|recursive)::tests::\w+) \.\.\. ok$', out, re.M)
        check('13 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out' in out
              and len(set(names)) == 13, 'upstream assertions')
        run('cargo', 'build', '-p', 'codex-hepta-ndu', '--bin', 'suite', '--frozen', *args)
        exe = build / 'target' / name / 'suite'
        profiles[name] = {'tests': sorted(names), 'binary': sha(exe.read_bytes())}
    result = dict(rustc=compiler, cargo=cargo, originals=originals, profiles=profiles,
                  sources={p: sha((ROOT / p).read_bytes()) for p in
                          ['suite.rs', 'prepare.py', 'source.json', 'PROTOCOL.zh.md']},
                  manifests={p: sha((build / p).read_bytes()) for p in [*writes, 'Cargo.lock']})
    (build / 'build.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(compiler, cargo, len(originals), len(versions),
          {name: len(item['tests']) for name, item in profiles.items()})


if __name__ == '__main__':
    main()
