"""Preserve checked source positions without changing language admission.

Assembly exceptions carry parser/checker locations. CLI presentation and Agent
details artifacts share this serializer; none of these records is a proof or
an execution permission. Native CLI control and formatter wires are unchanged.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json

from .hia_program import HIAProgramRejected
from .hia_source_map import _source_name, locate_diagnostic

_DIAGNOSTIC_SCHEMA = "hepta.hia.assembly-diagnostic.v1"
_PAGE_LIMIT = 256 * 1024
_INLINE_RELATED = 16


def _line_span(raw, line):
    """A known syntax line is a line span, never a guessed token location."""
    if type(raw) is not bytes or type(line) is not int or line < 1:
        return None
    lines = raw.splitlines(keepends=True)
    if line > len(lines):
        return None
    body = lines[line - 1].rstrip(b"\r\n")
    try:
        text = body.decode("utf-8")
    except UnicodeError:
        return None
    start = sum(len(value) for value in lines[:line - 1])
    return {"kind": "source_line", "line": line, "column": 1,
            "end_line": line, "end_column": len(text) + 1,
            "byte_start": start, "byte_end": start + len(body)}


def bind_assembly_diagnostic(error, raw, source_name, *, locations=None):
    """Attach the actual parse/Core refusal to its already captured source."""
    if not isinstance(error, HIAProgramRejected):
        raise TypeError("a Core or assembly refusal is required")
    source_name = _source_name(source_name)
    located = locate_diagnostic(error, locations or (), source_name)
    span = located.get("span", getattr(error, "source_span", None))
    line = located.get("line", getattr(error, "line", None))
    column = located.get("column", getattr(error, "column", None))
    if span is None:
        span = _line_span(raw, line)
        if span is not None:
            column = span["column"]
    error.source_name = source_name
    error.line, error.column = line, column
    error.source_span = deepcopy(span)
    error.related_locations = deepcopy(located.get(
        "related", getattr(error, "related_locations", [])))
    if type(raw) is bytes:
        error.source_sha256 = sha256(raw).hexdigest()
        error.source_bytes = len(raw)
    return error


def program_diagnostic(error, *, source_name=None):
    """Serialize a language refusal; ordinary driver errors keep their shape."""
    if not isinstance(error, HIAProgramRejected):
        return {"code": "E_DRIVER", "message": str(error), "phase": "driver"}
    name = getattr(error, "source_name", None) if source_name is None else _source_name(source_name)
    result = {"code": error.code, "message": str(error),
              "phase": getattr(error, "phase", "core_verification"),
              "source_name": name, "line": getattr(error, "line", None),
              "column": getattr(error, "column", None),
              "span": deepcopy(getattr(error, "source_span", None)),
              "related": deepcopy(getattr(error, "related_locations", [])),
              "core_location": deepcopy(getattr(error, "location", None))}
    for key in ("source_sha256", "source_bytes"):
        if hasattr(error, key):
            result[key] = getattr(error, key)
    return result


def assembly_rejection(error, *, source_artifact=None):
    """A diagnostic document for a refused source, with no admitted Core hash."""
    diagnostic = program_diagnostic(error)
    result = {"schema": _DIAGNOSTIC_SCHEMA, "accepted": False,
              "deployment_authority": False, "safety_certificate": False,
              "native_artifact_created": False, "diagnostic": diagnostic}
    for key in ("source_sha256", "source_bytes"):
        if key in diagnostic:
            result[key] = diagnostic[key]
    if source_artifact is not None:
        result["source_artifact"] = deepcopy(source_artifact)
    return result


def cli_source_name(namespace):
    """Produce a bounded display label without rejecting a valid filesystem path."""
    name = getattr(namespace, "input", None)
    if type(name) is not str or not name:
        return None
    if any(ord(char) < 32 for char in name):
        name = json.dumps(name, ensure_ascii=False)
    if len(name) > 4096:
        name = name[:4093] + "..."
    return _source_name(name)


def name_cli_diagnostic(result, namespace):
    """Keep the diagnostic checker callback's existing one-argument contract."""
    name = cli_source_name(namespace)
    if name is None or type(result) is not dict:
        return result
    diagnostic = result.get("diagnostic")
    if type(diagnostic) is not dict:
        return result
    result = deepcopy(result)
    result["diagnostic"]["source_name"] = name
    return result


def driver_error_document(error, namespace=None):
    name = None if namespace is None else cli_source_name(namespace)
    return {"ok": False, "status": "error",
            "diagnostics": [program_diagnostic(error, source_name=name)]}


def publish_assembly_rejection(store, document):
    """Retain all related spans in bounded pages through the existing detail slot."""
    index = deepcopy(document)
    diagnostic = index["diagnostic"]
    message = diagnostic["message"]
    if len(message) > 4096:
        diagnostic["message"] = message[:4096]
        diagnostic["message_truncated"] = True
        diagnostic["original_message_characters"] = len(message)
    related = diagnostic.get("related", [])
    diagnostic["related"] = related[:_INLINE_RELATED]
    pages, rows, size = [], [], 0

    def publish(values):
        return store.json({
            "schema": "hepta.hia.assembly-diagnostic-locations.v1",
            "source_sha256": index.get("source_sha256"),
            "related": values,
            "diagnostic_grants_admission": False,
        }, "assembly-diagnostic")

    for row in related[_INLINE_RELATED:]:
        width = len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode()) + 1
        if width > _PAGE_LIMIT - 1024:
            raise ValueError("diagnostic location exceeds its bounded artifact page")
        if rows and size + width > _PAGE_LIMIT - 1024:
            pages.append(publish(rows))
            rows, size = [], 0
        rows.append(row)
        size += width
    if rows:
        pages.append(publish(rows))
    index["related_locations"] = {
        "inline_count": len(diagnostic["related"]), "total_count": len(related),
        "pages": pages, "complete": True,
    }
    encoded = json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode()
    if len(encoded) > _PAGE_LIMIT:
        raise ValueError("diagnostic index exceeds its bounded artifact page")
    return store.json(index, "assembly-diagnostic")
