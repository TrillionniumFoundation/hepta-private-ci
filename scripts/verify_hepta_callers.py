#!/usr/bin/env python3
"""Verify the closed set of privileged Hepta product call sites.

This is a source proof, not a runtime or production-authority receipt. It uses a
small lexical Rust scanner so comments, string literals and cfg-test-only items
cannot manufacture a product call site. The manifest intentionally distinguishes
product code from examples and tests; ignored paths remain covered by ordinary
compiler and test checks but cannot satisfy a product-caller requirement.

B4 has two independent closed sets:
1. every privileged boundary in the inventory must have a boundary row; and
2. every non-ignored Rust call matching that row's lexical call pattern must be
   one of the explicitly declared product callers.

The optional ``call_pattern`` is a Python regular expression over Rust code with
comments, literals and cfg-test items stripped. It exists for method syntax such
as ``authority.claim(...)`` where a fully-qualified symbol does not appear at
the call site. ``receiver_type`` instead derives receivers from explicit type,
binding and field declarations, refusing unresolved possible authority calls.
Rows without either option retain the original exact-symbol behavior.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "CALLERS.toml"
sys.path.insert(0, str(Path(__file__).resolve().parent))
manifest_storage = importlib.import_module("hepta_caller_manifest")
typed_callers = importlib.import_module("hepta_typed_callers")
nominal_callers = importlib.import_module("hepta_caller_nominal")
successor_guards = importlib.import_module("hepta_caller_successors")
UnresolvedTypedReceiver = typed_callers.UnresolvedTypedReceiver
authority_fields = typed_callers.authority_fields
has_authority_call = typed_callers.has_authority_call

RAW_STRING_START = re.compile(r'r(#{0,255})"')


# The source index is immutable within verify, while a view can be rebuilt.
# Bound only memoized views; eviction never changes the rule or source inputs.
_MAX_CACHED_AUTHORITY_VIEWS = 8


def _remember_authority_fields(cache, key, value):
    while len(cache) >= _MAX_CACHED_AUTHORITY_VIEWS:
        cache.pop(next(iter(cache)))
    cache[key] = value


class VerificationFailure(RuntimeError):
    """One or more caller-proof invariants failed."""


@dataclass(frozen=True)
class Boundary:
    identifier: str
    symbol: str
    definition_path: str
    definition_markers: tuple[str, ...]
    product_callers: tuple[str, ...]
    caller_markers: tuple[str, ...]
    call_pattern: str | None
    receiver_type: str | None = None
    receiver_methods: tuple[str, ...] = ()
    receiver_qualified_paths: tuple[str, ...] = ()
    additional_definitions: tuple[tuple[str, tuple[str, ...]], ...] = ()
    caller_requirements: tuple[tuple[str, tuple[str, ...]], ...] = ()
    definition_successor: dict[str, Any] | None = None
    caller_successors: tuple[tuple[str, dict[str, Any]], ...] = ()


def _resolve_successor_references(data):
    """Reuse an embedded reviewed live record; historical checks stay per rule."""
    records = {}
    for row in data.get("protected_file", []):
        if not isinstance(row, dict):
            continue
        for guard in [row, *row.get("additional_guards", [])]:
            if not isinstance(guard, dict):
                continue
            record = guard.get("guard_successor")
            if record is None:
                continue
            if not isinstance(record, dict) or record.get("schema") != "hepta.caller-guard-successor.v1":
                raise VerificationFailure("embedded protected successor must be a complete record")
            identifier = record.get("rule_id")
            if not isinstance(identifier, str) or not identifier or identifier in records:
                raise VerificationFailure("ambiguous embedded protected successor identity")
            records[identifier] = record
    def resolve(value):
        if not isinstance(value, dict) or "protected_successor_ref" not in value:
            return value
        if set(value) != {"protected_successor_ref"}:
            raise VerificationFailure("closed protected successor reference required")
        identifier = value["protected_successor_ref"]
        if not isinstance(identifier, str) or identifier not in records:
            raise VerificationFailure("unknown protected successor reference")
        return records[identifier]
    for row in data.get("boundary", []):
        if not isinstance(row, dict):
            continue
        if "definition_successor" in row:
            row["definition_successor"] = resolve(row["definition_successor"])
        for caller in row.get("caller_successors", []):
            if isinstance(caller, dict) and "record" in caller:
                caller["record"] = resolve(caller["record"])
    return data

def _load_manifest(path: Path) -> dict[str, Any]:
    try:
        data = manifest_storage.load_manifest(path)
    except manifest_storage.ManifestStorageError as exc:
        raise VerificationFailure(f"cannot read caller manifest: {exc}") from exc
    if data.get("schema_version") != 2:
        raise VerificationFailure("CALLERS.toml schema_version must be 2")
    if data.get("plan_id") != "HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN":
        raise VerificationFailure("CALLERS.toml plan_id mismatch")
    authority = data.get("authority")
    if not isinstance(authority, dict) or not authority:
        raise VerificationFailure("CALLERS.toml requires a closed authority table")
    positive = sorted(key for key, value in authority.items() if value is not False)
    if positive:
        raise VerificationFailure(f"caller proof grants authority: {positive}")
    return _resolve_successor_references(data)


def _path_markers(row: dict[str, Any], key: str):
    entries = row.get(key, [])
    if not isinstance(entries, list):
        raise VerificationFailure(f"{key} must be a list")
    result = []
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "markers"}:
            raise VerificationFailure(f"{key} requires exact path/markers records")
        path = entry["path"]
        if not isinstance(path, str) or not path or path in seen:
            raise VerificationFailure(f"{key} has duplicate or invalid path")
        seen.add(path)
        result.append((path, _string_tuple(entry, "markers")))
    return tuple(result)


def _path_successors(row: dict[str, Any]):
    entries = row.get("caller_successors", [])
    if not isinstance(entries, list):
        raise VerificationFailure("caller_successors must be a list")
    result = []
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "record"}:
            raise VerificationFailure("caller successor requires exact path/record")
        path = entry["path"]
        if not isinstance(path, str) or not path or path in seen:
            raise VerificationFailure("duplicate or invalid caller successor path")
        seen.add(path)
        result.append((path, entry["record"]))
    return tuple(result)


def _required_markers(text: str, markers: tuple[str, ...], label: str) -> None:
    for marker in markers:
        if marker not in text:
            raise VerificationFailure(f"{label}: missing guard marker {marker!r}")


def _verify_successor(
    root: Path, record: dict[str, Any], historical_check, required_live_path: str
) -> None:
    try:
        result = successor_guards.verify(
            root,
            record,
            historical_check,
            lambda guards, text: _verify_protected_text(
                guards, text, guards["path"]
            ),
        )
        if required_live_path not in result["live_successors_verified"]:
            raise VerificationFailure("successor does not bind its declared live path")
    except (successor_guards.SuccessorFailure, OSError, UnicodeError) as exc:
        raise VerificationFailure(f"invalid guard successor: {exc}") from exc


def _boundary_rows(data: dict[str, Any]) -> tuple[Boundary, ...]:
    rows = data.get("boundary")
    if not isinstance(rows, list) or not rows:
        raise VerificationFailure("CALLERS.toml must declare at least one boundary")
    boundaries: list[Boundary] = []
    identifiers: set[str] = set()
    symbols: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise VerificationFailure("every boundary entry must be a table")
        identifier = row.get("id")
        symbol = row.get("symbol")
        definition_path = row.get("definition_path")
        if not all(
            isinstance(value, str) and value
            for value in (identifier, symbol, definition_path)
        ):
            raise VerificationFailure(
                "boundary id, symbol and definition_path are required"
            )
        if identifier in identifiers:
            raise VerificationFailure(f"duplicate boundary id: {identifier}")
        if symbol in symbols:
            raise VerificationFailure(f"duplicate boundary symbol: {symbol}")
        call_pattern = row.get("call_pattern")
        if call_pattern is not None:
            if not isinstance(call_pattern, str) or not call_pattern:
                raise VerificationFailure(
                    f"{identifier}: call_pattern must be a non-empty string"
                )
            try:
                re.compile(call_pattern)
            except re.error as exc:
                raise VerificationFailure(
                    f"{identifier}: invalid call_pattern: {exc}"
                ) from exc
        receiver_type = row.get("receiver_type")
        if receiver_type is not None and (
            not isinstance(receiver_type, str)
            or not re.fullmatch(r"[A-Za-z_]\w*", receiver_type)
        ):
            raise VerificationFailure(f"{identifier}: invalid receiver_type")
        receiver_methods = (
            _string_tuple(row, "receiver_methods") if "receiver_methods" in row else ()
        )
        if receiver_methods and (
            receiver_type is None
            or any(
                not re.fullmatch(r"[A-Za-z_]\w*", method) for method in receiver_methods
            )
        ):
            raise VerificationFailure(f"{identifier}: invalid receiver_methods")
        qualified_paths = _string_tuple(row, "receiver_qualified_paths") if "receiver_qualified_paths" in row else ()
        if any(not re.fullmatch(r"(?:[A-Za-z_]\w*::)+[A-Za-z_]\w*", path)
               or receiver_type is None or not path.endswith("::" + receiver_type)
               or path.startswith(("crate::", "self::", "super::")) for path in qualified_paths):
            raise VerificationFailure(f"{identifier}: invalid qualified receiver path")
        extra_definitions = _path_markers(row, "additional_definitions")
        caller_requirements = _path_markers(row, "caller_requirements")
        if any(path not in _string_tuple(row, "product_callers")
               for path, _ in caller_requirements):
            raise VerificationFailure(f"{identifier}: caller requirement outside closed set")
        caller_successors = _path_successors(row)
        if any(path not in _string_tuple(row, "product_callers")
               for path, _ in caller_successors):
            raise VerificationFailure(f"{identifier}: caller successor outside closed set")
        if definition_path in {path for path, _ in extra_definitions}:
            raise VerificationFailure(f"{identifier}: repeated definition path")
        identifiers.add(identifier)
        symbols.add(symbol)
        boundaries.append(
            Boundary(
                identifier=identifier,
                symbol=symbol,
                definition_path=definition_path,
                definition_markers=_string_tuple(row, "definition_markers"),
                product_callers=_string_tuple(row, "product_callers"),
                caller_markers=_string_tuple(row, "caller_markers"),
                call_pattern=call_pattern,
                receiver_type=receiver_type,
                receiver_methods=receiver_methods,
                receiver_qualified_paths=qualified_paths,
                additional_definitions=extra_definitions,
                caller_requirements=caller_requirements,
                definition_successor=row.get("definition_successor"),
                caller_successors=caller_successors,
            )
        )
    return tuple(boundaries)


def _string_tuple(row: dict[str, Any], key: str) -> tuple[str, ...]:
    value = row.get(key)
    if not isinstance(value, list) or not all(
        isinstance(item, str) and item for item in value
    ):
        raise VerificationFailure(f"{key} must be a list of non-empty strings")
    return tuple(value)


def _verify_privileged_inventory(
    data: dict[str, Any], boundaries: tuple[Boundary, ...]
) -> tuple[str, ...]:
    inventory = data.get("privileged_inventory")
    if not isinstance(inventory, dict):
        raise VerificationFailure("CALLERS.toml requires [privileged_inventory]")
    required = _string_tuple(inventory, "required_boundary_ids")
    if len(required) != len(set(required)):
        raise VerificationFailure(
            "privileged inventory contains duplicate boundary ids"
        )
    declared = {boundary.identifier for boundary in boundaries}
    required_set = set(required)
    if declared != required_set:
        missing = sorted(required_set - declared)
        unclassified = sorted(declared - required_set)
        raise VerificationFailure(
            "privileged boundary inventory mismatch; "
            f"missing={missing}, unclassified={unclassified}"
        )
    return tuple(sorted(required))


def _strip_rust_non_code(source: str) -> str:
    """Replace Rust comments and literals with spaces while preserving newlines."""

    output = list(source)
    length = len(source)
    index = 0
    state = "code"
    block_depth = 0
    raw_hashes = 0
    while index < length:
        char = source[index]
        next_char = source[index + 1] if index + 1 < length else ""
        if state == "code":
            if char == "/" and next_char == "/":
                output[index] = output[index + 1] = " "
                index += 2
                state = "line_comment"
                continue
            if char == "/" and next_char == "*":
                output[index] = output[index + 1] = " "
                index += 2
                block_depth = 1
                state = "block_comment"
                continue
            if char == '"':
                output[index] = " "
                index += 1
                state = "string"
                continue
            if char == "'" and _looks_like_char_literal(source, index):
                output[index] = " "
                index += 1
                state = "char"
                continue
            if char == "r":
                raw_match = RAW_STRING_START.match(source, index)
                if raw_match is not None:
                    raw_hashes = len(raw_match.group(1))
                    for offset in range(index, raw_match.end()):
                        output[offset] = " "
                    index = raw_match.end()
                    state = "raw_string"
                    continue
            index += 1
            continue
        if state == "line_comment":
            if char == "\n":
                state = "code"
            else:
                output[index] = " "
            index += 1
            continue
        if state == "block_comment":
            if char == "/" and next_char == "*":
                output[index] = output[index + 1] = " "
                block_depth += 1
                index += 2
            elif char == "*" and next_char == "/":
                output[index] = output[index + 1] = " "
                block_depth -= 1
                index += 2
                if block_depth == 0:
                    state = "code"
            else:
                if char != "\n":
                    output[index] = " "
                index += 1
            continue
        if state in {"string", "char"}:
            delimiter = '"' if state == "string" else "'"
            if char == "\\":
                output[index] = " "
                if index + 1 < length:
                    if source[index + 1] != "\n":
                        output[index + 1] = " "
                    index += 2
                else:
                    index += 1
            elif char == delimiter:
                output[index] = " "
                index += 1
                state = "code"
            else:
                if char != "\n":
                    output[index] = " "
                index += 1
            continue
        if state == "raw_string":
            terminator = '"' + ("#" * raw_hashes)
            if source.startswith(terminator, index):
                for offset in range(len(terminator)):
                    output[index + offset] = " "
                index += len(terminator)
                state = "code"
            else:
                if char != "\n":
                    output[index] = " "
                index += 1
            continue
        raise AssertionError(f"unknown scanner state: {state}")
    return "".join(output)


def _cfg_without_test(expression: str) -> bool | None:
    """Evaluate only the test atom; unknown platform/features remain possible."""
    expression = expression.strip()
    if expression == "test":
        return False
    composite = re.fullmatch(r"(all|any|not)\s*\((.*)\)", expression, re.DOTALL)
    if composite is None:
        return None
    operator, body = composite.groups()
    arguments = []
    depth = start = 0
    for index, char in enumerate(body):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            arguments.append(body[start:index])
            start = index + 1
    if body[start:].strip():
        arguments.append(body[start:])
    values = [_cfg_without_test(argument) for argument in arguments]
    if operator == "not":
        return not values[0] if len(values) == 1 and values[0] is not None else None
    if operator == "all":
        return (
            False
            if False in values
            else (True if all(value is True for value in values) else None)
        )
    return (
        True
        if True in values
        else (False if all(value is False for value in values) else None)
    )


def _strip_cfg_test_items(code: str) -> str:
    """Blank Rust items whose cfg expression cannot hold outside tests.

    The input has already had comments and literals blanked, so bracket/brace
    matching cannot be confused by braces inside strings. Newlines are retained
    to keep diagnostics stable. `cfg(all(test, unix))` is test-only; production
    alternatives such as `cfg(any(test, unix))` and `cfg(not(test))` are retained.
    """

    # A separately included helper may carry its own Rust inner cfg. Only
    # leading file attributes can gate this complete file: an inner cfg inside
    # a nested module must never hide surrounding production calls.
    preamble = 0
    while True:
        preamble = _skip_space(code, preamble)
        if not code.startswith("#![", preamble):
            break
        end = _matching_delimiter(code, preamble + 2, "[", "]")
        if end is None:
            raise VerificationFailure("unbalanced Rust file attribute in caller scan")
        attribute = code[preamble : end + 1]
        cfg = re.fullmatch(r"#!\[\s*cfg\s*\((.*)\)\s*\]", attribute, re.DOTALL)
        if cfg is not None and _cfg_without_test(cfg.group(1)) is False:
            return "".join("\n" if char == "\n" else " " for char in code)
        preamble = end + 1

    output = list(code)
    index = 0
    while index < len(code):
        start = code.find("#[", index)
        if start < 0:
            break
        attr_end = _matching_delimiter(code, start + 1, "[", "]")
        if attr_end is None:
            break
        attribute = code[start : attr_end + 1]
        cfg = re.fullmatch(r"#\[\s*cfg\s*\((.*)\)\s*\]", attribute, re.DOTALL)
        if cfg is None or _cfg_without_test(cfg.group(1)) is not False:
            index = attr_end + 1
            continue

        cursor = attr_end + 1
        # Rust permits additional attributes between cfg(test) and the item.
        while True:
            cursor = _skip_space(code, cursor)
            if not code.startswith("#[", cursor):
                break
            extra_end = _matching_delimiter(code, cursor + 1, "[", "]")
            if extra_end is None:
                raise VerificationFailure("unbalanced Rust attribute in caller scan")
            cursor = extra_end + 1

        item_end = _rust_item_end(code, cursor)
        if item_end is None:
            raise VerificationFailure(
                "cannot determine cfg-test item boundary in caller scan"
            )
        for offset in range(start, item_end + 1):
            if output[offset] != "\n":
                output[offset] = " "
        index = item_end + 1
    return "".join(output)


def _matching_delimiter(
    source: str, open_index: int, opener: str, closer: str
) -> int | None:
    if open_index >= len(source) or source[open_index] != opener:
        return None
    depth = 0
    for index in range(open_index, len(source)):
        char = source[index]
        if char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return index
    return None


def _skip_space(source: str, index: int) -> int:
    while index < len(source) and source[index].isspace():
        index += 1
    return index


def _rust_item_end(source: str, start: int) -> int | None:
    """Find the end of one already-lexed Rust item conservatively."""

    # A cfg-gated match arm may be a single expression with no body braces.
    # Bound only this arm through its top-level comma or the enclosing brace.
    arm = re.match(r"[A-Za-z_][\w:]*(?:\s*\([^;{}]*\))?\s*=>", source[start:])
    if arm:
        paren = bracket = brace = 0
        for offset in range(start + arm.end(), len(source)):
            char = source[offset]
            if char == "(": paren += 1
            elif char == ")" and paren: paren -= 1
            elif char == "[": bracket += 1
            elif char == "]" and bracket: bracket -= 1
            elif char == "{": brace += 1
            elif char == "}" and brace: brace -= 1
            elif char == "}" and not (paren or bracket): return offset - 1
            elif char == "," and not (paren or bracket or brace): return offset
        return None

    # A cfg-gated enum variant is not a free item. Its tuple closes before
    # the following comma/enclosing enum brace; scanning for the next body
    # would incorrectly erase a later production declaration.
    variant = re.match(r"(?:r#)?[A-Za-z_]\w*\s*\(", source[start:])
    if variant:
        opening = start + variant.end() - 1
        closing = _matching_delimiter(source, opening, "(", ")")
        if closing is None:
            return None
        following = _skip_space(source, closing + 1)
        if following < len(source) and source[following] == ",":
            return following
        if following < len(source) and source[following] == "}":
            return following - 1
    unit = re.match(r"(?:r#)?[A-Za-z_]\w*\s*(?=[,}])", source[start:])
    if unit:
        following = start + unit.end()
        return following if source[following] == "," else following - 1

    # An attribute can guard a struct field or a struct-expression entry. Those
    # end at a top-level comma, not at the next function body or semicolon.
    # Preserve the enclosing brace even when the final field has no comma.
    field = re.match(r"(?:pub(?:\([^)]*\))?\s+)?\w+\s*:(?!:)", source[start:])
    if field:
        paren = bracket = brace = angle = 0
        for index in range(start, len(source)):
            char = source[index]
            if char == "(":
                paren += 1
            elif char == ")" and paren:
                paren -= 1
            elif char == "[":
                bracket += 1
            elif char == "]" and bracket:
                bracket -= 1
            elif char == "{":
                brace += 1
            elif char == "}" and brace:
                brace -= 1
            elif char == "}" and not (paren or bracket or angle):
                return index - 1
            elif char == "<" and not (paren or bracket or brace):
                angle += 1
            elif char == ">" and angle:
                angle -= 1
            elif char == "," and not (paren or bracket or brace or angle):
                return index
        return None

    paren = 0
    bracket = 0
    index = start
    while index < len(source):
        char = source[index]
        if char == "(":
            paren += 1
        elif char == ")" and paren:
            paren -= 1
        elif char == "[":
            bracket += 1
        elif char == "]" and bracket:
            bracket -= 1
        elif paren == 0 and bracket == 0 and char == ";":
            return index
        elif paren == 0 and bracket == 0 and char == "{":
            return _matching_delimiter(source, index, "{", "}")
        index += 1
    return None


def _looks_like_char_literal(source: str, index: int) -> bool:
    if index + 2 >= len(source):
        return False
    if source[index + 1] == "\\":
        return index + 3 < len(source) and source[index + 3] == "'"
    return source[index + 2] == "'"


def _source_files(root: Path, source_roots: tuple[str, ...]) -> tuple[Path, ...]:
    files: list[Path] = []
    resolved_root = root.resolve()
    for relative_root in source_roots:
        source_root = (root / relative_root).resolve()
        if not source_root.is_relative_to(resolved_root):
            raise VerificationFailure(
                f"source root escapes repository: {relative_root}"
            )
        for path in source_root.rglob("*.rs"):
            if path.is_symlink():
                raise VerificationFailure(
                    f"Rust source symlink is not allowed: {path.relative_to(root)}"
                )
            files.append(path)
    return tuple(sorted(files))


def _is_ignored(relative: str, fragments: tuple[str, ...]) -> bool:
    normalized = f"/{relative.replace(os.sep, '/')}"
    return any(fragment in normalized for fragment in fragments)


def _verify_boundary(
    root: Path,
    boundary: Boundary,
    source_index: dict[str, str],
    ignored_fragments: tuple[str, ...],
    *,
    fields_by_receiver_type: dict[str, typed_callers.AuthorityFields] | None = None,
    nominal_index=None,
) -> dict[str, Any]:
    definition = root / boundary.definition_path
    if not definition.is_file():
        raise VerificationFailure(f"{boundary.identifier}: definition file is missing")
    definition_text = definition.read_text(encoding="utf-8")
    if boundary.definition_successor is not None:
        _verify_successor(
            root, boundary.definition_successor,
            lambda text: _required_markers(
                text, boundary.definition_markers, boundary.identifier
            ),
            boundary.definition_path,
        )
    else:
        for marker in boundary.definition_markers:
            if marker not in definition_text:
                raise VerificationFailure(
                    f"{boundary.identifier}: missing definition marker {marker!r}"
                )
    definitions = {boundary.definition_path}
    for relative, markers in boundary.additional_definitions:
        definition_path = root / relative
        if not definition_path.is_file():
            raise VerificationFailure(f"{boundary.identifier}: additional definition missing")
        _required_markers(
            definition_path.read_text(encoding="utf-8"), markers, relative
        )
        definitions.add(relative)

    if boundary.call_pattern is None:
        call_pattern = re.compile(re.escape(boundary.symbol) + r"\s*\(")
    else:
        call_pattern = re.compile(boundary.call_pattern)
    try:
        if not boundary.receiver_type:
            fields = {}
        elif nominal_index is not None:
            receiver_key = (boundary.receiver_type, tuple(sorted(definitions)))
            if fields_by_receiver_type is None:
                fields = typed_callers.nominal_authority_fields(nominal_index, boundary.receiver_type, tuple(sorted(definitions)))
            else:
                if receiver_key not in fields_by_receiver_type:
                    value = typed_callers.nominal_authority_fields(nominal_index, boundary.receiver_type, tuple(sorted(definitions)))
                    _remember_authority_fields(fields_by_receiver_type, receiver_key, value)
                fields = fields_by_receiver_type[receiver_key]
        elif fields_by_receiver_type is None:
            # Preserve the uncached four-argument path for independent checks.
            fields = authority_fields(source_index, boundary.receiver_type, boundary.receiver_qualified_paths)
        else:
            receiver_key = (boundary.receiver_type, boundary.receiver_qualified_paths)
            if receiver_key not in fields_by_receiver_type:
                value = authority_fields(
                    source_index, boundary.receiver_type, boundary.receiver_qualified_paths
                )
                _remember_authority_fields(fields_by_receiver_type, receiver_key, value)
            fields = fields_by_receiver_type[receiver_key]
    except UnresolvedTypedReceiver as error:
        raise VerificationFailure(f"{boundary.identifier}: {error}") from error
    observed: set[str] = set()
    for relative, code in source_index.items():
        if relative in definitions or _is_ignored(
            relative, ignored_fragments
        ):
            continue
        # Only a resolved module graph may prove an external file test-only.
        # Unknown or unregistered files remain in the production census.
        if nominal_index is not None and relative in nominal_index.test_only_paths:
            continue
        if boundary.receiver_type:
            try:
                methods = boundary.receiver_methods or (
                    boundary.symbol.rsplit("::", 1)[-1],
                )
                matched_values = [
                    has_authority_call(code, boundary.receiver_type, method, fields, source_path=relative)
                    for method in methods
                ]
                matched = any(matched_values)
            except UnresolvedTypedReceiver as error:
                raise VerificationFailure(
                    f"{boundary.identifier}: {relative}: {error}"
                ) from error
        else:
            matched = bool(call_pattern.search(code))
        if matched:
            observed.add(relative)
    expected = set(boundary.product_callers)
    if observed != expected:
        missing = sorted(expected - observed)
        unexpected = sorted(observed - expected)
        raise VerificationFailure(
            f"{boundary.identifier}: caller set mismatch; missing={missing}, unexpected={unexpected}"
        )
    for caller in boundary.product_callers:
        caller_path = root / caller
        if not caller_path.is_file():
            raise VerificationFailure(
                f"{boundary.identifier}: caller file is missing: {caller}"
            )
        caller_text = caller_path.read_text(encoding="utf-8")
        requirements = dict(boundary.caller_requirements).get(caller, ())
        successor = dict(boundary.caller_successors).get(caller)
        if successor is not None:
            _verify_successor(
                root, successor,
                lambda text: _required_markers(
                    text, boundary.caller_markers + requirements, caller
                ),
                caller,
            )
        else:
            for marker in boundary.caller_markers:
                if marker not in caller_text:
                    raise VerificationFailure(
                        f"{boundary.identifier}: caller {caller} lacks guard marker {marker!r}"
                    )
            _required_markers(caller_text, requirements, caller)
    return {
        "id": boundary.identifier,
        "symbol": boundary.symbol,
        "callPattern": boundary.call_pattern,
        "receiverType": boundary.receiver_type,
        "receiverMethods": list(boundary.receiver_methods),
        "productCallers": sorted(observed),
    }


def _verify_required_order(
    row: dict[str, Any],
    code: str,
    relative: str,
    *,
    literal_positions: dict[str, int] | None = None,
) -> None:
    sequences = row.get("required_order", [])
    if not isinstance(sequences, list) or any(
        not isinstance(sequence, list)
        or len(sequence) < 2
        or any(not isinstance(marker, str) or not marker for marker in sequence)
        for sequence in sequences
    ):
        raise VerificationFailure(
            f"{relative}: required_order must contain marker sequences"
        )
    for sequence in sequences:
        offset = 0
        for marker in sequence:
            found = (
                literal_positions[marker]
                if literal_positions is not None and marker in literal_positions
                else code.find(marker, offset)
            )
            if found < offset:
                raise VerificationFailure(
                    f"{relative}: required code order missing: {sequence!r}"
                )
            offset = found + len(marker)


def _verify_function_order(
    row: dict[str, Any], code: str, relative: str, source: str
) -> None:
    """Require call order inside one actual function, never across definitions."""
    rows = row.get("required_function_order", [])
    if not isinstance(rows, list):
        raise VerificationFailure(f"{relative}: required_function_order must be a list")
    for item in rows:
        if not isinstance(item, dict):
            raise VerificationFailure(f"{relative}: function order must be a table")
        function = item.get("function")
        sequence = item.get("sequence")
        if not isinstance(function, str) or not re.fullmatch(
            r"fn [A-Za-z_]\w*(?:<(?:[A-Za-z_]\w*(?:: [A-Za-z_]\w*)?|'[A-Za-z]\w*)"
            r"(?:, (?:[A-Za-z_]\w*(?:: [A-Za-z_]\w*)?|'[A-Za-z]\w*))*>)?\(",
            function,
        ):
            raise VerificationFailure(f"{relative}: exact function marker required")
        if code.count(function) != 1:
            raise VerificationFailure(
                f"{relative}: unique code function required: {function}"
            )
        start = code.index(function)
        end = _rust_item_end(code, start)
        if end is None or code[end] != "}":
            raise VerificationFailure(f"{relative}: function body required: {function}")
        body = code[start : end + 1]
        cursor = len(function)
        while nested := re.search(r"\bfn\s+(?:r#)?\w+", body[cursor:]):
            nested_start = cursor + nested.start()
            nested_end = _rust_item_end(body, nested_start)
            if nested_end is None:
                raise VerificationFailure(
                    f"{relative}: unresolved nested function: {function}"
                )
            body = (
                body[:nested_start]
                + "".join(
                    "\n" if char == "\n" else " "
                    for char in body[nested_start : nested_end + 1]
                )
                + body[nested_end + 1 :]
            )
            cursor = nested_end + 1
        for marker in _string_tuple(item, "top_level") if "top_level" in item else ():
            matches = list(re.finditer(re.escape(marker), body))
            if len(matches) != 1:
                raise VerificationFailure(
                    f"{relative}: unique top-level code marker required: {marker}"
                )
            prefix = body[: matches[0].start()]
            if prefix.count("{") - prefix.count("}") != 1:
                raise VerificationFailure(
                    f"{relative}: top-level function code required: {marker}"
                )
        # Locate only exact literal calls whose real code syntax survives the
        # authoritative comment/literal/test/nested-function masks at that span.
        # Other strings must never supply ordinary code guards.
        literal_positions: dict[str, int] = {}
        literal_calls = (
            _string_tuple(item, "literal_calls") if "literal_calls" in item else ()
        )
        if len(set(literal_calls)) != len(literal_calls):
            raise VerificationFailure(f"{relative}: duplicate literal call marker")
        for marker in literal_calls:
            masked = _strip_rust_non_code(marker)
            if (
                re.fullmatch(
                    r'(?:\.[A-Za-z_]\w*|[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\("(?:[^"\\]|\\.)*"\)',
                    marker,
                )
                is None
                or not masked.strip()
                or masked == marker
            ):
                raise VerificationFailure(f"{relative}: exact literal call required")
            matches = [
                match.start()
                for match in re.finditer(re.escape(marker), source[start : end + 1])
                if body[match.start() : match.end()] == masked
            ]
            if len(matches) != 1:
                raise VerificationFailure(
                    f"{relative}: unique actual literal call required"
                )
            literal_positions[marker] = matches[0]
        _verify_required_order(
            {"required_order": [sequence]},
            body,
            relative + ":" + function,
            literal_positions=literal_positions,
        )


def _verify_live_functions(row: dict[str, Any], source: str, relative: str) -> None:
    """Bind reviewed complete bodies to real function items, not comment text."""
    definitions = row.get("required_live_functions", [])
    if not isinstance(definitions, list):
        raise VerificationFailure(f"{relative}: live function bindings must be a list")
    code = _strip_cfg_test_items(_strip_rust_non_code(source))
    for entry in definitions:
        if not isinstance(entry, dict) or set(entry) != {"definition", "occurrences"}:
            raise VerificationFailure(f"{relative}: closed live function record required")
        definition, count = entry["definition"], entry["occurrences"]
        if not isinstance(definition, str) or re.match(r"fn\s+(?:r#)?[A-Za-z_]\w*\s*(?:<|\()", definition) is None:
            raise VerificationFailure(f"{relative}: complete function definition required")
        if type(count) is not int or not 0 < count <= 32:
            raise VerificationFailure(f"{relative}: bounded function occurrence count required")
        masked = _strip_cfg_test_items(_strip_rust_non_code(definition))
        if _rust_item_end(masked, 0) != len(masked) - 1:
            raise VerificationFailure(f"{relative}: exactly one complete function required")
        actual = []
        for match in re.finditer(re.escape(definition), source):
            start, end = match.span()
            if code[start:end] == masked and _rust_item_end(code, start) == end - 1:
                actual.append(start)
        if len(actual) != count:
            raise VerificationFailure(f"{relative}: reviewed live function body drift")


def _verify_protected_text(row: dict[str, Any], text: str, relative: str) -> None:
    _verify_live_functions(row, text, relative)
    for marker in _string_tuple(row, "required"):
        if marker not in text:
            raise VerificationFailure(
                f"{relative}: required marker missing: {marker!r}"
            )
    code = _strip_cfg_test_items(_strip_rust_non_code(text))
    _verify_required_order(row, code, relative)
    _verify_function_order(row, code, relative, text)
    for marker in _string_tuple(row, "forbidden"):
        pattern = re.escape(marker)
        if marker and (marker[0].isalnum() or marker[0] == "_"):
            pattern = r"(?<!\w)" + pattern
        if marker and (marker[-1].isalnum() or marker[-1] == "_"):
            pattern += r"(?!\w)"
        if re.search(pattern, code):
            raise VerificationFailure(
                f"{relative}: forbidden marker present: {marker!r}"
            )


def _verify_protected_files(root: Path, data: dict[str, Any]) -> list[str]:
    rows = data.get("protected_file")
    if not isinstance(rows, list) or not rows:
        raise VerificationFailure("CALLERS.toml must declare protected_file entries")
    checked = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("path"), str):
            raise VerificationFailure("protected_file.path is required")
        additional = row.get("additional_guards", [])
        if not isinstance(additional, list):
            raise VerificationFailure("additional_guards must be a list")
        for guard in [row, *additional]:
            if not isinstance(guard, dict) or not isinstance(guard.get("path"), str):
                raise VerificationFailure("additional guard requires its actual path")
            relative = guard["path"]
            if guard is not row and "additional_guards" in guard:
                raise VerificationFailure("nested additional guards are not accepted")
            successor = guard.get("guard_successor")
            if successor is not None:
                live_path = guard.get("successor_live_path")
                if not isinstance(live_path, str):
                    raise VerificationFailure("guard successor needs its live path")
                _verify_successor(
                    root, successor,
                    lambda text, guard=guard, relative=relative:
                        _verify_protected_text(guard, text, relative),
                    live_path,
                )
            else:
                path = root / relative
                if not path.is_file():
                    raise VerificationFailure(f"protected file is missing: {relative}")
                _verify_protected_text(
                    guard, path.read_text(encoding="utf-8"), relative
                )
        checked.append(row["path"])
    return checked



def _build_nominal_index(root, source_index, raw_sources=None, lexical_sources=None):
    """Build a fresh explicit module index for one verification invocation."""
    if raw_sources is None:
        raw_sources = {path: (root / path).read_text(encoding="utf-8") for path in source_index}
    if lexical_sources is None:
        lexical_sources = {path: _strip_rust_non_code(raw) for path, raw in raw_sources.items()}
    crate_names = {}
    for relative in source_index:
        if relative.endswith("/src/lib.rs"):
            directory = relative[:-len("/src/lib.rs")]
            cargo = root / directory / "Cargo.toml"
            if cargo.is_file():
                config = tomllib.loads(cargo.read_text(encoding="utf-8"))
                name = config.get("lib", {}).get("name", config.get("package", {}).get("name"))
                if isinstance(name, str): crate_names[directory] = name.replace("-", "_")
    cargo_documents = {}
    inspected_directories = set()
    for relative in source_index:
        directory = Path(relative).parent
        for parent in (directory, *directory.parents):
            key = parent.as_posix()
            if key in inspected_directories:
                continue
            inspected_directories.add(key)
            cargo = root / parent / "Cargo.toml"
            if cargo.is_file():
                cargo_documents[key] = tomllib.loads(cargo.read_text(encoding="utf-8"))
    editions = {}
    for directory, document in cargo_documents.items():
        package = document.get("package")
        if not isinstance(package, dict): continue
        edition = package.get("edition", "2015")
        if isinstance(edition, dict) and edition.get("workspace") is True:
            workspaces = [(base, item["workspace"]) for base, item in cargo_documents.items()
                          if isinstance(item.get("workspace"), dict)
                          and (directory == base or directory.startswith(base.rstrip("/") + "/") or base == ".")]
            if workspaces:
                _, workspace = max(workspaces, key=lambda item: len(item[0]))
                edition = workspace.get("package", {}).get("edition")
        if str(edition) in {"2015", "2018", "2021", "2024"}:
            editions[directory] = str(edition)
    dependencies = nominal_callers.cargo_dependency_routes(cargo_documents)
    binaries = nominal_callers.cargo_binary_roots(cargo_documents, source_index)
    try:
        history=nominal_callers.checked_retained_history(root,raw_sources)
    except nominal_callers.NominalResolutionError as error:
        raise VerificationFailure(str(error)) from error
    indexed_sources=source_index
    if history is not None:
        indexed_sources=dict(source_index);raw_sources=dict(raw_sources);lexical_sources=dict(lexical_sources)
        for path,raw in history["virtual_raw"].items():
            raw_sources[path]=raw
            lexical_sources[path]=_strip_rust_non_code(raw)
            indexed_sources[path]=_strip_cfg_test_items(lexical_sources[path])
        directory=history["historical_directory"]
        dependencies=dict(dependencies)
        dependencies[directory]=dependencies.get(history["crate_directory"],{}).copy()
        editions=dict(editions);editions[directory]=editions.get(history["crate_directory"],"2015")
    model=nominal_callers.NominalIndex(indexed_sources,raw_sources,crate_names,all_sources=lexical_sources,
                                     dependencies=dependencies,binary_roots=binaries,editions=editions)
    try:nominal_callers.attach_retained_history(model,history)
    except nominal_callers.NominalResolutionError as error:
        raise VerificationFailure(str(error)) from error
    model.census_sources=source_index
    typed_callers._finite_bind_reviewed_source_inputs(model, root)
    return model






def verify(root: Path = ROOT, manifest_path: Path | None = None) -> dict[str, Any]:
    root = root.resolve()
    path = manifest_path or root / "CALLERS.toml"
    data = _load_manifest(path)
    source_roots = _string_tuple(data, "source_roots")
    ignored = _string_tuple(data, "ignored_path_fragments")
    files = _source_files(root, source_roots)
    boundaries = _boundary_rows(data)
    inventory = _verify_privileged_inventory(data, boundaries)
    source_index: dict[str, str] = {}
    raw_sources = {}
    lexical_sources = {}
    for source_path in files:
        raw = source_path.read_text(encoding="utf-8")
        raw_sources[source_path.relative_to(root).as_posix()] = raw
        code = _strip_rust_non_code(raw)
        lexical_sources[source_path.relative_to(root).as_posix()] = code
        source_index[source_path.relative_to(root).as_posix()] = _strip_cfg_test_items(
            code
        )
    # This index is immutable for this verify call. Never retain derived fields
    # across invocations: source-closure tests edit the same paths between checks.
    fields_by_receiver_type: dict[str, typed_callers.AuthorityFields] = {}
    nominal_index = None
    if data.get("typed_nominal") is True:
        nominal_index = _build_nominal_index(root, source_index, raw_sources, lexical_sources)
    elif "typed_nominal" in data:
        raise VerificationFailure("typed_nominal must be true when present")
    results = [
        _verify_boundary(
            root,
            boundary,
            source_index,
            ignored,
            fields_by_receiver_type=fields_by_receiver_type,
            nominal_index=nominal_index,
        )
        for boundary in boundaries
    ]
    protected = _verify_protected_files(root, data)
    return {
        "schema": "hepta.caller-proof-receipt.v2",
        "status": "PASS_HEPTA_CALLER_CLOSED_SET",
        "boundaries": results,
        "privilegedInventory": list(inventory),
        "protectedFiles": protected,
        "rustFilesScanned": len(files),
        "historicalSourceContexts": list(getattr(nominal_index,"historical_contexts",())),
        "authorityGranted": False,
    }


def _self_test_typed_field_cache() -> None:
    """Compare real cached/uncached scans and invalidate on fresh source reads."""
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "src"
        source.mkdir()
        (source / "lib.rs").write_text("mod owner; mod holder; mod caller;\npub use owner::{ActualAuthority, Unrelated};\n", encoding="utf-8")
        definition = source / "owner.rs"
        holder = source / "holder.rs"
        caller = source / "caller.rs"
        definition.write_text(
            "pub struct ActualAuthority;\npub struct Unrelated;\n"
            "impl ActualAuthority {\n"
            "    pub fn run(&self) {}\n"
            "    pub fn inspect(&self) {}\n"
            "}\n",
            encoding="utf-8",
        )
        manifest = (
            "schema_version = 2\ntyped_nominal = true\n"
            'plan_id = "HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN"\n'
            'source_roots = ["src"]\n'
            'ignored_path_fragments = ["/tests/", "/examples/", "_tests.rs"]\n'
            "[authority]\nproduction = false\n"
            "[privileged_inventory]\n"
            'required_boundary_ids = ["actual_run", "actual_inspect"]\n'
        )
        for method in ("run", "inspect"):
            manifest += (
                "[[boundary]]\n"
                f'id = "actual_{method}"\n'
                f'symbol = "ActualAuthority::{method}"\n'
                'definition_path = "src/owner.rs"\n'
                'definition_markers = ["pub struct ActualAuthority;"]\n'
                'product_callers = ["src/caller.rs"]\n'
                'caller_markers = ["fn check("]\n'
                'receiver_type = "ActualAuthority"\n'
                f'receiver_methods = ["{method}"]\n'
            )
        manifest += (
            '[[protected_file]]\npath = "src/owner.rs"\n'
            'required = ["pub struct ActualAuthority;"]\nforbidden = ["unsafe"]\n'
        )
        (root / "CALLERS.toml").write_text(manifest, encoding="utf-8")

        def uncached_boundaries() -> list[dict[str, Any]]:
            data = _load_manifest(root / "CALLERS.toml")
            ignored = _string_tuple(data, "ignored_path_fragments")
            source_index = {
                path.relative_to(root).as_posix(): _strip_cfg_test_items(
                    _strip_rust_non_code(path.read_text(encoding="utf-8"))
                )
                for path in _source_files(root, _string_tuple(data, "source_roots"))
            }
            model = _build_nominal_index(root, source_index)
            return [
                _verify_boundary(root, boundary, source_index, ignored, nominal_index=model)
                for boundary in _boundary_rows(data)
            ]

        # The same root and receiver type acquire a different alias and field
        # owner on the second verify. A cache outside verify would be stale.
        versions = (
            (
                "use crate::owner::ActualAuthority as CurrentAlias;\n"
                "pub struct Holder { held: CurrentAlias }\n",
                "Holder",
            ),
            (
                "use crate::owner::Unrelated as CurrentAlias;\n"
                "use crate::owner::ActualAuthority as NextAlias;\n"
                "pub struct Holder { held: CurrentAlias }\n"
                "pub struct NewHolder { held: NextAlias }\n",
                "NewHolder",
            ),
        )
        for declaration, receiver in versions:
            holder.write_text(declaration, encoding="utf-8")
            caller.write_text(
                f"use crate::holder::{receiver};\nfn check(owner: &{receiver}) {{\n"
                "    owner.held.run();\n    owner.held.inspect();\n}\n",
                encoding="utf-8",
            )
            with patch.object(
                typed_callers, "nominal_authority_fields", wraps=typed_callers.nominal_authority_fields
            ) as cached_fields:
                receipt = verify(root)
            if cached_fields.call_count != 1:
                raise VerificationFailure("typed fields must be built once per verify")
            with patch.object(
                typed_callers, "nominal_authority_fields", wraps=typed_callers.nominal_authority_fields
            ) as uncached_fields:
                original = uncached_boundaries()
            if uncached_fields.call_count != 2 or receipt["boundaries"] != original:
                raise VerificationFailure("cached and uncached caller reports differ")

        caller.write_text(
            "use crate::holder::NewHolder;use crate::owner::ActualAuthority;\nfn opaque(owner: &NewHolder) -> &ActualAuthority { &owner.held }\n"
            "fn check(owner: &NewHolder) {\n"
            "    let unknown = opaque(owner);\n"
            "    unknown.run();\n    owner.held.inspect();\n}\n",
            encoding="utf-8",
        )
        expected = (
            "actual_run: src/caller.rs: "
            "unresolved possible ActualAuthority::run receiver"
        )
        for scan in (lambda: verify(root), uncached_boundaries):
            try:
                scan()
            except VerificationFailure as error:
                if str(error) != expected:
                    raise VerificationFailure(
                        "cached and uncached unresolved diagnostics differ"
                    ) from error
            else:
                raise VerificationFailure("typed cache accepted an unresolved receiver")

        holder.write_text(
            versions[1][0] + "pub struct Broken { held: ActualAuthority,\n",
            encoding="utf-8",
        )
        for scan in (lambda: verify(root), uncached_boundaries):
            try:
                scan()
            except VerificationFailure as error:
                if str(error) != "actual_run: unbalanced Rust authority context":
                    raise VerificationFailure(
                        "cached and uncached field-error attribution differs"
                    ) from error
            else:
                raise VerificationFailure("typed cache accepted unbalanced fields")


def _self_test_qualified_method_references() -> None:
    """Exercise function items through the real scanner and boundary verifier."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "src"
        source.mkdir()
        (source / "lib.rs").write_text("mod owner;mod caller;mod decoys;mod extra;pub use owner::ActualAuthority;\n", encoding="utf-8")
        (source / "owner.rs").write_text(
            "pub struct ActualAuthority;\n"
            "impl ActualAuthority { pub fn run(&self) {} }\n"
            "fn definition_reference() { let _ = ActualAuthority::run; }\n",
            encoding="utf-8",
        )
        (root / "CALLERS.toml").write_text(
            "schema_version = 2\ntyped_nominal = true\n"
            'plan_id = "HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN"\n'
            'source_roots = ["src"]\n'
            'ignored_path_fragments = ["/tests/", "/examples/", "_tests.rs"]\n'
            "[authority]\nproduction = false\n"
            "[privileged_inventory]\n"
            'required_boundary_ids = ["actual_run"]\n'
            "[[boundary]]\n"
            'id = "actual_run"\n'
            'symbol = "ActualAuthority::run"\n'
            'receiver_type = "ActualAuthority"\n'
            'definition_path = "src/owner.rs"\n'
            'definition_markers = ["pub struct ActualAuthority;"]\n'
            'product_callers = ["src/caller.rs"]\n'
            'caller_markers = ["fn check("]\n'
            '[[protected_file]]\npath = "src/owner.rs"\n'
            'required = ["pub struct ActualAuthority;"]\nforbidden = ["unsafe"]\n',
            encoding="utf-8",
        )
        (source / "decoys.rs").write_text(
            "// ActualAuthority::run\n"
            "/* ActualAuthority::run */\n"
            "fn decoys() {\n"
            '    let _ = "ActualAuthority::run";\n'
            "    let _ = ActualAuthority::run_suffix;\n"
            "    let _ = PrefixActualAuthority::run;\n"
            "    let _ = ActualAuthoritySuffix::run;\n"
            "}\n"
            "#[cfg(test)] mod tests {\n"
            "    fn test_reference() { let _ = ActualAuthority::run; }\n"
            "}\n",
            encoding="utf-8",
        )
        ignored = source / "tests"
        ignored.mkdir()
        (ignored / "ignored.rs").write_text(
            "fn ignored_reference() { let _ = ActualAuthority::run; }\n",
            encoding="utf-8",
        )
        caller = source / "caller.rs"
        versions = (
            "fn check(owner: &ActualAuthority) { ActualAuthority::run(owner); }\n",
            "fn check(owner: &ActualAuthority) { owner.run(); }\n",
            "fn check(owner: Option<&ActualAuthority>) {\n"
            "    let _ = owner.map(crate::ActualAuthority::run);\n"
            "}\n",
            "use crate::ActualAuthority as CurrentAlias;\n"
            "fn check(owner: Option<&CurrentAlias>) {\n"
            "    let _ = owner.map(CurrentAlias::run);\n"
            "}\n",
        )
        for code in versions:
            caller.write_text("use crate::ActualAuthority;\n" + code, encoding="utf-8")
            receipt = verify(root)
            if receipt["boundaries"][0]["productCallers"] != ["src/caller.rs"]:
                raise VerificationFailure(
                    "typed function-item caller was not preserved"
                )

        def require_rejection(expected: str) -> None:
            try:
                verify(root)
            except VerificationFailure as error:
                if str(error) != expected:
                    raise VerificationFailure(
                        "typed function-item rejection changed attribution"
                    ) from error
            else:
                raise VerificationFailure(
                    "typed function-item boundary accepted a bypass"
                )

        extra = source / "extra.rs"
        extra.write_text(
            "use crate::ActualAuthority;\nfn extra(owner: Option<&ActualAuthority>) {\n"
            "    let _ = owner.map(ActualAuthority::run);\n"
            "}\n",
            encoding="utf-8",
        )
        require_rejection(
            "actual_run: caller set mismatch; missing=[], unexpected=['src/extra.rs']"
        )
        extra.unlink()
        verify(root)

        # Finding an explicit function item must not skip an opaque dot receiver.
        caller.write_text(
            "use crate::ActualAuthority;\nfn opaque(owner: &ActualAuthority) -> &ActualAuthority { owner }\n"
            "fn check(owner: &ActualAuthority) {\n"
            "    let _ = ActualAuthority::run;\n"
            "    let unknown = opaque(owner);\n"
            "    unknown.run();\n"
            "}\n",
            encoding="utf-8",
        )
        require_rejection(
            "actual_run: src/caller.rs: "
            "unresolved possible ActualAuthority::run receiver"
        )
        caller.write_text("use crate::ActualAuthority;\n" + versions[2], encoding="utf-8")
        verify(root)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=("verify", "self-test"), nargs="?", default="verify"
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    if args.command == "self-test":
        code = _strip_rust_non_code(
            'call(); // Hidden::new()\nlet s = "Hidden::new()"; /* Nested /* x */ */ real();\n'
        )
        if "Hidden::new" in code or "call" not in code or "real" not in code:
            raise VerificationFailure("lexical scanner self-test failed")
        if re.search(r"authority\s*\.\s*claim\s*\(", "authority\n  .claim(x)") is None:
            raise VerificationFailure("method call-pattern self-test failed")
        cfg_code = _strip_cfg_test_items(
            "#[cfg(all(test, unix))]\nmod tests { fn x() { authority.claim(x); } }\nauthority.claim(y);\n"
        )
        if (
            cfg_code.count("authority.claim") != 1
            or "authority.claim(y)" not in cfg_code
        ):
            raise VerificationFailure("cfg-test stripping self-test failed")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            protected = root / "protected.rs"
            manifest = {
                "protected_file": [
                    {
                        "path": "protected.rs",
                        "required": ["required_error_code"],
                        "forbidden": ["codex_hepta_memory::CognitiveStore"],
                    }
                ]
            }
            protected.write_text(
                "let error = codex_hepta_memory::CognitiveStoreError;\n"
                'let code = "required_error_code";\n'
                "// codex_hepta_memory::CognitiveStore\n"
                'let example = "codex_hepta_memory::CognitiveStore";\n'
                "#[cfg(test)] mod tests { use codex_hepta_memory::CognitiveStore; }\n",
                encoding="utf-8",
            )
            _verify_protected_files(root, manifest)
            with protected.open("a", encoding="utf-8") as handle:
                handle.write("use codex_hepta_memory::CognitiveStore;\n")
            try:
                _verify_protected_files(root, manifest)
            except VerificationFailure:
                pass
            else:
                raise VerificationFailure("protected code boundary self-test failed")
        _self_test_typed_field_cache()
        _self_test_qualified_method_references()
        print(
            json.dumps({"status": "PASS_HEPTA_CALLER_PROOF_SELF_TEST"}, sort_keys=True)
        )
        return 0
    try:
        receipt = verify(args.root.resolve(), args.manifest)
    except VerificationFailure as exc:
        print(f"FAIL_HEPTA_CALLER_PROOF: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
