"""Materialize a complete fixed Git tree without checkout filters or repository execution."""
import time
STARTED = time.monotonic_ns()
DEADLINE = time.monotonic() + 600
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import posixpath
import re
import shutil
import sys

ROOT = Path("/home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3")
if len(sys.argv) != 2:
    raise SystemExit("expected exact EXECUTION_BINDINGS SHA256")
raw_binding = (ROOT / "preparation_v1/EXECUTION_BINDINGS.json").read_bytes()
if sha256(raw_binding).hexdigest() != sys.argv[1]:
    raise SystemExit("execution binding identity mismatch")
binding = json.loads(raw_binding)
for name, pin in binding["files"].items():
    path = ROOT / name
    if path.resolve(strict=True) != path or sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
        raise SystemExit("pre-import preparation identity mismatch: " + name)
sys.path.insert(0, str(ROOT / "preparation_v1"))
from byte_inputs import (COMMIT, URL, GIT, PYTHON, TREE_LIMIT, FILE_LIMIT, COUNT_LIMIT,
    METADATA_LIMIT, require, check_time, write_json, safe_relative, source_identities,
    tree_identities, exact_patch, blob_id)
from owned_command import run, owned_bytes

WORK = ROOT / "materialization_v1"
TREE = ROOT / "isolated_checkout_v1"


class BlobSink:
    def __init__(self, sequence, groups, sizes, deadline):
        self.sequence, self.groups, self.sizes = sequence, groups, sizes
        self.deadline = deadline
        self.index = 0
        self.buffer = bytearray()
        self.remaining = None
        self.stream = None
        self.first_path = None
        self.link_bytes = bytearray()
        self.digest = self.git_digest = None
        self.rows = {}
        self.total = 0

    def start(self, header):
        fields = header.decode("ascii").split(" ")
        require(self.index < len(self.sequence) and len(fields) == 3, "blob_header")
        oid = self.sequence[self.index]
        require(fields == [oid, "blob", str(self.sizes[oid])], "blob_header_identity")
        self.remaining = self.sizes[oid]
        self.digest = sha256()
        self.git_digest = sha1(b"blob " + str(self.remaining).encode() + b"\0")
        self.first_path = next((r for r in self.groups[oid] if r["mode"] != "120000"), None)
        self.link_bytes = bytearray()
        if self.first_path is not None:
            path = TREE / self.first_path["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            self.stream = path.open("xb")

    def finish_object(self):
        oid = self.sequence[self.index]
        require(self.git_digest.hexdigest() == oid, "complete_git_blob_identity")
        if self.stream is not None:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()
            self.stream = None
        for row in self.groups[oid]:
            check_time(self.deadline)
            path = TREE / row["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            if row["mode"] == "120000":
                data = (TREE / self.first_path["path"]).read_bytes() if self.first_path else bytes(self.link_bytes)
                require(len(data) <= 4096, "symlink_target_size")
                target = data.decode("utf-8", "strict")
                require(target and "\x00" not in target and not target.startswith("/"), "relative_symlink")
                combined = posixpath.normpath(str(PurePosixPath(row["path"]).parent / target))
                require(combined != ".." and not combined.startswith("../"), "symlink_stays_in_tree")
                os.symlink(target, path)
            else:
                if row is not self.first_path:
                    with (TREE / self.first_path["path"]).open("rb") as source, path.open("xb") as dest:
                        while data := source.read(1024 * 1024):
                            check_time(self.deadline)
                            dest.write(data)
                        dest.flush()
                        os.fsync(dest.fileno())
                path.chmod(0o700 if row["mode"] == "100755" else 0o600)
            self.rows[row["path"]] = {"mode": row["mode"], "git_blob": oid,
                "bytes": self.sizes[oid], "sha256": self.digest.hexdigest()}
            self.total += self.sizes[oid]
            require(self.total <= TREE_LIMIT, "materialized_tree_limit")
        self.index += 1
        self.remaining = None

    def feed(self, chunk):
        self.buffer.extend(chunk)
        while self.buffer:
            check_time(self.deadline)
            if self.remaining is None:
                index = self.buffer.find(b"\n")
                if index < 0:
                    require(len(self.buffer) < 100, "bounded_blob_header")
                    break
                header = bytes(self.buffer[:index])
                del self.buffer[:index + 1]
                self.start(header)
            if self.remaining:
                size = min(self.remaining, len(self.buffer))
                data = bytes(self.buffer[:size])
                del self.buffer[:size]
                self.digest.update(data)
                self.git_digest.update(data)
                if self.stream is None:
                    self.link_bytes.extend(data)
                    require(len(self.link_bytes) <= 4096, "bounded_symlink_bytes")
                else:
                    self.stream.write(data)
                self.remaining -= size
                if self.remaining:
                    break
            if self.remaining == 0:
                if not self.buffer:
                    break
                require(self.buffer[0] == 10, "blob_delimiter")
                del self.buffer[0]
                self.finish_object()

    def finish(self):
        require(self.index == len(self.sequence) and not self.buffer and self.remaining is None,
                "complete_blob_batch")

    def close(self):
        if self.stream is not None:
            try:
                self.stream.flush()
                os.fsync(self.stream.fileno())
            finally:
                self.stream.close()
                self.stream = None


def main():
    started = STARTED
    deadline = DEADLINE
    WORK.mkdir(mode=0o700)
    logs, empty, repo = WORK / "commands", WORK / "empty_hooks_and_template", WORK / "objects.git"
    env = {}
    before = None
    result = {"schema": "ndu.hia.full-parent-materialization.v2", "passed": False,
              "parent_commit": COMMIT, "repository": URL, "first_error": None}
    def git(label, args, data=b"", sink=None, cap=METADATA_LIMIT):
        command = [str(GIT), "-c", "gc.auto=0", "-c", "maintenance.auto=false",
                   "-c", "core.hooksPath=" + str(empty), "-c", "core.fsmonitor=false"]
        if label != "normal_ref" and label != "init":
            command += ["--git-dir=" + str(repo)]
        return run(command + args, WORK, env, logs, label, deadline, cap,
                   data, sink, repo if repo.exists() else None, 1536 * 1024 ** 2)
    try:
        require(Path(sys.executable).resolve() == PYTHON, "fixed_preparation_python")
        require(ROOT.resolve(strict=True) == ROOT and not os.path.lexists(TREE), "fresh_materialization_tree")
        before = source_identities(binding, deadline)
        result["source_identities_before"] = before
        require(shutil.disk_usage(ROOT).free >= 5 * 1024 ** 3, "starting_free_bytes")
        TREE.mkdir(mode=0o700)
        logs.mkdir(mode=0o700)
        empty.mkdir(mode=0o700)
        env.update(os.environ)
        forbidden = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                     "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")
        require(not any(name in env for name in forbidden) and
                not any(name.startswith("GIT_TRACE") for name in env), "normal_git_environment")
        env["GIT_TERMINAL_PROMPT"] = "0"
        ref = git("normal_ref", ["ls-remote", "--exit-code", URL, "HEAD"])["stdout"]
        require(re.fullmatch(rb"[0-9a-f]{40}\tHEAD\n", ref) is not None, "normal_ref_receipt")
        result["observed_remote_HEAD"] = ref.decode("ascii").split()[0]
        git("init", ["init", "--bare", "--object-format=sha1", "--template=" + str(empty), str(repo)])
        git("fixed_fetch", ["fetch", "--no-tags", "--no-recurse-submodules", "--depth=1", URL, COMMIT])
        found = git("fetched_commit", ["rev-parse", "--verify", "FETCH_HEAD^{commit}"])["stdout"]
        require(found == (COMMIT + "\n").encode(), "fixed_commit_fetched")
        raw_commit = git("commit_object", ["cat-file", "commit", COMMIT])["stdout"]
        require(sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest() == COMMIT,
                "raw_commit_identity")
        tree_oid = raw_commit.splitlines()[0].decode("ascii")
        require(re.fullmatch(r"tree [0-9a-f]{40}", tree_oid) is not None, "root_tree_oid")
        result["parent_tree"] = tree_oid[5:]
        listing = git("full_tree", ["ls-tree", "-r", "-z", "--full-tree", COMMIT])["stdout"]
        require(listing.endswith(b"\0"), "complete_tree_listing")
        groups, names = {}, set()
        for entry in listing[:-1].split(b"\0"):
            meta, raw_name = entry.split(b"\t", 1)
            mode, kind, oid = meta.decode("ascii").split(" ")
            name = raw_name.decode("utf-8", "strict")
            safe_relative(name)
            require(len(raw_name) <= 4096 and name not in names, "unique_bounded_path")
            require(kind == "blob" and mode in ("100644", "100755", "120000")
                    and re.fullmatch("[0-9a-f]{40}", oid) is not None, "supported_complete_tree_entry")
            names.add(name)
            groups.setdefault(oid, []).append({"path": name, "mode": mode})
        require(0 < len(names) <= COUNT_LIMIT, "complete_tree_count")
        for name in names:
            require(not any(str(p) in names for p in PurePosixPath(name).parents if str(p) != "."),
                    "no_leaf_parent_collision")
        sequence = list(groups)
        batch = ("\n".join(sequence) + "\n").encode()
        sizes_raw = git("blob_sizes", ["cat-file", "--batch-check"], batch)["stdout"].splitlines()
        require(len(sizes_raw) == len(sequence), "all_blob_sizes")
        sizes = {}
        for oid, raw in zip(sequence, sizes_raw):
            fields = raw.decode("ascii").split(" ")
            require(len(fields) == 3 and fields[:2] == [oid, "blob"] and fields[2].isascii()
                    and fields[2].isdecimal(), "blob_size_record")
            size = int(fields[2])
            require(0 <= size <= FILE_LIMIT, "bounded_blob")
            require(not any(row["mode"] == "120000" for row in groups[oid]) or size <= 4096,
                    "declared_symlink_size_bound")
            sizes[oid] = size
        require(sum(sizes[oid] * len(rows) for oid, rows in groups.items()) <= TREE_LIMIT, "full_tree_declared_size")
        sink = BlobSink(sequence, groups, sizes, deadline)
        stream_cap = sum(sizes.values()) + len(sequence) * 100
        git("complete_blobs", ["cat-file", "--batch"], batch, sink, stream_cap)
        parent = sink.rows
        tree_identities(TREE, parent, deadline)
        write_json(WORK / "PARENT_TREE_MANIFEST.json", parent)
        post = dict(parent)
        for row in binding["production"]:
            target = row["target"]
            source_bytes = (ROOT / row["candidate"]).read_bytes()
            if row["operation"] == "patch_fixed_base":
                require(parent[target]["git_blob"] == row["base_git_blob"], "reviewed_patch_base")
                original = (TREE / target).read_bytes()
                updated = exact_patch(original, (ROOT / row["patch"]).read_bytes(), target)
                require(updated == source_bytes, "patch_reconstruction_full_bytes")
                (TREE / target).unlink()
            else:
                require(target not in parent, "new_helper_absent_in_parent")
                updated = source_bytes
            from byte_inputs import write_new
            write_new(TREE / target, updated)
            (TREE / target).chmod(0o600)
            post[target] = {"mode": "100644", "bytes": len(updated),
                           "sha256": sha256(updated).hexdigest(), "git_blob": blob_id(updated)}
        tree_identities(TREE, post, deadline)
        after = source_identities(binding, deadline)
        require(before == after, "source_and_tools_unchanged")
        write_json(WORK / "PATCHED_TREE_MANIFEST.json", post)
        from byte_inputs import file_identity
        result.update({"parent_files": len(parent), "patched_files": len(post),
            "complete_parent_bytes": sum(r["bytes"] for r in parent.values()),
            "complete_patched_bytes": sum(r["bytes"] for r in post.values()),
            "patched_manifest": file_identity(WORK / "PATCHED_TREE_MANIFEST.json", deadline),
            "source_identities_before": before, "source_identities_after": after,
            "binding_sha256": sys.argv[1], "tree_root": str(TREE), "passed": True})
        require(owned_bytes(repo) <= 1536 * 1024 ** 2, "final_object_store_limit")
        check_time(deadline)
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        result["passed"] = False
    try:
        result["source_identities_after"] = source_identities(binding, deadline)
        require(before == result["source_identities_after"], "final_source_and_tools_unchanged")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        result["first_error"] = result["first_error"] or error
        result["final_identity_error"] = error
        result["passed"] = False
    result["elapsed_ns_before_receipt"] = time.monotonic_ns() - started
    write_json(WORK / "RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "parent_commit": COMMIT,
        "result": str(WORK / "RESULT.json")}, sort_keys=True), flush=True)
    check_time(deadline)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
