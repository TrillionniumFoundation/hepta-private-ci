#!/usr/bin/env python3
"""Select the smallest trustworthy CI boundary for an exact Git diff.

Known Hepta packages stay on the module-local path. Shared repository build
inputs and unknown non-Hepta code retain the full-repository fallback. Derived
views never acquire native scope merely because they are checked in.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from pathlib import PurePosixPath
from typing import Iterable

GROUPS = frozenset({"inference", "effects", "lifecycle", "learning", "objective"})
PACKAGE_GROUPS = {
    "hepta-infer-core": {"inference"},
    "hepta-operations": {"effects", "lifecycle"},
    "hepta-automation": {"effects", "lifecycle"},
    "hepta-contracts": set(GROUPS),
    "hepta-control-plane": {"lifecycle", "effects", "objective"},
    "hepta-supervisor": {"lifecycle", "effects"},
    "hepta-fleet": {"lifecycle"},
    "hepta-agentd": set(GROUPS),
    "hepta-types": set(GROUPS),
    "hepta-learning-ledger": {"learning"},
    "hepta-learning-artifacts": {"learning"},
    "hepta-intelligence-eval": {"learning"},
    "hepta-objective": {"objective", "learning"},
    "hepta-prompt-optimizer": {"objective", "learning"},
    "hepta-plasticity": {"learning", "lifecycle"},
    "hepta-intelligence": {"objective", "learning"},
    "hepta-intuition": {"objective", "learning"},
    "hepta-neuron": {"learning"},
    "hepta-ndu": {"objective", "learning"},
    "hepta-cognitive-read": {"learning"},
    "hepta-cognitive-store": {"learning", "lifecycle"},
    "hepta-memory-retrieval": {"learning"},
    "hepta-memory-federation": {"learning", "lifecycle"},
    "hepta-prompt-registry": {"objective", "learning"},
}

DERIVED_ONLY_DOCS = frozenset(
    {
        "docs/STATUS.md",
        "docs/learning/ALGORITHM_STATUS.md",
        "docs/readiness/STATUS.md",
        "docs/cns/STATUS.md",
        "docs/modules/SOURCE_BINDINGS.json",
        "docs/modules/MODULE_DOCS.json",
    }
)

FILE_GROUPS = {
    # Stable typed contracts with a single architecture concern should not
    # expand to every Hepta lane merely because they live in a shared crate.
    "codex-rs/hepta-types/src/topology.rs": {"lifecycle"},
    "codex-rs/hepta-control-plane/src/module_runtime.rs": {"lifecycle"},
    "codex-rs/hepta-control-plane/src/module_runtime_safety_tests.rs": {"lifecycle"},
    "codex-rs/hepta-supervisor/src/module_runtime.rs": {"lifecycle"},
    "codex-rs/hepta-supervisor/src/module_runtime_safety_tests.rs": {"lifecycle"},
    "codex-rs/hepta-fleet/src/module_catalog.rs": {"lifecycle"},
    "codex-rs/hepta-plasticity/src/topology_v3.rs": {"learning", "lifecycle"},
    "codex-rs/hepta-plasticity/src/durable_topology_registry.rs": {
        "learning",
        "lifecycle",
    },
}

# These integration fixtures cross production Bazel dependency boundaries
# that Cargo's dev-dependency feature set does not fully exercise. Keep the
# full Bazel matrix active for either source path.
BAZEL_SENSITIVE_TESTS = frozenset(
    {
        "codex-rs/hepta-agentd/tests/plasticity_process_e2e.rs",
        "codex-rs/hepta-automation/tests/automation.rs",
    }
)

# These packages own PoN's executable, TaskFlow attempt, control RPC, signed
# capability, and final-use boundaries. Shared/unknown build inputs also retain
# the paired qualification through full_repo below.
PON_PACKAGES = frozenset(
    {
        "hepta-agentd",
        "hepta-agent-protocol",
        "hepta-automation",
        "hepta-fleet",
        "hepta-authbus",
        "hepta-contracts",
        "hepta-types",
        "hepta-control-plane",
        "hepta-evidence",
        "hepta-paths",
    }
)


CANONICAL_DOC_GROUPS = {
    "docs/modules/MODULES.json": {"lifecycle"},
    "docs/architecture/ARCHITECTURE.json": set(GROUPS),
    "docs/data/DATA_AUTHORITY.json": set(GROUPS),
    "CALLERS.toml": {"effects", "lifecycle"},
}


def select(paths: Iterable[str], *, force_full: bool = False) -> dict[str, bool]:
    selected = set(GROUPS) if force_full else set()
    derived = force_full
    full_repo = force_full
    pon_pair = force_full
    runtime_codex = force_full
    chat_owner = force_full

    for path in paths:
        parts = PurePosixPath(path).parts
        if (
            not path
            or path.startswith("/")
            or ".." in parts
            or "\\" in path
            or "\x00" in path
        ):
            raise ValueError(f"invalid repository path: {path!r}")

        if (
            path.startswith("qualification/learning-artifacts/")
            or path.startswith("docs/modules/learning.artifacts/")
            or path
            in {
                "scripts/hepta-learning-artifacts-qualification.py",
                "scripts/hepta_learning_artifacts_qualification.py",
                "scripts/hepta_learning_artifacts_claims.py",
                "scripts/hepta-lane-e-closure.py",
                "scripts/test_hepta_learning_artifacts_qualification.py",
                "scripts/test_hepta_learning_artifacts_claims.py",
                "scripts/test_hepta_learning_artifacts_ci.py",
            }
        ):
            selected.add("learning")
            derived = True
            continue

        if len(parts) > 2 and parts[0] == "codex-rs" and parts[1] in PON_PACKAGES:
            pon_pair = True
        if path in {
            "scripts/hepta_pon_pair_ci.py",
            "scripts/test_hepta_pon_pair_ci.py",
        }:
            pon_pair = True
        runtime_codex |= (
            path.startswith("docs/modules/runtime.codex/")
            or path == "qualification/module-execution-dossiers/detail/runtime.codex.md"
        )
        if path.startswith(
            (
                "codex-rs/hepta-matrixd/",
                "codex-rs/hepta-matrix-store/",
                "codex-rs/hepta-agentd/",
                "codex-rs/ext/queue/",
                "codex-rs/app-server-client/",
                "codex-rs/app-server-protocol/",
                "codex-rs/core/",
                "codex-rs/state/",
                "codex-rs/protocol/",
                "apps/hepta-ui-shared/",
                "apps/hepta-control-ui/rust/",
            )
        ) or path in {
            "scripts/hepta_chat_owner_ci.py",
            "scripts/test_hepta_chat_owner_ci.py",
        }:
            chat_owner = True

        if path in DERIVED_ONLY_DOCS or path.startswith(
            "qualification/module-execution-dossiers/detail/"
        ):
            derived = True
            continue

        if path in {"README.md", "CONTRIBUTING.md"} or (
            path.startswith("docs/") and path.endswith(".md")
        ):
            continue

        if path in CANONICAL_DOC_GROUPS:
            selected.update(CANONICAL_DOC_GROUPS[path])
            derived = True
            continue

        if path.startswith("docs/contracts/") or path.startswith("docs/control-plane/"):
            selected.update(GROUPS)
            derived = True
            continue

        if path.startswith("docs/"):
            # Declarative documentation stays on the derived/static path.
            # Executable or unfamiliar file types under docs/ are not trusted
            # as prose merely because of their directory and retain the
            # conservative full-repository fallback.
            derived = True
            if PurePosixPath(path).suffix not in {".md", ".json", ".yaml", ".yml"}:
                selected.update(GROUPS)
                full_repo = True
            continue

        if path.startswith("apps/hepta-browser/"):
            selected.add("effects")
            continue

        if path in FILE_GROUPS:
            selected.update(FILE_GROUPS[path])
            continue

        if path in BAZEL_SENSITIVE_TESTS:
            # Exercise the Bazel product dependency boundary as well as native
            # owner tests; this fixture has a known Cargo/Bazel feature split.
            selected.update(GROUPS)
            full_repo = True
            continue

        if len(parts) > 2 and parts[0] == "codex-rs":
            package = parts[1]
            if package in PACKAGE_GROUPS:
                selected.update(PACKAGE_GROUPS[package])
                continue
            if package.startswith("hepta-"):
                # A newly introduced Hepta package stays inside architecture
                # qualification; workspace manifest/lock edits separately force
                # full repository validation.
                selected.update(GROUPS)
                continue
            full_repo = True
            selected.update(GROUPS)
            continue

        if path in {"codex-rs/Cargo.toml", "codex-rs/Cargo.lock"}:
            full_repo = True
            selected.update(GROUPS)
            continue

        if path.startswith("scripts/hepta_ci_") or path.startswith(
            ".github/workflows/"
        ):
            full_repo = True
            selected.update(GROUPS)
            derived = True
            continue

        if (
            path.startswith("scripts/hepta")
            or path.startswith("scripts/test_hepta")
            or (
                len(parts) == 3
                and path.startswith("scripts/tests/test_hepta")
                and PurePosixPath(path).suffix == ".py"
            )
        ):
            derived = True
            continue

        # Unknown shared source/build inputs are the conservative escape hatch.
        full_repo = True
        selected.update(GROUPS)
        derived = True

    return {
        **{group: group in selected for group in sorted(GROUPS)},
        "native": bool(selected),
        "derived": derived,
        "full_repo": full_repo,
        "pon_pair": pon_pair or full_repo,
        # Any native owner can reach the runtime through reverse/dev edges.
        # Keep its source and deterministic-merge qualification conservative.
        "runtime_codex": runtime_codex or bool(selected) or full_repo,
        "chat_owner": chat_owner or full_repo,
    }


def changed_paths(base: str, head: str) -> list[str]:
    if not all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (base, head)):
        raise ValueError(
            "base and head must be exact 40-character Git commit identities"
        )
    result = subprocess.run(
        [
            "git",
            "--no-replace-objects",
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--name-only",
            "--no-renames",
            "-z",
            base,
            head,
            "--",
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return [
        value.decode("utf-8", "strict") for value in result.stdout.split(b"\0") if value
    ]


def include_input_scope(
    scope: dict[str, bool],
    paths: list[str],
    base: str,
    head: str,
) -> dict[str, bool]:
    """Join embedded-input impact using exact Cargo OWNERS, never name guesses.

    Inspect all otherwise-static inputs, including JSON/YAML, not just prose.
    Only embedded inputs (or consumers with computed includes) widen native
    scope. Unrelated navigation documents remain lightweight. Native file-level
    scope is retained; this pass does not re-expand unrelated source changes.
    """
    if scope["full_repo"]:
        return scope
    static_paths = [path for path in paths if not select([path])["native"]]
    if not static_paths:
        return scope
    from hepta_ci_dependencies import graph, select_packages
    import tomllib

    # An invalid candidate graph is a failure, never an empty test plan.
    after = graph(Path.cwd(), head)
    try:
        before = graph(Path.cwd(), base)
    except (
        subprocess.CalledProcessError,
        ValueError,
        KeyError,
        tomllib.TOMLDecodeError,
    ):
        return select([], force_full=True)
    embedded = {path for path, _ in before.external_inputs | after.external_inputs}
    affected = [path for path in static_paths if path in embedded]
    opaque = before.opaque_input_consumers | after.opaque_input_consumers
    # A computed include can consume any otherwise-static input. Seed its exact
    # old/new owner paths and retain the dependency planner's reverse/dev edges.
    affected.extend(
        f"{root}/Cargo.toml"
        for root, package in sorted(
            set(before.owners.items()) | set(after.owners.items())
        )
        if package in opaque
    )
    if not affected:
        return scope
    impact = select_packages(affected, before, after)
    if impact["full_workspace"]:
        return select([], force_full=True)
    packages = set(impact["packages"])
    roots = [
        f"{root}/Cargo.toml"
        for root, package in after.owners.items()
        if package in packages
    ]
    extra = select(roots)
    return {key: value or extra[key] for key, value in scope.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    parser.add_argument("--head", required=True)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--github-output")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.head):
        parser.error("--head must be an exact 40-character Git commit identity")
    if not args.full and not args.base:
        parser.error("an exact --base is required unless --full is explicitly selected")
    paths = [] if args.full else changed_paths(args.base, args.head)
    scope = select(paths, force_full=args.full)
    if not args.full:
        scope = include_input_scope(scope, paths, args.base, args.head)
    print(
        json.dumps(
            {
                "source_head": args.head,
                "base": args.base,
                "paths": paths,
                "scope": scope,
            },
            sort_keys=True,
        )
    )
    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as stream:
            for name, enabled in scope.items():
                stream.write(f"{name}={str(enabled).lower()}\n")


if __name__ == "__main__":
    main()
