"""Materialize exact original SHA2 dependencies for Control and Prompt oracles."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import tarfile


ENVIRONMENT = "HIA_PROMPT_LOCAL_SHADOW_SHA2_CUSTODY"
ARCHIVE_BYTES = 5_935_735
ARCHIVE_SHA256 = "e33dad0bd14d3f4579f8ead18533809aa16d62b3efa06c6f737da6f48f76de3f"
MANIFEST_SHA256 = "851b4d6fa90c4cdf7d32284db4b9b0cd5c6e05be3c48752139da4d60158cdb48"
REPORT_SHA256 = "48f2660aecac50340a77ad6a93616db19b0952b4e171f618ba7b6a171400adf4"
REQUIRED_MODULES = frozenset((
    "control_owner_set_digest", "control_grant_request_digest",
    "control_prepared_plan_digest", "control_ndu_evaluation_digest",
    "control_snapshot_digest", "control_plan_receipt_digest", "control_candidate_digest",
    "control_planner_journal", "control_journal_anchor",
    "prompt_local_shadow",
))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def record(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            f"original dependency input must be a distinct regular file: {path}")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    after = path.lstat()
    require((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            f"original dependency input changed while hashing: {path}")
    return {"path": str(path), "bytes": info.st_size, "sha256": digest}


def inventory(directory):
    require(not directory.is_symlink() and directory.is_dir(),
            "explicit original dependency custody directory is unavailable")
    manifest_path = directory / "manifest.json"
    manifest_record = record(manifest_path)
    require(manifest_record["sha256"] == MANIFEST_SHA256,
            "original dependency custody manifest differs")
    raw = manifest_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256,
            "original dependency custody manifest changed before parsing")
    manifest = json.loads(raw)
    require(manifest["schema"] == "hia.prompt-local-shadow-encoding.sha2-custody.v1"
            and manifest["source_report_sha256"] == REPORT_SHA256
            and len(manifest["entries"]) == 680,
            "original dependency custody authority differs")
    expected = {row["relative_path"]: row for row in manifest["entries"]}
    require(len(expected) == 680, "duplicate original dependency input")
    actual = {}
    for path in sorted(directory.rglob("*")):
        require(not path.is_symlink(), "original dependency custody contains a link")
        if path.is_dir():
            continue
        relative = path.relative_to(directory).as_posix()
        actual[relative] = record(path)
    require(set(actual) == set(expected) | {"manifest.json"},
            "original dependency custody file set differs")
    for relative, row in expected.items():
        require(all(actual[relative][key] == row[key] for key in ("bytes", "sha256")),
                f"original dependency custody file differs: {relative}")
    require(actual["evidence/original-report.json"]["sha256"] == REPORT_SHA256,
            "original dependency producing report differs")
    return {"manifest": manifest_record, "entries": actual}


def extract(archive, destination):
    authority = record(archive)
    require(authority["bytes"] == ARCHIVE_BYTES and authority["sha256"] == ARCHIVE_SHA256,
            "selected original dependency archive differs")
    with tarfile.open(archive, "r:gz") as stream:
        members = stream.getmembers()
        names = [member.name for member in members]
        require(len(names) == len(set(names)), "duplicate original dependency archive member")
        files = {}
        manifests = []
        for member in members:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and ".." not in path.parts
                    and (member.isdir() or member.isfile()),
                    "unsafe original dependency archive member")
            if not member.isfile():
                continue
            require(member.size <= 134_217_728, "original dependency member is too large")
            require(path not in files, "duplicate normalized original dependency archive member")
            files[path] = member
            if path.name == "manifest.json":
                raw = stream.extractfile(member).read()
                if hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256:
                    manifests.append(path)
        require(len(manifests) == 1, "original dependency archive manifest is missing or ambiguous")
        prefix = manifests[0].parent
        destination.mkdir()
        for path, member in files.items():
            require(path.is_relative_to(prefix), "original dependency archive escapes its package")
            relative = path.relative_to(prefix)
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                shutil.copyfileobj(stream.extractfile(member), output)
            target.chmod(member.mode & 0o777)
    require(record(archive) == authority, "original dependency archive changed during extraction")
    return authority


def prepare(run, repo, environment, modules, dependencies=(), *, archive=None):
    selected = sorted(REQUIRED_MODULES.intersection(modules))
    if not selected:
        return None, {}
    destination = run.output / "original-sha2-custody"
    report_path = run.output / "reports/original-sha2-custody.json"
    report = {
        "schema": "codex.hia.original-sha2-custody-inputs.v1",
        "required_modules": selected, "passed": False,
        "new_cargo_commands": 0, "new_native_commands": 0,
        "original_execution_transferred": False, "native_qualification_transferred": False,
        "original_per_gate_lock_and_toolchain_admission_required": True,
    }

    def prepare_inputs(_):
        try:
            require(archive is None or ENVIRONMENT not in environment,
                    "select either an original dependency directory or archive")
            if ENVIRONMENT in environment:
                value = environment[ENVIRONMENT]
                require(bool(value), "explicit original dependency custody selection is empty")
                source = Path(value)
                if not source.is_absolute():
                    source = repo / source
                before = inventory(source)
                report["selection"] = {"kind": "explicit-directory", "path": str(source)}
                destination.mkdir()
                for relative in before["entries"]:
                    target = destination / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source / relative, target)
                require(inventory(source) == before,
                        "explicit original dependency custody changed during copying")
            else:
                require(archive is not None,
                        "selected ABI gates require --original-sha2-custody-archive or " + ENVIRONMENT)
                archive_path = Path(archive)
                if not archive_path.is_absolute():
                    archive_path = repo / archive_path
                report["selection"] = {"kind": "explicit-archive", "path": str(archive_path)}
                report["selection"].update(extract(archive_path, destination))
            report["inventory"] = inventory(destination)
            report["passed"] = True
            return report
        except BaseException as error:
            report["error"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(report, indent=2) + "\n")

    stage = run.stage("original-sha2-dependency-inputs", depends=dependencies, check=prepare_inputs)
    return stage, {ENVIRONMENT: str(destination)}
