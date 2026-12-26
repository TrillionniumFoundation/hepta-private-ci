"""Definition-backed type names for opt-in nominal caller boundaries.

Only declarations reached through actual Rust module items establish a crate
identity. Explicit imports and reexports preserve that identity. Unknown names
remain possible authority names; ambiguous or local shadowing is rejected.
This is a conservative lexical check, not a replacement for Rust compilation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import posixpath
import re


class NominalTypeError(ValueError):
    pass


_PREFIX = "__HEPTA_NOMINAL_OTHER_"
_UNKNOWN = ("unknown", ())
_IDENTIFIER = r"(?:r#)?[A-Za-z_]\w*"
_PATH = re.compile(rf"(?<![\w#]){_IDENTIFIER}(?:\s*::\s*{_IDENTIFIER})*(?![\w#])")
_ITEM = re.compile(r"(?<![\w#])(mod|use|struct|enum|union|trait|type)\s+")


def _identifier(spelling: str) -> str:
    # Rust's r# prefix is lexical spelling, not part of the nominal identity.
    raw = spelling.startswith("r#")
    name = spelling[2:] if raw else spelling
    if not re.fullmatch(r"[A-Za-z_]\w*", name) or (
        raw and name in {"_", "crate", "self", "Self", "super"}
    ):
        raise NominalTypeError("unsupported nominal identifier")
    return name


def _closing(code: str, start: int, opening: str, closing: str) -> int:
    depth = 0
    for index in range(start, len(code)):
        if code[index] == opening:
            depth += 1
        elif code[index] == closing:
            depth -= 1
            if depth == 0:
                return index
    raise NominalTypeError("unbalanced nominal type context")


def _join(directory: str, relative: str) -> str:
    joined = posixpath.normpath(posixpath.join(directory, relative))
    if relative.startswith("/") or joined == ".." or joined.startswith("../"):
        raise NominalTypeError("nominal module path leaves the source root")
    return joined


def _use_paths(expression: str, prefix: tuple[str, ...] = ()):
    expression = expression.strip()
    brace = expression.find("{")
    if brace >= 0:
        end = _closing(expression, brace, "{", "}")
        if expression[end + 1 :].strip():
            raise NominalTypeError("unsupported grouped nominal import")
        head = expression[:brace].strip().removesuffix("::")
        base = prefix + tuple(part.strip() for part in head.split("::") if part.strip())
        body = expression[brace + 1 : end]
        depth = 0
        begin = 0
        for index, char in enumerate(body + ","):
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            elif char == "," and depth == 0:
                item = body[begin:index].strip()
                if item:
                    yield from _use_paths(item, base)
                begin = index + 1
        return
    parts = re.split(r"\s+as\s+", expression)
    if len(parts) > 2:
        raise NominalTypeError("unsupported nominal import alias")
    path = prefix + tuple(part.strip() for part in parts[0].split("::") if part.strip())
    if not path or any(not re.fullmatch(rf"{_IDENTIFIER}|\*", part) for part in path):
        raise NominalTypeError("unsupported nominal import path")
    path = tuple(_identifier(part) if part != "*" else part for part in path)
    if path[-1] == "self":
        path = path[:-1]
    if not path:
        raise NominalTypeError("empty nominal import path")
    name = parts[1].strip() if len(parts) == 2 else path[-1]
    if name != "*" and not re.fullmatch(_IDENTIFIER, name):
        raise NominalTypeError("unsupported nominal import name")
    yield _identifier(name) if name != "*" else name, path


def _attributes(code: str, raw: str, position: int):
    end = position
    while visibility := re.search(
        r"\b(?:pub(?:\s*\([^()]*\))?|unsafe)\s*$", code[:end]
    ):
        end = visibility.start()
    attributes = []
    while True:
        while end and code[end - 1].isspace():
            end -= 1
        if not end or code[end - 1] != "]":
            break
        depth = 1
        begin = end - 2
        while begin >= 0 and depth:
            depth += (code[begin] == "]") - (code[begin] == "[")
            begin -= 1
        if depth or begin < 0 or code[begin] != "#":
            break
        attributes.append((code[begin:end], raw[begin:end]))
        end = begin
    return attributes


def _path_attribute(code: str, raw: str, position: int):
    paths = []
    for masked, original in _attributes(code, raw, position):
        if re.search(r"\bpath\b", masked):
            match = re.fullmatch(r'#\[\s*path\s*=\s*"([^"\\]+)"\s*\]', original)
            if match is None:
                return None, True
            paths.append(match.group(1))
    if len(paths) > 1:
        return None, True
    return paths[0] if paths else None, False


@dataclass
class _Scope:
    key: tuple[str, ...]
    path: str
    begin: int
    end: int
    directory: str
    path_base: str
    registered: bool
    opaque_exports: bool = False
    declarations: dict[str, set[tuple[str, ...]]] = field(default_factory=dict)
    conditional_names: set[str] = field(default_factory=set)
    aliases: dict[str, list[str]] = field(default_factory=dict)
    imports: dict[str, list[tuple[str, ...]]] = field(default_factory=dict)
    globs: list[tuple[str, ...]] = field(default_factory=list)
    modules: dict[str, set[tuple[str, ...]]] = field(default_factory=dict)


class NominalTypes:
    def __init__(
        self,
        sources: dict[str, str],
        raw_sources: dict[str, str],
        *,
        crate_name: str,
        crate_root: str,
        definition_path: str,
        target: str,
    ):
        if not isinstance(crate_name, str) or not re.fullmatch(
            r"[A-Za-z_]\w*", crate_name
        ):
            raise NominalTypeError("invalid nominal crate name")
        if not isinstance(target, str) or not re.fullmatch(r"[A-Za-z_]\w*", target):
            raise NominalTypeError("invalid nominal authority name")
        if crate_root not in sources or definition_path not in sources:
            raise NominalTypeError("nominal crate root or definition is missing")
        if set(sources) != set(raw_sources) or any(
            len(sources[path]) != len(raw_sources[path]) for path in sources
        ):
            raise NominalTypeError("nominal raw and masked source positions differ")
        if any(_PREFIX in code for code in sources.values()):
            raise NominalTypeError("reserved nominal identifier in source")
        self.sources = sources
        self.raw_sources = raw_sources
        self.crate_name = crate_name
        self.root = (crate_name,)
        self.target = target
        self.scopes: dict[tuple[str, ...], _Scope] = {}
        self.file_scopes: dict[str, list[_Scope]] = {}
        self.item_positions: dict[str, set[int]] = {}
        self.depths = {}
        self.names = {target}
        while True:
            previous = set(self.names)
            for code in sources.values():
                for name in previous:
                    self.names.update(
                        _identifier(alias)
                        for alias in re.findall(
                            rf"(?<![\w#])(?:r#)?{re.escape(name)}\s+as\s+"
                            rf"({_IDENTIFIER})(?![\w#])",
                            code,
                        )
                    )
                for alias in re.finditer(
                    rf"(?<![\w#])type\s+({_IDENTIFIER})(?:\s*<[^;{{}}]*>)?"
                    r"\s*=\s*([^;]+);",
                    code,
                ):
                    if any(
                        re.search(rf"\b{re.escape(name)}\b", alias.group(2))
                        for name in previous
                    ):
                        self.names.add(_identifier(alias.group(1)))
            if self.names == previous:
                break
        self._file(self.root, crate_root, ())
        for path in sources:
            if path not in self.file_scopes:
                self._scope(
                    ("@file", path), path, 0, len(sources[path]), "", "", False, ()
                )
        targets = {
            origin
            for scope in self.file_scopes[definition_path]
            if scope.registered
            for origin in scope.declarations.get(target, ())
        }
        if len(targets) != 1:
            raise NominalTypeError(
                "authority definition has no unique registered nominal type"
            )
        self.origin = targets.pop()
        self.other_tokens: dict[tuple[str, ...], str] = {}
        self._reject_local_shadowing()

    def _file(self, key, path, ancestors):
        if path in ancestors:
            raise NominalTypeError("recursive nominal module file")
        directory = posixpath.dirname(path)
        base = posixpath.basename(path)
        children = directory if key == self.root or base == "mod.rs" else path[:-3]
        self._scope(
            key,
            path,
            0,
            len(self.sources[path]),
            children,
            directory,
            True,
            ancestors + (path,),
        )

    def _scope(
        self, key, path, begin, end, directory, path_base, registered, ancestors
    ):
        if key in self.scopes:
            raise NominalTypeError("ambiguous nominal module registration")
        scope = _Scope(key, path, begin, end, directory, path_base, registered)
        self.scopes[key] = scope
        self.file_scopes.setdefault(path, []).append(scope)
        code = self.sources[path]
        if path not in self.depths:
            values = [0]
            for char in code:
                values.append(values[-1] + (char == "{") - (char == "}"))
            self.depths[path] = values
        depths = self.depths[path]
        level = depths[begin]
        module_conditions: dict[str, bool] = {}
        scope.opaque_exports = any(
            depths[begin + macro.start()] == level
            for macro in re.finditer(
                r"\b(?:[A-Za-z_]\w*::)*[A-Za-z_]\w*\s*!", code[begin:end]
            )
        )
        for match in _ITEM.finditer(code, begin, end):
            if depths[match.start()] != level:
                continue
            self.item_positions.setdefault(path, set()).add(match.start())
            kind = match.group(1)
            attributes = _attributes(code, self.raw_sources[path], match.start())
            conditional = any(
                re.search(r"\b(?:cfg|cfg_attr)\b", masked) for masked, _ in attributes
            )
            if kind == "use":
                terminal = code.find(";", match.end(), end)
                if terminal < 0:
                    raise NominalTypeError("unterminated nominal import")
                for name, imported in _use_paths(code[match.end() : terminal]):
                    if name == "*":
                        scope.globs.append(imported[:-1])
                    else:
                        scope.imports.setdefault(name, []).append(imported)
                        if conditional:
                            scope.conditional_names.add(name)
                continue
            name_match = re.match(rf"({_IDENTIFIER})(?![\w#])", code[match.end() : end])
            if name_match is None:
                continue
            name = _identifier(name_match.group(1))
            after_name = match.end() + name_match.end()
            if conditional:
                scope.conditional_names.add(name)
            if kind == "mod":
                tail = re.match(r"\s*([;{])", code[after_name:end])
                if tail is None:
                    continue
                opening = after_name + tail.end() - 1
                conditional_module = any(
                    re.fullmatch(r"#\[\s*cfg\s*\(.*\)\s*\]", masked, re.DOTALL)
                    for masked, _ in attributes
                )
                if (
                    registered
                    and name in module_conditions
                    and not (conditional_module and module_conditions[name])
                ):
                    raise NominalTypeError("ambiguous nominal module registration")
                module_conditions[name] = conditional_module
                # Keep every conditional registration without selecting a host
                # configuration or merging distinct nominal definitions. Each
                # private key still occupies one module level for super paths.
                child_name = (
                    f"@cfg:{name}:{match.start()}" if conditional_module else name
                )
                child = key + (child_name,)
                scope.modules.setdefault(name, set()).add(child)
                relative, unsupported = _path_attribute(
                    code, self.raw_sources[path], match.start()
                )
                if unsupported or not registered:
                    continue
                if tail.group(1) == "{":
                    closing = _closing(code, opening, "{", "}")
                    child_dir = (
                        _join(path_base, relative)
                        if relative
                        else _join(directory, name)
                    )
                    self._scope(
                        child,
                        path,
                        opening + 1,
                        closing,
                        child_dir,
                        child_dir,
                        True,
                        ancestors,
                    )
                else:
                    candidates = (
                        [_join(path_base, relative)]
                        if relative
                        else [
                            _join(directory, name + ".rs"),
                            _join(directory, name + "/mod.rs"),
                        ]
                    )
                    available = [
                        candidate
                        for candidate in candidates
                        if candidate in self.sources
                    ]
                    if len(available) > 1:
                        raise NominalTypeError("ambiguous external nominal module")
                    if available:
                        self._file(child, available[0], ancestors)
            elif name in self.names:
                if kind == "type":
                    terminal = code.find(";", after_name, end)
                    if terminal >= 0:
                        equals = code.find("=", after_name, terminal)
                        if equals >= 0:
                            scope.aliases.setdefault(name, []).append(
                                code[equals + 1 : terminal]
                            )
                else:
                    scope.declarations.setdefault(name, set()).add(
                        key + ("@type", name)
                    )

    def _member(self, scope, name, seen):
        lookup = (scope.key, name)
        if lookup in seen:
            return {_UNKNOWN}
        seen = seen | {lookup}
        found = set()
        if name in scope.declarations:
            found.update(("type", origin) for origin in scope.declarations[name])
        if name in scope.modules:
            found.update(("module", key) for key in scope.modules[name])
        if name in scope.aliases:
            for expression in scope.aliases[name]:
                # A compound alias can hide a type through an unresolved
                # argument. Only a complete simple path establishes identity.
                match = _PATH.fullmatch(expression.strip())
                if match is None:
                    found.add(_UNKNOWN)
                else:
                    values = self._resolve(
                        scope,
                        tuple(
                            _identifier(part)
                            for part in re.split(r"\s*::\s*", match.group())
                        ),
                        seen,
                    )
                    found.update(values or {_UNKNOWN})
        if name in scope.imports:
            for path in scope.imports[name]:
                found.update(self._resolve(scope, path, seen) or {_UNKNOWN})
        # A conditional named item can be absent in another configuration.
        # Include any alternate glob or opaque export before choosing identity.
        if found and name not in scope.conditional_names:
            return found
        if scope.opaque_exports:
            found.add(_UNKNOWN)
        for path in scope.globs:
            modules = self._resolve(scope, path, seen)
            if not modules:
                found.add(_UNKNOWN)
            for kind, key in modules:
                if kind == "module" and key in self.scopes:
                    found.update(self._member(self.scopes[key], name, seen))
                else:
                    found.add(_UNKNOWN)
        return found

    def _resolve(self, scope, parts, seen=frozenset()):
        if not parts:
            return set()
        # A package spelling alone is not a dependency binding. Resolve only
        # crate/self/super and declarations/imports from the actual module tree.
        if parts[0] == "crate":
            if not scope.registered:
                return set()
            values, rest = {("module", self.root)}, parts[1:]
        elif parts[0] in {"self", "super"}:
            key, offset = scope.key, 1
            if parts[0] == "super":
                if not scope.registered:
                    return set()
                key = key[:-1]
                while offset < len(parts) and parts[offset] == "super":
                    key, offset = key[:-1], offset + 1
            values, rest = {("module", key)}, parts[offset:]
        else:
            values, rest = self._member(scope, parts[0], seen), parts[1:]
        for name in rest:
            next_values = set()
            for kind, key in values:
                if kind == "module" and key in self.scopes:
                    next_values.update(self._member(self.scopes[key], name, seen))
                elif kind in {"module", "unknown"}:
                    # An unresolved conditional branch must not disappear
                    # beside a branch with a known unrelated definition.
                    next_values.add(_UNKNOWN)
            values = next_values
        return values

    def _scope_at(self, path, position):
        matches = [
            scope
            for scope in self.file_scopes[path]
            if scope.begin <= position < scope.end
        ]
        deepest = max(len(scope.key) for scope in matches)
        matches = [scope for scope in matches if len(scope.key) == deepest]
        if len(matches) != 1:
            raise NominalTypeError("source has multiple nominal module contexts")
        return matches[0]

    def _reject_local_shadowing(self):
        for path, code in self.sources.items():
            for item in _ITEM.finditer(code):
                if item.start() in self.item_positions.get(path, ()):
                    continue
                if any(
                    re.search(rf"\b{re.escape(name)}\b", code) for name in self.names
                ):
                    raise NominalTypeError("unsupported local authority type shadowing")
            for generic in re.finditer(
                rf"(?<![\w#])(?:(?:fn|struct|enum|union|trait|type)"
                rf"\s+{_IDENTIFIER}\s*|impl\s*)<",
                code,
            ):
                depth = 1
                closing = generic.end()
                while closing < len(code) and depth:
                    char = code[closing]
                    if char == "<":
                        depth += 1
                    elif char == ">" and code[closing - 1] != "-":
                        depth -= 1
                    closing += 1
                if depth:
                    raise NominalTypeError("unbalanced generic authority context")
                parameters = code[generic.end() : closing - 1]
                declared = {
                    _identifier(name)
                    for name in re.findall(
                        rf"(?:^|,)\s*({_IDENTIFIER})(?=\s*(?::|=|,|$))",
                        parameters,
                    )
                }
                if self.names.intersection(declared):
                    raise NominalTypeError(
                        "unsupported generic authority type shadowing"
                    )

    def normalize(self, path: str) -> str:
        code = self.sources[path]

        def replacement(match):
            parts = tuple(
                _identifier(part) for part in re.split(r"\s*::\s*", match.group())
            )
            if not any(part in self.names for part in parts):
                return match.group()
            scope = self._scope_at(path, match.start())
            for length in range(len(parts), 0, -1):
                values = self._resolve(scope, parts[:length])
                types = {origin for kind, origin in values if kind == "type"}
                if len(types) > 1:
                    raise NominalTypeError("ambiguous authority type import")
                if _UNKNOWN in values:
                    break
                if types:
                    origin = types.pop()
                    if origin == self.origin:
                        token = self.target
                    else:
                        token = self.other_tokens.setdefault(
                            origin, _PREFIX + str(len(self.other_tokens))
                        )
                    return "::".join((token, *parts[length:]))
            # An unresolved alias is still a possible authority. It must never
            # be treated as an explicit unrelated type just because of spelling.
            for index, part in enumerate(parts):
                if part in self.names:
                    return "::".join((self.target, *parts[index + 1 :]))
            return match.group()

        return _PATH.sub(replacement, code)
