#!/usr/bin/env python3
"""Run the isolated federation-wire qualification with repository test defaults."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARGO_ROOT = ROOT / "codex-rs"
MANIFEST = CARGO_ROOT / "hepta-memory-federation-wire/Cargo.toml"


def absent_package_conjunction(predicate: str, package_names: set[str]) -> bool:
    """Prove a complete, supported conjunction is false for this package graph.

    A prefix alone is insufficient: ``absent & unavailable | present`` still
    applies to present tests. Unknown matchers and syntax stay untouched so
    nextest remains responsible for validating them.
    """
    prefix = re.match(r"package\(([A-Za-z0-9_-]+)\)\s*&", predicate)
    if prefix is None or prefix.group(1) in package_names:
        return False
    token = re.compile(
        r"\s*(package\([A-Za-z0-9_-]+\)|test\(=?[A-Za-z0-9_:]+\)|kind\(test\)|[()&|])"
    )
    tokens: list[str] = []
    offset = 0
    while offset < len(predicate):
        if not predicate[offset:].strip():
            break
        match = token.match(predicate, offset)
        if match is None:
            return False
        tokens.append(match.group(1))
        offset = match.end()
    cursor = 0

    def atom() -> None:
        nonlocal cursor
        if cursor >= len(tokens):
            raise ValueError("missing filter operand")
        value = tokens[cursor]
        cursor += 1
        if value == "(":
            expression()
            if cursor >= len(tokens) or tokens[cursor] != ")":
                raise ValueError("unclosed filter group")
            cursor += 1
        elif value in {"&", "|", ")"}:
            raise ValueError("invalid filter operand")

    def conjunction() -> None:
        nonlocal cursor
        atom()
        while cursor < len(tokens) and tokens[cursor] == "&":
            cursor += 1
            atom()

    def expression() -> bool:
        nonlocal cursor
        conjunction()
        union = False
        while cursor < len(tokens) and tokens[cursor] == "|":
            union = True
            cursor += 1
            conjunction()
        return union

    try:
        has_outer_union = expression()
    except ValueError:
        return False
    return cursor == len(tokens) and not has_outer_union


def absent_package_filter(predicate: str, package_names: set[str]) -> bool:
    """Prove grouped unions false only when every arm is known inapplicable.

    Preserve unsupported matchers, malformed expressions, and every union with
    an applicable or unknown arm. Conjunctions retain the existing narrow proof.
    """
    predicate = predicate.strip()
    if absent_package_conjunction(predicate, package_names):
        return True
    depth = 0
    start = 0
    arms: list[str] = []
    closes_outer_early = False
    for index, character in enumerate(predicate):
        if character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth < 0:
                return False
            if depth == 0 and index != len(predicate) - 1:
                closes_outer_early = True
        elif character == "|" and depth == 0:
            arms.append(predicate[start:index])
            start = index + 1
    if depth != 0:
        return False
    if arms:
        arms.append(predicate[start:])
        return all(absent_package_filter(arm, package_names) for arm in arms)
    if predicate.startswith("(") and predicate.endswith(")") and not closes_outer_early:
        return absent_package_filter(predicate[1:-1], package_names)
    return False


def project_nextest_config(
    source: str, package_names: set[str]
) -> tuple[str, list[dict]]:
    """Drop only provably inapplicable exact-package filter overrides."""
    sections: list[str] = []
    for line in source.splitlines(keepends=True):
        if line.startswith("[") or not sections:
            sections.append(line)
        else:
            sections[-1] += line
    kept: list[str] = []
    removed: list[dict] = []
    for section in sections:
        header = section.splitlines()[0]
        match = re.fullmatch(r"\[\[profile\.([A-Za-z0-9_-]+)\.overrides\]\]", header)
        if match:
            profile = match.group(1)
            row = tomllib.loads(section)["profile"][profile]["overrides"][0]
            predicate = row.get("filter", "")
            if absent_package_filter(predicate, package_names):
                removed.append({"profile": profile, "override": row})
                continue
        kept.append(section)
    projected = "".join(kept)
    expected = copy.deepcopy(tomllib.loads(source))
    for row in removed:
        profile = expected["profile"][row["profile"]]
        profile["overrides"].remove(row["override"])
        if not profile["overrides"]:
            del profile["overrides"]
    if tomllib.loads(projected) != expected:
        raise ValueError("projection changed settings beyond absent package overrides")
    return projected, removed


def run(argv: list[str], output: Path, name: str) -> str:
    print(json.dumps({"phase": name, "argv": argv}), flush=True)
    lines: list[str] = []
    with (output / f"{name}.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            argv,
            cwd=CARGO_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        assert process.stdout is not None
        for line in process.stdout:
            log.write(line)
            log.flush()
            print(line, end="", flush=True)
            lines.append(line)
        returncode = process.wait()
    if returncode:
        raise subprocess.CalledProcessError(returncode, argv)
    return "".join(lines)


def qualify(phase: str, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    manifest_arg = str(MANIFEST)
    root_manifest = tomllib.loads((CARGO_ROOT / "Cargo.toml").read_text())
    manifest = tomllib.loads(MANIFEST.read_text())
    if manifest["workspace"]["lints"] != root_manifest["workspace"]["lints"]:
        raise ValueError("isolated workspace lint policy drifted from codex-rs")
    metadata = json.loads(
        subprocess.check_output(
            [
                "cargo",
                "metadata",
                "--locked",
                "--format-version=1",
                "--manifest-path",
                manifest_arg,
            ],
            cwd=CARGO_ROOT,
            text=True,
        )
    )
    metadata_bytes = (json.dumps(metadata, sort_keys=True) + "\n").encode()
    (output / "metadata.json").write_bytes(metadata_bytes)
    if Path(metadata["workspace_root"]).resolve() != MANIFEST.parent:
        raise ValueError("federation-wire must retain its independent workspace")
    if phase in {"all", "test"}:
        source = (CARGO_ROOT / ".config/nextest.toml").read_text()
        projected, removed = project_nextest_config(
            source, {package["name"] for package in metadata["packages"]}
        )
        config = output / "nextest.toml"
        config.write_text(projected)
        (output / "nextest-projection.json").write_text(
            json.dumps(
                {
                    "sourceSha256": hashlib.sha256(source.encode()).hexdigest(),
                    "projectedSha256": hashlib.sha256(projected.encode()).hexdigest(),
                    "metadataSha256": hashlib.sha256(metadata_bytes).hexdigest(),
                    "metadataPackages": sorted(
                        package["name"] for package in metadata["packages"]
                    ),
                    "removedAbsentPackageOverrides": removed,
                    "allOtherSettingsUnchanged": True,
                },
                indent=2,
            )
            + "\n"
        )
        test_args = [
            "just",
            "test",
            "--manifest-path",
            manifest_arg,
            "--config-file",
            str(config),
            "--locked",
            "--test-threads",
            "1",
            "--success-output",
            "immediate",
        ]
        # The canonical engine is a dependency of this standalone workspace.
        run(
            test_args + ["-p", "codex-hepta-memory-federation", "--lib"],
            output,
            "canonical-v2-lib-tests",
        )
        run(test_args, output, "unit-tests")
    if phase in {"all", "docs"}:
        # Use Cargo's artifact messages for the current library, never a cached
        # filename glob: missing --extern can falsely satisfy compile_fail.
        build = run(
            [
                "cargo",
                "build",
                "--manifest-path",
                manifest_arg,
                "--locked",
                "--lib",
                "--message-format=json",
            ],
            output,
            "doc-library",
        )
        artifacts: set[str] = set()
        for line in build.splitlines():
            if not line.startswith("{"):
                continue
            message = json.loads(line)
            if (
                message.get("reason") == "compiler-artifact"
                and message.get("package_id") == metadata["resolve"]["root"]
                and message["target"]["name"] == "codex_hepta_memory_federation_wire"
            ):
                artifacts.update(
                    name for name in message["filenames"] if name.endswith(".rlib")
                )
        if len(artifacts) != 1:
            raise ValueError(f"expected one current library artifact, got {artifacts}")
        result = run(
            [
                "cargo",
                "rustdoc",
                "--manifest-path",
                manifest_arg,
                "--locked",
                "--lib",
                "--",
                "--test",
                "--test-args",
                "--show-output",
                "--extern",
                "codex_hepta_memory_federation_wire=" + artifacts.pop(),
            ],
            output,
            "compile-fail-docs",
        )
        for diagnostic in ("E0599", "E0616", "E0451"):
            if diagnostic not in result:
                raise ValueError(
                    f"compile_fail boundary was not exercised: {diagnostic}"
                )
    if phase in {"all", "capacity"}:
        result_path = output / "capacity.json"
        run(
            [
                "cargo",
                "run",
                "--manifest-path",
                manifest_arg,
                "--locked",
                "--bin",
                "memory_federation_capacity_probe",
                "--",
                str(result_path),
            ],
            output,
            "capacity-probe",
        )
        metrics = json.loads(result_path.read_text())
        if (
            metrics.get("schema") != "hepta.memory-federation.capacity-probe.v1"
            or metrics.get("profile") != "logical-host-candidate-not-production-slo"
        ):
            raise ValueError(
                "capacity probe did not emit its original qualification profile"
            )
    if phase in {"all", "lint"}:
        run(
            [
                "cargo",
                "clippy",
                "--manifest-path",
                manifest_arg,
                "--locked",
                "--all-targets",
                "--",
                "-D",
                "warnings",
            ],
            output,
            "clippy",
        )
        run(
            ["cargo", "fmt", "--manifest-path", manifest_arg, "--", "--check"],
            output,
            "format-check",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--phase", choices=("all", "test", "docs", "capacity", "lint"), default="all"
    )
    args = parser.parse_args()
    qualify(args.phase, args.output_dir.resolve())


if __name__ == "__main__":
    main()
