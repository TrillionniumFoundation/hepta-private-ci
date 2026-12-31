"""Bounded byte retention only; never imports qualification or numerical code."""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile

MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_regular(path, cap=MAX_FILE):
    path = Path(path)
    require(path.resolve(strict=True) == path, "redirected file path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap, "bounded unique regular file")
        raw = stream.read(cap + 1)
        require(len(raw) == before.st_size
                and identity(before) == identity(os.fstat(stream.fileno()))
                == identity(path.stat(follow_symlinks=False)), "file changed during read")
    return raw


def new_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= MAX_FILE, "transport record bound")
    with Path(path).open("xb") as stream:
        require(stream.write(raw) == len(raw), "short transport record")
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": digest(raw)}


def verify_source(root, request):
    source = root / "source"
    raw = read_regular(root / "SOURCE_TRANSPORT_MANIFEST.json", 65536)
    require(digest(raw) == request["transport_manifest_sha256"], "transport manifest pin")
    manifest = json.loads(raw)
    package = read_regular(root / "finite_belief_v2_frozen_source.zip")
    require(digest(package) == request["archive_sha256"] and len(package) == 139029,
            "complete frozen archive pin")
    expected = {row["path"]: row for row in manifest["archive"]["members"]}
    require(len(expected) == 47, "exact source roster")
    actual, entries = {}, 0
    for path in source.rglob("*"):
        entries += 1
        require(entries <= 100 and not path.is_symlink(), "bounded source tree")
        if path.is_file():
            name = path.relative_to(source).as_posix()
            require(name in expected, "unknown staged source")
            raw = read_regular(path)
            row = {"bytes": len(raw), "sha256": digest(raw)}
            require(row == {key: expected[name][key] for key in row}, "staged source pin")
            actual[name] = row
        else:
            require(path.is_dir(), "special source entry")
    require(set(actual) == set(expected) and sum(row["bytes"] for row in actual.values()) == 383944,
            "complete staged source readback")
    require(actual["SOURCE_FREEZE_V2.json"]["sha256"] == request["freeze_sha256"], "freeze pin")
    return actual


def collect_output(root, output, request, process_exit_code):
    raw = read_regular(root / "LITERAL_ARTIFACT_ALLOWLIST.json", 65536)
    require(digest(raw) == request["allowlist_sha256"], "literal output allowlist pin")
    allowlist = json.loads(raw)
    normal = set(allowlist["normal_completion_expected_names"])
    allowed = normal | set(allowlist["failure_retention_additional_allowed_names"])
    require(len(normal) == 111 and len(allowed) == 141, "literal roster sizes")
    require(output.is_dir() and output.resolve() == output, "actual output directory")
    bodies, rows, entries, total = {}, {}, 0, 0
    for path in output.rglob("*"):
        entries += 1
        require(entries <= 168 and not path.is_symlink(), "bounded output tree")
        if path.is_file():
            name = path.relative_to(output).as_posix()
            require(name in allowed and len(rows) < 128, "unknown or excess output file")
            body = read_regular(path)
            total += len(body)
            require(total <= MAX_TOTAL, "inclusive output byte cap")
            bodies[name] = body
            rows[name] = {"relative_path": name, "bytes": len(body), "sha256": digest(body)}
        else:
            require(path.is_dir(), "special output entry")
    gates = {"exact_normal_roster": set(rows) == normal,
             "manifest_valid": False, "qualification_passed": False,
             "terminal_gate_passed": False, "process_exit_zero": process_exit_code == 0}
    diagnostics = []
    try:
        manifest = json.loads(bodies["ARTIFACT_MANIFEST.json"])
        expected_rows = [rows[name] for name in sorted(rows) if name != "ARTIFACT_MANIFEST.json"]
        require(manifest["files_excluding_self"] == expected_rows
                and manifest["files_including_self"] == len(rows)
                and manifest["bytes_including_self"] == total
                and manifest["bytes_excluding_self"] == total - len(bodies["ARTIFACT_MANIFEST.json"])
                and manifest["self_identity_external"] is True,
                "complete inclusive artifact manifest")
        gates["manifest_valid"] = True
        qualification = json.loads(bodies["QUALIFICATION.json"])
        terminal = json.loads(bodies["TERMINAL_GATE.json"])
        gates["qualification_passed"] = qualification.get("passed") is True
        gates["terminal_gate_passed"] = (terminal.get("passed") is True
            and terminal.get("qualification") == rows["QUALIFICATION.json"])
    except (KeyError, ValueError, TypeError) as error:
        diagnostics.append({"type": type(error).__name__, "message": str(error)[:512]})
    archive = root / "SCIENCE_OUTPUT_ORIGINALS.zip"
    with archive.open("xb") as stream:
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, allowZip64=False) as z:
            for name in sorted(bodies):
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                z.writestr(info, bodies[name])
        stream.flush()
        os.fsync(stream.fileno())
    archive_raw = read_regular(archive, MAX_TOTAL + 65536)
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None and set(z.namelist()) == set(rows)
                and len(z.namelist()) == len(rows), "retained archive roster or CRC")
        for name in rows:
            require(z.read(name) == bodies[name], "retained archive bytes")
    for name in rows:
        require(read_regular(output / name) == bodies[name], "output changed during archival")
    return {"files": [rows[name] for name in sorted(rows)], "total_bytes": total,
            "archive": {"filename": archive.name, "bytes": len(archive_raw), "sha256": digest(archive_raw)},
            "archive_header_time_is_execution_time": False, "gates": gates,
            "intake_passed": all(gates.values()), "diagnostics": diagnostics}
