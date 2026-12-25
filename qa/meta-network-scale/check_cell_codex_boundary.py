#!/usr/bin/env python3
"""Reject direct Codex harness dependencies from Hepta cell/decision crates.

A source-only architectural gate; it does not grant runtime, model, tool or
promotion authority. Cell owners may depend on Hepta contracts and pure
utilities, but execution effects must enter through the typed adapter owner.
"""
import argparse
from pathlib import Path
import sys
import tomllib
from typing import Any

CELL_CRATES = (
    "hepta-types",
    "hepta-neuron",
    "hepta-intuition",
    "hepta-ndu",
    "hepta-plasticity",
    "hepta-infer-core",
    "hepta-cognitive-types",
)
DEPENDENCY_SECTIONS = frozenset(
    ("dependencies", "dev-dependencies", "build-dependencies")
)
# Admit only reviewed, authority-free Cell/Cognitive contract crates and pure
# paths. Broad codex-hepta-* or codex-utils-* allowances could accidentally
# admit agentd, tool/PTY, governance or production writer dependencies.
ALLOWED_PACKAGES = frozenset(
    (
        "codex-hepta-types",
        "codex-hepta-contracts",
        "codex-hepta-infer-core",
        "codex-hepta-neuron",
        "codex-hepta-ndu",
        "codex-hepta-intuition",
        "codex-hepta-plasticity",
        "codex-hepta-cognitive-types",
        "codex-utils-absolute-path",
    )
)


def normalized_package(name: str) -> str:
    return name.lower().replace("_", "-")


def prohibited_package(package: str) -> bool:
    package = normalized_package(package)
    return package.startswith("codex-") and package not in ALLOWED_PACKAGES


def check_manifest(
    manifest: dict[str, Any], crate: str, workspace_dependencies: dict[str, Any] | None = None
) -> list[str]:
    """Inspect every Cargo dependency table, including target-specific tables.

    Resolve package renaming, so an innocuous dependency alias cannot silently
    bring codex-core back into a cell's compile-time type graph.
    """
    violations: list[str] = []

    def visit(value: Any, keys: tuple[str, ...]) -> None:
        if not isinstance(value, dict):
            return
        for key, child in value.items():
            if key in DEPENDENCY_SECTIONS and isinstance(child, dict):
                for alias, declaration in child.items():
                    package = (
                        declaration.get("package", alias)
                        if isinstance(declaration, dict)
                        else alias
                    )
                    if isinstance(package, str) and prohibited_package(package):
                        location = ".".join((*keys, key))
                        violations.append(
                            f"{crate}: {location}.{alias} directly depends on "
                            f"the Codex execution crate {package}"
                        )
                        continue
                    # Cargo workspace = true inherits the root declaration,
                    # including its real package name. A harmless-looking local
                    # alias can otherwise point directly at codex-core.
                    if isinstance(declaration, dict) and declaration.get("workspace") is True:
                        if workspace_dependencies is not None:
                            inherited = workspace_dependencies.get(alias)
                            if inherited is None:
                                violations.append(
                                    f"{crate}: {key}.{alias} has no root workspace dependency"
                                )
                                continue
                            package = (
                                inherited.get("package", alias)
                                if isinstance(inherited, dict)
                                else alias
                            )
                    if isinstance(package, str) and prohibited_package(package):
                        location = ".".join((*keys, key))
                        violations.append(
                            f"{crate}: {location}.{alias} directly depends on "
                            f"the Codex execution crate {package}"
                        )
            elif isinstance(child, dict):
                visit(child, (*keys, key))

    visit(manifest, ())
    return violations


CARGO_CONFIG_NAMES = ("config", "config.toml")
# Existing reviewed Windows target flags in codex-rs/.cargo/config.toml.
# This is a closed source-profile allowlist: arbitrary flags can alter cfg,
# linking, and the generated binary even with a correct Cargo.lock.
APPROVED_WINDOWS_RUSTFLAGS = {
    'cfg(all(windows, target_env = "msvc"))': [
        "-C", "link-arg=/STACK:8388608", "-C", "target-feature=+crt-static",
    ],
    "aarch64-pc-windows-msvc": [
        "-C", "link-arg=/STACK:8388608", "-C", "link-arg=/arm64hazardfree",
    ],
    'cfg(all(windows, target_env = "gnu"))': [
        "-C", "link-arg=-Wl,--stack,8388608",
    ],
}


def check_cargo_configuration_sources(root: Path) -> list[str]:
    """Deny repo-configured source rebinding, compiler flags and executable hooks.

    Cargo may load .cargo/config.toml from ancestors of its invocation. Check
    the repo, workspace and protected members. User CARGO_HOME, process env and
    command-line --config remain outside this *source-only* static check.
    """
    violations: list[str] = []
    workspace_root = root / "codex-rs"
    # hepta-types has a separate pure-contract check in the current gate.
    configuration_crates = CELL_CRATES
    directories = (root, workspace_root, *(workspace_root / name for name in configuration_crates))
    for directory in directories:
        cargo_dir = directory / ".cargo"
        rel = cargo_dir.relative_to(root).as_posix()
        if cargo_dir.is_symlink():
            violations.append(f"workspace: {rel} is a symbolic link")
            continue
        if not cargo_dir.exists():
            continue
        if not cargo_dir.is_dir():
            violations.append(f"workspace: {rel} must be a directory")
            continue
        for filename in CARGO_CONFIG_NAMES:
            config_file = cargo_dir / filename
            place = config_file.relative_to(root).as_posix()
            if config_file.is_symlink():
                violations.append(f"workspace: {place} is a symbolic link")
                continue
            if not config_file.exists():
                continue
            if not config_file.is_file():
                violations.append(f"workspace: {place} must be a regular config file")
                continue
            try:
                config = tomllib.loads(config_file.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
                violations.append(f"workspace: unreadable Cargo configuration {place}: {exc}")
                continue
            # Unknown tables may add credential providers, shell aliases,
            # proxies, or unstable build features; deny rather than guessing.
            known_top_level = {"source", "registry", "registries", "env", "build", "target"}
            for key in sorted(set(config) - known_top_level):
                violations.append(
                    f"workspace: {place} has unreviewed Cargo configuration [{key}]"
                )
            for key in ("source", "registry", "registries"):
                if key in config:
                    violations.append(f"workspace: {place} has unreviewed [{key}] source override")
            configured_env = config.get("env", {})
            if not isinstance(configured_env, dict):
                violations.append(f"workspace: {place} has malformed [env] configuration")
            else:
                # LD_PRELOAD, PATH, CC, RUSTUP_TOOLCHAIN etc can alter build
                # semantics without a CARGO_ or RUSTC_ prefix.
                for key in configured_env:
                    # Preserve only the reviewed root SQLite fdatasync profile.
                    entry = configured_env[key]
                    if (
                        place == ".cargo/config.toml"
                        and key == "LIBSQLITE3_FLAGS"
                        and isinstance(entry, dict)
                        and set(entry) == {"value", "force"}
                        and entry["value"] == "-DHAVE_FDATASYNC=__linux__"
                        and entry["force"] is False
                    ):
                        continue
                    violations.append(
                        f"workspace: {place} configures unreviewed build environment {key!r}"
                    )
            build = config.get("build", {})
            if not isinstance(build, dict):
                violations.append(f"workspace: {place} has malformed [build] configuration")
            else:
                for key in sorted(build):
                    violations.append(f"workspace: {place} defines unreviewed [build] setting {key}")
            targets = config.get("target", {})
            if not isinstance(targets, dict):
                violations.append(f"workspace: {place} has malformed [target] configuration")
            else:
                for triple, definition in targets.items():
                    if not isinstance(definition, dict):
                        violations.append(f"workspace: {place} has malformed target {triple!r}")
                    else:
                        for key in sorted(set(definition) - {"rustflags"}):
                            violations.append(
                                f"workspace: {place} defines unreviewed target {triple!r} {key}"
                            )
                        if "rustflags" in definition and (
                            place != "codex-rs/.cargo/config.toml"
                            or triple not in APPROVED_WINDOWS_RUSTFLAGS
                            or definition["rustflags"] != APPROVED_WINDOWS_RUSTFLAGS[triple]
                        ):
                            violations.append(
                                f"workspace: {place} defines unreviewed target {triple!r} rustflags"
                            )
    return violations


PURE_NATIVE_EXPORTS = (
    "EXECUTION_CONTRACT_VERSION_V1",
    "CellExecutionIntentV1",
    "CodexTurnBindingV1",
    "ExecutionContractError",
    "ExecutionIntentKindV1",
    "ExecutionReceiptV1",
    "ExecutionStatusV1",
    "FinalPayloadDigestV1",
    "GenerationFenceWitnessV1",
    "NativeExecutionAdapter",
    "RecoveryDispositionV1",
    "RuntimeExecutionError",
    "RuntimeReceiptV1",
    "RuntimeToolIntentV1",
    "ToolOutcomeV1",
)


def check_native_facade_exports(facade_source: str) -> list[str]:
    """Source-only ABI custody guard; Rust compilation remains mandatory."""
    import re

    violations: list[str] = []
    for name in PURE_NATIVE_EXPORTS:
        expected = rf"(?m)^[ \t]*pub[ \t]+use[ \t]+codex_hepta_types[ \t]*::[ \t]*{re.escape(name)}[ \t]*;[ \t]*(?://.*)?$"
        if not re.search(expected, facade_source):
            violations.append(
                f"hepta-codex-adapter: missing direct pure ABI re-export {name}"
            )

    protected_names = "|".join(re.escape(name) for name in PURE_NATIVE_EXPORTS)
    local_definition = (
        rf"\b(?:pub(?:\s*\([^)]*\))?\s+)?"
        rf"(?:struct|enum|trait|type|union|const|static)\s+"
        rf"(?:{protected_names})\b"
    )
    if re.search(local_definition, facade_source):
        violations.append("hepta-codex-adapter: duplicate execution contract definition")
    return violations



def check_foundation_manifest(manifest: dict[str, Any]) -> list[str]:
    """The authority-free Cell contract crate can depend only on pinned sha2.

    A non-Codex runtime such as tokio/rmcp/reqwest could bypass the normal
    codex-* denylist without this strict foundational dependency check.
    """
    violations: list[str] = []
    dependencies = manifest.get("dependencies")
    if dependencies != {"sha2": {"workspace": True}}:
        violations.append(
            "hepta-types: foundation dependencies must be exactly sha2 (workspace = true)"
        )
    for key in ("dev-dependencies", "build-dependencies"):
        if manifest.get(key):
            violations.append(f"hepta-types: unreviewed {key} dependencies")
    targets = manifest.get("target")
    if isinstance(targets, dict):
        for target, configuration in targets.items():
            if isinstance(configuration, dict):
                for key in DEPENDENCY_SECTIONS:
                    if configuration.get(key):
                        violations.append(
                            f"hepta-types: target.{target}.{key} may not add dependencies"
                        )
    return violations


def check_foundation_build_boundary(
    manifest: dict[str, Any], crate_root: Path, crate: str = "hepta-types"
) -> list[str]:
    """Deny compile-time effects even without extra Cargo dependencies.

    Cargo automatically executes an adjacent build.rs unless explicitly disabled.
    An imported contract crate cannot become an authority path by adding a build
    script, proc macro or custom native linking declaration.
    """
    violations: list[str] = []
    package = manifest.get("package")
    package = package if isinstance(package, dict) else {}
    if "build" in package and package["build"] is not False:
        violations.append(f"{crate}: explicit build script is forbidden")
    if "links" in package:
        violations.append(f"{crate}: native linking declaration is forbidden")

    lib = manifest.get("lib")
    lib = lib if isinstance(lib, dict) else {}
    if lib.get("proc-macro") is True:
        violations.append(f"{crate}: proc-macro entry point is forbidden")

    implicit_build = crate_root / "build.rs"
    if implicit_build.is_symlink() or implicit_build.exists():
        violations.append(f"{crate}: implicit build.rs is forbidden")
    return violations



def check_foundation_manifest_current_profile(
    manifest: dict[str, Any], workspace_deps: dict[str, Any]
) -> list[str]:
    """Retain the original sha2 guard and the reviewed Current dev-only helper.

    The strict original predicate remains unchanged. Only a correctly named
    pretty_assertions entry in a development table is removed from its input.
    Production/build declarations and unresolved or renamed aliases remain
    visible to the original rejection path.
    """
    import copy

    normalized = copy.deepcopy(manifest)

    def retain_current_development(value: Any) -> None:
        if not isinstance(value, dict):
            return
        development = value.get("dev-dependencies")
        if isinstance(development, dict) and "pretty_assertions" in development:
            entry = development["pretty_assertions"]
            package = entry.get("package", "pretty_assertions") if isinstance(entry, dict) else "pretty_assertions"
            permitted = package == "pretty_assertions"
            if isinstance(entry, dict) and entry.get("workspace") is True:
                inherited = workspace_deps.get("pretty_assertions")
                inherited_package = inherited.get("package", "pretty_assertions") if isinstance(inherited, dict) else "pretty_assertions"
                permitted = permitted and inherited is not None and inherited_package == "pretty_assertions"
            if permitted:
                del development["pretty_assertions"]
                if not development:
                    del value["dev-dependencies"]
        for child in value.values():
            if isinstance(child, dict):
                retain_current_development(child)

    retain_current_development(normalized)
    return check_foundation_manifest(normalized)


def check_foundation_source_profile(root: Path) -> list[str]:
    """Bind the strict foundation predicate to the current workspace input."""
    try:
        manifest = tomllib.loads((root / "codex-rs/hepta-types/Cargo.toml").read_text(encoding="utf-8"))
        workspace = tomllib.loads((root / "codex-rs/Cargo.toml").read_text(encoding="utf-8"))
        workspace_deps = workspace["workspace"]["dependencies"]
        if not isinstance(workspace_deps, dict):
            raise ValueError("workspace.dependencies must be a table")
    except (OSError, UnicodeError, tomllib.TOMLDecodeError, KeyError, TypeError, ValueError) as exc:
        return [f"hepta-types: cannot validate foundation source profile: {exc}"]
    return check_foundation_manifest_current_profile(manifest, workspace_deps)


def check_native_facade_source(root: Path) -> list[str]:
    """Run the original complete ABI predicate on the live facade source."""
    facade = root / "codex-rs/hepta-codex-adapter/src/execution_contract.rs"
    try:
        text = facade.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"hepta-codex-adapter: cannot read compatibility facade: {exc}"]
    return check_native_facade_exports(text)


def check_workspace(root: Path) -> list[str]:
    violations: list[str] = []
    workspace_file = root / "codex-rs" / "Cargo.toml"
    try:
        workspace = tomllib.loads(workspace_file.read_text(encoding="utf-8"))
        workspace_deps = workspace["workspace"]["dependencies"]
        if not isinstance(workspace_deps, dict):
            raise ValueError("workspace.dependencies must be a table")
    except (OSError, UnicodeError, tomllib.TOMLDecodeError, KeyError, TypeError, ValueError) as exc:
        return [f"workspace: cannot resolve dependency inheritance: {exc}"]
    violations.extend(check_cargo_configuration_sources(root))
    for name in CELL_CRATES:
        manifest_file = root / "codex-rs" / name / "Cargo.toml"
        try:
            manifest = tomllib.loads(manifest_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
            violations.append(f"{name}: cannot parse pinned Cargo manifest: {exc}")
            continue
        package_info = manifest.get("package")
        package_name = package_info.get("name") if isinstance(package_info, dict) else None
        if package_name != f"codex-{name}":
            violations.append(f"{name}: crate identity differs from expected codex-{name}")
        violations.extend(check_manifest(manifest, name, workspace_deps))
        violations.extend(check_foundation_build_boundary(manifest, manifest_file.parent, name))
    return violations



def check_pure_cell_contract(root: Path) -> list[str]:
    """Ensure source Cell contracts remain independent of Codex and effects.

    This is only a closed-world direct-source and manifest check, not binary
    transitive attestation or a runtime FinalUse grant.
    """
    import re
    errors: list[str] = []
    manifest_path = root / "codex-rs" / "hepta-types" / "Cargo.toml"
    workspace_path = root / "codex-rs" / "Cargo.toml"
    try:
        manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        workspace = tomllib.loads(workspace_path.read_text(encoding="utf-8"))
        root_deps = workspace["workspace"]["dependencies"]
        if manifest.get("package", {}).get("name") != "codex-hepta-types":
            errors.append("hepta-types: crate identity changed")
        inherited = root_deps.get("sha2")
        if inherited is None or (isinstance(inherited, dict) and inherited.get("package", "sha2") != "sha2"):
            errors.append("hepta-types: sha2 root dependency is absent or renamed")
    except (OSError, UnicodeError, tomllib.TOMLDecodeError, KeyError, TypeError, ValueError) as exc:
        return [f"hepta-types: cannot validate pure manifest: {exc}"]

    def visit(value: Any, scope: tuple[str, ...]) -> None:
        if not isinstance(value, dict):
            return
        for name, child in value.items():
            if name in DEPENDENCY_SECTIONS and isinstance(child, dict):
                for alias, item in child.items():
                    package = item.get("package", alias) if isinstance(item, dict) else alias
                    # Production and build dependencies retain only sha2.
                    # The assertion helper is confined to dev-dependencies,
                    # including target-specific development tables.
                    allowed = alias == "sha2" or (
                        name == "dev-dependencies" and alias == "pretty_assertions"
                    )
                    location = ".".join((*scope, name))
                    if not allowed or package != alias:
                        errors.append(
                            f"hepta-types: {location}.{alias} "
                            f"introduces non-pure dependency {package}"
                        )
                        continue
                    if isinstance(item, dict) and item.get("workspace") is True:
                        inherited = root_deps.get(alias)
                        if inherited is None:
                            errors.append(
                                f"hepta-types: {location}.{alias} "
                                "has no root workspace dependency"
                            )
                            continue
                        inherited_package = (
                            inherited.get("package", alias)
                            if isinstance(inherited, dict)
                            else alias
                        )
                        if inherited_package != alias:
                            errors.append(
                                f"hepta-types: {location}.{alias} "
                                f"introduces non-pure dependency {inherited_package}"
                            )
            if isinstance(child, dict):
                visit(child, (*scope, name))

    visit(manifest, ())
    pure = root / "codex-rs" / "hepta-types" / "src" / "execution_contract.rs"
    facade = root / "codex-rs" / "hepta-codex-adapter" / "src" / "execution_contract.rs"
    try:
        pure_source = pure.read_text(encoding="utf-8")
        facade_source = facade.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return errors + [f"hepta-types: missing source/facade: {exc}"]
    if re.search(r"\bcodex_[a-z0-9_]+::|\bextern\s+crate\s+codex_", pure_source):
        errors.append("hepta-types: pure execution contract imports a Codex crate")
    if "pub trait NativeExecutionAdapter" not in pure_source:
        errors.append("hepta-types: native execution contract missing")
    if "pub use codex_hepta_types::" not in facade_source:
        errors.append("hepta-codex-adapter: compatibility facade missing")
    # Prevent a second, independently mutable execution/receipt shape in
    # the Codex facade, which could bypass pure contract validation.
    if re.search(r"\b(?:pub\s+)?(?:struct|enum|trait)\s+(?:CellExecutionIntentV1|ExecutionReceiptV1|RuntimeReceiptV1)\b", facade_source):
        errors.append("hepta-codex-adapter: duplicate execution contract definition")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    args = parser.parse_args(argv)
    violations = check_workspace(args.root)
    violations.extend(check_pure_cell_contract(args.root))
    violations.extend(check_foundation_source_profile(args.root))
    violations.extend(check_native_facade_source(args.root))
    for violation in violations:
        print(violation, file=sys.stderr)
    if violations:
        return 1
    print(
        f"Cell/Codex crate isolation: {len(CELL_CRATES)} owners checked; "
        "no direct harness dependencies"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
