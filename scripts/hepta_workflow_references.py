"""Distinguish current workflow references from pinned historical blob paths.

Only the path value in either existing Git-object inventory schema is historical.
Other strings in the same JSON remain current references. This classifies the
reference's meaning; it does not attest the availability or integrity of a Git
object whose identifiers were recorded by an earlier audit.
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


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("non-JSON numeric constant: " + value)


def _strings(value, pattern, pointer="", parent_key=None):
    if isinstance(value, dict):
        historical = _historical_blob(value, parent_key, pattern)
        for key, child in value.items():
            child_pointer = pointer + "/" + key.replace("~", "~0").replace("/", "~1")
            yield child_pointer + " (key)", key
            if not (historical and key == "path"):
                yield from _strings(child, pattern, child_pointer, key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _strings(child, pattern, pointer + "/" + str(index))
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
            for pointer, string in _strings(value, pattern):
                for match in pattern.finditer(string):
                    yield match.group("path"), "JSON " + pointer
            return
    for match in pattern.finditer(text):
        yield match.group("path"), str(text.count("\n", 0, match.start()) + 1)
