#!/usr/bin/env python3
"""Reject direct Codex harness dependencies from Hepta cell/decision crates.

A source-only architectural gate; it does not grant runtime, model, tool or
promotion authority. Cell owners may depend on Hepta contracts and pure
utilities, but execution effects must enter through the typed adapter owner.
"""

import argparse
import re
from pathlib import Path
import sys
import tomllib
from typing import Any

PURE_COMPUTE_CRATES = frozenset(("hepta-bellman-core", "hepta-encoder-core"))
CELL_CRATES = (
    "hepta-neuron",
    "hepta-intuition",
    "hepta-ndu",
    "hepta-plasticity",
    "hepta-infer-core",
    "hepta-cognitive-types",
    "hepta-types",
    "hepta-bellman-core",
    "hepta-encoder-core",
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
        "codex-hepta-ndu",
        "codex-hepta-intuition",
        "codex-hepta-plasticity",
        "codex-hepta-cognitive-types",
        "codex-hepta-bellman-core",
        "codex-hepta-encoder-core",
        "codex-utils-absolute-path",
    )
)


def normalized_package(name: str) -> str:
    return name.lower().replace("_", "-")


def prohibited_package(package: str) -> bool:
    package = normalized_package(package)
    return package.startswith("codex-") and package not in ALLOWED_PACKAGES


def _reviewed_infer_dependency(
    crate: str,
    keys: tuple[str, ...],
    section: str,
    alias: str,
    declaration: Any,
    workspace_dependencies: dict[str, Any] | None,
) -> bool:
    """Preserve two exact existing Infer support edges, not a package allowance."""
    if crate != "hepta-infer-core" or keys:
        return False
    # The retained production WAL passes its owned file to the Evidence metrics
    # writer. Other owners, dependency tables, aliases and declarations stay denied.
    if section == "dependencies" and alias == "codex-hepta-evidence":
        return declaration == {"path": "../hepta-evidence"}
    # Only Infer's integration crash test resolves its already-built fault child.
    # A root alias or package override must not turn this dev edge into a harness.
    return (
        section == "dev-dependencies"
        and alias == "codex-utils-cargo-bin"
        and isinstance(declaration, dict)
        and declaration.get("workspace") is True
        and declaration == {"workspace": True}
        and workspace_dependencies is not None
        and workspace_dependencies.get(alias) == {"path": "utils/cargo-bin"}
    )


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
                    if crate in PURE_COMPUTE_CRATES:
                        if not (
                            not keys
                            and key == "dependencies"
                            and alias == "codex-hepta-types"
                            and declaration == {"path": "../hepta-types"}
                        ):
                            location = ".".join((*keys, key, alias))
                            violations.append(
                                f"{crate}: {location} is outside the pure compute type dependency"
                            )
                        continue
                    package = (
                        declaration.get("package", alias)
                        if isinstance(declaration, dict)
                        else alias
                    )
                    reviewed = _reviewed_infer_dependency(
                        crate, keys, key, alias, declaration, workspace_dependencies
                    )
                    if (
                        isinstance(package, str)
                        and prohibited_package(package)
                        and not reviewed
                    ):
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
                    if (
                        isinstance(package, str)
                        and prohibited_package(package)
                        and not reviewed
                    ):
                        location = ".".join((*keys, key))
                        violations.append(
                            f"{crate}: {location}.{alias} directly depends on "
                            f"the Codex execution crate {package}"
                        )
            elif isinstance(child, dict):
                visit(child, (*keys, key))

    visit(manifest, ())
    return violations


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
        if name in PURE_COMPUTE_CRATES:
            package_data = package_info if isinstance(package_info, dict) else {}
            if package_data.get("build") not in (None, False) or (
                manifest_file.parent / "build.rs"
            ).exists():
                violations.append(f"{name}: build scripts are outside the pure compute boundary")
            lib_info = manifest.get("lib", {})
            if not isinstance(lib_info, dict) or lib_info.get("proc-macro", False):
                violations.append(f"{name}: procedural macros are outside the pure compute boundary")
        violations.extend(check_manifest(manifest, name, workspace_deps))
    return violations


def check_pure_compute_sources(root: Path) -> list[str]:
    """Keep the shared implementations free of concrete IO and execution imports."""
    violations: list[str] = []
    for name in sorted(PURE_COMPUTE_CRATES):
        source_dir = root / "codex-rs" / name / "src"
        paths = sorted(source_dir.glob("**/*.rs"))
        if not paths or not (source_dir / "lib.rs").is_file():
            violations.append(f"{name}: missing shared computation source")
        for path in paths:
            try:
                source = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                violations.append(f"{name}: cannot read {path.name}: {exc}")
                continue
            imports = re.findall(
                r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?(?:use|extern\s+crate)\s+"
                r"(codex_[A-Za-z_0-9]+|hepta_runtime)\b",
                source,
            )
            denied = sorted(set(imports) - {"codex_hepta_types"})
            if denied:
                violations.append(f"{name}/{path.name}: effect-owner imports {denied}")
            if re.search(r"\bstd::(?:process|net|fs)\b", source) or re.search(
                r"\bstd::\s*\{[^}]*\b(?:process|net|fs)\b", source
            ):
                violations.append(f"{name}/{path.name}: concrete IO or execution import")
    return violations



def check_pure_contract_source(root: Path) -> list[str]:
    """Deny Codex/runtime effect imports in the extracted Cell contract.

    Structural/source-only: execution and external authority validation remain
    independent and require actual runtime and signature receipts.
    """
    path = root / "codex-rs" / "hepta-types" / "src" / "execution_contract.rs"
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"hepta-types: missing pure execution contract: {exc}"]
    violations: list[str] = []
    for declaration in (
        "pub struct CellExecutionIntentV1",
        "pub struct ExecutionReceiptV1",
        "pub struct RuntimeToolIntentV1",
        "pub struct RuntimeReceiptV1",
        "pub trait NativeExecutionAdapter",
    ):
        if declaration not in source:
            violations.append(f"hepta-types: missing {declaration}")
    forbidden = re.findall(
        r"(?m)^\s*(?:pub\s+)?(?:use|extern\s+crate)\s+"
        r"(codex_[A-Za-z_0-9]+|hepta_runtime)\b",
        source,
    )
    if forbidden:
        violations.append(f"hepta-types: forbidden imports {sorted(set(forbidden))}")
    if re.search(r"\bstd::(?:process|net|fs)::", source):
        violations.append("hepta-types: OS effect imports forbidden")
    return violations

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    args = parser.parse_args(argv)
    violations = check_workspace(args.root)
    violations.extend(check_pure_contract_source(args.root))
    violations.extend(check_pure_compute_sources(args.root))
    for violation in violations:
        print(violation, file=sys.stderr)
    if violations:
        return 1
    print(
        f"Cell/Codex crate isolation: {len(CELL_CRATES)} owners checked; "
        "no direct harness dependencies; exact Infer support edges only"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
