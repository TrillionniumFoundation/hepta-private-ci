"""Conservative source matching for methods on an explicit authority type.

Inputs are Rust with literals/comments/test items removed by the caller proof.
Unsupported possible authority receivers fail closed. Explicit unrelated types
are kept distinct, including wrappers that expose the same method name.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache


class UnresolvedTypedReceiver(ValueError):
    pass


@dataclass(frozen=True)
class _RustType:
    name: str
    arguments: tuple[_RustType | None, ...] = ()
    qualified: str | None = None
    trait_methods: frozenset[str] | None = None
    explicit_path: bool = False


class AuthorityFields(dict[tuple[str, str], _RustType | None]):
    def __init__(self, aliases: frozenset[str]):
        super().__init__()
        self.aliases = aliases
        self.relevant_owners: set[str] = set()
        self.functions: dict[str, _RustType | None] = {}
        self.methods: dict[tuple[str, str], _RustType | None] = {}
        self.relevant_functions: set[str] = set()
        self.deref_owners: set[str] = set()
        self.declared_fields: list[tuple[str, _RustType | None]] = []
        self.declared_functions: list[tuple[str, _RustType | None]] = []
        self.declared_methods: list[tuple[str, _RustType | None]] = []
        self.declared_outputs: list[tuple[str, _RustType | None]] = []


@lru_cache(maxsize=8192)
def _end(code: str, start: int, opening: str, closing: str) -> int:
    depth = 0
    for index in range(start, len(code)):
        if code[index] == opening:
            depth += 1
        elif code[index] == closing:
            depth -= 1
            if depth == 0:
                return index
    raise UnresolvedTypedReceiver("unbalanced Rust authority context")


def _parts(text: str, separator: str = ",", *, types: bool = False) -> list[str]:
    """Split outside balanced syntax; generic brackets apply to types only."""
    stack: list[str] = []
    pairs = {"(": ")", "[": "]", "{": "}"}
    if types:
        pairs["<"] = ">"
    output = []
    start = 0
    for index, char in enumerate(text):
        if char in pairs:
            stack.append(pairs[char])
        elif stack and char == stack[-1]:
            stack.pop()
        elif char == separator and not stack:
            output.append(text[start:index])
            start = index + 1
    output.append(text[start:])
    return output


def _declared_aliases(code: str, target: str) -> set[str]:
    aliases = set(re.findall(rf"\b{re.escape(target)}\s+as\s+(\w+)", code))
    aliases.update(
        re.findall(rf"\btype\s+(\w+)\s*=\s*(?:\w+::)*{re.escape(target)}\s*;", code)
    )
    return aliases


@lru_cache(maxsize=8192)
def _normalize_aliases(
    code: str, target: str, aliases: frozenset[str] = frozenset()
) -> str:
    aliases = aliases | _declared_aliases(code, target)
    for alias in aliases:
        code = re.sub(rf"\b{re.escape(alias)}\b", target, code)
    return code


def _standard_type_imports(code: str) -> dict[str, str]:
    """Recognize explicit standard Mutex imports, retaining their provenance.

    A different module's private Mutex must not override std::sync::Mutex.
    Nested or conflicting aliases remain unsupported rather than guessing scope.
    """

    def leaves(text: str, prefix: str = ""):
        for item in _parts(text):
            item = item.strip()
            brace = item.find("{")
            if brace >= 0 and item.endswith("}"):
                yield from leaves(item[brace + 1 : -1], prefix + item[:brace])
            else:
                parts = re.split(r"\s+as\s+", item)
                path = re.sub(r"\s+", "", prefix + parts[0]).removeprefix("::")
                yield (
                    path,
                    parts[-1].strip() if len(parts) > 1 else path.split("::")[-1],
                )

    aliases = {}
    blocked = set(re.findall(r"\b(?:struct|enum|type|trait)\s+(\w+)", code))
    for match in re.finditer(r"\buse\s+([^;]+);", code):
        for path, name in leaves(match.group(1)):
            if path == "std::sync::Mutex" and not _block_path(code, match.start()):
                aliases[name] = path
            else:
                blocked.add(name)
    return {name: path for name, path in aliases.items() if name not in blocked}


def _type(
    raw: str,
    owner: str | None = None,
    imports: dict[str, str] | None = None,
) -> _RustType | None:
    raw = raw.strip()
    while re.match(r"&\s*(?:'[A-Za-z_]\w*\s*)?(?:mut\s+)?", raw):
        raw = re.sub(r"^&\s*(?:'[A-Za-z_]\w*\s*)?(?:mut\s+)?", "", raw).strip()
    if raw.startswith("[") and raw.endswith("]") and ";" not in raw:
        return _RustType("slice", (_type(raw[1:-1], owner, imports),))
    match = re.fullmatch(
        r"(?:::)?(?:[A-Za-z_]\w*::)*([A-Za-z_]\w*)(?:\s*<(.*)>)?", raw, re.DOTALL
    )
    if match is None:
        return None
    name, arguments = match.groups()
    spelling = raw.split("<", 1)[0].strip().removeprefix("::")
    qualified = (imports or {}).get(spelling, spelling)
    explicit_path = "::" in spelling or raw.startswith("::")
    qualified = qualified if explicit_path or qualified == "std::sync::Mutex" else None
    if name == "Self":
        if owner is None:
            return None
        name = owner
    return _RustType(
        name,
        tuple(
            _type(part, owner, imports)
            for part in _parts(arguments, types=True)
            if part.strip() and not part.strip().startswith("'")
        )
        if arguments is not None
        else (),
        qualified,
        explicit_path=explicit_path,
    )


def _generic_names(header: str) -> set[str]:
    match = re.search(r"<(.+)>", header, re.DOTALL)
    if match is None:
        return set()
    names = set()
    for part in _parts(match.group(1), types=True):
        name = re.match(r"\s*([A-Za-z_]\w*)", part)
        if name and name.group(1) != "const":
            names.add(name.group(1))
    return names


def _opaque_generics(
    value: _RustType | None,
    names: set[str],
    trait_bindings: dict[str, _RustType] | None = None,
) -> _RustType | None:
    if value is None:
        return None
    if (
        value.explicit_path
        and value.qualified
        and value.qualified.split("::", 1)[0] in names | {"Self"}
    ):
        return None
    if value.name in names and not value.explicit_path:
        return (trait_bindings or {}).get(value.name) if not value.arguments else None
    return _RustType(
        value.name,
        tuple(_opaque_generics(item, names) for item in value.arguments),
        value.qualified,
        value.trait_methods,
        value.explicit_path,
    )


def _enclosing_trait_generics(code: str, position: int) -> set[str]:
    declarations = list(re.finditer(r"\btrait\s+\w+\s*<", code[:position]))
    if not declarations:
        return set()
    names = set()
    scope = _block_path(code, position)
    for declaration in declarations:
        opening = declaration.end() - 1
        cursor, depth = opening + 1, 1
        while cursor < len(code) and depth:
            char = code[cursor]
            if char in "([{":
                cursor = _end(code, cursor, char, {"(": ")", "[": "]", "{": "}"}[char])
            elif char == "<":
                depth += 1
            elif char == ">" and code[cursor - 1] != "-":
                depth -= 1
            cursor += 1
        if depth:
            raise UnresolvedTypedReceiver("unbalanced Rust trait generic context")
        brace = code.find("{", cursor)
        semicolon = code.find(";", cursor)
        if brace in scope and (semicolon < 0 or brace < semicolon):
            names.update(_generic_names(code[opening:cursor].replace("->", "  ")))
    return names


def _generic_trait_bindings(
    code: str, function, opening: int, closing: int, body: int
) -> dict[str, _RustType]:
    """Prove direct dispatch through a single, explicitly declared local trait.

    This does not identify a generic parameter's concrete type. Only methods
    declared with a self receiver on that exact trait are known. Unresolved
    traits, additional bounds, shadowed declarations and other methods remain
    unknown. Calls inside implementations are scanned independently.
    """
    scope = _block_path(code, function.start())
    owners = [
        start
        for start, end, _ in _impl_contexts(code)
        if start < function.start() <= end
    ]
    if scope and (not owners or scope != (code.find("{", owners[-1]),)):
        return {}
    if re.search(r"\bwhere\b", code[closing + 1 : body]):
        return {}
    local = code[body + 1 : _end(code, body, "{", "}")]
    if re.search(r"\b\w+(?:::\w+)*\s*!\s*[({\[]", local):
        return {}
    header = code[function.end() : opening].strip()
    if not header.startswith("<") or not header.endswith(">"):
        return {}
    generics = _generic_names(header)
    result = {}
    for part in _parts(header[1:-1], types=True):
        bound = re.fullmatch(r"\s*(\w+)\s*:\s*(\w+)\s*", part)
        if bound is None or bound.group(2) in generics:
            continue
        name, trait = bound.groups()
        if re.search(
            rf"\b(?:type|struct|enum|union|trait)\s+{re.escape(name)}\b"
            rf"|\buse\s+[^;]*\b{re.escape(name)}\b[^;]*;",
            local,
        ):
            continue
        declarations = list(
            re.finditer(rf"\b(?:struct|enum|type|trait)\s+{re.escape(trait)}\b", code)
        )
        if len(declarations) != 1 or re.search(
            rf"\buse\s+[^;]*\b{re.escape(trait)}\b[^;]*;", code
        ):
            continue
        declaration = declarations[0]
        if not re.match(r"trait\s", declaration.group()) or _block_path(
            code, declaration.start()
        ):
            continue
        brace = code.find("{", declaration.end())
        if brace < 0 or code[declaration.end() : brace].strip():
            continue
        finish = _end(code, brace, "{", "}")
        methods = set()
        for method in re.finditer(r"\bfn\s+(\w+)\s*\(", code[brace + 1 : finish]):
            start = brace + 1 + method.start()
            if _block_path(code, start) != (brace,):
                continue
            parameters_start = brace + method.end()
            parameters_end = _end(code, parameters_start, "(", ")")
            receiver = _parts(code[parameters_start + 1 : parameters_end])[0].strip()
            if re.fullmatch(
                r"(?:&\s*(?:'\w+\s*)?(?:mut\s+)?)?(?:mut\s+)?self", receiver
            ):
                methods.add(method.group(1))
        if methods:
            result[name] = _RustType(name, trait_methods=frozenset(methods))
    return result


def _contains(type_name: _RustType | None, names: set[str]) -> bool:
    return type_name is not None and (
        type_name.name in names
        or any(_contains(argument, names) for argument in type_name.arguments)
    )


def _deref(type_name: _RustType | None) -> _RustType | None:
    while (
        type_name is not None
        and type_name.name in {"Arc", "Rc", "Box", "MutexGuard"}
        and len(type_name.arguments) == 1
    ):
        type_name = type_name.arguments[0]
    return type_name


@lru_cache(maxsize=8192)
def _impl_contexts(code: str):
    rows = []
    for match in re.finditer(
        r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{",
        code,
    ):
        rows.append(
            (
                match.start(),
                _end(code, match.end() - 1, "{", "}"),
                match.group(1).split("::")[-1],
            )
        )
    return tuple(rows)


def _impl_owner(code: str, position: int) -> str | None:
    owners = [
        owner for start, end, owner in _impl_contexts(code) if start < position <= end
    ]
    return owners[-1] if owners else None


@lru_cache(maxsize=8192)
def _functions(code: str):
    rows = []
    for match in re.finditer(r"\bfn\s+(\w+)", code):
        opening = code.find("(", match.end())
        if opening < 0:
            continue
        closing = _end(code, opening, "(", ")")
        brace = code.find("{", closing)
        semicolon = code.find(";", closing)
        if brace < 0 or (semicolon >= 0 and semicolon < brace):
            continue
        rows.append((match, opening, closing, brace, _end(code, brace, "{", "}")))
    return tuple(rows)


def _record_unique(index: dict, key, value) -> None:
    # Distinct modules may declare the same name. Never select one by spelling.
    index[key] = None if key in index else value


def authority_fields(source_index: dict[str, str], target: str) -> AuthorityFields:
    """Index explicit fields and unique declared returns, never variable names."""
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
    fields = AuthorityFields(frozenset(aliases - {target}))
    for raw in source_index.values():
        code = _normalize_aliases(raw, target, fields.aliases)
        imports = _standard_type_imports(code)
        # Read the associated name before alias normalization can rewrite it.
        # Outputs keep owners in scan scope; await still has unknown type.
        for start, end, owner in _impl_contexts(raw):
            brace = raw.find("{", start)
            for associated in re.finditer(
                r"\btype\s+Output\s*=\s*([^;]+);", raw[brace + 1 : end]
            ):
                position = brace + 1 + associated.start()
                if _block_path(raw, position) != (*_block_path(raw, brace), brace):
                    continue
                name = _normalize_aliases(owner, target, fields.aliases)
                annotation = _normalize_aliases(
                    associated.group(1), target, fields.aliases
                )
                header = _normalize_aliases(raw[start:brace], target, fields.aliases)
                value = _opaque_generics(
                    _type(annotation, name, imports), _generic_names(header)
                )
                fields.declared_outputs.append((name, value))
        for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\{", code):
            finish = _end(code, declaration.end() - 1, "{", "}")
            for field in _parts(code[declaration.end() : finish], types=True):
                match = re.search(r"\b(\w+)\s*:\s*(.+)", field, re.DOTALL)
                if match is None:
                    continue
                key = declaration.group(1), match.group(1)
                value = _opaque_generics(
                    _type(match.group(2), declaration.group(1), imports),
                    _generic_names(declaration.group()),
                )
                fields.declared_fields.append((declaration.group(1), value))
                if key in fields and fields[key] != value:
                    fields[key] = None
                else:
                    fields[key] = value
        contexts = list(_impl_contexts(code))
        for start, end, name in contexts:
            brace = code.find("{", start)
            if re.search(r"\bDeref(?:Mut)?\s+for\b", code[start:brace]):
                fields.deref_owners.add(name)
                associated = re.search(
                    r"\btype\s+Target\s*=\s*([^;]+);", code[brace:end]
                )
                if associated:
                    fields.declared_fields.append(
                        (name, _type(associated.group(1), imports=imports))
                    )
        for match, opening, closing, brace, _ in _functions(code):
            owners = [
                name for start, end, name in contexts if start < match.start() <= end
            ]
            owner = owners[-1] if owners else None
            signature = code[closing + 1 : brace].strip()
            annotation = (
                signature[2:].split("where", 1)[0].strip()
                if signature.startswith("->")
                else "()"
            )
            generics = _generic_names(code[match.end() : opening])
            generics.update(_enclosing_trait_generics(code, match.start()))
            for start, end, _ in contexts:
                if start < match.start() <= end:
                    generics.update(_generic_names(code[start : code.find("{", start)]))
            value = _opaque_generics(_type(annotation, owner, imports), generics)
            if owner:
                _record_unique(fields.methods, (owner, match.group(1)), value)
                fields.declared_methods.append((owner, value))
            else:
                _record_unique(fields.functions, match.group(1), value)
                fields.declared_functions.append((match.group(1), value))
    related = {target}
    while True:
        owners = {
            owner
            for owner, value in (
                fields.declared_fields
                + fields.declared_methods
                + fields.declared_outputs
            )
            if _contains(value, related)
        }
        if owners <= related:
            break
        related.update(owners)
    fields.relevant_owners = related - {target}
    fields.relevant_functions = {
        name for name, value in fields.declared_functions if _contains(value, related)
    }
    return fields


def _receiver_type(
    receiver: str,
    bindings: dict[str, _RustType | None],
    owner: str | None,
    fields: AuthorityFields,
) -> _RustType | None:
    parts = re.sub(r"\s+", "", receiver).split(".")
    current = (
        _RustType(owner) if parts[0] == "self" and owner else bindings.get(parts[0])
    )
    for field in parts[1:]:
        # Await is an expression, not a field spelled with the raw identifier.
        if field == "await":
            return None
        current = _deref(current)
        current = fields.get((current.name, field)) if current else None
    return current


def _diverges(expression: str) -> bool:
    expression = expression.strip()
    if (
        expression.startswith("{")
        and _end(expression, 0, "{", "}") == len(expression) - 1
    ):
        statements = [
            part.strip() for part in _parts(expression[1:-1], ";") if part.strip()
        ]
        expression = statements[-1] if statements else ""
    return bool(re.match(r"return\b", expression))


def _expression_type(
    expression: str,
    bindings: dict[str, _RustType | None],
    owner: str | None,
    fields: AuthorityFields,
    target: str,
    generics: set[str] | None = None,
) -> _RustType | None:
    expression = re.sub(r"^\s*&\s*(?:mut\s+)?", "", expression).strip()
    if expression.startswith("match "):
        brace = expression.find("{")
        if brace < 0 or _end(expression, brace, "{", "}") != len(expression) - 1:
            return None
        scrutinee = _expression_type(
            expression[6:brace], bindings, owner, fields, target, generics
        )
        if (
            scrutinee is None
            or scrutinee.name not in {"Result", "Option"}
            or not scrutinee.arguments
        ):
            return None
        variant = "Ok" if scrutinee.name == "Result" else "Some"
        success = False
        for arm in _parts(expression[brace + 1 : -1]):
            if not arm.strip():
                continue
            pattern, arrow, value = arm.partition("=>")
            passthrough = re.fullmatch(
                rf"\s*{variant}\s*\(\s*(?:mut\s+)?(\w+)\s*\)\s*", pattern
            )
            if (
                arrow
                and passthrough
                and value.strip() == passthrough.group(1)
                and not success
            ):
                success = True
            elif not arrow or not _diverges(value):
                return None
        return scrutinee.arguments[0] if success else None

    name = re.match(r"(?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*", expression)
    if name is None:
        return None
    spelling = name.group()
    path = spelling.removeprefix("::").split("::")
    if (len(path) > 1 and path[0] in (generics or set())) or (
        len(path) > 2 and path[0] == "Self"
    ):
        return None
    offset = name.end()
    rest = expression[offset:].lstrip()
    offset = len(expression) - len(rest)
    if rest.startswith("{"):
        finish = _end(expression, offset, "{", "}")
        current = _type(spelling, owner)
        offset = finish + 1
    elif rest.startswith("("):
        finish = _end(expression, offset, "(", ")")
        path = spelling.split("::")
        if len(path) == 1:
            current = None if spelling in bindings else fields.functions.get(spelling)
        else:
            constructor_owner = owner if path[-2] == "Self" else path[-2]
            current = fields.methods.get((constructor_owner, path[-1]))
            if (
                constructor_owner,
                path[-1],
            ) not in fields.methods and constructor_owner == target:
                current = _RustType(target)
        offset = finish + 1
    else:
        current = (
            _RustType(owner) if spelling == "self" and owner else bindings.get(spelling)
        )
    while offset < len(expression):
        if expression[offset].isspace():
            offset += 1
            continue
        if expression[offset] == "?":
            current = (
                current.arguments[0]
                if current
                and current.name in {"Result", "Option"}
                and current.arguments
                else None
            )
            offset += 1
            continue
        part = re.match(r"\.\s*(\w+)\s*", expression[offset:])
        if part is None:
            return None
        member = part.group(1)
        if member == "await":
            return None
        offset += part.end()
        if offset >= len(expression) or expression[offset] != "(":
            current = _deref(current)
            current = fields.get((current.name, member)) if current else None
            continue
        finish = _end(expression, offset, "(", ")")
        arguments = expression[offset + 1 : finish].strip()
        offset = finish + 1
        receiver = _deref(current)
        if (
            receiver
            and receiver.qualified != "std::sync::Mutex"
            and (receiver.name, member) in fields.methods
        ):
            current = fields.methods[receiver.name, member]
            continue
        # Conversion names alone do not prove that their result is the receiver.
        if (
            member == "take"
            and receiver
            and receiver.name == "Option"
            and not arguments
        ):
            current = receiver
        elif (
            member in {"ok_or", "ok_or_else"} and receiver and receiver.name == "Option"
        ):
            current = _RustType("Result", (*receiver.arguments, None))
        elif member == "map_err" and receiver and receiver.name == "Result":
            current = receiver
        elif (
            member in {"unwrap", "expect"}
            and receiver
            and receiver.name in {"Result", "Option"}
            and receiver.arguments
        ):
            current = receiver.arguments[0]
        elif (
            member == "lock"
            and receiver
            and receiver.qualified == "std::sync::Mutex"
            and len(receiver.arguments) == 1
            and not arguments
        ):
            current = _RustType(
                "Result", (_RustType("MutexGuard", receiver.arguments), None)
            )
        elif (
            member in {"iter", "iter_mut", "into_iter"}
            and receiver
            and receiver.name in {"Vec", "slice"}
            and not arguments
        ):
            current = _RustType("iterator", receiver.arguments)
        else:
            current = (
                fields.methods.get((receiver.name, member))
                if receiver and receiver.qualified != "std::sync::Mutex"
                else None
            )
    return current


@lru_cache(maxsize=8192)
def _block_path(code: str, position: int) -> tuple[int, ...]:
    stack = []
    for index, char in enumerate(code[:position]):
        if char == "{":
            stack.append(index)
        elif char == "}" and stack:
            stack.pop()
    return tuple(stack)


@lru_cache(maxsize=8192)
def _statement_end(code: str, start: int) -> int:
    stack = []
    pairs = {"(": ")", "[": "]", "{": "}"}
    for index in range(start, len(code)):
        char = code[index]
        if char in pairs:
            stack.append(pairs[char])
        elif stack and char == stack[-1]:
            stack.pop()
        elif not stack and char == ";":
            return index
    return len(code)


def _bindings(
    code: str, position: int, target: str, owner: str | None, fields: AuthorityFields
) -> dict[str, _RustType | None]:
    functions = [row for row in _functions(code) if row[3] < position <= row[4]]
    if not functions:
        return {}
    function, opening, closing, brace, _ = functions[-1]
    imports = _standard_type_imports(code)
    generics = _generic_names(code[function.end() : opening])
    generics.update(_enclosing_trait_generics(code, function.start()))
    trait_bindings = _generic_trait_bindings(code, function, opening, closing, brace)
    for start, end, _ in _impl_contexts(code):
        if start < function.start() <= end:
            generics.update(_generic_names(code[start : code.find("{", start)]))
    bindings: dict[str, _RustType | None] = {}
    for parameter in _parts(code[opening + 1 : closing], types=True):
        match = re.match(r"\s*(?:mut\s+)?(\w+)\s*:\s*(.+)", parameter, re.DOTALL)
        if match:
            bindings[match.group(1)] = _opaque_generics(
                _type(match.group(2), owner, imports), generics, trait_bindings
            )
    call_scope = _block_path(code, position)
    scope = code[brace + 1 : position]
    events = []
    represented = set()
    for match in re.finditer(
        r"\blet\s+((?:Some|Ok)\s*\(\s*(?:mut\s+)?\w+\s*\)|(?:mut\s+)?\w+)(?:\s*:\s*([^=;]+))?\s*=\s*",
        scope,
    ):
        event = brace + 1 + match.start()
        if re.search(r"\b(?:if|while)\s*$", code[:event]):
            continue
        represented.add(event)
        declaration_scope = _block_path(code, event)
        if call_scope[: len(declaration_scope)] != declaration_scope:
            continue
        expression_start = brace + 1 + match.end()
        finish = _statement_end(code, expression_start)
        if finish >= position:
            continue
        events.append((event, "let", match, code[expression_start:finish]))
    for match in re.finditer(r"\bfor\s+(?:mut\s+)?(\w+)\s+in\s+([^{};]+)\s*\{", scope):
        event = brace + 1 + match.start()
        body = brace + match.end()
        if body < position <= _end(code, body, "{", "}"):
            events.append((event, "for", match, match.group(2)))
            represented.add(event)
    # An unsupported binding must shadow an outer unrelated type too. Otherwise
    # unknown destructuring would silently inherit the outer variable's class.
    for match in re.finditer(r"\blet\s+", scope):
        event = brace + 1 + match.start()
        if event in represented:
            continue
        equal = code.find("=", brace + 1 + match.end(), position)
        if equal < 0:
            continue
        pattern = code[brace + 1 + match.end() : equal]
        if ";" in pattern:
            continue
        declaration_scope = _block_path(code, event)
        conditional = re.search(r"\b(?:if|while)\s*$", code[:event])
        if conditional:
            active = any(opening > equal for opening in call_scope)
        else:
            active = (
                call_scope[: len(declaration_scope)] == declaration_scope
                and _statement_end(code, equal + 1) < position
            )
        if active:
            names = set(re.findall(r"\b[A-Za-z_]\w*\b", pattern)) - {
                "mut",
                "ref",
                "self",
                "Self",
            }
            events.append((event, "unknown", names, None))
    for match in re.finditer(r"\bfor\s+([^{};]+?)\s+in\b", scope, re.DOTALL):
        event = brace + 1 + match.start()
        if event not in represented and any(
            opening > brace + match.end() for opening in call_scope
        ):
            names = set(re.findall(r"\b[A-Za-z_]\w*\b", match.group(1))) - {
                "mut",
                "ref",
                "self",
                "Self",
            }
            events.append((event, "unknown", names, None))
    for match in re.finditer(
        r"(?:[=(,\[{:>&]|\b(?:move|return)\s+)\s*\|([^|;\n]+)\|", scope
    ):
        after = brace + 1 + match.end()
        body = after + len(code[after:]) - len(code[after:].lstrip())
        active = body < position and (
            _end(code, body, "{", "}") >= position
            if code[body] == "{"
            else _statement_end(code, body) >= position
        )
        if active:
            names = set(re.findall(r"\b[A-Za-z_]\w*\b", match.group(1))) - {
                "mut",
                "ref",
                "self",
                "Self",
            }
            events.append((after, "unknown", names, None))
    for _, kind, match, expression in sorted(events, key=lambda event: event[0]):
        if kind == "unknown":
            for name in match:
                bindings[name] = None
            continue
        if kind == "for":
            value = _expression_type(
                expression, bindings, owner, fields, target, generics
            )
            element = (
                value.arguments[0]
                if value
                and value.name in {"Vec", "slice", "iterator"}
                and len(value.arguments) == 1
                else None
            )
            bindings[match.group(1)] = (
                element if element and not element.arguments else None
            )
            continue
        pattern, annotation = match.groups()
        extracted = re.fullmatch(r"(Some|Ok)\s*\(\s*(?:mut\s+)?(\w+)\s*\)", pattern)
        if extracted:
            expression = re.split(r"\s+else\s*\{", expression, maxsplit=1)[0]
            value = _expression_type(
                expression, bindings, owner, fields, target, generics
            )
            container = "Option" if extracted.group(1) == "Some" else "Result"
            bindings[extracted.group(2)] = (
                value.arguments[0]
                if value and value.name == container and value.arguments
                else None
            )
        else:
            name = re.sub(r"^mut\s+", "", pattern)
            bindings[name] = (
                _opaque_generics(
                    _type(annotation, owner, imports), generics, trait_bindings
                )
                if annotation
                else _expression_type(
                    expression, bindings, owner, fields, target, generics
                )
            )
    return bindings


@lru_cache(maxsize=128)
def _type_name_pattern(names: frozenset[str]) -> re.Pattern[str]:
    # The disjunction preserves each original word-boundary expression. Cache
    # only the compiled syntax, never a caller decision or a source-file result.
    alternatives = (rf"\b{re.escape(name)}\b" for name in sorted(names))
    return re.compile("|".join(alternatives) or r"(?!)")


def _method_receiver_expression(code: str, position: int) -> str | None:
    """Read a variable/field receiver with explicitly declared method returns."""
    finish = position
    cursor = position
    while True:
        while cursor > 0 and code[cursor - 1].isspace():
            cursor -= 1
        called = cursor > 0 and code[cursor - 1] == ")"
        if called:
            depth = 1
            cursor -= 1
            while cursor > 0 and depth:
                cursor -= 1
                if code[cursor] == ")":
                    depth += 1
                elif code[cursor] == "(":
                    depth -= 1
            if depth:
                return None
        name = re.search(r"\b[A-Za-z_]\w*\s*$", code[:cursor])
        if name is None:
            return None
        start = name.start()
        cursor = start
        while cursor > 0 and code[cursor - 1].isspace():
            cursor -= 1
        if cursor > 0 and code[cursor - 1] == ".":
            cursor -= 1
            continue
        # Free/associated constructors, indexing, macro bindings and other
        # unsupported bases cannot become an unrelated same-spelled local.
        if called or (cursor > 0 and code[cursor - 1] in ":#$"):
            return None
        return code[start:finish].strip()


def has_authority_call(
    code: str, target: str, method: str, fields: AuthorityFields
) -> bool:
    code = _normalize_aliases(code, target, fields.aliases)
    type_names = {target, *fields.relevant_owners, *fields.relevant_functions}
    if not _type_name_pattern(frozenset(type_names)).search(code):
        return False
    qualified = rf"\b{re.escape(target)}\s*::\s*{re.escape(method)}\s*\("
    found = bool(re.search(qualified, code))
    potential = re.compile(rf"\.\s*{re.escape(method)}\s*\(")
    for call in potential.finditer(code):
        owner = _impl_owner(code, call.start())
        bindings = _bindings(code, call.start(), target, owner, fields)
        receiver = _method_receiver_expression(code, call.start())
        resolved = (
            _deref(
                _expression_type(receiver, bindings, owner, fields, target)
                if "(" in receiver
                else _receiver_type(receiver, bindings, owner, fields)
            )
            if receiver
            else None
        )
        if resolved and resolved.trait_methods is not None:
            if method in resolved.trait_methods:
                continue
            resolved = None
        if resolved and resolved.name == target:
            found = True
        elif (
            resolved is None
            or _contains(resolved, {target})
            or (
                resolved.name in fields.deref_owners
                and (resolved.name, method) not in fields.methods
            )
        ):
            raise UnresolvedTypedReceiver(
                f"unresolved possible {target}::{method} receiver"
            )
    return found
