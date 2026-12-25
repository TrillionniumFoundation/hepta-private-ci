"""Reproducible isolated native replay build; not full-workspace qualification."""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tomllib

ROOT_CRATES = ("hepta-types", "hepta-contracts", "hepta-ndu")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def toml_value(value):
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(k)} = {toml_value(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(map(toml_value, value)) + "]"
    return json.dumps(value, ensure_ascii=True)


def production_closure(repo, workspace, *, patch_paths=()):
    """Include target-specific path dependencies even when building on another OS."""
    source_root = repo / "codex-rs"
    pending = [source_root / crate for crate in ROOT_CRATES]
    pending.extend(source_root / path for path in patch_paths)
    crates, inherited = set(), set()
    while pending:
        source = pending.pop()
        if any(path.is_symlink() for path in (source, *source.parents)):
            raise ValueError(f"symlink source dependency rejected: {source}")
        source = source.resolve(strict=True)
        if not source.is_relative_to(source_root) or not source.is_dir():
            raise ValueError(f"source dependency outside codex-rs: {source}")
        relative = source.relative_to(source_root).as_posix()
        if relative in crates:
            continue
        crates.add(relative)
        manifest_path = source / "Cargo.toml"
        if manifest_path.is_symlink() or not manifest_path.is_file():
            raise ValueError(f"regular dependency manifest required: {manifest_path}")
        manifest = tomllib.loads(manifest_path.read_text())
        sections = [manifest, *manifest.get("target", {}).values()]
        for section in sections:
            for kind in ("dependencies", "build-dependencies"):
                for name, declaration in section.get(kind, {}).items():
                    if not isinstance(declaration, dict):
                        continue
                    base = source
                    if declaration.get("workspace"):
                        inherited.add(name)
                        declaration = workspace["dependencies"][name]
                        base = source_root
                    if isinstance(declaration, dict) and "path" in declaration:
                        pending.append(base / declaration["path"])
    return sorted(crates), sorted(inherited)


def workspace_path_patches(repo, manifest, names):
    """Opt in to exact repository-local crates.io patches for an isolated build."""
    if len(names) != len(set(names)):
        raise ValueError("duplicate workspace patch requested")
    selected = {}
    paths = []
    available = manifest.get("patch", {}).get("crates-io", {})
    for name in sorted(names):
        declaration = available.get(name)
        if not isinstance(declaration, dict) or set(declaration) != {"path"}:
            raise ValueError(f"exact local workspace patch required: {name}")
        relative = declaration["path"]
        if (not isinstance(relative, str) or not relative or
                Path(relative).is_absolute() or ".." in Path(relative).parts):
            raise ValueError(f"workspace patch path must stay inside codex-rs: {name}")
        source = repo / "codex-rs" / relative
        if any(path.is_symlink() for path in (source, *source.parents)):
            raise ValueError(f"symlink workspace patch rejected: {source}")
        source = source.resolve(strict=True)
        if not source.is_relative_to(repo / "codex-rs") or not source.is_dir():
            raise ValueError(f"workspace patch outside codex-rs: {source}")
        patch_manifest = source / "Cargo.toml"
        if patch_manifest.is_symlink() or not patch_manifest.is_file():
            raise ValueError(f"regular workspace patch manifest required: {source}")
        package = tomllib.loads(patch_manifest.read_text()).get("package", {})
        if package.get("name") != name:
            raise ValueError(f"workspace patch package name mismatch: {name}")
        selected[name] = copy.deepcopy(declaration)
        paths.append(relative)
    return selected, paths


def without_dev_dependencies(text):
    """Remove dev tables while preserving all other manifest bytes and semantics."""
    kept, skipping = [], False
    for line in text.splitlines(keepends=True):
        header = re.fullmatch(r"\s*\[(.+)\]\s*(?:#.*)?", line.rstrip("\r\n"))
        if header:
            table = header.group(1)
            skipping = (table == "dev-dependencies" or table.startswith("dev-dependencies.")
                        or table.startswith("target.") and ".dev-dependencies" in table)
        if not skipping:
            kept.append(line)
    result = "".join(kept)
    expected = copy.deepcopy(tomllib.loads(text))
    expected.pop("dev-dependencies", None)
    for target in expected.get("target", {}).values():
        target.pop("dev-dependencies", None)
    # Dev-only target tables still imply an empty parent in the original TOML.
    # Materialize that parent so the full semantic equality guard remains exact.
    retained = tomllib.loads(result)
    for target, table in expected.get("target", {}).items():
        if not table and target not in retained.get("target", {}):
            result += "\n[target." + json.dumps(target) + "]\n"
    if tomllib.loads(result) != expected:
        raise ValueError("dev dependency removal changed production manifest semantics")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New scratch directory outside repository")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--cargo", default=shutil.which("cargo"))
    parser.add_argument("--clippy", action="store_true")
    parser.add_argument("--workspace-patch", action="append", default=[], metavar="CRATE",
                        help="Preserve a named exact local crates.io patch from this repository")
    parser.add_argument("--binary", choices=("ndu-group-replay", "ndu-group-control"),
                        default="ndu-group-replay")
    args = parser.parse_args()
    repo, output = args.repo.resolve(strict=True), args.output.resolve()
    if (args.output.is_symlink() or output.exists() or output == repo or repo in output.parents
            or output in repo.parents or not output.parent.is_dir()):
        parser.error("output must be a new directory outside repository with an existing parent")
    if not args.cargo:
        parser.error("cargo unavailable; supply --cargo")
    cargo = str(Path(shutil.which(args.cargo) or args.cargo).absolute())
    if not Path(cargo).is_file():
        parser.error("cargo executable not found")
    root_manifest = tomllib.loads((repo / "codex-rs/Cargo.toml").read_text())
    root = root_manifest["workspace"]
    patches, patch_paths = workspace_path_patches(repo, root_manifest, args.workspace_patch)
    crates, dependencies = production_closure(repo, root, patch_paths=patch_paths)
    # Inspect every input before copying; reject links rather than following them.
    inputs = [repo / "codex-rs/Cargo.toml", repo / "codex-rs/rust-toolchain.toml"]
    for crate in crates:
        source = repo / "codex-rs" / crate
        if source.is_symlink() or not source.is_dir():
            parser.error(f"missing/nonregular source crate: {crate}")
        for path in sorted(source.rglob("*")):
            if path.is_symlink() or (not path.is_dir() and not path.is_file()):
                parser.error(f"nonregular source rejected: {path}")
            if path.is_file():
                inputs.append(path)
    if any(path.is_symlink() or not path.is_file() for path in inputs):
        parser.error("regular source manifests and toolchain file required")
    hashes = {str(path.relative_to(repo)): sha(path) for path in inputs}
    output.mkdir(mode=0o700)
    for crate in crates:
        shutil.copytree(repo / "codex-rs" / crate, output / crate, symlinks=True)
        if any(path.is_symlink() for path in (output / crate).rglob("*")):
            raise ValueError("source changed to a symlink during copying")
        manifest = output / crate / "Cargo.toml"
        # Only dev dependencies are removed; production sources/dependencies stay exact.
        manifest.write_text(without_dev_dependencies(manifest.read_text()))
    shutil.copyfile(repo / "codex-rs/rust-toolchain.toml", output / "rust-toolchain.toml")
    tables = {"workspace.package": root["package"],
              "workspace.dependencies": {key: root["dependencies"][key] for key in dependencies},
              "workspace.lints": root["lints"]}
    if patches:
        tables["patch.crates-io"] = patches
    manifest = f'[workspace]\nmembers = {toml_value(crates)}\nresolver = "3"\n'
    for name, values in tables.items():
        manifest += f"\n[{name}]\n" + "\n".join(f"{k} = {toml_value(v)}" for k, v in values.items()) + "\n"
    (output / "Cargo.toml").write_text(manifest)
    # Verify copies against the frozen original byte hashes; manifests are the only exceptions.
    source_manifests = {f"codex-rs/{crate}/Cargo.toml" for crate in crates}
    for relative, expected in hashes.items():
        parts = Path(relative).parts
        if len(parts) > 2 and relative not in source_manifests:
            if sha(output.joinpath(*parts[1:])) != expected:
                raise ValueError(f"source copy changed bytes: {relative}")
    (output / "source-hashes.json").write_text(json.dumps(hashes, indent=2) + "\n")
    receipt = dict(schema="hepta.ndu.isolated-native-build.v1", source_sha256=hashes,
                   build_script_sha256=sha(Path(__file__)),
                   scope="isolated native replay; exact source copies with generated minimal manifests",
                   production_dependency_closure=crates,
                   repository_dependencies_modified=False, original_repository_lockfile_used=False,
                   full_workspace_qualification=False, production_owner_integrated=False,
                   general_fbsde_solved=False, commands=[], clippy_requested=args.clippy)
    if patches:
        receipt["repository_local_patches"] = patches

    def run(command, name):
        result = subprocess.run(command, cwd=output, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=1200)
        (output / f"{name}.log").write_text(result.stdout)
        receipt["commands"].append(dict(command=command, returncode=result.returncode, log=f"{name}.log"))
        print(result.stdout, end="", flush=True)
        result.check_returncode()
        return result.stdout.strip()

    try:
        receipt["cargo"] = run([cargo, "--version"], "cargo-version")
        rustc = str(Path(cargo).with_name("rustc"))
        receipt["rustc"] = run([rustc, "--version", "--verbose"], "rustc-version")
        run([cargo, "generate-lockfile"], "resolve")
        run([cargo, "build", "--locked", "--target-dir", str(output / "target"),
             "-p", "codex-hepta-ndu", "--bin", args.binary], "build")
        if args.clippy:
            run([cargo, "clippy", "--locked", "--target-dir", str(output / "target"),
                 "-p", "codex-hepta-ndu", "--bin", args.binary,
                 "--", "-D", "warnings"], "clippy")
        binary = output / "target/debug" / args.binary
        if not binary.is_file():
            binary = binary.with_suffix(".exe")
        receipt.update(build_passed=True, binary=str(binary), binary_name=args.binary,
                       binary_sha256=sha(binary))
    except (OSError, subprocess.SubprocessError) as error:
        receipt.update(build_passed=False, error_type=type(error).__name__)
        raise
    finally:
        generated = [output / "Cargo.toml", output / "Cargo.lock", output / "rust-toolchain.toml"]
        generated += [output / crate / "Cargo.toml" for crate in crates]
        receipt["generated_sha256"] = {str(path.relative_to(output)): sha(path) for path in generated if path.is_file()}
        (output / "build-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Isolated native binary: {receipt['binary']}")


if __name__ == "__main__":
    main()
