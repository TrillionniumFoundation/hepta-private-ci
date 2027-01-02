"""Exact fixed-checkout and additive source-capsule admission; no Rust execution."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

MAX_FILE = 64 * 1024**2
MAX_SOURCE = 3 * 1024**3
MAX_ENTRIES = 250_000


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def read(path, cap=MAX_FILE):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded regular input")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "input changed while read")
    require(len(raw) == before.st_size and len(raw) <= cap, "input size")
    return raw


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def git(base, *arguments):
    return subprocess.check_output(["git", "-C", str(base), *arguments], timeout=60)


def canonical_path(base, relative):
    require(isinstance(relative, str) and relative and "\0" not in relative, "source path")
    parts = Path(relative).parts
    require(not Path(relative).is_absolute() and ".." not in parts and ".git" not in parts, "confined path")
    path = base / relative
    require(path.parent.resolve().is_relative_to(base), "source parent containment")
    return path


def file_row(base, relative):
    path = canonical_path(base, relative)
    state = path.lstat()
    if stat.S_ISLNK(state.st_mode):
        raw = os.readlink(path).encode()
        mode = "120000"
    else:
        raw = read(path)
        mode = "100755" if state.st_mode & 0o111 else "100644"
    return {"path": relative, "mode": mode, "bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw)}


def fixed_tree(base):
    rows = {}
    for record in git(base, "ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if not record:
            continue
        metadata, name = record.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        require(kind == "blob" and mode in ("100644", "100755", "120000"), "no unbound submodules")
        relative = name.decode()
        require(relative not in rows, "unique Git source path")
        rows[relative] = {"mode": mode, "git_blob": oid}
    require(0 < len(rows) <= MAX_ENTRIES, "source entry cap")
    return rows


def inventory(base, expected):
    rows, total = [], 0
    for relative in sorted(expected):
        row = file_row(base, relative)
        want = expected[relative]
        for key in ("mode", "git_blob", "bytes", "sha256"):
            if key in want:
                require(row[key] == want[key], "source mismatch: " + relative + ":" + key)
        total += row["bytes"]
        require(total <= MAX_SOURCE, "complete source byte cap")
        rows.append(row)
    # Ignored runtime outputs are outside the source identity. Every unignored
    # new source must be one of the explicitly frozen capsule additions.
    extras = git(base, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
    require(all(not name or name.decode() in expected for name in extras), "unexpected new source")
    return rows



def prepare(base, capsule_file, plan, output):
    require(plan['status'] == 'frozen_for_root_review_and_single_execution', 'unbound draft is not executable')
    require(base.is_dir() and base == base.resolve(), 'canonical complete checkout')
    raw = read(capsule_file, 4 * 1024**2)
    require(sha(raw) == plan['source_capsule_sha256'], 'frozen capsule digest')
    capsule = strict_json(raw)
    require(capsule['schema'] == 'hepta.selected-lifecycle.source.r0', 'selected lifecycle capsule schema')
    require(capsule['base_revision'] == plan['fixed_source_commit'], 'fixed reviewed baseline')
    require(git(base, 'rev-parse', 'HEAD').decode().strip() == plan['fixed_source_commit'], 'fixed checkout commit')
    require(git(base, 'rev-parse', 'HEAD^{tree}').decode().strip() == plan['fixed_root_tree'], 'fixed complete tree')
    require(git(base, 'rev-parse', 'HEAD:codex-rs').decode().strip() == plan['fixed_codex_tree'], 'fixed Rust tree')
    require(not git(base, 'status', '--porcelain', '--untracked-files=normal'), 'complete clean original checkout')
    original = fixed_tree(base)
    before = inventory(base, original)
    save(output / 'SOURCE_BASELINE.json', before)
    save(output / 'INPUT_SOURCE_CAPSULE.json', raw)
    expected = {row['path']: row for row in before}
    parents = {}
    for row in capsule['before_files']:
        relative = row['path']
        require(relative not in parents and row['mode'] == '100644', 'unique complete original parent')
        data = row['content'].encode()
        require(len(data) == row['bytes'] and sha(data) == row['sha256'] and blob(data) == row['git_blob'],
                'complete parent bytes')
        parents[relative] = {k: row[k] for k in ('mode', 'bytes', 'sha256', 'git_blob')}
    require(len(parents) == 8, 'three owned parents and five installed context files')
    paths = [row['path'] for row in capsule['files']]
    require(paths == sorted(set(paths)) == plan['allowed_overlay_paths'] and len(paths) == 19,
            'nineteen exact source inputs')
    mutable = set(plan['source_mutations']['allowed'])
    context = set(plan['immutable_context_paths'])
    require(len(mutable) == 14 and len(context) == 5 and not mutable & context
            and mutable | context == set(paths), 'fourteen owned and five immutable context files')
    require(capsule['owned_candidate_paths'] == sorted(mutable)
            and capsule['immutable_context_paths'] == sorted(context), 'exact source ownership scope')
    require(set(parents) <= set(paths) and context <= set(parents), 'complete parent namespace')
    require(sorted(set(paths) - set(parents)) == capsule['absent_paths']
            and len(capsule['absent_paths']) == 11, 'eleven genuinely new paths')
    for row in capsule['files']:
        path = canonical_path(base, row['path'])
        require(row['mode'] == '100644', 'reviewed regular source mode')
        if row['path'] in parents:
            actual = file_row(base, row['path'])
            require(all(actual[k] == v for k, v in parents[row['path']].items()), 'exact complete current parent')
        else:
            require(row['path'] not in original and not path.exists() and not path.is_symlink(),
                    'new source path absent')
        data = row['content'].encode()
        require(len(data) == row['bytes'] and sha(data) == row['sha256'] and blob(data) == row['git_blob'],
                'complete reviewed candidate bytes')
        if row['path'] in context:
            require(all(row[k] == parents[row['path']][k] for k in ('mode', 'bytes', 'sha256', 'git_blob')),
                    'installed Selection20 context already equals the actual qualified bytes')
    for row in capsule['files']:
        if row['path'] in context:
            continue
        path = canonical_path(base, row['path'])
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('wb' if row['path'] in parents else 'xb') as stream:
            stream.write(row['content'].encode())
            stream.flush()
            os.fsync(stream.fileno())
        path.chmod(0o644)
        expected[row['path']] = {k: row[k] for k in ('path', 'mode', 'bytes', 'sha256', 'git_blob')}
    after = inventory(base, expected)
    save(output / 'SOURCE_EXPECTED.json', after)
    save(output / 'SOURCE_BINDING.json', {
        'schema': 'hepta.selected-lifecycle.github-source-binding.r0', 'capsule_sha256': sha(raw),
        'fixed_commit': plan['fixed_source_commit'], 'fixed_codex_tree': plan['fixed_codex_tree'],
        'fixed_root_tree': plan['fixed_root_tree'], 'source_file_count': len(after),
        'source_input_count': 19, 'installed_owned_count': 14, 'immutable_context_count': 5,
        'full_parent_count': 8, 'absent_additions': 11, 'context_files_rewritten': 0,
        'source_bytes': sum(row['bytes'] for row in after), 'all_unlisted_tracked_paths_preserved': True,
        'Rust_builds': 0, 'tests': 0, 'HIA_compile_VM_native': 0})
    return after
