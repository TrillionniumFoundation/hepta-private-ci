"""Exact source and byte custody for the separate rebuilt owner16 domain."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess


SOURCES = {
    "native15": ("ae39735ac801c33c2166f043ea1471c3c445460a", "6d15a6c7cb648af9e85418d3aa03f1260f77548c"),
    "native16": ("b762fa3f20ed78f6567b6fca68a2ca0524733fff", "9c670d2fb44b428f5e8d75a6558b803bcd5a8861"),
    "compiler": ("0de5657a80f96b138525ac7ee9ce11712a83a10d", "c5e625c6c4b891b5680bed16bc711d91337d7491"),
}
MODULES = (
    "seek_sequence", "utf8_boundaries", "utf8_prefix", "metric_tag", "markdown_location",
    "ascii_json_fragment", "uuid_matches", "template_parser", "template_render", "template_index",
    "prefix_match", "prefix_admission", "policy_summary", "network_domains", "allowed_prefixes",
    "command_dispatch",
)
RUSTC_SHA = "4a84e05991ad6f2a84c1361c29b52b38c390365bd1fc269b1936c88d482a8928"
WORKFLOW_RUNNER_SHA = "7ab4a3347ccd9486e0839fea7111dc41d13ea776757149f090bc8b34abeb2e32"
FROZEN_READER_SHA = "81bc4bda00cde1dde1466fa5283c4ff9a64510e3ffa5c6645a64e85c18cbb428"


def require(condition, message):
    if not condition:
        raise RuntimeError("source-qualified owner16: " + message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git_object(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def identity(info):
    return {"device": info.st_dev, "inode": info.st_ino, "mode": stat.S_IMODE(info.st_mode),
            "links": info.st_nlink, "bytes": info.st_size,
            "mtime_ns": info.st_mtime_ns, "ctime_ns": info.st_ctime_ns}


def regular(path, independent=False, contents=False):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "noncanonical file: " + str(path))
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    chunks, hash_value = [], hashlib.sha256()
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode), "not a regular file: " + str(path))
        require(not independent or before.st_nlink == 1, "hard-linked package input: " + str(path))
        while data := os.read(descriptor, 1024 * 1024):
            hash_value.update(data)
            if contents:
                chunks.append(data)
        after = os.fstat(descriptor)
        require(identity(before) == identity(after) == identity(path.lstat()),
                "file changed during complete read: " + str(path))
    finally:
        os.close(descriptor)
    row = {"path": str(path), "sha256": hash_value.hexdigest(), **identity(before)}
    return (row, b"".join(chunks)) if contents else row


def json_record(path):
    row, data = regular(path, contents=True)
    return row, json.loads(data)


def checked(path, expected, extent=None):
    row = regular(path)
    require(row["sha256"] == expected and (extent is None or row["bytes"] == extent),
            "recorded bytes differ: " + str(path))
    return row


def write_new(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(data)
    Path(path).chmod(0o644)
    return regular(path)


def tree_files(root, independent=False):
    root = Path(root)
    require(root.resolve(strict=True) == root and root.is_dir(), "noncanonical directory")
    files, directories = [], []
    for directory, names, leaves in os.walk(root, followlinks=False):
        names.sort()
        leaves.sort()
        for name in names:
            path = Path(directory) / name
            info = path.lstat()
            require(stat.S_ISDIR(info.st_mode) and not path.is_symlink(), "non-directory in package walk")
            directories.append(str(path.relative_to(root)))
        for name in leaves:
            path = Path(directory) / name
            files.append({"relative_path": str(path.relative_to(root)), **regular(path, independent=independent)})
    return {"directories": sorted(directories), "files": files}


def source_snapshot(root, role):
    root = Path(root).resolve(strict=True)
    revision, tree = SOURCES[role]
    environment = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"}

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], env=environment, timeout=30)

    require(git("rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines() == [revision, tree], "wrong published source")
    require(not git("status", "--porcelain=v1", "--untracked-files=all"), "published source is not clean")
    commit = git("cat-file", "commit", revision)
    require(git_object("commit", commit) == revision and commit.splitlines()[0] == ("tree " + tree).encode(),
            "raw publication commit differs")
    rows = []
    for entry in git("ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, object_id = metadata.decode().split()
        relative = os.fsdecode(name)
        path = root / relative
        require(kind == "blob" and mode in ("100644", "100755", "120000"), "unexpected Git source kind")
        if mode == "120000":
            info = path.lstat()
            require(stat.S_ISLNK(info.st_mode), "Git symlink changed")
            data = os.fsencode(os.readlink(path))
            row = {"path": str(path), "sha256": digest(data), **identity(info), "bytes": len(data),
                   "symlink_text": os.fsdecode(data)}
        else:
            row, data = regular(path, independent=True, contents=True)
            require(row["mode"] == (0o755 if mode == "100755" else 0o644), "Git regular-file mode differs")
        require(git_object("blob", data) == object_id, "physical source bytes differ from full Git tree")
        rows.append({"relative_path": relative, "git_mode": mode, "git_blob": object_id, **row})
    return {"role": role, "root": str(root), "revision": revision, "tree": tree,
            "raw_commit_hex": commit.hex(), "files": rows}


def workflow_evidence(root, role):
    root = Path(root).resolve(strict=True)
    record, result = json_record(root / "RESULT.json")
    count = 39 if role == "native15" else 41
    require(result["schema"] == "codex.hia.published-owner-original-workflow.v1"
            and result["profile"] == role and result["passed"] is True
            and result["executed_original_validation_blocks"] == count
            and result["original_budget_seconds"] == 3600 and result["elapsed_seconds"] <= 3600
            and result["runner_sha256"] == WORKFLOW_RUNNER_SHA
            and result["actual_ci_claimed"] is False, "original workflow campaign is not qualified")
    for field in ("source_bytes_and_identity_unchanged", "original_scripts_unchanged", "original_workflow_unchanged",
                  "runner_unchanged", "host_namespace_and_tmp_unchanged"):
        require(result[field] is True, "workflow custody field failed: " + field)
    require((result["source"]["commit"], result["source"]["tree"]) == SOURCES[role], "workflow source tuple differs")
    protected = [record]
    for row in result["steps"]:
        require(row["outcome"] == "success", "original workflow step did not pass")
        if row["kind"] != "original-shell":
            continue
        require(row["returncode"] == 0 and row["script_unchanged"] is True and row["timeout_cleanup"] is None,
                "original shell did not complete normally")
        script = root / "scripts" / f"{row['index']:03d}.sh"
        protected.append(checked(script, row["original_script_sha256"]))
        for stream in ("stdout", "stderr"):
            item = row["logs"][stream]
            protected.append(checked(item["path"], item["sha256"], item["bytes"]))
        namespace = row["namespace"]
        require(namespace["uid"] == namespace["euid"] == namespace["gid"] == 1000
                and namespace["user_namespace_unchanged"] is True and namespace["private_mount_namespace"] is True
                and int(namespace["cap_eff"], 16) == int(namespace["cap_prm"], 16) == int(namespace["cap_amb"], 16) == 0
                and namespace["temporary_filesystem"] == "private tmpfs"
                and namespace["temporary_capacity_bytes"] == 16 * 1024 ** 3
                and namespace["persistent_disk_or_reboot_qualification"] is False,
                "ordinary-user execution boundary differs")
    before_row, before = json_record(root / "SOURCE_BEFORE.json")
    after_row, after = json_record(root / "SOURCE_AFTER.json")
    require(before == after, "complete workflow source snapshots differ")
    protected.extend((before_row, after_row))
    return result, before, protected


def command_records(public):
    records = []
    for command in public["commands"]:
        require(command["returncode"] == 0 and command.get("timed_out", False) is False,
                "original public command did not complete")
        for name in ("stdout", "stderr"):
            row = command[name]
            records.append(checked(row["path"], row["sha256"], row["bytes"]))
    return records


def native_evidence(root, source, role):
    root, source = Path(root).resolve(strict=True), Path(source).resolve(strict=True)
    record, build = json_record(root / "build.json")
    count = 15 if role == "native15" else 16
    require(build["status"] == "built" and build["build_mode"] == "native-selfhost"
            and build["compiler_fixed_point"] is True, "normal native selfhost construction is required")
    require(tuple(build["modules"]) == MODULES[:count] and tuple(build["toolchain"]["modules"]) == MODULES[:count]
            and build["toolchain"]["revision"] == SOURCES["compiler"][0], "wrong native module/compiler tuple")
    generations = build["bootstrap_generations"]
    require(len(generations) == 3 and {row["produced_sha256"] for row in generations} == {build["compiler_sha256"]},
            "B1/B2/B3 are not one fixed point")
    for field, name in (("toolchain_lock_sha256", "hia/toolchain.json"), ("build_driver_sha256", "hia/build.py"),
                        ("cargo_helper_sha256", "hia/cargo_build.rs")):
        checked(source / name, build[field])
    inventory = tree_files(root, independent=True)
    require(len(inventory["files"]) == (204 if count == 15 else 216), "complete native artifact count differs")
    by_name = {row["relative_path"]: row for row in inventory["files"]}
    seed = build["bootstrap_seed"]
    require(seed["ok"] is True and seed["seed_only"] is True
            and seed["output"] == str(root / "bootstrap/B0.so")
            and by_name["bootstrap/B0.so"]["sha256"] == seed["artifact_sha256"]
            and by_name["bootstrap/B0.so"]["bytes"] == seed["artifact_bytes"], "bootstrap seed bytes differ")
    previous = seed["artifact_sha256"]
    for index, generation in enumerate(generations, 1):
        stem = f"bootstrap/B{index}"
        image = by_name[stem + ".image.bin"]
        source_input = by_name[stem + ".input.bin"]
        require(generation["case"] == f"B{index}" and generation["status"] == "returned"
                and generation["abi_status"] == 0 and generation["source_unchanged"] is True
                and not generation["forbidden_compiler_modules_loaded"]
                and generation["format"] == ("seed-shared" if index == 1 else "flat-x86-64")
                and generation["artifact_sha256"] == previous
                and generation["produced_image"] == image["path"]
                and generation["produced_sha256"] == image["sha256"]
                and generation["produced_bytes"] == image["bytes"]
                and generation["input_sha256"] == generation["source_sha256"] == seed["source_sha256"] == source_input["sha256"]
                and generation["input_bytes"] == source_input["bytes"], "physical bootstrap chain differs")
        previous = image["sha256"]
    for name, module in build["modules"].items():
        checked(source / "hia" / (name + ".hepta"), module["source_sha256"])
        link = module["codex_link_abi"]
        require(link["symbol"] == "codex_hia_" + name and not link["undefined_symbols"], "native symbol/import profile differs")
        for field in ("archive", "object", "library"):
            require(by_name[link[field]]["sha256"] == link[field + "_sha256"], "native product bytes differ")
        require(by_name[name + ".so"]["sha256"] == module["library_sha256"], "native inspection library differs")
        compilation = module["compilation"]
        require(compilation["status"] == "returned" and compilation["abi_status"] == 0
                and compilation["source_unchanged"] is True and not compilation["forbidden_compiler_modules_loaded"]
                and compilation["format"] == "flat-x86-64"
                and compilation["artifact_sha256"] == build["compiler_sha256"]
                and compilation["produced_image"] == str(root / (name + ".o"))
                and compilation["produced_sha256"] == by_name[name + ".o"]["sha256"]
                and compilation["produced_bytes"] == by_name[name + ".o"]["bytes"], "module was not produced by admitted B3")
    return build, inventory, record


def recheck(records):
    for expected in records:
        actual = regular(expected["path"], independent=expected["links"] == 1)
        require(actual == {key: expected[key] for key in actual},
                "full bytes or physical custody changed: " + expected["path"])
