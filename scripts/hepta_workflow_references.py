"""Distinguish current workflow references from pinned historical blob paths.

Only path values in the existing Git-object inventory schemas or a complete
commit-pinned formatter receipt are historical. Other strings in the same JSON
remain current references. This classifies the reference's meaning; it does not
attest the availability or integrity of the recorded historical bytes.
"""

import json
import re


def _digest(value, length):
    return (
        isinstance(value, str)
        and len(value) == length
        and re.fullmatch(r"[0-9a-f]+", value) is not None
        and any(c != "0" for c in value)
    )


def _historical_blob(value, parent_key, pattern):
    if not isinstance(value, dict):
        return False
    if not (
        _digest(value.get("commit"), 40)
        and isinstance(value.get("path"), str)
        and pattern.fullmatch(value["path"])
    ):
        return False
    if set(value) == {"commit", "path", "blob_sha256"}:
        return _digest(parent_key, 40) and _digest(value["blob_sha256"], 64)
    required = {"oid", "type", "nbytes", "sha256", "commit", "path"}
    return (
        required <= set(value) <= required | {"marker"}
        and value["type"] == "blob"
        and _digest(value["oid"], 40)
        and _digest(value["sha256"], 64)
        and type(value["nbytes"]) is int
        and value["nbytes"] >= 0
        and ("marker" not in value or type(value["marker"]) is bool)
    )


def _formatter_paths(value, pattern):
    """Recognize the existing before/after CI receipt, never arbitrary path lists."""
    required = {
        "source_commit",
        "ci_job",
        "prettier",
        "scope",
        "before_exit",
        "after_exit",
        "workflow_files",
        "changes",
    }
    if not isinstance(value, dict) or not (
        required <= set(value) <= required | {"broader_local_check"}
    ):
        return frozenset()
    if not (
        _digest(value["source_commit"], 40)
        and type(value["ci_job"]) is int
        and value["ci_job"] > 0
        and isinstance(value["prettier"], str)
        and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value["prettier"])
        and all(isinstance(value[k], str) and value[k] for k in ("scope", "changes"))
        and type(value["before_exit"]) is int
        and 0 < value["before_exit"] <= 255
        and type(value["after_exit"]) is int
        and value["after_exit"] == 0
    ):
        return frozenset()
    rows = value["workflow_files"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 128:
        return frozenset()
    paths = set()
    for row in rows:
        if not (
            isinstance(row, dict)
            and set(row)
            == {"path", "before_sha256", "after_sha256", "parsed_yaml_identical"}
            and isinstance(row["path"], str)
            and pattern.fullmatch(row["path"])
            and _digest(row["before_sha256"], 64)
            and _digest(row["after_sha256"], 64)
            and row["parsed_yaml_identical"] is True
            and row["path"] not in paths
        ):
            return frozenset()
        paths.add(row["path"])
    return frozenset(f"/workflow_files/{index}/path" for index in range(len(rows)))


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("non-JSON numeric constant: " + value)


def _strings(value, pattern, pointer="", parent_key=None, historical_paths=frozenset()):
    if isinstance(value, dict):
        historical = _historical_blob(value, parent_key, pattern)
        for key, child in value.items():
            child_pointer = pointer + "/" + key.replace("~", "~0").replace("/", "~1")
            yield child_pointer + " (key)", key
            if not (
                (historical and key == "path") or child_pointer in historical_paths
            ):
                yield from _strings(
                    child, pattern, child_pointer, key, historical_paths
                )
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _strings(
                child,
                pattern,
                pointer + "/" + str(index),
                historical_paths=historical_paths,
            )
    elif isinstance(value, str):
        yield pointer or "/", value


def workflow_references(text, pattern, *, historical_json=False):
    """Yield (workflow, location), preserving every unqualified current use."""
    if historical_json:
        try:
            value = json.loads(
                text, object_pairs_hook=_unique, parse_constant=_invalid_constant
            )
        except (ValueError, TypeError, RecursionError):
            # An invalid or ambiguous inventory receives no historical exception.
            pass
        else:
            for pointer, string in _strings(
                value, pattern, historical_paths=_formatter_paths(value, pattern)
            ):
                for match in pattern.finditer(string):
                    yield match.group("path"), "JSON " + pointer
            return
    for match in pattern.finditer(text):
        yield match.group("path"), str(text.count("\n", 0, match.start()) + 1)
