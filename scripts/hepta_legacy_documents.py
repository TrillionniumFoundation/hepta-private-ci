"""Distinguish the base native terminal receipt contract from legacy prose."""

import hashlib
import json
from pathlib import Path
import re


def _unique_object(items):
    value = dict(items)
    if len(value) != len(items):
        raise ValueError("duplicate JSON key")
    return value


def native_terminal_receipt(
    root: Path, path: str, *, expected_identity: tuple[int, str] | None = None
) -> bool:
    """Recognize a closed wire shape, without certifying its outcome or origin.

    Failure, incomplete output and log errors remain execution observations.
    Other status variants and added fields need separate contract review; a
    filename, digest or claimed consumer alone never establishes this shape.
    A supplied exact identity is an additional constraint on the parsed bytes.
    """
    relative = Path(path)
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or relative.suffix.lower() != ".json"
    ):
        return False
    target = root / relative
    try:
        if target.is_symlink() or not target.is_file():
            return False
        if not target.resolve().is_relative_to(root.resolve()):
            return False
        if expected_identity is None:
            text = target.read_text(encoding="utf-8")
        else:
            expected_bytes, _ = expected_identity
            with target.open("rb") as stream:
                body = stream.read(expected_bytes + 1)
            if (len(body), hashlib.sha256(body).hexdigest()) != expected_identity:
                return False
            text = body.decode("utf-8")
        value = json.loads(text, object_pairs_hook=_unique_object)
    except (OSError, UnicodeError, ValueError, RecursionError):
        return False
    flags = {
        "audit_recorded",
        "automatic_retry",
        "cancelled",
        "output_complete",
        "output_durable",
        "terminal_publication_confirmed",
        "timed_out",
    }
    fields = flags | {
        "at_unix_ms",
        "exit_code",
        "job_id",
        "launch_nonce",
        "log_bytes",
        "log_errors",
        "log_synced",
        "log_truncated",
        "state",
        "terminal_publication_protocol",
    }
    if type(value) is not dict or set(value) != fields:
        return False
    if any(type(value[key]) is not bool for key in flags):
        return False
    if type(value["state"]) is not str or value["state"] not in {
        "succeeded",
        "failed",
        "cancelled",
        "timed_out",
    }:
        return False
    if type(value["job_id"]) is not str or not value["job_id"].strip():
        return False
    if type(value["launch_nonce"]) is not str or not re.fullmatch(
        r"[0-9a-fA-F]{32}", value["launch_nonce"]
    ):
        return False
    if type(value["at_unix_ms"]) is not int or not 0 <= value["at_unix_ms"] < 2**64:
        return False
    if (
        type(value["exit_code"]) is not int
        or not -(2**31) <= value["exit_code"] < 2**31
    ):
        return False
    if (
        type(value["terminal_publication_protocol"]) is not int
        or value["terminal_publication_protocol"] != 1
    ):
        return False
    streams = {"stdout", "stderr"}
    for key in ("log_bytes", "log_errors", "log_synced", "log_truncated"):
        if type(value[key]) is not dict or set(value[key]) != streams:
            return False
    for stream in streams:
        counts = value["log_bytes"][stream]
        if type(counts) is not dict or set(counts) != {"seen", "stored"}:
            return False
        if any(
            type(count) is not int or not 0 <= count < 2**64
            for count in counts.values()
        ):
            return False
        if (
            value["log_errors"][stream] is not None
            and type(value["log_errors"][stream]) is not str
        ):
            return False
        if any(
            type(value[key][stream]) is not bool
            for key in ("log_synced", "log_truncated")
        ):
            return False
    return True


def legacy_path_hits(
    root: Path,
    system: dict,
    paths,
    *,
    pinned_receipts: dict[str, tuple[int, str]] | None = None,
) -> list[dict]:
    """Apply every path rule; only naming heuristics admit typed contracts."""
    canonical = set(system["canonicalPaths"])
    rules = [
        (rule["id"], re.compile(rule["regex"], re.I))
        for rule in system["forbiddenLegacyPathRules"]
    ]
    preserve = (
        system.get("preservePolicy", {}).get("implementationContractsPreserved") is True
    )
    hits = []
    for path in paths:
        if path in canonical:
            continue
        for name, pattern in rules:
            if not pattern.search(path):
                continue
            if (
                name == "versioned-development-plan"
                and preserve
                and native_terminal_receipt(
                    root,
                    path,
                    expected_identity=(pinned_receipts or {}).get(path),
                )
            ):
                continue
            hits.append({"path": path, "rule": name})
            break
    return hits
