"""Conservative source matching for methods on an explicit authority type.

Inputs are Rust with literals/comments/test items removed by the caller proof.
This is not a Rust type checker: unsupported possible authority receivers fail
closed, while explicit unrelated receiver types do not create false owners.
"""

from __future__ import annotations

import re

from hepta_nominal_types import NominalTypeError, NominalTypes


class UnresolvedTypedReceiver(ValueError):
    pass


class AuthorityFields(dict[tuple[str, str], str]):
    def __init__(self, aliases: frozenset[str]):
        super().__init__()
        self.aliases = aliases
        self.original_sources: dict[str, str] | None = None
        self.normalized_sources: dict[str, str] | None = None


class CallIndexes:
    """Reuse complete parsing results only within one verification snapshot."""

    def __init__(self):
        self.normalizations: dict[tuple[str, str, frozenset[str]], str] = {}
        self.delimiters: dict[tuple[str, str, str], dict[int, int]] = {}
        self.type_name_patterns: dict[frozenset[str], re.Pattern[str]] = {}


def _end(
    code: str,
    start: int,
    opening: str,
    closing: str,
    *,
    call_indexes: CallIndexes | None = None,
) -> int:
    if (
        call_indexes is not None
        and 0 <= start < len(code)
        and code[start] == opening
        and opening != closing
    ):
        key = (code, opening, closing)
        if key not in call_indexes.delimiters:
            matches: dict[int, int] = {}
            stack: list[int] = []
            for index, char in enumerate(code):
                if char == opening:
                    stack.append(index)
                elif char == closing and stack:
                    matches[stack.pop()] = index
            call_indexes.delimiters[key] = matches
        end = call_indexes.delimiters[key].get(start)
        if end is not None:
            return end
    # Unmatched contexts still fail at the original call, never while indexing
    # an unrelated suffix. Uncached finite callers retain the original scan.
    depth = 0
    for index in range(start, len(code)):
        if code[index] == opening:
            depth += 1
        elif code[index] == closing:
            depth -= 1
            if depth == 0:
                return index
    raise UnresolvedTypedReceiver("unbalanced Rust authority context")


def _declared_aliases(code: str, target: str) -> set[str]:
    aliases = set(re.findall(rf"\b{re.escape(target)}\s+as\s+(\w+)", code))
    aliases.update(
        re.findall(rf"\btype\s+(\w+)\s*=\s*(?:\w+::)*{re.escape(target)}\s*;", code)
    )
    return aliases


def _normalize_aliases(
    code: str,
    target: str,
    aliases: frozenset[str] = frozenset(),
    *,
    call_indexes: CallIndexes | None = None,
) -> str:
    if call_indexes is not None:
        key = (code, target, aliases)
        if key in call_indexes.normalizations:
            return call_indexes.normalizations[key]
    aliases = aliases | _declared_aliases(code, target)
    for alias in aliases:
        code = re.sub(rf"\b{re.escape(alias)}\b", target, code)
    if call_indexes is not None:
        call_indexes.normalizations[key] = code
    return code


def authority_fields(
    source_index: dict[str, str],
    target: str,
    *,
    call_indexes: CallIndexes | None = None,
) -> AuthorityFields:
    """Keep typed fields across split impl modules; no variable-name allowlist."""
    aliases = {target}
    while True:
        discovered = {
            alias
            for code in source_index.values()
            for name in aliases
            for alias in _declared_aliases(code, name)
        }
        if discovered <= aliases:
            break
        aliases.update(discovered)
    return _field_index(
        source_index,
        target,
        frozenset(aliases - {target}),
        True,
        call_indexes=call_indexes,
    )


def nominal_authority_fields(
    source_index: dict[str, str],
    raw_sources: dict[str, str],
    target: str,
    *,
    crate_name: str,
    crate_root: str,
    definition_path: str,
    call_indexes: CallIndexes | None = None,
) -> AuthorityFields:
    try:
        nominal = NominalTypes(
            source_index,
            raw_sources,
            crate_name=crate_name,
            crate_root=crate_root,
            definition_path=definition_path,
            target=target,
        )
        normalized = {path: nominal.normalize(path) for path in source_index}
    except NominalTypeError as error:
        raise UnresolvedTypedReceiver(str(error)) from error
    fields = _field_index(
        normalized, target, frozenset(), False, call_indexes=call_indexes
    )
    fields.original_sources = source_index
    fields.normalized_sources = normalized
    return fields


def _field_index(
    source_index: dict[str, str],
    target: str,
    aliases: frozenset[str],
    normalize: bool,
    *,
    call_indexes: CallIndexes | None = None,
) -> AuthorityFields:
    fields = AuthorityFields(aliases)
    for code in source_index.values():
        if normalize:
            code = _normalize_aliases(
                code, target, fields.aliases, call_indexes=call_indexes
            )
        if target not in code:
            continue
        for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\{", code):
            end = _end(code, declaration.end() - 1, "{", "}", call_indexes=call_indexes)
            for field in re.finditer(
                r"\b(\w+)\s*:\s*([^,;{}]+)", code[declaration.end() : end]
            ):
                type_name = _type(field.group(2), target)
                if type_name == target:
                    fields[declaration.group(1), field.group(1)] = target
    return fields


def _type(raw: str, target: str) -> str | None:
    if re.search(rf"\b{re.escape(target)}\b", raw):
        return target
    names = re.findall(r"\b[A-Za-z_]\w*\b", raw)
    names = [
        name for name in names if name not in {"mut", "pub", "crate", "self", "super"}
    ]
    return names[-1] if names else None


def _impl_owner(
    code: str, position: int, *, call_indexes: CallIndexes | None = None
) -> str | None:
    owner = None
    for match in re.finditer(
        r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{",
        code[:position],
    ):
        if _end(code, match.end() - 1, "{", "}", call_indexes=call_indexes) >= position:
            owner = match.group(1).split("::")[-1]
    return owner


def _function_parameters(
    code: str, start: int, *, call_indexes: CallIndexes | None = None
) -> tuple[int, int] | None:
    name = re.match(r"fn\s+\w+", code[start:])
    if name is None:
        return None
    cursor = start + name.end()
    while cursor < len(code) and code[cursor].isspace():
        cursor += 1
    if cursor < len(code) and code[cursor] == "<":
        depth = 1
        cursor += 1
        while cursor < len(code) and depth:
            char = code[cursor]
            if char == "{":
                # Const generic expressions may contain comparisons or shifts.
                cursor = _end(code, cursor, "{", "}", call_indexes=call_indexes) + 1
                continue
            if char == "<":
                depth += 1
            elif char == ">" and code[cursor - 1] != "-":
                depth -= 1
            cursor += 1
        if depth:
            raise UnresolvedTypedReceiver("unbalanced generic function parameters")
        while cursor < len(code) and code[cursor].isspace():
            cursor += 1
    if cursor >= len(code) or code[cursor] != "(":
        raise UnresolvedTypedReceiver("missing Rust function parameters")
    return cursor, _end(code, cursor, "(", ")", call_indexes=call_indexes)


def _function_start(
    code: str, position: int, *, call_indexes: CallIndexes | None = None
) -> int:
    start = 0
    for match in re.finditer(r"\bfn\s+\w+", code[:position]):
        parameters = _function_parameters(
            code, match.start(), call_indexes=call_indexes
        )
        if parameters is None:
            continue
        _, closing = parameters
        brace = code.find("{", closing)
        semicolon = code.find(";", closing)
        if (
            brace >= 0
            and (semicolon < 0 or brace < semicolon)
            and _end(code, brace, "{", "}", call_indexes=call_indexes) >= position
        ):
            start = match.start()
    return start


def _receiver_type(
    receiver: str,
    bindings: dict[str, str | None],
    owner: str | None,
    fields: dict[tuple[str, str], str],
) -> str | None:
    parts = re.sub(r"\s+", "", receiver).split(".")
    current = owner if parts[0] == "self" else bindings.get(parts[0])
    for field in parts[1:]:
        current = fields.get((current, field)) if current else None
    return current


def _bindings(
    code: str,
    position: int,
    target: str,
    owner: str | None,
    fields: dict[tuple[str, str], str],
    *,
    call_indexes: CallIndexes | None = None,
) -> dict[str, str | None]:
    function_start = _function_start(code, position, call_indexes=call_indexes)
    parameters = _function_parameters(code, function_start, call_indexes=call_indexes)
    # A generic bound (including Fn(...)) is not a function parameter. Keep
    # the actual parameter list and the original subsequent local bindings.
    scope_start = parameters[0] + 1 if parameters is not None else function_start
    scope = code[scope_start:position]
    bindings = {}
    for parameter in re.finditer(r"\b(\w+)\s*:\s*([^,;={}]+)", scope):
        bindings[parameter.group(1)] = _type(parameter.group(2), target)
    for assignment in re.finditer(
        r"\blet\s+(?:mut\s+)?(\w+)(?:\s*:\s*([^=;]+))?\s*=\s*([^;]+)", scope
    ):
        name, annotation, expression = assignment.groups()
        if annotation:
            bindings[name] = _type(annotation, target)
            continue
        # Standard shared-owner cloning preserves the wrapped receiver type.
        # Treat an opaque clone argument as unresolved, never as an unrelated
        # `Arc`/`Rc` constructor that could silently hide an authority call.
        shared_clone = re.match(
            r"\s*(?:std\s*::\s*(?:sync|rc)\s*::\s*)?(?:Arc|Rc)\s*::\s*clone\s*\(",
            expression,
        )
        if shared_clone:
            argument = re.fullmatch(
                r"\s*&?\s*((?:self|[A-Za-z_]\w*)(?:\s*\.\s*\w+)*)\s*\)\s*",
                expression[shared_clone.end() :],
            )
            bindings[name] = (
                _receiver_type(argument.group(1), bindings, owner, fields)
                if argument
                else None
            )
            continue
        constructor = re.match(
            r"(?:[A-Za-z_]\w*::)*([A-Za-z_]\w*)\s*::\s*\w+\s*\(", expression
        )
        if constructor:
            bindings[name] = constructor.group(1)
            continue
        alias = re.fullmatch(
            r"\s*&?\s*(?:mut\s+)?((?:[A-Za-z_]\w*)(?:\s*\.\s*\w+)*?)(?:\s*\.\s*(?:clone|as_ref|borrow|deref)\s*\(\s*\))?\s*",
            expression,
        )
        bindings[name] = (
            _receiver_type(alias.group(1), bindings, owner, fields) if alias else None
        )
    return bindings


def has_authority_call(
    code: str,
    target: str,
    method: str,
    fields: AuthorityFields,
    *,
    source_path: str | None = None,
    call_indexes: CallIndexes | None = None,
) -> bool:
    if fields.normalized_sources is None:
        code = _normalize_aliases(
            code, target, fields.aliases, call_indexes=call_indexes
        )
    else:
        if (
            source_path not in fields.normalized_sources
            or fields.original_sources is None
            or fields.original_sources.get(source_path) != code
        ):
            raise UnresolvedTypedReceiver("nominal call source is not the indexed body")
        code = fields.normalized_sources[source_path]
    # The field index is derived from type declarations, including declarations
    # in a parent module. A typed variable/impl must name either the authority
    # or an indexed field owner. Avoid parsing unrelated crates' homonyms.
    type_names = frozenset({target, *(owner for owner, _ in fields)})
    # Search the complete finite spelling set once per body. Cache only the
    # pattern, never a caller decision: changing fields changes this key, and
    # every source body still passes through the original receiver checks.
    type_pattern = (
        call_indexes.type_name_patterns.get(type_names)
        if call_indexes is not None
        else None
    )
    if type_pattern is None:
        type_pattern = re.compile(
            r"\b(?:" + "|".join(re.escape(name) for name in sorted(type_names)) + r")\b"
        )
        if call_indexes is not None:
            call_indexes.type_name_patterns[type_names] = type_pattern
    if type_pattern.search(code) is None:
        return False
    qualified = rf"\b{re.escape(target)}\s*::\s*{re.escape(method)}\s*\("
    found = bool(re.search(qualified, code))
    potential = re.compile(rf"\.\s*{re.escape(method)}\s*\(")
    for call in potential.finditer(code):
        owner = _impl_owner(code, call.start(), call_indexes=call_indexes)
        bindings = _bindings(
            code, call.start(), target, owner, fields, call_indexes=call_indexes
        )
        receiver = re.search(
            r"\b(?:self|[A-Za-z_]\w*)(?:\s*\.\s*\w+)*\s*$", code[: call.start()]
        )
        resolved = (
            _receiver_type(receiver.group(), bindings, owner, fields)
            if receiver
            else None
        )
        if resolved == target:
            found = True
        elif resolved is None:
            raise UnresolvedTypedReceiver(
                f"unresolved possible {target}::{method} receiver"
            )
    return found
