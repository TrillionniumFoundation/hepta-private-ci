"""Explicit canonical privacy projection of an otherwise exact historical tree.

The full old-checkout predicate is not executed by this profile. Protected old
bodies are never requested or materialized. Original Rust inputs and consumers
remain unchanged; the complete original tree is still accounted for by metadata.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import time

PROFILE = "canonical-privacy-projection-v1"
PROFILE_ENV = "HIA_HISTORICAL_WORKSPACE_PROFILE"
AUTHORITY = Path(__file__).resolve().parent / "fixtures/historical_privacy_authority.json"
AUTHORITY_BYTES = 141163
AUTHORITY_SHA256 = "0c7fe28ca73acb4cf201d45fc527977bc997f70c6d3d469639d9e844af3d249a"
PROTECTED_COUNT = 535
WITHDRAWN_COUNT = 55
REVISIONS = {
    "84bd4e794cc0a95d8a3caed2eaee9ad65b16d360": "69b894b9c881b4dfb1520d38f0e24e5d8929f1c1",
    "62b76a806dde2339e3771c7ba12bc41938b58255": "1cb0b46dbab076e75705e7e5da873f32f888da78",
    "4bd130e540a0d4096271cf06c791eac6ce5df96d": "080cefb71c9641be507cc8b6bd36c4e2ae1e1cd3",
}


def require(value, message):
    if not value:
        raise AssertionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    value = {}
    for name, item in pairs:
        require(name not in value, "duplicate privacy authority field")
        value[name] = item
    return value


def canonical_path(name):
    require(isinstance(name, str) and name and not Path(name).is_absolute()
            and ".." not in Path(name).parts and str(Path(name)) == name
            and not any(c in name for c in "\0\r\n\t"), "noncanonical Git path")
    return name


def authority(path=None):
    raw = Path(AUTHORITY if path is None else path).read_bytes()
    require(len(raw) == AUTHORITY_BYTES and sha(raw) == AUTHORITY_SHA256,
            "canonical privacy or independent backup authority differs")
    value = json.loads(raw, object_pairs_hook=unique_object)
    require(value["schema"] == "codex.hia.historical-privacy-authority.v1"
            and value["profile"] == PROFILE, "privacy profile differs")
    rows = value["protected_paths"]
    require(len(rows) == len({r["path"] for r in rows}) == PROTECTED_COUNT
            and sum(r["canonical"] is None for r in rows) == WITHDRAWN_COUNT,
            "complete unique protected population differs")
    for row in rows:
        name = canonical_path(row["path"])
        require(name.startswith(("evidence/", "qualification/", "research/", "scratch/", "tools/"))
                and not name.endswith((".rs", ".toml", ".py", ".sh", ".yml", ".yaml",
                                       ".hia", ".hepta", ".bzl", ".bazel"))
                and not Path(name).name.startswith("BUILD.")
                and Path(name).name not in ("Cargo.lock", "BUILD", "WORKSPACE",
                                           ".bazelrc", ".bazelversion"),
                "privacy population cannot be extended to production source")
        target = row["canonical"]
        require(target is None or (target["mode"] == "100644" and target["kind"] == "blob"
                and type(target["bytes"]) is int and 0 <= target["bytes"] <= 16 * 1024**2),
                "canonical public projection type or size differs")
    require({r["revision"]: r["tree"] for r in value["workspaces"]} == REVISIONS,
            "historical revision/tree authority differs")
    backup = value["independent_backup"]
    require(backup["strict_fsck"] is True and backup["independent_restore"] is True
            and backup["zero_bundle_prerequisites"] is True and backup["objects"] > 0,
            "independent full backup qualification required")
    return value


def selected():
    value = os.environ.get(PROFILE_ENV)
    require(value in (None, PROFILE), "unknown historical workspace profile")
    return value == PROFILE


def complete_object_metadata(command, environment, requested, result, deadline, sized):
    """Normalize only the exact no-lazy-fetch missing-object diagnostic."""
    require(isinstance(requested, bytes) and requested.endswith(b"\n")
            and len(requested) <= 4 * 1024**2, "bounded exact object metadata request")
    pending = requested[:-1].split(b"\n")
    require(0 < len(pending) <= 100000
            and all(len(oid) == 40 and all(c in b"0123456789abcdef" for c in oid)
                    for oid in pending), "exact hexadecimal object metadata request")
    parts, total = [], 0
    while True:
        require(len(result.stdout) <= 4 * 1024**2 and len(result.stderr) <= 1024**2,
                "bounded historical Git metadata")
        require(not result.stdout or result.stdout.endswith(b"\n"),
                "complete object metadata prefix")
        lines = result.stdout[:-1].split(b"\n") if result.stdout else []
        require(len(lines) <= len(pending), "ordered complete object metadata prefix")
        for oid, line in zip(pending, lines):
            fields = line.split(b" ")
            require(fields == [oid, b"missing"]
                    or (len(fields) == (3 if sized else 2) and fields[0] == oid
                        and fields[1] in (b"blob", b"tree", b"commit", b"tag")
                        and (not sized or fields[2].isdigit())),
                    "ordered complete object metadata prefix")
        if result.returncode == 0:
            require(len(lines) == len(pending), "complete object metadata response")
            parts.append(result.stdout)
            total += len(result.stdout)
            require(total <= 4 * 1024**2, "bounded historical Git metadata")
            return b"".join(parts)
        require(result.returncode == 128 and len(lines) < len(pending),
                "historical Git metadata command failed")
        oid = pending[len(lines)]
        expected = (b"warning: lazy fetching disabled; some objects may not be available\n"
                    b"fatal: could not fetch " + oid + b" from promisor remote\n")
        require(result.stderr == expected, "historical Git metadata command failed")
        # Only this next requested object is proven missing. Query the remaining
        # original requests; never infer their presence from another object's error.
        observed = result.stdout + oid + b" missing\n"
        parts.append(observed)
        total += len(observed)
        require(total <= 4 * 1024**2, "bounded historical Git metadata")
        pending = pending[len(lines) + 1:]
        if not pending:
            return b"".join(parts)
        remaining = deadline - time.monotonic()
        require(remaining > 0, "historical Git metadata deadline exhausted")
        result = subprocess.run(command, input=b"\n".join(pending) + b"\n",
                                env=environment, capture_output=True, timeout=remaining)


def git(root, *arguments, env=None, stdin=None, materialize=False):
    environment = dict(os.environ if env is None else env)
    for key in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                "GIT_CONFIG_PARAMETERS", "GIT_NO_LAZY_FETCH"):
        environment.pop(key, None)
    environment.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
                       GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
                       GIT_CONFIG_GLOBAL="/dev/null")
    if not materialize:
        environment["GIT_NO_LAZY_FETCH"] = "1"
    command = ["git", "--no-pager", "-c", "core.hooksPath=/dev/null",
               "-c", "gc.auto=0", "-c", "maintenance.auto=false",
               "-c", "core.fsmonitor=false", "-c", "core.autocrlf=false",
               "-c", "core.eol=lf", "-C", str(root), *arguments]
    deadline = time.monotonic() + 180
    result = subprocess.run(command, input=stdin, env=environment,
                            capture_output=True, timeout=180)
    if not materialize and arguments in (
            ("cat-file", "--batch-check=%(objectname) %(objecttype)"),
            ("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)")):
        return complete_object_metadata(command, environment, stdin, result, deadline,
                                        arguments[1].endswith("%(objectsize)"))
    require(result.returncode == 0, "historical Git command failed: " + " ".join(arguments[:2]))
    require(len(result.stdout) <= 4 * 1024**2 and len(result.stderr) <= 1024**2,
            "bounded historical Git metadata")
    return result.stdout


def tree_rows(raw):
    require(raw.endswith(b"\0"), "complete NUL-framed historical tree")
    rows, names = [], set()
    for entry in raw[:-1].split(b"\0"):
        header, encoded = entry.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = canonical_path(encoded.decode("utf-8"))
        require(name not in names and kind == "blob"
                and mode in ("100644", "100755", "120000")
                and len(oid) == 40 and all(c in "0123456789abcdef" for c in oid),
                "duplicate or unsupported historical Git leaf")
        names.add(name)
        rows.append({"path": name, "mode": mode, "kind": kind, "git_blob": oid})
    return rows


def governance(repo, value, env=None):
    pin = value["governance"]
    prior = None
    for step in pin["commits"]:
        require(prior is None or step["parent"] == prior, "privacy commit chain differs")
        raw = git(repo, "cat-file", "commit", step["revision"], env=env)
        header = raw.split(b"\n\n", 1)[0].splitlines()
        require(header[0].decode() == "tree " + step["tree"]
                and [r.decode()[7:] for r in header if r.startswith(b"parent ")] == [step["parent"]],
                "canonical privacy commit identity differs")
        difference = git(repo, "diff-tree", "--no-commit-id", "--no-renames", "--no-abbrev",
                         "-r", "--raw", "-z", step["parent"], step["revision"], env=env)
        require(sha(difference) == step["complete_raw_diff_sha256"],
                "complete canonical privacy diff differs")
        prior = step["revision"]
    require(prior == pin["canonical_revision"]
            and pin["commits"][-1]["tree"] == pin["canonical_tree"],
            "canonical privacy endpoint differs")
    current = {r["path"]: r for r in tree_rows(git(
        repo, "ls-tree", "-r", "-z", "--full-tree", pin["canonical_revision"], env=env))}
    for row in value["protected_paths"]:
        target = row["canonical"]
        require(current.get(row["path"]) == (None if target is None else
                {"path": row["path"], **{k: target[k] for k in ("mode", "kind", "git_blob")}}),
                "canonical protected leaf differs: " + row["path"])
    notice = current.get(pin["notice_path"])
    require(notice is not None and notice["git_blob"] == pin["notice_git_blob"],
            "canonical privacy notice differs")
    return pin


def projection(repo, revision, tree, value, env=None):
    choices = [r for r in value["workspaces"] if r["revision"] == revision and r["tree"] == tree]
    require(len(choices) == 1 and REVISIONS.get(revision) == tree, "unsupported historical tree")
    expected = choices[0]
    require(git(repo, "rev-parse", revision + "^{tree}", env=env).decode().strip() == tree,
            "original Git tree differs")
    raw = git(repo, "ls-tree", "-r", "-z", "--full-tree", revision, env=env)
    require(sha(raw) == expected["complete_tree_sha256"], "complete original Git population differs")
    rows = tree_rows(raw)
    require(len(rows) == expected["leaf_count"], "complete original population count differs")
    protected = {r["path"]: r["canonical"] for r in value["protected_paths"]}
    old = {r["path"]: r for r in expected["protected"]}
    require(len(old) == len(expected["protected"])
            and {r["path"] for r in rows if r["path"] in protected} == set(old),
            "historical protected population differs")
    projected = []
    for row in rows:
        name = row["path"]
        if name not in protected:
            projected.append(row)
            continue
        source = old[name]
        require((row["mode"], row["kind"], row["git_blob"])
                == (source["original_mode"], source["original_kind"], source["original_oid"]),
                "protected original object metadata differs")
        target = protected[name]
        if target is not None:
            projected.append({"path": name, **{k: target[k] for k in ("mode", "kind", "git_blob")}})
    return expected, rows, projected



def prefetch_projected_blobs(repo, projected, env=None):
    """Fetch only missing exact projected blobs, in bounded explicit batches."""
    oids = sorted({row["git_blob"] for row in projected})
    require(oids and len(oids) <= 100000, "bounded projected blob population")
    requested = ("\n".join(oids) + "\n").encode("ascii")
    require(len(requested) <= 4 * 1024**2, "bounded projected object request")
    def inspect():
        raw = git(repo, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                  env=env, stdin=requested)
        lines = raw.splitlines()
        require(len(lines) == len(oids), "complete projected object metadata")
        missing = []
        for oid, line in zip(oids, lines):
            fields = line.decode("ascii").split()
            require(fields and fields[0] == oid, "ordered projected object metadata")
            if fields == [oid, "missing"]:
                missing.append(oid)
            else:
                require(len(fields) == 3 and fields[1] == "blob"
                        and fields[2].isdigit() and int(fields[2]) <= 16 * 1024**2,
                        "projected object type or size differs")
        return missing
    missing = inspect()
    batches = []
    if missing:
        require(git(repo, "config", "--get", "remote.origin.promisor", env=env).strip() == b"true"
                and git(repo, "config", "--get", "remote.origin.partialclonefilter", env=env).strip() == b"blob:none",
                "missing projected blobs require the original blob:none promisor")
        for start in range(0, len(missing), 2048):
            batch = missing[start:start + 2048]
            payload = ("\n".join(batch) + "\n").encode("ascii")
            git(repo, "fetch", "--no-tags", "--no-write-fetch-head",
                "--recurse-submodules=no", "--filter=blob:none", "--stdin", "origin",
                env=env, stdin=payload, materialize=True)
            batches.append({"objects": len(batch), "request_sha256": sha(payload)})
    require(not inspect(), "all projected blobs must exist before checkout")
    return {"projected_unique_objects": len(oids), "missing_before": len(missing),
            "batch_limit": 2048, "fetch_batches": batches, "missing_after": 0,
            "requested_only_projected_oids": True}


def physical_leaf(root, row):
    path = root / row["path"]
    for parent in path.parents:
        if parent == root:
            break
        require(parent.is_dir() and not parent.is_symlink(), "historical source parent alias")
    identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
                          s.st_mtime_ns, s.st_ctime_ns)
    before = path.lstat()
    if row["mode"] == "120000":
        require(stat.S_ISLNK(before.st_mode) and path.resolve(strict=True).is_relative_to(root),
                "retained historical symlink escapes")
        raw = os.fsencode(os.readlink(path))
    else:
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and bool(before.st_mode & 0o111) == (row["mode"] == "100755"),
                "retained historical type or mode differs")
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            require(identity(os.fstat(stream.fileno())) == identity(before), "opened identity differs")
            raw = stream.read(16 * 1024**2 + 1)
            require(len(raw) == before.st_size <= 16 * 1024**2
                    and identity(os.fstat(stream.fileno())) == identity(before), "stable bounded source required")
    require(identity(path.lstat()) == identity(before), "source changed during read")
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(oid == row["git_blob"], "retained or canonical bytes differ: " + row["path"])
    return [row["path"], row["mode"], oid, sha(raw), len(raw)]


def state(root, revision, tree, current, lock_path, lock_sha, lock_key):
    value = authority()
    root, current = Path(root).resolve(strict=True), Path(current).resolve(strict=True)
    require(not root.is_relative_to(current) and not current.is_relative_to(root),
            "historical workspace must be independent of current source")
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
            and git(root, "rev-parse", "HEAD").decode().strip() == revision
            and git(root, "rev-parse", "HEAD^{tree}").decode().strip() == tree,
            "original HEAD or tree differs")
    governance(root, value)
    expected, original, projected = projection(root, revision, tree, value)
    index = git(root, "ls-files", "--stage", "-z").split(b"\0")[:-1]
    require(index == [(r["mode"] + " " + r["git_blob"] + " 0\t" + r["path"]).encode() for r in projected],
            "exact canonical projected index required")
    require(git(root, "ls-files", "-v", "-z").split(b"\0")[:-1]
            == [("H " + r["path"]).encode() for r in projected], "hidden sparse or assume-unchanged entry")
    wanted = {row["path"] for row in projected}
    for row in value["protected_paths"]:
        if row["path"] not in wanted:
            require(not os.path.lexists(root / row["path"]), "withdrawn or foreign protected path revived")
    observed = set()
    for base, directories, files in os.walk(root, followlinks=False):
        if Path(base) == root:
            directories[:] = [n for n in directories if n != ".git"]
            files = [n for n in files if n != ".git"]
        for name in directories + files:
            path = Path(base) / name
            if not path.is_dir() or path.is_symlink():
                observed.add(path.relative_to(root).as_posix())
    require(observed == wanted, "extra or missing projected input")
    bindings = [physical_leaf(root, row) for row in projected]
    require(sha((root / lock_path).read_bytes()) == lock_sha, "original locked dependency graph changed")
    protected = {r["path"]: r["canonical"] for r in value["protected_paths"]}
    for name, _, _, _, size in bindings:
        if name in protected:
            require(size == protected[name]["bytes"], "canonical public projection size differs")
    return {"schema": "codex.hia.canonical-privacy-workspace-state.v1", "profile": PROFILE,
            "root": str(root), "revision": revision, "tree": tree, "files": len(bindings),
            "bytes": sum(row[4] for row in bindings), lock_key: lock_sha,
            "inventory_sha256": sha(json.dumps(bindings, separators=(",", ":")).encode()),
            "complete_original_tree_files": len(original),
            "complete_original_tree_sha256": expected["complete_tree_sha256"],
            "protected_original_metadata": expected["protected"],
            "privacy_authority_sha256": AUTHORITY_SHA256,
            "independent_backup": value["independent_backup"],
            "original_complete_checkout_qualification": "not_executed",
            "canonical_privacy_projection_qualified": True,
            "protected_original_blob_content_requested": False,
            "backup_rebuilt_in_this_run": False}


def prepare_projected_workspace(repo, directory, revision, tree, env=None):
    value = authority()
    repo, directory = Path(repo).resolve(strict=True), Path(directory).absolute()
    require(directory.parent.resolve(strict=True) == directory.parent
            and not os.path.lexists(directory) and not directory.is_relative_to(repo)
            and not repo.is_relative_to(directory), "fresh independent workspace destination required")
    require(git(repo, "rev-parse", "--is-bare-repository", env=env).strip() == b"false",
            "preparation requires an owned checkout, never the qualified backup")
    governance(repo, value, env=env)
    expected, original, projected = projection(repo, revision, tree, value, env=env)
    git(repo, "worktree", "add", "--no-checkout", "--detach", str(directory), revision, env=env)
    require({p.name for p in directory.iterdir()} == {".git"}, "no historical bodies before projection")
    git(directory, "read-tree", "--empty", env=env)
    index = b"".join((r["mode"] + " " + r["git_blob"] + "\t" + r["path"] + "\0").encode() for r in projected)
    git(directory, "update-index", "-z", "--index-info", env=env, stdin=index)
    prefetched = prefetch_projected_blobs(repo, projected, env=env)
    git(directory, "checkout-index", "--all", env=env)
    return {"schema": "codex.hia.canonical-privacy-workspace-preparation.v1", "profile": PROFILE,
            "root": str(directory), "revision": revision, "tree": tree,
            "privacy_authority_sha256": AUTHORITY_SHA256,
            "complete_original_tree_sha256": expected["complete_tree_sha256"],
            "original_tree_files": len(original), "projected_files": len(projected),
            "projected_blob_prefetch": prefetched,
            "original_complete_checkout_qualification": "not_executed",
            "protected_original_blob_content_requested": False,
            "unqualified_until_state_verified": True}
