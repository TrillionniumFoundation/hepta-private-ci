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
``receiver_nominal = true`` additionally binds a typed row to the declaration
in its definition file through that package's actual library module tree.
It separates proved homonyms, preserves aliases/reexports and refuses ambiguous
or unsupported shadowing; it does not supply a product-caller allowlist.
"""

from __future__ import annotations

import argparse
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
from hepta_typed_callers import (
    CallIndexes,
    UnresolvedTypedReceiver,
    authority_fields,
    has_authority_call,
    nominal_authority_fields,
)

RAW_STRING_START = re.compile(r'r(#{0,255})"')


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
    receiver_nominal: bool = False


def _load_manifest(path: Path) -> dict[str, Any]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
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
    return data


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
        receiver_nominal = row.get("receiver_nominal", False)
        if not isinstance(receiver_nominal, bool) or (
            receiver_nominal and receiver_type is None
        ):
            raise VerificationFailure(f"{identifier}: invalid receiver_nominal")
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
                receiver_nominal=receiver_nominal,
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

    # Leading inner attributes apply to the whole source file. Stop at the
    # first item so a nested module's inner cfg cannot erase product callers.
    prefix = _skip_space(code, 0)
    while code.startswith("#![", prefix):
        attr_end = _matching_delimiter(code, prefix + 2, "[", "]")
        if attr_end is None:
            raise VerificationFailure("unbalanced Rust file attribute in caller scan")
        attribute = code[prefix : attr_end + 1]
        cfg = re.fullmatch(r"#!\[\s*cfg\s*\((.*)\)\s*\]", attribute, re.DOTALL)
        if cfg is not None and _cfg_without_test(cfg.group(1)) is False:
            return "".join("\n" if char == "\n" else " " for char in code)
        prefix = _skip_space(code, attr_end + 1)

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


def _nominal_fields(
    root: Path,
    boundary: Boundary,
    source_index: dict[str, str],
    ignored_fragments: tuple[str, ...],
    raw_source_index: dict[str, str] | None,
    *,
    field_indexes: dict[tuple[Any, ...], Any] | None = None,
    call_indexes: CallIndexes | None = None,
):
    """Resolve opt-in homonyms from actual declarations, never caller names."""
    relative = Path(boundary.definition_path)
    if relative.is_absolute() or ".." in relative.parts:
        raise VerificationFailure("nominal definition must be repository-relative")
    parent = relative.parent
    manifest = None
    while parent != Path("."):
        candidate = root / parent / "Cargo.toml"
        if candidate.is_file():
            manifest = candidate
            break
        parent = parent.parent
    if manifest is None:
        raise VerificationFailure("nominal authority crate manifest is missing")
    try:
        cargo = tomllib.loads(manifest.read_text(encoding="utf-8"))
        package = cargo["package"]["name"]
        library = cargo.get("lib", {})
        crate_name = library.get("name", package.replace("-", "_"))
        library_path = Path(library.get("path", "src/lib.rs"))
    except (
        OSError,
        KeyError,
        TypeError,
        AttributeError,
        tomllib.TOMLDecodeError,
    ) as error:
        raise VerificationFailure("invalid nominal authority crate manifest") from error
    if library_path.is_absolute() or ".." in library_path.parts:
        raise VerificationFailure("nominal library must remain within its package")
    crate_root = (parent / library_path).as_posix()
    selected = {
        path: code
        for path, code in source_index.items()
        if not _is_ignored(path, ignored_fragments)
    }
    raw = {}
    for path, code in selected.items():
        if raw_source_index is not None:
            if path not in raw_source_index:
                raise VerificationFailure("nominal raw source body is missing")
            raw[path] = raw_source_index[path]
        else:
            # Finite mutation fixtures may add a source only in memory. The
            # ordinary whole-source verifier always supplies its same-read raw
            # index, including the original #[path] attribute literals.
            original = root / path
            raw[path] = (
                original.read_text(encoding="utf-8") if original.is_file() else code
            )
    if field_indexes is not None:
        # Include ordered complete bodies, not paths or object identities alone.
        field_key = (
            "nominal",
            tuple(selected.items()),
            tuple(raw.items()),
            boundary.receiver_type,
            crate_name,
            crate_root,
            boundary.definition_path,
        )
        if field_key in field_indexes:
            return field_indexes[field_key]
    fields = nominal_authority_fields(
        selected,
        raw,
        boundary.receiver_type,
        crate_name=crate_name,
        crate_root=crate_root,
        definition_path=boundary.definition_path,
        call_indexes=call_indexes,
    )
    if field_indexes is not None:
        field_indexes[field_key] = fields
    return fields


def _verify_boundary(
    root: Path,
    boundary: Boundary,
    source_index: dict[str, str],
    ignored_fragments: tuple[str, ...],
    *,
    raw_source_index: dict[str, str] | None = None,
    field_indexes: dict[tuple[Any, ...], Any] | None = None,
    call_indexes: CallIndexes | None = None,
) -> dict[str, Any]:
    definition = root / boundary.definition_path
    if not definition.is_file():
        raise VerificationFailure(f"{boundary.identifier}: definition file is missing")
    definition_text = definition.read_text(encoding="utf-8")
    for marker in boundary.definition_markers:
        if marker not in definition_text:
            raise VerificationFailure(
                f"{boundary.identifier}: missing definition marker {marker!r}"
            )

    if boundary.call_pattern is None:
        call_pattern = re.compile(re.escape(boundary.symbol) + r"\s*\(")
    else:
        call_pattern = re.compile(boundary.call_pattern)
    try:
        if boundary.receiver_nominal:
            fields = _nominal_fields(
                root,
                boundary,
                source_index,
                ignored_fragments,
                raw_source_index,
                field_indexes=field_indexes,
                call_indexes=call_indexes,
            )
        elif boundary.receiver_type:
            if field_indexes is not None:
                field_key = (
                    "lexical",
                    tuple(source_index.items()),
                    boundary.receiver_type,
                )
            if field_indexes is not None and field_key in field_indexes:
                fields = field_indexes[field_key]
            else:
                fields = authority_fields(
                    source_index, boundary.receiver_type, call_indexes=call_indexes
                )
                if field_indexes is not None:
                    field_indexes[field_key] = fields
        else:
            fields = {}
    except UnresolvedTypedReceiver as error:
        raise VerificationFailure(f"{boundary.identifier}: {error}") from error
    observed: set[str] = set()
    for relative, code in source_index.items():
        if relative == boundary.definition_path or _is_ignored(
            relative, ignored_fragments
        ):
            continue
        if boundary.receiver_type:
            try:
                methods = boundary.receiver_methods or (
                    boundary.symbol.rsplit("::", 1)[-1],
                )
                matched = any(
                    has_authority_call(
                        code,
                        boundary.receiver_type,
                        method,
                        fields,
                        source_path=relative,
                        call_indexes=call_indexes,
                    )
                    for method in methods
                )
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
        for marker in boundary.caller_markers:
            if marker not in caller_text:
                raise VerificationFailure(
                    f"{boundary.identifier}: caller {caller} lacks guard marker {marker!r}"
                )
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
            r"fn [A-Za-z_]\w*\(", function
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


def _verify_protected_files(root: Path, data: dict[str, Any]) -> list[str]:
    rows = data.get("protected_file")
    if not isinstance(rows, list) or not rows:
        raise VerificationFailure("CALLERS.toml must declare protected_file entries")
    checked: list[str] = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("path"), str):
            raise VerificationFailure("protected_file.path is required")
        relative = row["path"]
        path = root / relative
        if not path.is_file():
            raise VerificationFailure(f"protected file is missing: {relative}")
        text = path.read_text(encoding="utf-8")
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
        checked.append(relative)
    return checked


def verify(root: Path = ROOT, manifest_path: Path | None = None) -> dict[str, Any]:
    path = manifest_path or root / "CALLERS.toml"
    data = _load_manifest(path)
    source_roots = _string_tuple(data, "source_roots")
    ignored = _string_tuple(data, "ignored_path_fragments")
    files = _source_files(root, source_roots)
    boundaries = _boundary_rows(data)
    inventory = _verify_privileged_inventory(data, boundaries)
    source_index: dict[str, str] = {}
    raw_source_index: dict[str, str] = {}
    for source_path in files:
        raw = source_path.read_text(encoding="utf-8")
        raw_source_index[source_path.relative_to(root).as_posix()] = raw
        code = _strip_rust_non_code(raw)
        source_index[source_path.relative_to(root).as_posix()] = _strip_cfg_test_items(
            code
        )
    # Reuse only successful indexes within this verification's source snapshot.
    # Every boundary still performs its own definition, method and caller checks.
    field_indexes: dict[tuple[Any, ...], Any] = {}
    # Parsing indexes share only complete string inputs in this invocation.
    # They do not cache boundary decisions or suppress any caller checks.
    call_indexes = CallIndexes()
    results = [
        _verify_boundary(
            root,
            boundary,
            source_index,
            ignored,
            raw_source_index=raw_source_index,
            field_indexes=field_indexes,
            call_indexes=call_indexes,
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
        "authorityGranted": False,
    }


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
        # A test-only writer opener nested inside an impl must not expand the
        # closed-world product caller set; an unguarded opener must remain visible.
        opener = "ProductionDurableWriter::open_with_live_verifier"
        source = (
            "impl Fixture {\n"
            "    #[cfg(test)]\n"
            f"    pub async fn new() {{ {opener}(); }}\n"
            f"    pub fn production() {{ {opener}(); }}\n"
            "}\n"
        )
        scanned = _strip_cfg_test_items(_strip_rust_non_code(source))
        if scanned.count(opener) != 1:
            raise VerificationFailure("test-only writer opener caller proof regression")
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
