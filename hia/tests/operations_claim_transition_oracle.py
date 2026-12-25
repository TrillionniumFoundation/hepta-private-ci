"""Compile unchanged claim expressions and the complete frozen durable model."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import tarfile
import tomllib

ROOT = Path(__file__).resolve().parents[2]
REVISION = "62b76a806dde2339e3771c7ba12bc41938b58255"
TREE = "1cb0b46dbab076e75705e7e5da873f32f888da78"
LOCK_PATH = "codex-rs/Cargo.lock"
LOCK_SHA = "2d14717bd3f1c09d07a099bbb9e195f54aa4c85ec47a9d00d0b2610ea5782e7b"
ARCHIVE_SHA = "7d8503361c434056156948789f43c3c56dd4c06cbbb5b4260c2a7fec614390a6"
MANIFEST_SHA = "636d071b974df4c3aafb348d646c0e2836fb3a674f7854366932c166ffb975a4"
DEPENDENCY_MANIFEST_SHA = "9f10ef1592e236c35cbf3c01fdcb5c2840af485bc96120aad9668c6faf5cb01a"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def frozen_sources():
    directory = ROOT / "hia/tests/fixtures"
    archive = directory / "operations_claim_transition_original.tar.gz"
    manifest_path = directory / "operations_claim_transition_original.manifest.json"
    require(digest(archive.read_bytes()) == ARCHIVE_SHA, "original archive changed")
    require(digest(manifest_path.read_bytes()) == MANIFEST_SHA, "original manifest changed")
    manifest = json.loads(manifest_path.read_bytes())
    require(manifest["revision"] == REVISION, "original revision changed")
    expected = {row["path"]: row for row in manifest["files"]}
    require(len(expected) == len(manifest["files"]) == 4, "original inventory changed")
    sources, seen = {}, set()
    with tarfile.open(archive, "r:gz") as stream:
        for member in stream:
            require(member.isfile() and member.name in expected and member.name not in seen,
                    "unexpected original member")
            seen.add(member.name)
            require(not Path(member.name).is_absolute() and ".." not in Path(member.name).parts,
                    "invalid original member path")
            raw = stream.extractfile(member).read()
            row = expected[member.name]
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(len(raw) == row["bytes"] and digest(raw) == row["sha256"]
                    and blob == row["git_blob"], "original source differs: " + member.name)
            sources[Path(member.name).name] = raw
    require(seen == set(expected) and len(sources) == 4, "incomplete original archive")
    return sources, manifest, {str(archive): ARCHIVE_SHA, str(manifest_path): MANIFEST_SHA}


def complete_original_workspace_state(root):
    """Bind the complete historical checkout, including manifests and ignored files."""
    root = root.resolve(strict=True)
    require(not root.is_relative_to(ROOT.resolve()) and not ROOT.resolve().is_relative_to(root),
            "original workspace must be independent of the current checkout")
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")

    def git(*args):
        result = subprocess.run(["git", "-C", str(root), *args], env=env,
                                capture_output=True, check=True)
        return result.stdout

    require(git("rev-parse", "--show-toplevel").decode().strip() == str(root),
            "original workspace must be a checkout root")
    require(git("rev-parse", "HEAD").decode().strip() == REVISION
            and git("rev-parse", "HEAD^{tree}").decode().strip() == TREE,
            "original workspace revision or tree differs")
    require(not git("status", "--porcelain=v1", "--untracked-files=all", "--ignored=matching"),
            "original workspace must be clean, including ignored files")
    inventory = git("ls-tree", "-r", "-z", "--full-tree", "HEAD")
    bindings, total = [], 0
    for entry in inventory.split(b"\0"):
        if not entry:
            continue
        header, raw_name = entry.split(b"\t", 1)
        mode, kind, expected = header.decode().split()
        name = raw_name.decode()
        require(kind == "blob" and mode in ("100644", "100755", "120000")
                and not Path(name).is_absolute() and ".." not in Path(name).parts,
                "unsupported original workspace entry: " + name)
        path = root / name
        metadata = path.lstat()
        if mode == "120000":
            require(stat.S_ISLNK(metadata.st_mode) and path.resolve().is_relative_to(root),
                    "original workspace symlink escapes: " + name)
            raw = os.fsencode(os.readlink(path))
        else:
            require(stat.S_ISREG(metadata.st_mode)
                    and bool(metadata.st_mode & 0o111) == (mode == "100755"),
                    "original workspace file type or executable mode differs: " + name)
            raw = path.read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(actual == expected, "original workspace bytes differ: " + name)
        bindings.append([name, mode, actual, digest(raw), len(raw)])
        total += len(raw)
    require(bindings, "empty original workspace")
    require(digest((root / LOCK_PATH).read_bytes()) == LOCK_SHA,
            "original locked dependency graph changed")
    return dict(root=str(root), revision=REVISION, tree=TREE, files=len(bindings), bytes=total,
                workspace_lock_sha256=LOCK_SHA,
                inventory_sha256=digest(json.dumps(bindings, separators=(",", ":")).encode()))


def original_workspace_state(root):
    import historical_privacy_workspace as privacy
    if REVISION in privacy.REVISIONS:
        require(privacy.selected(), "explicit canonical privacy workspace profile required")
        return privacy.state(root, REVISION, TREE, ROOT, LOCK_PATH, LOCK_SHA,
                             "workspace_lock_sha256")
    return complete_original_workspace_state(root)


def prepare_original_workspace(work, explicit, report):
    import historical_privacy_workspace as privacy

    if explicit is not None:
        root = explicit.resolve(strict=True)
    elif REVISION in privacy.REVISIONS:
        require(privacy.selected(), "explicit canonical privacy workspace profile required")
        root = work / "original-workspace"
        report["original_workspace_preparation"] = privacy.prepare_projected_workspace(
            ROOT, root, REVISION, TREE, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
    else:
        root = work / "original-workspace"
        require(not root.exists(), "preserve the previous original workspace")
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
        tree = subprocess.run(["git", "-C", str(ROOT), "rev-parse", REVISION + "^{tree}"],
                              env=env, capture_output=True)
        require(tree.returncode == 0 and tree.stdout.decode().strip() == TREE,
                "missing original Git tree; explicitly prepare the declared historical workspace")
        command = ["git", "-C", str(ROOT), "worktree", "add", "--detach", str(root), REVISION]
        result = subprocess.run(command, env=env, capture_output=True)
        for stream in ("stdout", "stderr"):
            (work / ("workspace." + stream)).write_bytes(getattr(result, stream))
        report["original_workspace_preparation"] = dict(command=command, returncode=result.returncode,
                                                         network_fetch_allowed=False)
        require(result.returncode == 0,
                "original worktree creation failed; prepare all declared historical objects first")
    report["original_workspace"] = original_workspace_state(root)
    return root


def dependency_inputs(contract, original_root):
    specification = contract["original_dependency_manifest"]
    path = ROOT / specification["path"]
    raw = path.read_bytes()
    require(len(raw) == specification["bytes"]
            and digest(raw) == specification["sha256"] == DEPENDENCY_MANIFEST_SHA,
            "original dependency manifest changed")
    manifest = json.loads(raw)
    require(manifest["schema"] == "codex.hia.operations-claim-original-dependencies.v1"
            and manifest["revision"] == REVISION and len(manifest["files"]) == 114,
            "original dependency authority changed")
    inputs = {str(path): digest(raw)}
    for name, row in manifest["files"].items():
        require(name.startswith(("codex-rs/hepta-types/", "codex-rs/hepta-contracts/"))
                and ".." not in Path(name).parts, "unexpected original dependency path")
        source = original_root / name
        raw = source.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"]
                and blob == row["git_blob"], "original dependency source changed: " + name)
        inputs[str(source)] = row["sha256"]
    lock = original_root / LOCK_PATH
    require(digest(lock.read_bytes()) == manifest["workspace_lock_sha256"] == LOCK_SHA,
            "original locked dependency graph changed")
    inputs[str(lock)] = manifest["workspace_lock_sha256"]
    return manifest, inputs


def between(text, start, end):
    require(text.count(start) == 1, "ambiguous original statement start: " + start)
    left = text.index(start)
    right = text.index(end, left)
    return text[left:right]


def original_logic(sources):
    exact = sources["exact_claim.rs"].decode()
    store = sources["durable_store.rs"].decode()
    next_claim = between(store, "    pub async fn claim_next(", "    pub async fn renew_claim(")
    eligibility = between(exact, "        if operation_state !=", "\n        {\n")
    generation = between(exact, "        let current_generation = ledger_generation.max(outbox_generation);",
                         "        let attempts: i64")
    attempts = between(exact, "        if attempts >= MAX_DURABLE_OUTBOX_ATTEMPTS {", "        let fence: i64")
    increment = between(next_claim, "        let next_attempts = attempts + 1;", "        let lease_until")
    deadline = between(exact, "        let lease_until = now", "        let destination: String")
    require(deadline == between(next_claim, "        let lease_until = now", "        let operation = load_operation_tx"),
            "original deadline expressions differ")
    counter = between(store, "fn next_revision(revision: u64)", "\nfn now_millis(")
    model = sources["model.rs"].decode()
    outcome_start = model.index("#[derive(Clone, Copy, Debug, Eq, PartialEq)]\npub enum ReconciliationOutcome")
    outcome_end = model.index("\n#[derive", outcome_start + 1)
    outcome = model[outcome_start:outcome_end]
    blocks = dict(eligibility=eligibility, generation=generation, attempts=attempts,
                  next_attempt=increment, deadline=deadline, next_revision=counter,
                  reconciliation_outcome=outcome)
    generated = (outcome + "\nmod durable_model;\n"
                 "use durable_model::{DurableOperationError, DurableOperationState, MAX_DURABLE_OUTBOX_ATTEMPTS};\n"
                 "use codex_hepta_types::Generation;\n"
                 "fn eligibility(operation_state: DurableOperationState, outbox_state: String, next_eligible: i64, now: i64) "
                 "-> Result<u64, DurableOperationError> {\n" + eligibility
                 + " { return Ok(0); }\n Ok(1)\n}\n"
                 "fn generation(owner_generation: Generation, ledger_generation: u64, outbox_generation: u64) "
                 "-> Result<u64, DurableOperationError> {\n" + generation + " Ok(0)\n}\n"
                 "fn attempts(attempts: u32) -> Result<u64, DurableOperationError> {\n"
                 + attempts + increment + " Ok(u64::from(next_attempts))\n}\n"
                 "fn deadline(now: i64, lease_ms: u64) -> Result<i64, DurableOperationError> {\n"
                 + deadline + " Ok(lease_until)\n}\n" + counter + "\n")
    return generated, {name: {"bytes": len(value.encode()), "sha256": digest(value.encode())}
                       for name, value in blocks.items()}


DRIVER = r'''
use std::io::{BufRead, Write};

fn unhex(text: &str) -> Vec<u8> {
    assert_eq!(text.len() % 2, 0);
    text.as_bytes().chunks_exact(2)
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap()).collect()
}

fn main() {
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let (encoded, original_text) = line.split_once(' ').unwrap();
        let raw = unhex(encoded);
        let words: Vec<u64> = raw.chunks_exact(8)
            .map(|word| u64::from_le_bytes(word.try_into().unwrap())).collect();
        assert_eq!(words.len(), 8);
        let (step, a, b, c, d, e) = (words[1], words[2], words[3], words[4], words[5], words[6]);
        let observed = match step {
            1 => {
                let bytes = unhex(original_text);
                assert_eq!(bytes.len() as u64, d);
                let mut prefix = [0_u8; 8];
                let count = bytes.len().min(6);
                prefix[..count].copy_from_slice(&bytes[..count]);
                assert_eq!(u64::from_le_bytes(prefix), e);
                let state = match a {
                    0 => DurableOperationState::Prepared, 1 => DurableOperationState::Dispatching,
                    2 => DurableOperationState::Dispatched, 3 => DurableOperationState::Indeterminate,
                    4 => DurableOperationState::Applied, 5 => DurableOperationState::NotApplied,
                    6 => DurableOperationState::Quarantined, _ => panic!("typed operation state"),
                };
                eligibility(state, String::from_utf8(bytes).unwrap(),
                            i64::from_le_bytes(b.to_le_bytes()), i64::from_le_bytes(c.to_le_bytes()))
            }
            2 => generation(Generation::new(a).unwrap(), b, c),
            3 => attempts(a.try_into().unwrap()),
            4 => next_revision(a),
            5 => deadline(i64::from_le_bytes(a.to_le_bytes()), b)
                .map(|value| u64::from_le_bytes(value.to_le_bytes())),
            _ => panic!("canonical operation"),
        };
        let (status, value) = match observed {
            Ok(value) => (0, value),
            Err(DurableOperationError::StaleGeneration) => (1, 0),
            Err(DurableOperationError::Capacity) => (if step == 3 { 2 } else { 3 }, 0),
            other => panic!("unexpected original outcome: {other:?}"),
        };
        writeln!(output, "1 {step} {status} {value} {a} {b} {c} {d} {e} 0").unwrap();
    }
}
'''


def build_original(sources, contract, work, report, original_workspace=None):
    original_root = prepare_original_workspace(work, original_workspace, report)
    dependency_manifest, source_bindings = dependency_inputs(contract, original_root)
    logic, blocks = original_logic(sources)
    require(blocks == contract["selected_original_blocks"], "original statement selection changed")
    (work / "durable_model.rs").write_bytes(sources["durable_model.rs"])
    main = work / "main.rs"
    main.write_text(logic + "\n" + DRIVER)
    cargo = shutil.which("cargo")
    require(cargo, "cargo is required")
    rustc = os.environ.get("RUSTC")
    if rustc is None:
        rustup = shutil.which("rustup")
        require(rustup, "rustup is required to resolve the actual Rust compiler")
        rustc = subprocess.check_output([rustup, "which", "rustc"],
                                        cwd=original_root / "codex-rs", text=True).strip()
    rustc = Path(rustc).resolve(strict=True)
    version = subprocess.check_output([str(rustc), "-Vv"],
                                      cwd=original_root / "codex-rs", text=True)
    channel = tomllib.loads((original_root / "codex-rs/rust-toolchain.toml").read_text())["toolchain"]["channel"]
    require("release: " + channel + "\n" in version, "original compiler differs from the historical toolchain")
    compiler_files = [rustc, Path(cargo),
                      *(rustc.parent.parent / "lib").glob("librustc_driver*.so"),
                      *(rustc.parent.parent / "lib").glob("libLLVM*.so*")]
    compiler_inputs = {str(path): digest(path.read_bytes()) for path in compiler_files}
    target = Path(os.environ.get("HIA_ORACLE_CARGO_TARGET_DIR", str(work / "dependencies"))).resolve()
    require(not target.is_relative_to(ROOT.resolve()) and not target.is_relative_to(original_root),
            "original dependency target must be outside both source checkouts")
    owners = {"codex_hepta_types": "hepta-types", "codex_hepta_contracts": "hepta-contracts"}
    command = [cargo, "build", "--locked", "--lib",
               "-p", "codex-hepta-types", "-p", "codex-hepta-contracts",
               "--message-format=json", "--target-dir", str(target)]
    env = dict(os.environ)
    env["RUSTC"] = str(rustc)
    for key in ("HIA_SOURCE", "CODEX_HIA_NATIVE_LIB_DIR", "LD_PRELOAD"):
        env.pop(key, None)
    result = subprocess.run(command, cwd=original_root / "codex-rs", env=env,
                            capture_output=True, timeout=1200)
    cargo_stdout = work / "cargo.stdout"
    cargo_stdout.write_bytes(result.stdout)
    (work / "cargo.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "locked original dependency build failed")
    emitted = {name: [] for name in owners}
    for line in result.stdout.splitlines():
        row = json.loads(line)
        name = row.get("target", {}).get("name")
        if row.get("reason") == "compiler-artifact" and name in owners:
            owner = original_root / "codex-rs" / owners[name]
            require(Path(row["manifest_path"]).resolve() == owner / "Cargo.toml"
                    and Path(row["target"]["src_path"]).resolve() == owner / "src/lib.rs"
                    and row["target"]["kind"] == ["lib"] and row["profile"]["test"] is False,
                    "original dependency source or target differs: " + name)
            require(sorted(row["features"]) == dependency_manifest["features"][name],
                    "original dependency features differ: " + name)
            emitted[name].append(row)
    libraries, bindings = {}, {**source_bindings, **compiler_inputs, str(cargo_stdout): digest(result.stdout)}
    for name, rows in emitted.items():
        require(len(rows) == 1, "original requested root compilation unit is ambiguous: " + name)
        row = rows[0]
        metadata = [Path(path).resolve() for path in row["filenames"] if path.endswith(".rmeta")]
        aliases = [Path(path).resolve() for path in row["filenames"] if path.endswith(".rlib")]
        require(len(metadata) == len(aliases) == 1 and metadata[0].parent == target / "debug/deps"
                and re.fullmatch("lib" + name + r"-[0-9a-f]{16}\.rmeta", metadata[0].name),
                "original requested root artifact is ambiguous: " + name)
        library = metadata[0].with_suffix(".rlib")
        require(aliases[0].parent in (target / "debug", target / "debug/deps")
                and digest(library.read_bytes()) == digest(aliases[0].read_bytes()),
                "original dependency alias differs from the exact compilation unit")
        suffix = library.stem.removeprefix("lib" + name + "-")
        fingerprint = target / "debug/.fingerprint" / (name.replace("_", "-") + "-" + suffix) / ("lib-" + name + ".json")
        data = json.loads(fingerprint.read_bytes())
        require(sorted(json.loads(data["features"])) == sorted(row["features"]),
                "original dependency fingerprint features differ")
        libraries[name] = library
        for path in (metadata[0], aliases[0], library, fingerprint):
            bindings[str(path)] = digest(path.read_bytes())
    binary = work / "original"
    rustc_command = [str(rustc), "--edition=2024", "-Awarnings", str(main), "-L",
                     f"dependency={target / 'debug/deps'}", "-o", str(binary)]
    for name, path in libraries.items():
        rustc_command += ["--extern", f"{name}={path}"]
    result = subprocess.run(rustc_command, cwd=original_root / "codex-rs", env=env,
                            capture_output=True, timeout=180)
    (work / "rustc.stdout").write_bytes(result.stdout)
    (work / "rustc.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original claim expression compilation failed: " + result.stderr.decode())
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in bindings.items()),
            "original dependency changed during compilation")
    require(original_workspace_state(original_root) == report["original_workspace"],
            "original workspace changed during compilation")
    report["original_compilation"] = dict(
        source_revision=REVISION, selected_blocks=blocks, generated_source_sha256=digest(main.read_bytes()),
        rustc=str(rustc), rustc_version=version, compiler_inputs=compiler_inputs,
        frozen_model_sha256=digest(sources["durable_model.rs"]), cargo_command=command,
        rustc_command=rustc_command, emitted_dependency_units=emitted, dependency_bindings=bindings,
        binary_sha256=digest(binary.read_bytes()),
        workspace_lock_sha256=digest((original_root / LOCK_PATH).read_bytes()),
        scope="Unchanged original expressions and complete frozen durable model. The requested "
              "default types/contracts roots provide the actual identifier, generation and authority "
              "types; the candidate claim implementation is never linked or called.")
    return binary


def evaluate(binary, typed_requests, work, report):
    unique = dict.fromkeys(typed_requests)
    require(unique, "empty original corpus")
    inputs = b"".join((raw.hex() + " " + text.hex() + "\n").encode() for raw, text in unique)
    (work / "original-inputs.txt").write_bytes(inputs)
    result = subprocess.run([str(binary)], input=inputs, capture_output=True, timeout=180)
    (work / "original.stdout").write_bytes(result.stdout)
    (work / "original.stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "original claim observation failed: " + result.stderr.decode())
    lines = result.stdout.splitlines()
    require(len(lines) == len(unique), "incomplete original observations")
    outputs, counts = {}, {}
    for (raw, _), line in zip(unique, lines):
        words = tuple(map(int, line.split()))
        request = struct.unpack("<8Q", raw)
        require(len(words) == 10 and words[:2] == request[:2] and words[4:] == request[2:],
                "original observation identity differs")
        value = struct.pack("<10Q", *words)
        require(raw not in outputs or outputs[raw] == value, "fixed prefix projection changed original equality")
        outputs[raw] = value
        key = f"{words[1]}:{words[2]}"
        counts[key] = counts.get(key, 0) + 1
    report["original_execution"] = dict(cases=len(unique), request_count=len(outputs),
                                        prefix_projection_equivalences=len(unique) - len(outputs), decisions=counts,
                                        input_sha256=digest(inputs), output_sha256=digest(result.stdout))
    return outputs
