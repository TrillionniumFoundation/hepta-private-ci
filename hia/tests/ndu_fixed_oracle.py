"""Build the real, unchanged original NDU crate in its complete historical workspace."""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tomllib

from ndu_fixed_dependencies import freeze
from ndu_fixed_support import copy_frozen, execute, read_json, record, recheck, require, save

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
REVISION = "4bd130e540a0d4096271cf06c791eac6ce5df96d"
TREE = "080cefb71c9641be507cc8b6bd36c4e2ae1e1cd3"
LOCK_PATH = "codex-rs/Cargo.lock"
LOCK_SHA = "bf699857d7d4048658f96a6e00adfcf3f83deed981769368ca71af8f97b056b1"
TOOLCHAIN_SHA = "e8b379eaa492bf59d35187de269afd1c4f55d85e0322f6fea32803a3fec1a380"
OWNER = "codex-rs/hepta-ndu/src/fixed.rs"
OWNER_SHA = "f400db811f757422339f5800de2451a7250bc582726c70c617138461ea52ead2"


def git(root, *args):
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "-C", str(root), *args], env=env, timeout=180)


def complete_workspace_state(root):
    root = root.resolve(strict=True)
    current = ROOT.resolve(strict=True)
    require(not root.is_relative_to(current) and not current.is_relative_to(root),
            "original workspace must be separate from the current checkout")
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
            and git(root, "rev-parse", "HEAD").decode().strip() == REVISION
            and git(root, "rev-parse", "HEAD^{tree}").decode().strip() == TREE,
            "original workspace revision/tree differs")
    require(not git(root, "status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching")
            and not git(root, "ls-files", "--others", "-z"), "original workspace is not completely clean")
    files, total = [], 0
    for entry in git(root, "ls-tree", "-r", "-z", "--full-tree", "HEAD").split(b"\0"):
        if not entry:
            continue
        head, name = entry.split(b"\t", 1)
        mode, kind, expected = head.decode().split()
        name = os.fsdecode(name)
        require(kind == "blob" and mode in ("100644", "100755", "120000")
                and not Path(name).is_absolute() and ".." not in Path(name).parts,
                "unsupported original source entry")
        path = root / name
        before = path.lstat()
        if mode == "120000":
            require(stat.S_ISLNK(before.st_mode) and path.resolve().is_relative_to(root),
                    "original source symlink escapes its checkout")
            raw = os.fsencode(os.readlink(path))
        else:
            require(stat.S_ISREG(before.st_mode) and bool(before.st_mode & 0o111) == (mode == "100755"),
                    "original source file type/mode differs")
            raw = path.read_bytes()
        after = path.lstat()
        require((before.st_dev, before.st_ino, before.st_mode, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_mode, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                "original source changed while reading")
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(blob == expected, "actual original source bytes differ: " + name)
        files.append([name, mode, blob, hashlib.sha256(raw).hexdigest(), len(raw)])
        total += len(raw)
    require(files and record(root / LOCK_PATH)["sha256"] == LOCK_SHA
            and record(root / "codex-rs/rust-toolchain.toml")["sha256"] == TOOLCHAIN_SHA,
            "original lock or toolchain file changed")
    require(tomllib.loads((root / "codex-rs/rust-toolchain.toml").read_text())["toolchain"]["channel"] == "1.96.0",
            "original Rust channel differs")
    return {"root": str(root), "revision": REVISION, "tree": TREE, "files": len(files), "bytes": total,
            "cargo_lock_sha256": LOCK_SHA, "toolchain_sha256": TOOLCHAIN_SHA,
            "inventory_sha256": hashlib.sha256(json.dumps(files, separators=(",", ":")).encode()).hexdigest()}


def workspace_state(root):
    import historical_privacy_workspace as privacy
    if REVISION not in privacy.REVISIONS:
        return complete_workspace_state(root)
    require(privacy.selected(), "explicit canonical privacy workspace profile required")
    result = privacy.state(root, REVISION, TREE, ROOT, LOCK_PATH, LOCK_SHA,
                           "cargo_lock_sha256")
    require(record(root / "codex-rs/rust-toolchain.toml")["sha256"] == TOOLCHAIN_SHA,
            "original toolchain file changed")
    require(tomllib.loads((root / "codex-rs/rust-toolchain.toml").read_text())["toolchain"]["channel"] == "1.96.0",
            "original Rust channel differs")
    result["toolchain_sha256"] = TOOLCHAIN_SHA
    return result


def prepare_workspace(work, explicit, report, env):
    import historical_privacy_workspace as privacy

    if explicit is not None:
        root = explicit.resolve(strict=True)
    elif REVISION in privacy.REVISIONS:
        require(privacy.selected(), "explicit canonical privacy workspace profile required")
        root = work / "original-workspace"
        report["original_workspace_preparation"] = privacy.prepare_projected_workspace(
            ROOT, root, REVISION, TREE, env=env)
    else:
        require(git(ROOT, "rev-parse", REVISION + "^{tree}").decode().strip() == TREE,
                "missing original Git objects; fetch the declared --list-oracles input first")
        root = work / "original-workspace"
        require(not root.exists(), "preserve the prior original workspace")
        execute("original-worktree", ["git", "-C", str(ROOT), "worktree", "add", "--detach", str(root), REVISION],
                work, report, env, timeout=180)
    report["original_workspace_before"] = workspace_state(root)
    reference, proof = read_json(HERE / "fixtures/ndu_fixed_original.manifest.json")
    require(reference["revision"] == REVISION, "original source manifest revision differs")
    proofs = [proof]
    for name, row in reference["files"].items():
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts
                and name.startswith(("codex-rs/hepta-ndu/", "codex-rs/hepta-types/", "codex-rs/hepta-contracts/")),
                "original API reference path differs")
        actual, raw = record(root / path, row["sha256"], raw=True)
        require(actual["bytes"] == row["bytes"]
                and hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"],
                "original API Git blob differs")
        proofs.append(actual)
    require(record(root / OWNER)["sha256"] == OWNER_SHA, "original fixed-point API differs")
    return root, proofs


def acquire_target(target, identity):
    """Reject an unowned nonempty directory before even creating a lock file."""
    require(target.absolute() == target.resolve(), "target must use its real path")
    target.mkdir(parents=True, exist_ok=True)
    marker = target / ".ndu-original-target.json"
    entries = {path.name for path in target.iterdir()}
    if marker.name in entries:
        require(read_json(marker)[0] == identity, "target belongs to another source/toolchain")
    else:
        require(not entries, "refusing to adopt another task's nonempty target")
    descriptor = os.open(target / ".ndu-original-writer.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    lease = os.fdopen(descriptor, "a+b")
    try:
        require(os.fstat(lease.fileno()).st_nlink == 1, "target lock must be an independent inode")
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if marker.exists():
            require(read_json(marker)[0] == identity, "target belongs to another source/toolchain")
        else:
            require({path.name for path in target.iterdir()} == {".ndu-original-writer.lock"},
                    "target changed before acquiring its writer lease")
            save(marker, identity)
        return lease, record(marker)
    except BaseException:
        lease.close()
        raise


def build_original(work, rustc, report, explicit_workspace=None):
    """Return the real frozen CLI and a held target writer lease; never use a stub."""
    report.setdefault("commands", [])
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env.update(PYTHONDONTWRITEBYTECODE="1", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0")
    forbidden = [name for name in env if name.startswith("CARGO_PROFILE_")]
    require(not forbidden, "original Cargo profiles cannot be overridden")
    removed = []
    overrides = {"HIA_SOURCE", "HEPTA_SOURCE", "CODEX_HIA_NATIVE_LIB_DIR", "LD_PRELOAD", "LD_AUDIT",
                 "LD_LIBRARY_PATH", "LIBRARY_PATH", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS",
                 "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC_WRAPPER",
                 "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTFLAGS",
                 "CARGO_BUILD_TARGET", "CARGO_BUILD_TARGET_DIR", "CARGO_BUILD_INCREMENTAL", "CARGO_INCREMENTAL"}
    overrides.update(name for name in env if name.startswith("CARGO_TARGET_")
                     and name.endswith(("_RUSTFLAGS", "_LINKER", "_RUNNER")))
    for name in sorted(overrides):
        if name in env:
            removed.append(name)
            del env[name]
    report["original_environment"] = {"removed_override_keys": removed, "sandbox_flags_modified": False}
    root, proofs = prepare_workspace(work, explicit_workspace, report, env)
    rustup = shutil.which("rustup", path=env.get("PATH"))
    cargo_shim = shutil.which("cargo", path=env.get("PATH"))
    require(rustup and cargo_shim, "Rust toolchain resolver and Cargo are required")
    proofs.extend((record(Path(rustup).resolve()), record(Path(cargo_shim).resolve())))
    cargo_result = execute("resolve-cargo", [rustup, "which", "--toolchain", "1.96.0", "cargo"],
                           work, report, env, cwd=root / "codex-rs", timeout=30)
    cargo = Path(Path(cargo_result["stdout"]["path"]).read_text().strip()).resolve(strict=True)
    cargo_version_result = execute("original-cargo-version", [str(cargo), "--version"],
                                   work, report, env, cwd=root / "codex-rs", timeout=30)
    cargo_version = Path(cargo_version_result["stdout"]["path"]).read_text()
    require(cargo_version.startswith("cargo 1.96.0 "), "actual original Cargo version differs")
    if rustc is None:
        rustc = env.get("RUSTC")
    if rustc is None:
        resolved = execute("resolve-rustc", [rustup, "which", "--toolchain", "1.96.0", "rustc"],
                           work, report, env, cwd=root / "codex-rs", timeout=30)
        rustc = Path(resolved["stdout"]["path"]).read_text().strip()
    rustc = Path(rustc).resolve(strict=True)
    env["RUSTC"] = str(rustc)
    version_result = execute("original-rustc-version", [str(rustc), "-Vv"], work, report, env,
                             cwd=root / "codex-rs", timeout=30)
    version = Path(version_result["stdout"]["path"]).read_text()
    require("release: 1.96.0\n" in version and "host: x86_64-unknown-linux-gnu\n" in version,
            "actual original Rust version/host differs")
    sysroot_result = execute("original-sysroot", [str(rustc), "--print", "sysroot"], work, report, env,
                             cwd=root / "codex-rs", timeout=30)
    sysroot = Path(Path(sysroot_result["stdout"]["path"]).read_text().strip()).resolve(strict=True)
    require(sysroot == rustc.parent.parent and cargo.parent == rustc.parent, "actual compiler/Cargo layout differs")
    driver = list((sysroot / "lib").glob("librustc_driver*.so"))
    llvm = list((sysroot / "lib").glob("libLLVM*.so*"))
    standard = list((sysroot / "lib/rustlib/x86_64-unknown-linux-gnu/lib").glob("*.rlib"))
    cc = shutil.which("cc", path=env.get("PATH"))
    ld = shutil.which("ld", path=env.get("PATH"))
    require(driver and llvm and standard and cc and ld, "actual Rust/linker libraries are incomplete")
    tool_paths = {rustc, cargo, Path(cc).resolve(), Path(ld).resolve(), Path(sys.executable).resolve(),
                  *(path.resolve() for path in driver + llvm + standard)}
    proofs.extend(record(path) for path in sorted(tool_paths))
    target = Path(os.environ.get("HIA_NDU_ORACLE_CARGO_TARGET_DIR", str(work / "dependency-target"))).resolve()
    require(not any(target.is_relative_to(source) or source.is_relative_to(target)
                    for source in (ROOT.resolve(), root)), "NDU dependency target overlaps source")
    identity = {"schema": "codex.hia.ndu-original-target.v1", "original_revision": REVISION,
                "original_tree": TREE, "rustc_sha256": record(rustc)["sha256"]}
    lease, target_proof = acquire_target(target, identity)
    proofs.append(target_proof)
    try:
        env["CARGO_TARGET_DIR"] = str(target)
        metadata = execute("original-metadata", [str(cargo), "metadata", "--locked", "--format-version=1"],
                           work, report, env, cwd=root / "codex-rs", timeout=1200)
        built = execute("original-ndu-build", [str(cargo), "build", "--locked", "--lib", "-p", "codex-hepta-ndu",
                         "--jobs=1", "--message-format=json", "--target-dir", str(target)],
                        work, report, env, cwd=root / "codex-rs", timeout=1200)
        closure = freeze(built["stdout"]["path"], metadata["stdout"]["path"], root, target,
                         work / "frozen-dependencies")
        for row in closure["files"]:
            proofs.extend((row["source_identity"], row["frozen_identity"]))
        proofs.append(record(work / "frozen-dependencies/report.json"))
        fixture = copy_frozen(HERE / "fixtures/ndu_fixed_original_cli.rs", work / "original_ndu_oracle.rs")
        proofs.extend((fixture["source_identity"], fixture["frozen_identity"]))
        binary = work / "original-ndu-oracle"
        command = [str(rustc), "--edition=2024", "--crate-name=ndu_fixed_original", "-C", "opt-level=0",
                   "-C", "debuginfo=1", "-C", "debug-assertions=yes", "-C", "overflow-checks=yes",
                   "-C", "linker=" + cc, str(work / "original_ndu_oracle.rs"),
                   "-L", "dependency=" + str(work / "frozen-dependencies/deps"), "-o", str(binary)]
        for name, path in sorted(closure["roots"].items()):
            command += ["--extern", name + "=" + path]
        execute("original-direct-rustc", command, work, report, env, cwd=root / "codex-rs", timeout=180)
        copied = copy_frozen(binary, work / "original-ndu-oracle.frozen")
        proofs.extend((copied["source_identity"], copied["frozen_identity"]))
        for row in report["commands"]:
            proofs.extend((row["stdout"], row["stderr"], record(work / (row["label"] + ".command.json"))))
        require(workspace_state(root) == report["original_workspace_before"], "original source changed during build")
        recheck(proofs)
        report["original_compilation"] = {"source_revision": REVISION, "source_tree": TREE,
            "cargo_lock_sha256": LOCK_SHA, "rustc": str(rustc), "rustc_version": version,
            "cargo": str(cargo), "cargo_version": cargo_version, "target": str(target),
            "dependency_freeze": record(work / "frozen-dependencies/report.json"),
            "binary": copied, "actual_roots": closure["roots"], "unit_count": len(closure["units"]),
            "input_proofs": proofs, "profile": "original dev: opt0/debug1, debug assertions and overflow checks",
            "uses_original_public_crate_api": True, "replacement_types_or_errors": False,
            "candidate_arithmetic_or_HIA_bridge_linked": False}
        return {"binary": Path(copied["frozen"]), "root": root, "proofs": proofs, "lease": lease, "env": env}
    except BaseException:
        lease.close()
        raise


def recheck_original(original, report):
    result = recheck(original["proofs"])
    state = workspace_state(original["root"])
    require(state == report["original_workspace_before"], "original source changed during actual oracle invocation")
    report["original_workspace_after"] = state
    report["original_inputs_after"] = result
