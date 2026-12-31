"""Retain the actual compiled consumers used by hia.validate.

The ELF and exact-JUnit helpers are copied from the original reviewed consumer
runner. They execute no tests and never transfer a previous qualification.
"""
import collections
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import xml.etree.ElementTree as ET

TARGET = None
OUT = None

def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'not a regular file: ' + str(path))
    st = path.stat()
    return {'path': str(path), 'bytes': st.st_size, 'sha256': sha(path),
            'mode': stat.S_IMODE(st.st_mode)}


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def durable_mkdir(path):
    path = Path(path)
    missing = []
    current = path
    while not current.exists():
        missing.append(current)
        current = current.parent
    for item in reversed(missing):
        item.mkdir()
        syncdir(item)
        syncdir(item.parent)


def put(path, data):
    path = Path(path)
    durable_mkdir(path.parent)
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    syncdir(path.parent)
    return identity(path)


def inventory_rows(path, package):
    data = json.loads(Path(path).read_text())
    suites = data.get('rust-suites')
    require(isinstance(suites, dict) and suites, 'missing compiled suites')
    ids = []
    for binary, suite in suites.items():
        require(suite.get('binary-id') == binary and suite.get('package-name') == package and
                suite.get('status') == 'listed', 'unbound compiled suite')
        require(isinstance(suite.get('testcases'), dict), 'missing compiled cases')
        for name, row in suite['testcases'].items():
            require(row.get('kind') == 'test' and row.get('filter-match') == {'status': 'matches'}
                    and type(row.get('ignored')) is bool, 'unexpected filtered compiled case')
            ids.append([binary, name])
    require(ids and len(ids) == len({tuple(row) for row in ids}) and
            type(data.get('test-count')) is int and data['test-count'] == len(ids),
            'compiled count or unique identity mismatch')
    return data, sorted(ids)


def preserve_elf(p, destination, executable):
    require(p.is_absolute() and p.is_file() and not p.is_symlink() and
            p.resolve().is_relative_to(TARGET.resolve()) and (not executable or os.access(p, os.X_OK)),
            'compiled ELF outside owned target or missing executable mode')
    with p.open('rb') as stream:
        require(stream.read(4) == b'\x7fELF', 'compiled artifact is not ELF')
    original = identity(p)
    durable_mkdir(destination.parent)
    with p.open('rb') as src, destination.open('xb') as dst:
        shutil.copyfileobj(src, dst, length=1024 * 1024)
        dst.flush()
        os.fsync(dst.fileno())
    destination.chmod(original['mode'])
    with destination.open('rb') as stream:
        os.fsync(stream.fileno())
    syncdir(destination.parent)
    require(sha(p) == original['sha256'] == sha(destination), 'ELF changed while preserving')
    require((p.stat().st_dev, p.stat().st_ino) !=
            (destination.stat().st_dev, destination.stat().st_ino), 'ELF is not independent')
    return {'original': original, 'preserved': identity(destination)}


def preserve_binaries(path, package, label):
    data, ids = inventory_rows(path, package)
    meta = data.get('rust-build-meta')
    require(isinstance(meta, dict) and meta.get('target-directory') == str(TARGET) and
            meta.get('build-directory', str(TARGET)) == str(TARGET),
            'compiled metadata target/build directory differs')
    helpers = meta.get('non-test-binaries')
    require(isinstance(helpers, dict), 'nextest omitted its non-test binary inventory')
    rows, helper_rows = [], []
    for index, (binary, suite) in enumerate(sorted(data['rust-suites'].items())):
        p = Path(suite.get('binary-path', ''))
        retained = preserve_elf(p, OUT / 'preserved' / label / (str(index) + '-' + p.name), True)
        rows.append({'binary_id': binary, **retained,
                     'test_ids': sorted([binary, name] for name in suite['testcases'])})
    seen = set()
    for package_id, values in sorted(helpers.items()):
        require(isinstance(package_id, str) and package_id and isinstance(values, list),
                'invalid non-test package inventory')
        for item in values:
            require(isinstance(item, dict) and isinstance(item.get('name'), str) and item['name']
                    and isinstance(item.get('kind'), str) and item['kind']
                    and isinstance(item.get('path'), str) and item['path'], 'invalid non-test binary')
            relative = Path(item['path'])
            require(not relative.is_absolute() and '..' not in relative.parts
                    and str(relative) == item['path'], 'non-test binary path is not target-relative')
            key = (package_id, item['name'], item['kind'], item['path'], item.get('build-platform'))
            require(key not in seen, 'duplicate non-test binary identity')
            seen.add(key)
            p = TARGET / relative
            destination = OUT / 'preserved' / label / 'non-test' / (str(len(helper_rows)) + '-' + p.name)
            retained = preserve_elf(p, destination, item['kind'] == 'bin')
            helper_rows.append({'package_id': package_id, 'metadata': item, **retained})
    return {'inventory': identity(path), 'compiled_test_ids': ids, 'executables': rows,
            'non_test_metadata': helpers, 'non_test_binaries': helper_rows,
            'non_test_binary_count': len(helper_rows), 'all_non_test_binaries_retained': True,
            'all_files_and_parent_directories_fsynced': True}


def verify_preserved(bundle, current_target):
    require(bundle.get('all_non_test_binaries_retained') is True and
            bundle.get('non_test_binary_count') == len(bundle.get('non_test_binaries', [])),
            'non-test binary preservation incomplete')
    for row in [*bundle['executables'], *bundle['non_test_binaries']]:
        old = row['preserved']
        require(identity(old['path']) == old, 'preserved executable changed')
        if current_target:
            require(identity(row['original']['path']) == row['original'],
                    'tested Cargo executable differs from retained pre-test bytes')
    return {'immutable_copies_verified': True, 'current_target_verified': current_target,
            'executable_count': len(bundle['executables']),
            'non_test_binary_count': len(bundle['non_test_binaries'])}


def release_test_binaries(run, bundle, target, posthash, stage):
    """Release completed test outputs after retaining their independent bytes."""
    require(posthash == {
        'immutable_copies_verified': True, 'current_target_verified': True,
        'executable_count': len(bundle['executables']),
        'non_test_binary_count': len(bundle['non_test_binaries'])},
        'completed execution must have an exact post-execution ELF receipt')
    verify_preserved(bundle, False)
    target = Path(target).resolve(strict=True)
    protected = set(run.summary.get('external_artifact_hashes', {}))
    protected.update(run.summary.get('formal_input_identities', {}))
    for retained in run.summary['preserved_bundles']:
        protected.update(row['original']['path'] for row in retained['non_test_binaries'])
    for row in bundle['non_test_binaries']:
        require(identity(row['original']['path']) == row['original'],
                'non-test executable changed before test cache release')
    record = {'target': str(target), 'eligible': [], 'released': [], 'kept': [],
              'unlinked_logical_bytes': 0, 'unlinked_allocated_bytes': 0}
    stage['test_cache_release'] = record
    planned = []
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mode', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink')
    for row in bundle['executables']:
        original = row['original']
        path = Path(original['path'])
        require(path.is_absolute() and path.resolve(strict=True) == path
                and path.is_relative_to(target), 'test cache release is outside its owned target')
        before = path.stat()
        require(identity(path) == original, 'completed test executable changed before release')
        observed = tuple(getattr(before, name) for name in fields)
        require(tuple(getattr(path.stat(), name) for name in fields) == observed,
                'completed test executable changed during release admission')
        if str(path) in protected or before.st_nlink != 1:
            record['kept'].append({'path': str(path), 'reason':
                'bound runtime artifact' if str(path) in protected else 'shared inode'})
            continue
        entry = {'original': original, 'preserved': row['preserved'],
                 'allocated_bytes': before.st_blocks * 512}
        record['eligible'].append(entry)
        planned.append((path, observed, entry))
    # Admit every path before changing any current Cargo output. The target's
    # existing qualification lease remains held throughout this stage.
    for path, observed, entry in planned:
        require(tuple(getattr(path.stat(), name) for name in fields) == observed,
                'completed test executable changed before unlink')
        path.unlink()
        record['released'].append(entry)
        record['unlinked_logical_bytes'] += entry['original']['bytes']
        record['unlinked_allocated_bytes'] += entry['allocated_bytes']
        syncdir(path.parent)
    return record


def exact_junit(path, expected):
    root = ET.parse(path).getroot()
    cases = list(root.iter('testcase'))
    actual = [[case.get('classname'), case.get('name')] for case in cases]
    require(actual and len({tuple(row) for row in actual}) == len(actual)
            and len({tuple(row) for row in expected}) == len(expected)
            and collections.Counter(map(tuple, actual)) == collections.Counter(map(tuple, expected)),
            'JUnit differs from exact compiled test multiset')
    for element in root.iter():
        name = element.tag.split('}')[-1].lower()
        require(name not in ('failure', 'error', 'skipped') and 'rerun' not in name
                and 'flaky' not in name and 'retry' not in name,
                'JUnit contains unsuccessful or retried execution')
    for suite in root.iter('testsuite'):
        require(int(suite.get('tests', '-1')) == len(list(suite.iter('testcase'))) and
                all(int(suite.get(key, '0')) == 0 for key in ('failures', 'errors', 'skipped')),
                'JUnit suite counts differ')
    return {'junit': identity(path), 'executed_test_ids': sorted(actual),
            'executed_test_count': len(actual), 'exact_compiled_multiset': True, 'retry_count': 0}


def configure(run, target):
    global TARGET, OUT
    TARGET = Path(target).resolve(strict=True)
    OUT = run.output
    require(TARGET.is_absolute() and not OUT.is_relative_to(TARGET),
            "retained evidence must be independent of its Cargo target")
    run.summary.setdefault("preserved_bundles", [])


def capture(run, inventory, package, label):
    configure(run, run.summary["cargo_targets"]["native" if label.startswith("native-") else "default"])
    bundle = preserve_binaries(inventory, package, label)
    run.summary["preserved_bundles"].append(bundle)
    return bundle


def source_inventory(repo):
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"}
    def read(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], env=env)
    head = read("rev-parse", "HEAD").decode().strip()
    tree = read("rev-parse", "HEAD^{tree}").decode().strip()
    require(not read("status", "--porcelain=v1", "--untracked-files=all").strip(),
            "source must remain clean and committed")
    rows = []
    for record in read("ls-tree", "-rz", "--full-tree", head).split(b"\0"):
        if not record:
            continue
        header, relative = record.split(b"\t", 1)
        mode, kind, blob = header.decode().split()
        name = relative.decode("utf-8")
        rel = Path(name)
        require(not rel.is_absolute() and ".." not in rel.parts
                and rel.as_posix() == name and kind == "blob", "invalid source entry")
        path = repo / rel
        if mode == "120000":
            require(path.is_symlink(), "missing source symlink")
            raw = os.readlink(path).encode()
        else:
            require(mode in ("100644", "100755") and path.is_file()
                    and not path.is_symlink(), "missing source file")
            require(("100755" if path.stat().st_mode & 0o111 else "100644") == mode,
                    "source executable mode changed")
            raw = path.read_bytes()
        require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == blob,
                "source bytes differ from the committed Git object: " + name)
        rows.append({"path": name, "mode": mode, "blob": blob, "bytes": len(raw),
                     "sha256": hashlib.sha256(raw).hexdigest()})
    require(rows and len({r["path"] for r in rows}) == len(rows), "empty/duplicate source inventory")
    return {"commit": head, "tree": tree, "files": rows}


def archive_source(run, repo):
    inventory = source_inventory(repo)
    inventory_file = run.output / "source-inventory.json"
    put(inventory_file, (json.dumps(inventory, indent=2) + "\n").encode())
    destination = run.output / "source.tar"
    with destination.open("xb") as raw_archive:
        with tarfile.open(fileobj=raw_archive, mode="w") as archive:
            for row in inventory["files"]:
                info = tarfile.TarInfo("source/" + row["path"])
                info.uid = info.gid = info.mtime = 0
                if row["mode"] == "120000":
                    data = os.readlink(repo / row["path"]).encode()
                    info.type, info.mode, info.linkname = tarfile.SYMTYPE, 0o777, data.decode()
                    archive.addfile(info)
                else:
                    data = (repo / row["path"]).read_bytes()
                    info.size = len(data)
                    info.mode = 0o755 if row["mode"] == "100755" else 0o644
                    archive.addfile(info, io.BytesIO(data))
                require(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"],
                        "source changed while being archived")
        raw_archive.flush()
        os.fsync(raw_archive.fileno())
    syncdir(destination.parent)
    observed = {}
    with tarfile.open(destination, mode="r:") as archive:
        for member in archive:
            name = member.name.removeprefix("source/")
            require(member.name == "source/" + name and name not in observed,
                    "archive has an unexpected or duplicate source member")
            if member.issym():
                data, mode = member.linkname.encode(), "120000"
            else:
                require(member.isfile(), "archive has a non-source member")
                data = archive.extractfile(member).read()
                mode = "100755" if member.mode & 0o111 else "100644"
            observed[name] = (mode, len(data), hashlib.sha256(data).hexdigest())
    expected = {r["path"]: (r["mode"], r["bytes"], r["sha256"]) for r in inventory["files"]}
    require(observed == expected and source_inventory(repo) == inventory,
            "archive readback or source postflight differs")
    run.summary["source_retention"] = {"archive": identity(destination),
        "inventory": identity(inventory_file), "all_members_read_back": True,
        "behavioral_qualification_transferred": False}
    return run.summary["source_retention"]


def native_inventory(directory):
    rows = []
    for path in sorted(Path(directory).rglob("*")):
        require(not path.is_symlink(), "native output contains a symlink")
        if path.is_file():
            rows.append(identity(path))
    require(rows, "native output inventory is empty")
    return rows


def finish(run, repo, source_stage, native_before):
    require(source_stage.get("status") == "passed", "source archive was not admitted")
    retained = source_stage["result"]
    require(identity(retained["inventory"]["path"]) == retained["inventory"]
            and identity(retained["archive"]["path"]) == retained["archive"],
            "retained source evidence changed")
    expected = json.loads(Path(retained["inventory"]["path"]).read_bytes())
    require(source_inventory(repo) == expected, "source changed during qualification")
    for row in run.summary.get("formal_input_identities", {}).values():
        require(identity(row["path"]) == row, "formal oracle or native evidence changed")
    for bundle in run.summary.get("preserved_bundles", []):
        verify_preserved(bundle, False)
    if native_before is not None:
        require(native_inventory(run.output / "native") == native_before,
                "native output changed during consumer execution")
    return {"source_archive_verified": True,
            "all_retained_test_and_non_test_ELFs_verified": True,
            "retained_bundle_count": len(run.summary.get("preserved_bundles", [])),
            "native_artifacts_unchanged": native_before is not None,
            "historical_pass_transferred": False}
