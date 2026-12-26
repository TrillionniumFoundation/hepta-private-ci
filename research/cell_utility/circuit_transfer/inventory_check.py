"""Rebuild Git tree identities from metadata. No blob-content coverage inferred."""
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys

SNAPSHOTS = {
    "hepta-private-ci": [
        ("49b9125c1ada1a8ecf43be6065442b668c28d937", "cb25828265633589d7cc0daef9b9d0b5cd9c717d"),
        ("3de12b23387b5f40aa7c5dadafa63a1a75b669e3", "6e42bf9596da890c7759ac2317b22e266adda2a1")],
    "Trillionnium-Chain": [
        ("660e56ddb933c9a30740599d86ea932d07dc6f5e", "2cf04cbc100c84c59eb8c834532816dcbf116673"),
        ("a274332bda924f0296b45383e1a2964884ecf5d7", "da63b69ab2ab311f3c525d7d6c52fc88bd5a8b81")],
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(rows, expected):
    directories = {"": expected}
    children = defaultdict(list)
    files = {}
    seen = set()
    for path, mode, oid in rows:
        require(path and path not in seen, "duplicate path")
        seen.add(path)
        parent, _, name = path.rpartition("/")
        require(name and name not in (".", "..") and not path.startswith("/"), "invalid path")
        require(mode in ("040000", "100644", "100755", "120000"), "mode")
        if mode == "040000":
            directories[path] = oid
        else:
            files[path] = (mode, oid)
        name = name.encode()
        sort_key = name + (b"/" if mode == "040000" else b"")
        record = mode.lstrip("0").encode() + b" " + name + b"\0" + bytes.fromhex(oid)
        children[parent].append((sort_key, record))
    require(set(children) <= directories.keys(), "missing parent directory")
    for name, oid in directories.items():
        content = b"".join(row for _, row in sorted(children[name]))
        raw = b"tree %d\0" % len(content) + content
        require(sha1(raw).hexdigest() == oid, "Git tree differs: " + name)
    return files, len(directories)


def inventory(files, directories, revision):
    return dict(commit=revision[0], tree=revision[1], directories_including_root=directories,
                file_paths=len(files), unique_file_objects=len({v[1] for v in files.values()}),
                symlinks=sum(m == "120000" for m, _ in files.values()),
                by_top=Counter(p.split("/")[0] if "/" in p else "." for p in files),
                source_extensions=Counter(PurePosixPath(p).suffix for p in files if
                                          p.endswith((".rs", ".hia", ".py", ".md", ".toml"))))


def compare(revisions, both):
    first, second = both
    main, dev = first[0], second[0]
    return dict(main=inventory(*first, revisions[0]),
                research_base=inventory(*second, revisions[1]),
                added=len(dev.keys()-main.keys()), removed=len(main.keys()-dev.keys()),
                changed=sum(main[p] != dev[p] for p in main.keys() & dev.keys()))


def local(repo, commit):
    out = subprocess.check_output(["git", "--no-lazy-fetch", "-C", repo,
                                   "ls-tree", "-r", "-t", "-z", commit])
    for item in out.split(b"\0"):
        if item:
            meta, path = item.split(b"\t", 1)
            mode, _, oid = meta.decode().split()
            yield path.decode(), mode, oid


def report(args):
    result = {}
    for i, (name, revisions) in enumerate(SNAPSHOTS.items()):
        if len(args) == 2 and args[0] == "--metadata":
            def read(k):
                raw = json.loads((Path(args[1])/f"{k}{i}.json").read_bytes())
                return [line[:3] for line in raw]
            main, changed = read("tree"), read("changed")
            tops = {p.split("/")[0] for p, _, _ in changed}
            dev = [r for r in main if r[0].split("/")[0] not in tops] + changed
            inputs = [main, dev]
        else:
            inputs = [local(args[i], rev[0]) for rev in revisions]
        result[name] = compare(revisions, [verify(r, ref[1]) for r, ref in
                                           zip(inputs, revisions, strict=True)])
    return result


def refs(rows):
    pairs = sorted((k, v) for k, v, _ in rows)
    require(len(pairs) == len(set(k for k, _ in pairs)), "duplicate refs")
    raw = "".join(f"{k}\t{v}\n" for k, v in pairs).encode()
    return dict(visible=len(pairs), distinct_heads=len(set(v for _, v in pairs)),
                main=dict(pairs)["main"], names_and_commits_sha256=sha256(raw).hexdigest())


if __name__ == "__main__":
    print(json.dumps(report(sys.argv[1:]), ensure_ascii=False, sort_keys=True, indent=2))
