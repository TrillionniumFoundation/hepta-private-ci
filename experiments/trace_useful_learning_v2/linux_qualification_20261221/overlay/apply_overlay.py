#!/usr/bin/env python3
"""Assemble exact reviewed 9A+9B source in a new directory; never run Rust."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import resource
import stat
import subprocess
import sys
import tarfile
import time

ARCHIVE_BYTES = 89845216
ARCHIVE_SHA = "48df64144d0e5d1796778794c5f2c672e536cb67df48d93228eea3ca3b76bdc7"
STAGES = [
    ("baseline", "manifests/00_baseline_ee850.json", 4207075,
     "c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3",
     "ee850c3f8d29da5bac7260d9399b173acfb3f6f8",
     "0040786aab89b22d17cdd5331437fe5abdd838ad", 13585),
    ("after_9a", "manifests/01_after_9a_5729.json", 4085994,
     "228ed3829f223e6ba63c590d6cf69fb7e6385e97f19aea488caae00158d25201",
     "5729c54b10935e7030c2d6b58b2fa47c6c72dc8b",
     "c08390009d692f44e1f194abfd721649198aba5d", 13590),
    ("after_9b", "manifests/02_after_9b_8a93.json", 4087202,
     "11a9356ee2254a8b445de2142329eebde4c285c76e77bc8605bfed14ee793a94",
     "8a93482db2f40823ed85ddbdb7a16adedb122411",
     "0c6ac7368da92e1b0d6964357a185526cdf1ad88", 13594),
]
PATCHES = [
    ("patches/01_published_parent_9a.patch", 67754,
     "ab8a714f2c0b955c5385b8b1241fbc16446730c4b215f3e1d76f228ad0f5295b"),
    ("patches/02_fixed_anchor_state_9b.patch", 46380,
     "f82744d62bc2d2af1be09a6f2e6210801766714e8262739b8343170eb274c8a3"),
]
PROTECTED_ROOTS = [
    "/home/qian-qi/hepta-linux-combination-d01ae8c518bc-rog-v1",
    "/home/qian-qi/hepta-linux-combination-d01ae8c518bc-v1",
    "/private/tmp/hepta-published-parent-d01ae8c518bc",
    "/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc",
    "/private/tmp/hepta-ridge-joint-test-d01ae8c518bc",
]

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical_name(name):
    require(isinstance(name, str) and name and "\0" not in name and "\\" not in name,
            "invalid path spelling")
    p = PurePosixPath(name)
    require(not p.is_absolute() and name == p.as_posix(), "noncanonical path: " + name)
    require(all(x not in (".", "..", ".git") for x in p.parts), "unsafe path: " + name)
    return name

def pinned_bytes(path, length, digest):
    require(stat.S_ISREG(path.lstat().st_mode), "not a regular input: " + str(path))
    data = path.read_bytes()
    require(len(data) == length and sha(data) == digest, "input pin mismatch: " + str(path))
    return data

def read_manifest(package, spec):
    label, rel, size, digest, tree, codex, count = spec
    document = json.loads(pinned_bytes(package / rel, size, digest))
    require(document.get("tree", document.get("combined_tree")) == tree,
            "manifest tree mismatch: " + label)
    if "codex_tree" in document:
        require(document["codex_tree"] == codex, "manifest codex tree mismatch")
    result = {}
    for e in document["entries"]:
        p = canonical_name(e["path"])
        require(p not in result, "duplicate inventory entry: " + p)
        require(e["type"] == "blob" and e["mode"] in ("100644", "100755", "120000"),
                "unsupported source object")
        result[p] = {
            "path": p, "mode": e["mode"], "bytes": e["bytes"], "sha256": e["sha256"],
            "blob": e.get("blob", e.get("git_blob_sha1")),
        }
    require(len(result) == count, "manifest path count mismatch: " + label)
    return result

def data_identity(data):
    return len(data), sha(data), hashlib.sha1(
        b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def require_data(data, entry):
    require(data_identity(data) == (entry["bytes"], entry["sha256"], entry["blob"]),
            "source content mismatch: " + entry["path"])

def archive_hash(raw):
    raw.seek(0)
    digest = hashlib.sha256()
    length = 0
    while block := raw.read(1024 * 1024):
        length += len(block)
        digest.update(block)
    require(length == ARCHIVE_BYTES and digest.hexdigest() == ARCHIVE_SHA,
            "baseline archive identity mismatch")
    raw.seek(0)

def preflight_tar(tf, inventory):
    seen = set()
    found = {}
    dirs = set()
    for m in tf.getmembers():
        name = canonical_name(m.name.rstrip("/") if m.isdir() else m.name)
        require(name not in seen, "duplicate archive member: " + name)
        seen.add(name)
        if m.isdir():
            dirs.add(name)
            continue
        require(name in inventory, "unlisted archive file: " + name)
        e = inventory[name]
        if m.issym():
            require(e["mode"] == "120000", "unexpected archive symlink")
            target = m.linkname
            require(target and not target.startswith("/") and "\0" not in target
                    and "\\" not in target, "unsafe symlink target")
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), target))
            require(resolved in inventory and inventory[resolved]["mode"] != "120000",
                    "symlink target must be an in-tree regular source")
            require_data(target.encode("utf-8"), e)
        else:
            require(m.isfile() and not m.islnk() and e["mode"] != "120000",
                    "unsupported archive member")
            require(m.size == e["bytes"], "archive file length mismatch")
            require(bool(m.mode & 0o111) == (e["mode"] == "100755"),
                    "archive execute mode mismatch")
            with tf.extractfile(m) as f:
                require_data(f.read(), e)
        found[name] = m
    require(set(found) == set(inventory), "archive inventory incomplete")
    links = {p for p, e in inventory.items() if e["mode"] == "120000"}
    require(links == {"codex-rs/vendor/bubblewrap/LICENSE"}, "unexpected link roster")
    for name in seen:
        require(not any(parent.as_posix() in links for parent in PurePosixPath(name).parents),
                "archive writes below a symlink")
    require(len(seen) == 15313 and len(dirs) == 1728, "archive member roster changed")
    return found

def reject_symlink_ancestors(path):
    for p in [path, *path.parents]:
        if p.exists() or p.is_symlink():
            require(not p.is_symlink(), "symlink ancestor: " + str(p))

def check_output(output, package, archive):
    require(output.is_absolute() and str(output) == os.path.normpath(str(output)),
            "output must be an absolute canonical path")
    reject_symlink_ancestors(output)
    require(not os.path.lexists(output), "output must not exist; never resume in place")
    require(output.parent.is_dir(), "create the intended parent directory explicitly first")
    protected = [Path(p) for p in PROTECTED_ROOTS] + [package, archive.parent]
    for p in protected:
        p = p.resolve()
        require(not output.is_relative_to(p) and not p.is_relative_to(output),
                "output overlaps protected source/input: " + str(p))

def extract_source(tf, found, inventory, source):
    source.mkdir(mode=0o700)
    for name in sorted(inventory):
        e = inventory[name]
        dest = source / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if e["mode"] == "120000":
            continue
        with tf.extractfile(found[name]) as incoming, dest.open("xb") as outgoing:
            while block := incoming.read(1024 * 1024):
                outgoing.write(block)
        dest.chmod(0o755 if e["mode"] == "100755" else 0o644)
    for name in sorted(inventory):
        if inventory[name]["mode"] == "120000":
            (source / name).symlink_to(found[name].linkname)

def verify_worktree(source, inventory, allow_git):
    found = {}
    def visit(directory, rel):
        for child in sorted(os.scandir(directory), key=lambda c: c.name):
            name = (rel + "/" if rel else "") + child.name
            if allow_git and not rel and child.name == ".git":
                require(child.is_dir(follow_symlinks=False), "unexpected .git object")
                continue
            info = child.stat(follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                visit(Path(child.path), name)
                continue
            require(name in inventory, "unexpected worktree file: " + name)
            e = inventory[name]
            if stat.S_ISLNK(info.st_mode):
                mode = "120000"
                data = os.readlink(child.path).encode("utf-8")
            else:
                require(stat.S_ISREG(info.st_mode), "special worktree object")
                mode = "100755" if info.st_mode & 0o111 else "100644"
                data = Path(child.path).read_bytes()
            require(mode == e["mode"], "worktree mode mismatch: " + name)
            require_data(data, e)
            found[name] = True
    visit(source, "")
    require(set(found) == set(inventory), "worktree path roster incomplete")

def git_environment():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_ATTR_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Hepta source assembly",
        "GIT_AUTHOR_EMAIL": "source-assembly@example.invalid",
        "GIT_COMMITTER_NAME": "Hepta source assembly",
        "GIT_COMMITTER_EMAIL": "source-assembly@example.invalid",
        "GIT_AUTHOR_DATE": "2026-12-21T00:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-12-21T00:00:00+00:00",
    })
    return env

def run_git(binary, source, args, result, data=None):
    argv = [binary, "-c", "core.autocrlf=false", "-c", "core.filemode=true",
            "-c", "core.attributesFile=/dev/null", "-c", "core.hooksPath=/dev/null",
            "-c", "commit.gpgsign=false", *args]
    completed = subprocess.run(argv, cwd=source, env=git_environment(), input=data,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
    out = completed.stdout.decode("utf-8", errors="strict")
    err = completed.stderr.decode("utf-8", errors="strict")
    result["git_commands"].append({"args": args, "exit_code": completed.returncode,
                                   "stdout": out, "stderr": err})
    require(completed.returncode == 0, "git operation failed: " + repr(args))
    return out.strip()

def verify_stage(git, source, spec, inventory, result):
    verify_worktree(source, inventory, allow_git=True)
    tree = run_git(git, source, ["write-tree"], result)
    codex = run_git(git, source, ["rev-parse", tree + ":codex-rs"], result)
    require(tree == spec[4] and codex == spec[5], "Git tree identity mismatch: " + spec[0])
    stage = {"name": spec[0], "tree": tree, "codex_tree": codex, "paths": len(inventory),
             "full_worktree_bytes_modes_blobs_verified": True}
    result["verified_stages"].append(stage)
    print(json.dumps({"stage": stage}), flush=True)

def write_json_absent(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2, sort_keys=True)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--git", default="/usr/bin/git")
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    package = Path(__file__).resolve().parent
    output = args.output
    start = time.monotonic()
    result = {"schema": "hepta.9ab.overlay.assembly.v1", "completed": False,
              "mode": "preflight-only" if args.preflight_only else "source-assembly",
              "python": sys.version, "python_executable": sys.executable,
              "script_sha256": sha(Path(__file__).read_bytes()),
              "source_qualification_only": True,
              "rust_builds_or_tests_executed": False,
              "published_or_installed_parent_claim": False,
              "git_commands": [], "verified_stages": []}
    created = False
    try:
        require(args.baseline_archive.is_absolute(), "archive path must be absolute")
        reject_symlink_ancestors(args.baseline_archive)
        check_output(output, package, args.baseline_archive)
        inventories = [read_manifest(package, s) for s in STAGES]
        patches = [pinned_bytes(package / p, n, h) for p, n, h in PATCHES]
        result["input_archive"] = {"path": str(args.baseline_archive),
                                   "bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA}
        result["input_manifests"] = [{"path": s[1], "bytes": s[2], "sha256": s[3]}
                                    for s in STAGES]
        result["input_patches"] = [{"path": p, "bytes": n, "sha256": h} for p, n, h in PATCHES]
        with args.baseline_archive.open("rb") as raw:
            require(stat.S_ISREG(os.fstat(raw.fileno()).st_mode), "archive not regular")
            archive_hash(raw)
            with tarfile.open(fileobj=raw, mode="r:gz") as tf:
                members = preflight_tar(tf, inventories[0])
                result["baseline_archive_members_verified"] = 15313
                result["baseline_source_paths_verified"] = len(members)
                if not args.preflight_only:
                    check_output(output, package, args.baseline_archive)
                    output.mkdir(mode=0o700)
                    created = True
                    source = output / "source"
                    extract_source(tf, members, inventories[0], source)
            archive_hash(raw)
            if not args.preflight_only:
                verify_worktree(source, inventories[0], allow_git=False)
                result["git_version"] = run_git(args.git, source, ["--version"], result)
                run_git(args.git, source,
                        ["init", "--quiet", "--template=", "--object-format=sha1",
                         "--initial-branch=overlay-baseline"], result)
                names = b"".join(p.encode("utf-8") + b"\0" for p in sorted(inventories[0]))
                run_git(args.git, source,
                        ["add", "--force", "--pathspec-from-file=-", "--pathspec-file-nul"],
                        result, names)
                verify_stage(args.git, source, STAGES[0], inventories[0], result)
                commit = run_git(args.git, source,
                                 ["commit-tree", STAGES[0][4], "-m",
                                  "Local immutable input snapshot; no upstream ancestry claim"],
                                 result)
                run_git(args.git, source, ["update-ref", "refs/heads/overlay-baseline", commit], result)
                result["local_snapshot_commit"] = commit
                result["local_snapshot_is_not_upstream_commit"] = True
                for number, patch in enumerate(patches, 1):
                    run_git(args.git, source, ["apply", "--check", "--index", "--binary", "-"],
                            result, patch)
                    run_git(args.git, source, ["apply", "--index", "--binary", "-"], result, patch)
                    verify_stage(args.git, source, STAGES[number], inventories[number], result)
                archive_hash(raw)
                result["output_source"] = str(source)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        result["wall_seconds"] = time.monotonic() - start
        result["self_cpu_seconds"] = usage.ru_utime + usage.ru_stime
        result["children_cpu_seconds"] = children.ru_utime + children.ru_stime
        result["completed"] = True
        if created:
            write_json_absent(output / "RESULT.json", result)
        print(json.dumps(result, indent=2, sort_keys=True), flush=True)
        return 0
    except Exception as exc:
        result["completed"] = False
        result["error_type"] = type(exc).__name__
        result["error"] = str(exc)
        result["wall_seconds"] = time.monotonic() - start
        if created:
            try:
                write_json_absent(output / "FAILED.json", result)
            except Exception as logging_error:
                result["failure_record_error"] = str(logging_error)
        print(json.dumps(result, indent=2, sort_keys=True), flush=True)
        return 1

if __name__ == "__main__":
    sys.exit(main())
