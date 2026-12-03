"""Admit exact-source Rust CI using bounded cleanup on its build filesystem."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess


def load_sibling(name: str):
    path = Path(__file__).resolve().with_name(name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cleanup = load_sibling("hepta_ci_scoped_disk")
admission = load_sibling("hepta_ci_disk_admission")
GIB = 1024**3
OPTIONAL_HOSTED_SDKS = cleanup.SDK_PATHS


def require_hosted_linux(environment: dict[str, str]) -> None:
    if platform.system() != "Linux":
        raise RuntimeError("disk admission requires an actual Linux host")
    for name, expected in (
        ("GITHUB_ACTIONS", "true"),
        ("RUNNER_OS", "Linux"),
        ("RUNNER_ENVIRONMENT", "github-hosted"),
    ):
        if environment.get(name) != expected:
            raise RuntimeError(
                "disk admission requires an ephemeral GitHub-hosted Linux runner"
            )


def eligible(target: Path, *, allowlist: tuple[Path, ...], workspace: Path) -> bool:
    """Classify legacy path requests; actual removal also requires all engine guards."""
    if target not in allowlist or not target.is_absolute() or target == Path("/"):
        return False
    if not target.is_dir() or target.is_mount():
        return False
    if (
        target == workspace
        or target in workspace.parents
        or workspace in target.parents
    ):
        return False
    return not any(path.is_symlink() for path in (target, *target.parents))


def build_target(workspace: Path, environment: dict[str, str]) -> Path:
    raw = environment.get("CARGO_TARGET_DIR", "target")
    target = Path(raw)
    if not target.is_absolute():
        target = workspace / "codex-rs" / target
    return Path(os.path.abspath(target))


def capacity(target: Path) -> dict:
    probe = target
    while not probe.exists():
        probe = probe.parent
    if not probe.is_dir():
        raise ValueError(
            "Cargo target must be a directory or have an existing directory ancestor"
        )
    return {
        "build_target": str(target),
        "measured_path": str(probe),
        "filesystem_device": probe.stat().st_dev,
        "free_bytes": shutil.disk_usage(probe).free,
    }


def apply_reclaim(
    workspace: Path,
    *,
    minimum_bytes: int,
    apply: bool,
    allowlist: tuple[Path, ...] | None = None,
    environment: dict[str, str] | None = None,
    evidence: dict | None = None,
    workspaces: tuple[Path, ...] | None = None,
) -> dict:
    if type(minimum_bytes) is not int or minimum_bytes < 0:
        raise ValueError("minimum_bytes must be a nonnegative integer")
    if allowlist is not None and tuple(allowlist) != cleanup.SDK_PATHS:
        raise ValueError("cleanup cannot expand or replace the fixed SDK allowlist")
    requested_target = build_target(
        workspace, os.environ if environment is None else environment
    )
    target = requested_target.resolve(strict=False)
    workspace_paths = workspaces or (
        workspace.absolute(),
        workspace.resolve(strict=True),
    )
    protected = tuple(dict.fromkeys((*workspace_paths, requested_target, target)))
    before = capacity(target)
    result = {} if evidence is None else evidence
    result.update(
        before_free_bytes=before["free_bytes"],
        after_free_bytes=before["free_bytes"],
        target_free_bytes=minimum_bytes,
        apply=apply,
        sdk_paths_reclaimed_or_planned=[],
        sdk_paths_skipped=[],
        removed_sdk_roots=[],
        attempted_sdk_roots=[],
        free_before_bytes=before["free_bytes"],
        build_capacity=before,
        capacity_observations=[before],
        sufficient=False,
    )
    try:
        if before["free_bytes"] >= minimum_bytes:
            return result
        plan = cleanup.collect_plan(protected)
        for entry in plan:
            current = capacity(target)
            if current["filesystem_device"] != before["filesystem_device"]:
                raise RuntimeError("build filesystem changed during disk admission")
            if current["free_bytes"] >= minimum_bytes:
                break
            if entry["device"] != before["filesystem_device"]:
                result["sdk_paths_skipped"].append(
                    {"path": entry["path"], "reason": "different filesystem"}
                )
                continue
            measured = {"path": entry["path"]}
            if apply and evidence is not None:
                if cleanup.inspect_sdk(Path(entry["path"]), protected) != entry:
                    raise RuntimeError("SDK identity changed before usage measurement")
                usage = subprocess.run(
                    [
                        "/usr/bin/sudo",
                        "-n",
                        "--",
                        "/usr/bin/du",
                        "-sB1",
                        "--one-file-system",
                        "--",
                        entry["path"],
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.split()
                if not usage or not usage[0].isdigit():
                    raise ValueError(
                        "SDK usage measurement did not return nonnegative bytes"
                    )
                measured["du_bytes"] = int(usage[0])
                result["attempted_sdk_roots"].append(measured)
            if apply:
                cleanup.apply_plan([entry], protected)
                result["removed_sdk_roots"].append(measured)
            result["sdk_paths_reclaimed_or_planned"].append(entry["path"])
            observed = capacity(target)
            result["capacity_observations"].append(observed)
            if observed["filesystem_device"] != before["filesystem_device"]:
                raise RuntimeError("build filesystem changed during disk admission")
    finally:
        after = capacity(target)
        result["capacity_observations"].append(after)
        if after["filesystem_device"] != before["filesystem_device"]:
            raise RuntimeError("build filesystem changed during disk admission")
        result.update(
            after_free_bytes=after["free_bytes"],
            free_after_bytes=after["free_bytes"],
            sufficient=after["free_bytes"] >= minimum_bytes,
            observed_free_change_bytes=after["free_bytes"] - before["free_bytes"],
            released_bytes=after["free_bytes"] - before["free_bytes"],
            free_change_is_observation_not_exclusive_attribution=True,
        )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--min-free-gib", type=int, default=20)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    if not 8 <= args.min_free_gib <= 80:
        parser.error("--min-free-gib must be in 8..80")
    require_hosted_linux(os.environ)
    workspaces = cleanup.protected_workspaces(os.environ)
    workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    receipt = admission.validate_receipt(args.receipt, workspaces)
    evidence = {
        "schema_version": 2,
        "qualification_scope": "disk-capacity-only",
        "test_results_included": False,
        "status": "running",
        "minimum_free_bytes": args.min_free_gib * GIB,
        **admission.bind_source(workspace, Path(__file__).resolve().parent, os.environ),
    }
    try:
        result = apply_reclaim(
            workspace,
            minimum_bytes=args.min_free_gib * GIB,
            apply=args.apply,
            evidence=evidence,
            workspaces=workspaces,
        )
        if args.apply and not result["sufficient"]:
            raise RuntimeError(
                "insufficient build-filesystem capacity after bounded SDK cleanup"
            )
        evidence["status"] = "passed" if args.apply else "dry-run"
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as error:
        evidence.update(status="failed", error=str(error))
    finally:
        try:
            admission.verify_checkout(workspace, evidence["source_sha"])
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            evidence.update(
                status="failed", source_unchanged=False, source_error=str(error)
            )
        admission.write_receipt(receipt, evidence, workspaces)
        print(json.dumps(evidence, sort_keys=True), flush=True)
    return 1 if evidence["status"] == "failed" else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"disk admission refused: {error}") from error
