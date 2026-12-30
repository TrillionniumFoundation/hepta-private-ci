"""Read only the exact original input allowlist; never starts model fitting."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import stat
import time

REQUIREMENTS_SHA256 = "5d343912b22120e3c834c238fe68e43afc6c845802c61bed82a1e3f81425f78d"
PROTOCOL_SHA256 = "b635c7bc0474486db1efeb2e9c3e326b59efb625bfb8264e1ae91ec778a9acc8"
HISTORIC_PREFIX = "/home/agent/hepta-decentralized-b949/hepta-private-ci/"


def inspect_file(path, expected):
    result = dict(path=str(path), expected=expected, matched=False)
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or any(p.is_symlink() for p in path.parents):
            raise ValueError("regular file with no symlink components required")
        if info.st_size > 2 * 1024 * 1024:
            raise ValueError("original allowlisted input exceeds read bound")
        data = path.read_bytes()
        after = path.stat()
        if (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("input changed during immutable-read observation")
        actual = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        result.update(actual=actual, matched=actual == expected)
        if not result["matched"]:
            result["error"] = "original bytes or digest mismatch"
    except (OSError, ValueError) as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)
    return result


def inspect_inputs(repo, inputs, requirements, protocol):
    start = time.perf_counter()
    req_raw, protocol_raw = requirements.read_bytes(), protocol.read_bytes()
    if hashlib.sha256(req_raw).hexdigest() != REQUIREMENTS_SHA256:
        raise ValueError("frozen input requirements changed")
    if hashlib.sha256(protocol_raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("frozen diagnostic protocol changed")
    req = json.loads(req_raw)
    rows = []
    for source in req["sources"]:
        if not source["path"].startswith(HISTORIC_PREFIX):
            raise ValueError("unknown historical source root")
        relative = Path(source["path"][len(HISTORIC_PREFIX):])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid source relative path")
        rows.append(dict(kind="source", **inspect_file(repo / relative,
            {"bytes": source["bytes"], "sha256": source["sha256"]})))
    for member, identity in req["required_archive_members"].items():
        relative = Path(member)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid original archive member")
        rows.append(dict(kind="original_data", **inspect_file(inputs / relative, identity)))
    matched = sum(r["matched"] for r in rows)
    return dict(schema="hepta.quadratic-input-file-gate.v1",
                status="files_ready_for_hidden_preflight" if matched == len(rows) else "blocked_missing_or_changed_original_files",
                requirements_sha256=REQUIREMENTS_SHA256, protocol_sha256=PROTOCOL_SHA256,
                required_files=len(rows), matched_files=matched, files=rows,
                hidden_preflight_executed=False, quadratic_fit_executed=False,
                new_text_metrics_computed=False, may_fit=False,
                remaining_gates=["four original checkpoint/state identities",
                    "four exact train and validation hidden cache identities",
                    "exact original moment array identities",
                    "four original validation target-loss identities",
                    "resource supervisor and frozen implementation identities"],
                environment=dict(python=platform.python_version(),
                    torch_module_present=importlib.util.find_spec("torch") is not None),
                elapsed_seconds=time.perf_counter() - start)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).parent
    result = inspect_inputs(args.repo.absolute(), args.inputs.absolute(),
                            here / "INPUT_REQUIREMENTS.json", here / "PROTOCOL.json")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k: result[k] for k in ("status", "required_files", "matched_files",
                    "quadratic_fit_executed", "new_text_metrics_computed")}))
    return 0 if result["status"] == "files_ready_for_hidden_preflight" else 2


if __name__ == "__main__":
    raise SystemExit(main())
