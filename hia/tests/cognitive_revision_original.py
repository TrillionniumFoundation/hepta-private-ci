"""Compile unchanged original model/contract sources and exact decision blocks."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tomllib


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
REVISION = "de690add2c00700ce33deb34c41469599966f5c8"
ARCHIVE_SHA = "ffa7b5e37cf0c985b6dab28e1e45973693a0bf31e4211a285cc9d1dda59fc8c8"
MANIFEST_SHA = "cff4cec858cc4c5576420b2838d28d4483b06423a01d4dbb1a801a08a9f9f6dc"


def require(value, message):
    if not value:
        raise AssertionError(message)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def frozen_sources(fixtures=FIXTURES):
    archive = Path(fixtures) / "cognitive_revision_original.tar.gz"
    manifest = Path(fixtures) / "cognitive_revision_original.manifest.json"
    require(sha(archive.read_bytes()) == ARCHIVE_SHA, "original archive changed")
    raw_manifest = manifest.read_bytes()
    require(sha(raw_manifest) == MANIFEST_SHA, "original inventory changed")
    inventory = json.loads(raw_manifest)
    require(inventory["revision"] == REVISION, "original revision changed")
    expected = {row["path"]: row for row in inventory["files"]}
    require(len(expected) == len(inventory["files"]) == 169, "original file inventory differs")
    sources = {}
    with tarfile.open(archive, "r:gz") as stream:
        for member in stream:
            name = member.name
            require(member.isfile() and name in expected and name not in sources,
                    "unexpected original archive member")
            require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                    "invalid original archive path")
            raw = stream.extractfile(member).read()
            row = expected[name]
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                    "original source content differs: " + name)
            git_hash = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(git_hash == row["git_blob"], "original Git blob differs: " + name)
            sources[name] = raw
    require(set(sources) == set(expected), "incomplete original archive")
    return sources, inventory


def original_logic(sources):
    source = sources["codex-rs/hepta-memory/src/cognitive_memory_store.rs"].decode()
    store = sources["codex-rs/hepta-memory/src/cognitive_store.rs"].decode()
    validate_start = source.index("pub(crate) fn validate_revision_draft(")
    validate_end = source.index("\npub(crate) async fn decode_revision(", validate_start)
    validate = source[validate_start:validate_end]
    transition_start = source.index("        if &current_scope != draft.scope_ref() {")
    transition_end = source.index("        insert_revision(\n", transition_start)
    transition = source[transition_start:transition_end]
    scope_start = source.index("impl MemoryRevisionDraft {\n")
    scope_end = source.index("\npub(crate) async fn insert_revision(", scope_start)
    scope = source[scope_start:scope_end]
    error_start = store.index("#[derive(Debug, thiserror::Error)]\npub enum CognitiveStoreError {")
    error_end = store.index("\n#[derive(Clone)]\npub struct CognitiveStore", error_start)
    original_error = store[error_start:error_end]
    # Only remove the procedural Display derive/attributes. Exact variants and payloads stay.
    error = original_error.replace("#[derive(Debug, thiserror::Error)]", "#[derive(Debug)]")
    error = re.sub(r'^    #\[error\(.*\)\]\n', "", error, flags=re.MULTILINE)
    generated = (
        "use crate::cognitive_model::{CognitiveScope, MemoryRevisionDraft, MemoryLifecycleState, MAX_MEMORY_BYTES};\n"
        + error + "\n" + scope + "\n" + validate
        + "\npub(crate) fn transition(current_revision: i64, expected_revision: u64, "
        "current_scope: CognitiveScope, current_lifecycle: String, draft: &MemoryRevisionDraft) "
        "-> Result<i64, CognitiveStoreError> {\n" + transition + "        Ok(next_revision)\n}\n"
    )
    blocks = {name: {"sha256": sha(value.encode()), "bytes": len(value.encode())}
              for name, value in (("validate_revision_draft", validate),
                                  ("post_authorization_transition", transition),
                                  ("scope_ref_impl", scope), ("original_error_enum", original_error))}
    return generated, blocks


def build_original(output, dependency_target=None, fixtures=FIXTURES, root=ROOT):
    output = Path(output).resolve()
    root = Path(root).resolve()
    require(not output.exists(), "oracle output already exists")
    require(root != output and root not in output.parents, "oracle output must be external")
    output.mkdir(parents=True)
    sources, inventory = frozen_sources(fixtures)
    source_root = output / "sources"
    for name, raw in sources.items():
        path = source_root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    original_lock = tomllib.loads(sources["codex-rs/Cargo.lock"].decode())
    current_lock = tomllib.loads((root / "codex-rs/Cargo.lock").read_text())
    def locked(lock):
        return {(p["name"], p["version"], p.get("source"), p.get("checksum"))
                for p in lock["package"] if p.get("source")}
    require(locked(current_lock) <= locked(original_lock), "oracle dependency lock drift")
    env = dict(os.environ)
    for key in ("HIA_SOURCE", "CODEX_HIA_NATIVE_LIB_DIR", "LD_PRELOAD"):
        env.pop(key, None)
    names = ("ed25519_dalek", "rustix", "serde", "serde_json", "sha2", "zeroize")
    libraries = {}
    dependency_selection = {}
    dependency_command = None
    if dependency_target is None:
        target = output / "dependency-target"
        env.update(CARGO_TARGET_DIR=str(target), CARGO_BUILD_JOBS="1", CARGO_INCREMENTAL="0")
        dependency_command = ["cargo", "+1.96.0", "build", "--locked", "-p", "codex-hepta-contracts",
                              "--no-default-features", "--lib", "--message-format=json"]
        result = subprocess.run(dependency_command, cwd=root / "codex-rs", env=env,
                                capture_output=True, timeout=900)
        (output / "dependencies.stdout").write_bytes(result.stdout)
        (output / "dependencies.stderr").write_bytes(result.stderr)
        require(result.returncode == 0, "original oracle dependency build failed")
        for line in result.stdout.decode().splitlines():
            row = json.loads(line)
            if row.get("reason") != "compiler-artifact" or row["target"]["name"] not in names:
                continue
            paths = [Path(p) for p in row["filenames"] if p.endswith(".rlib")]
            require(len(paths) == 1, "ambiguous dependency artifact")
            name = row["target"]["name"]
            require(name not in libraries or libraries[name] == paths[0], "duplicate dependency builds")
            libraries[name] = paths[0]
    else:
        target = Path(dependency_target).resolve()
        # A Cargo test target can retain host/target or earlier feature variants.
        # Resolve the exact dependency fingerprints used by its single contracts
        # artifact. Never select the newest file or an arbitrary matching rlib.
        parents = list((target / "debug/deps").glob("libcodex_hepta_contracts-*.rlib"))
        require(len(parents) == 1, "explicit cache contracts artifact is ambiguous")
        parent = parents[0]
        parent_suffix = parent.stem.removeprefix("libcodex_hepta_contracts-")
        parent_json = target / "debug/.fingerprint" / ("codex-hepta-contracts-" + parent_suffix) / "lib-codex_hepta_contracts.json"
        parent_data = json.loads(parent_json.read_bytes())
        parent_dependencies = {row[1]: row[3] for row in parent_data["deps"]}
        require(all((root / name).read_bytes() == raw for name, raw in sources.items()
                    if name.startswith("codex-rs/hepta-contracts/")),
                "cached contracts source differs from the immutable original")
        dependency_selection[str(parent)] = sha(parent.read_bytes())
        dependency_selection[str(parent_json)] = sha(parent_json.read_bytes())
        for name in names:
            require(name in parent_dependencies, "original dependency absent from parent fingerprint")
            matches = []
            for fingerprint in (target / "debug/.fingerprint").glob("*/lib-" + name + ".json"):
                raw_fingerprint = fingerprint.with_suffix("").read_bytes()
                value = int.from_bytes(bytes.fromhex(raw_fingerprint.decode()), "little")
                if value != parent_dependencies[name]:
                    continue
                data = json.loads(fingerprint.read_bytes())
                require(data["rustc"] == parent_data["rustc"]
                        and data["compile_kind"] == parent_data["compile_kind"],
                        "original dependency compiler/target differs")
                suffix = fingerprint.parent.name.rsplit("-", 1)[1]
                library = target / "debug/deps" / f"lib{name}-{suffix}.rlib"
                require(library.is_file(), "original dependency artifact missing")
                matches.append(library)
                dependency_selection[str(fingerprint)] = sha(fingerprint.read_bytes())
                dependency_selection[str(fingerprint.with_suffix(""))] = sha(raw_fingerprint)
            require(len(matches) == 1, "original dependency fingerprint is ambiguous: " + name)
            libraries[name] = matches[0]
    require(set(libraries) == set(names), "missing original dependency")
    dependency_hashes = {str(path): sha(path.read_bytes()) for path in libraries.values()}
    common = ["rustc", "+1.96.0", "--edition=2024", "-C", "opt-level=2", "-L",
              "dependency=" + str(target / "debug/deps"), "-L", "dependency=" + str(output)]
    commands = []
    def run(arguments, name):
        command = common + arguments
        commands.append(command)
        result = subprocess.run(command, env=env, capture_output=True, timeout=300)
        (output / (name + ".stdout")).write_bytes(result.stdout)
        (output / (name + ".stderr")).write_bytes(result.stderr)
        require(result.returncode == 0, "original Rust compilation failed: " + name)

    contracts = output / "libcodex_hepta_contracts.rlib"
    externs = [item for name, path in libraries.items() for item in ("--extern", name + "=" + str(path))]
    run(["--crate-name", "codex_hepta_contracts", "--crate-type", "rlib",
         str(source_root / "codex-rs/hepta-contracts/src/lib.rs"), *externs, "-o", str(contracts)], "contracts")
    logic, blocks = original_logic(sources)
    (output / "original_logic.rs").write_text(logic)
    driver = Path(fixtures) / "cognitive_revision_oracle.rs"
    (output / "driver.rs").write_bytes(driver.read_bytes())
    executable = output / "cognitive-revision-original"
    run(["--crate-name", "cognitive_revision_original", str(output / "driver.rs"),
         "--extern", "codex_hepta_contracts=" + str(contracts), *externs, "-o", str(executable)], "driver")
    require(all((source_root / name).read_bytes() == raw for name, raw in sources.items()),
            "original source changed during compilation")
    require(all(sha(Path(name).read_bytes()) == expected for name, expected in dependency_hashes.items()),
            "original dependencies changed during compilation")
    require(all(sha(Path(name).read_bytes()) == expected for name, expected in dependency_selection.items()),
            "original dependency selection changed during compilation")
    receipt = {
        "passed": True, "original_revision": REVISION, "complete_original_files": len(sources),
        "original_archive_sha256": inventory["archive_sha256"], "original_manifest_sha256": MANIFEST_SHA,
        "commands": commands, "dependency_command": dependency_command,
        "dependency_hashes": dependency_hashes, "dependency_selection": dependency_selection,
        "decision_blocks": blocks,
        "adaptation": "Exact original validation function, scope_ref implementation and post-authorization transition block; wrapper supplies observations only. The exact error enum retains variants/payloads with Display-only derive attributes removed. Full original model, framing and contracts compiled unchanged. SQL and authority remain covered by the original package tests.",
        "driver_sha256": sha(driver.read_bytes()), "generated_logic_sha256": sha(logic.encode()),
        "executable_sha256": sha(executable.read_bytes()), "contracts_sha256": sha(contracts.read_bytes()),
        "rustc_version": subprocess.check_output(["rustc", "+1.96.0", "--version"], env=env, text=True).strip(),
    }
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return executable, receipt
