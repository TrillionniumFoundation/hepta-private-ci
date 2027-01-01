"""Package the source-bound CLI already built by the native owner qualification."""

import hashlib
import importlib.util
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .targets import REPO_ROOT
from .targets import PackageVariant
from .targets import TargetSpec


TARGET = "x86_64-unknown-linux-gnu"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_state() -> dict:
    def git(*arguments: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), *arguments], text=True
        ).strip()

    return {
        "revision": git("rev-parse", "HEAD"),
        "tree": git("rev-parse", "HEAD^{tree}"),
        "status": git("status", "--porcelain", "--untracked-files=normal"),
    }


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def admit_complete_report(summary_path: Path, hepta_root: Path | None = None) -> None:
    # Use an isolated interpreter so the existing validator's absolute imports
    # cannot resolve to an unrelated module already imported by the packager.
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
            "from validation_matrix import admit_package_report; "
            "admit_package_report(Path(sys.argv[2]), Path(sys.argv[3]), "
            "Path(sys.argv[4]) if len(sys.argv) == 5 else None)",
            str(REPO_ROOT / "hia"),
            str(REPO_ROOT),
            str(summary_path),
            *([str(hepta_root.resolve(strict=True))] if hepta_root is not None else []),
        ],
        check=True,
    )


@dataclass(frozen=True)
class QualifiedCli:
    binary: Path
    summary_path: Path
    summary_sha256: str
    source: dict
    receipt: dict
    toolchain: dict
    mode: str


def select_qualified_cli(
    summary_path: Path,
    spec: TargetSpec,
    variant: PackageVariant,
    *,
    hepta_root: Path | None = None,
) -> QualifiedCli:
    require(
        spec.target == TARGET and variant.name == "codex",
        "HIA qualification packaging currently supports only the GNU Linux x86-64 Codex CLI",
    )
    summary_path = summary_path.resolve(strict=True)
    summary_bytes = summary_path.read_bytes()
    summary = json.loads(summary_bytes)
    require(
        summary.get("schema") == "codex.hia.validation.v1"
        and summary.get("status") == "passed",
        "HIA qualification must have completed successfully",
    )
    mode = summary.get("consumer_mode")
    require(
        mode in ("default", "native"), "select one default or native qualification run"
    )
    stages = summary.get("stages", [])
    require(
        stages
        and all(row.get("status") == "passed" for row in stages)
        and len({row.get("name") for row in stages}) == len(stages),
        "HIA qualification has incomplete, failed or duplicate stages",
    )
    by_name = {row["name"]: row for row in stages}
    for name in ("source", "plan-coverage", "inputs-unchanged"):
        require(name in by_name, f"HIA qualification is missing {name}")
    source = by_name["source"].get("result")
    require(
        isinstance(source, dict)
        and source == source_state()
        and not source.get("status"),
        "HIA qualification must match the current clean source commit and tree",
    )
    driver = summary.get("driver", {})
    require(
        driver.get("path") == str((REPO_ROOT / "hia/validate.py").resolve())
        and driver.get("sha256") == sha256(REPO_ROOT / "hia/validate.py"),
        "HIA qualification driver differs from this checkout",
    )
    toolchain = json.loads((REPO_ROOT / "hia/toolchain.json").read_text())
    require(
        summary.get("toolchain") == toolchain and toolchain.get("target") == TARGET,
        "HIA qualification compiler or target differs",
    )
    if hepta_root is None:
        admit_complete_report(summary_path)
    else:
        admit_complete_report(summary_path, hepta_root=hepta_root)
    name = f"{mode}-agentd-codex-" + (
        "policy-admission" if mode == "native" else "build"
    )
    require(name in by_name, "HIA qualification has no admitted production CLI")
    receipt = by_name[name].get("result", {})
    require(
        mode != "native" or receipt.get("native_policy", {}).get("passed") is True,
        "native CLI compiler policy was not admitted",
    )
    binary = summary_path.parent / "agentd-codex" / mode / "codex"
    require(
        receipt.get("executable") == str(binary),
        "HIA qualification selected a different CLI artifact",
    )
    selected = QualifiedCli(
        binary,
        summary_path,
        hashlib.sha256(summary_bytes).hexdigest(),
        source,
        receipt,
        toolchain,
        mode,
    )
    admit_qualified_cli(selected)
    return selected


def admit_qualified_cli(selected: QualifiedCli) -> None:
    require(
        sha256(selected.summary_path) == selected.summary_sha256
        and source_state() == selected.source,
        "HIA qualification or product source changed while packaging",
    )
    # Reuse the same admission as the real owner tests, including all retained
    # native policy artifacts; do not invent a weaker packaging-only receipt.
    path = REPO_ROOT / "hia/runtime_test_support.py"
    spec = importlib.util.spec_from_file_location("hia_package_runtime_support", path)
    module = importlib.util.module_from_spec(spec)
    # Execute these exact source bytes without writing an interpreter cache into
    # the qualified checkout. The following admission must see that source clean.
    exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    module.admit_codex_cli(selected.receipt, selected.mode == "native")


def write_package_record(package_dir: Path, selected: QualifiedCli) -> None:
    admit_qualified_cli(selected)
    require(
        sha256(package_dir / "bin/codex") == selected.receipt["sha256"],
        "packaged CLI differs from the qualified executable",
    )
    record = {
        "schema": "codex.hia.component-package.v1",
        "mode": selected.mode,
        "target": TARGET,
        "source_revision": selected.source["revision"],
        "source_tree": selected.source["tree"],
        "compiler_revision": selected.toolchain["revision"],
        "entrypoint_sha256": selected.receipt["sha256"],
        "qualification_summary_sha256": selected.summary_sha256,
        "whole_product_rewritten": False,
    }
    (package_dir / "hia-components.json").write_text(
        json.dumps(record, indent=2) + "\n"
    )
