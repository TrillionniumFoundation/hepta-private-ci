"""Conservative source matching for methods on an explicit authority type.

Inputs are Rust with literals/comments/test items removed by the caller proof.
This is not a Rust type checker: unsupported possible authority receivers fail
closed, while explicit unrelated receiver types do not create false owners.
"""

from __future__ import annotations

import re


class UnresolvedTypedReceiver(ValueError):
    pass


class AuthorityFields(dict[tuple[str, str], str]):
    def __init__(self, aliases: frozenset[str], qualified_paths: tuple[str, ...] = ()):
        super().__init__()
        self.aliases = aliases
        self.qualified_paths = qualified_paths
        self.declared_fields = {}
        self.method_returns = {}
        self.declared_traits = set()
        self.possible_method_owners = set()
        self.associated_returns = {}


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


def _declared_aliases(code: str, target: str) -> set[str]:
    # Both patterns require this exact literal. Disjoint source cannot declare
    # an alias; avoid scanning unrelated modules with either regular expression.
    if target not in code:
        return set()
    aliases = set(re.findall(rf"\b{re.escape(target)}\s+as\s+(\w+)", code))
    aliases.update(
        re.findall(rf"\btype\s+(\w+)\s*=\s*(?:\w+::)*{re.escape(target)}\s*;", code)
    )
    return aliases


def _normalize_aliases(
    code: str, target: str, aliases: frozenset[str] = frozenset()
) -> str:
    local = _declared_aliases(code, target)
    aliases = aliases | local
    # A same-spelling type/import in this module shadows an alias declared
    # elsewhere. A global alias fact never rewrites an unrelated local type.
    shadows = set(re.findall(r"\b(?:struct|enum|trait|type)\s+(\w+)", code))
    for declaration in re.finditer(r"\buse\s+([^;]+);", code):
        body = declaration.group(1)
        shadows.update(re.findall(r"\bas\s+(\w+)", body))
        shadows.update(re.findall(r"(\w+)\s*(?=,|\}|$)", body))
    # Only an alias explicitly established in this module is substituted.
    # Other modules' alias names remain possible, unresolved receivers.
    aliases = local
    for alias in aliases:
        if alias in code:
            code = re.sub(rf"(?<![:\w]){re.escape(alias)}\b", target, code)
    return code


def authority_fields(source_index: dict[str, str], target: str, qualified_paths: tuple[str, ...] = ()) -> AuthorityFields:
    """Keep typed fields across split impl modules; no variable-name allowlist."""
    source_index = {path: _normalize_qualified(code, target, qualified_paths)
                    for path, code in source_index.items()}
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
    fields = AuthorityFields(frozenset(aliases - {target}), qualified_paths)
    for code in source_index.values():
        code = _normalize_aliases(code, target, fields.aliases)
        if target not in code:
            continue
        for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\{", code):
            end = _end(code, declaration.end() - 1, "{", "}")
            for field_name, field_type in _declared_fields(code[declaration.end():end]):
                type_name = _type(field_type, target)
                if type_name == target:
                    fields[declaration.group(1), field_name] = target
    fields.declared_fields, fields.method_returns, fields.declared_traits, fields.possible_method_owners, fields.associated_returns = _declared_type_routes(
        {path: _normalize_aliases(code, target, fields.aliases) for path, code in source_index.items()},
        target,
    )
    for key, values in fields.declared_fields.items():
        if len(values) != 1 or None in values:
            fields.pop(key, None)
    return fields


def _normalize_qualified(code: str, target: str, paths: tuple[str, ...]) -> str:
    """Only manifest-pinned external nominal paths may become the target."""
    for path in paths:
        if not re.fullmatch(r"(?:[A-Za-z_]\w*::)+[A-Za-z_]\w*", path) or not path.endswith("::" + target):
            raise UnresolvedTypedReceiver("invalid qualified authority path")
        if path.startswith(("crate::", "self::", "super::")):
            raise UnresolvedTypedReceiver("relative authority paths need module context")
        code = re.sub(r"(?<![\w:])" + re.escape(path) + r"\b", target, code)
    return code



def _impl_owner(code: str, position: int) -> str | None:
    owner = None
    for match in re.finditer(r"\bimpl\b", code[:position]):
        # An implementation item starts at an item boundary. In particular,
        # parameter/return-position impl Trait does not introduce a new Self.
        prefix = code[:match.start()].rstrip()
        for modifier in ("unsafe", "default"):
            if re.search(r"\b" + modifier + r"$", prefix):
                prefix = prefix[:-len(modifier)].rstrip()
        if prefix and prefix[-1] not in "{;}]":
            continue
        cursor = match.end()
        stack = []
        opening = None
        while cursor < position:
            if code[cursor:cursor + 2] == "->":
                cursor += 2
                continue
            char = code[cursor]
            if char in "(<[":
                stack.append(char)
            elif char in ")>]":
                if not stack or stack[-1] != {")": "(", ">": "<", "]": "["}[char]:
                    break
                stack.pop()
            elif char == "{":
                if stack:
                    cursor = _end(code, cursor, "{", "}") + 1
                    continue
                opening = cursor
                break
            elif char in ";}" and not stack:
                break
            cursor += 1
        if opening is None or _end(code, opening, "{", "}") < position:
            continue
        # Every enclosing implementation supplies its own Self. An unsupported
        # inner self-type must erase an otherwise known outer implementation.
        header = code[match.end():opening].strip()
        owner = _impl_header_self_type(header)
    return owner


def _function_start(code: str, position: int) -> int:
    start = 0
    for match in re.finditer(r"\bfn\s+\w+", code[:position]):
        opening = code.find("(", match.end())
        if opening < 0:
            continue
        closing = _end(code, opening, "(", ")")
        brace = code.find("{", closing)
        semicolon = code.find(";", closing)
        if (
            brace >= 0
            and (semicolon < 0 or brace < semicolon)
            and _end(code, brace, "{", "}") >= position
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


def _option_match_bindings(code, position, bindings, owner, fields):
    """Resolve only explicit Some/Ok bindings of a proved Option/Result value."""
    output={}
    function_start=_function_start(code,position)
    for match in re.finditer(r"\bmatch\b\s*",code[function_start:position]):
        begin=function_start+match.end()
        opening=code.find("{",begin,position)
        if opening<0:continue
        closing=_end(code,opening,"{","}")
        if closing<position:continue
        expression=code[begin:opening].strip()
        # Each comma at this lexical arm depth terminates one arm.
        arm_start=opening+1;stack=[]
        arms=[]
        for i in range(opening+1,closing):
            char=code[i]
            if char in "([{":stack.append(char)
            elif char in ")]}":
                if stack and stack[-1]=={")":"(","]":"[","}":"{"}[char]:stack.pop()
            elif char=="," and not stack:
                arms.append((arm_start,i));arm_start=i+1
        arms.append((arm_start,closing))
        for left,right in arms:
            arrow=code.find("=>",left,right)
            if arrow<0 or not arrow+2<=position<=right:continue
            pattern=code[left:arrow].strip()
            pattern=pattern.split(" if ",1)[0].strip()
            values=([expression] if not(expression.startswith("(") and expression.endswith(")"))
                    else _signature_parts(expression[1:-1]))
            patterns=([pattern] if not(pattern.startswith("(") and pattern.endswith(")"))
                      else _signature_parts(pattern[1:-1]))
            found=list(re.finditer(r"\b(Some|Ok)\s*\(\s*(?:ref\s+)?(?:mut\s+)?([A-Za-z_]\w*)\s*\)",pattern))
            for occurrence in found:output[occurrence.group(2)]=(arrow,None)
            if len(values)!=len(patterns) or "|" in pattern:continue
            for part,value in zip(patterns,values):
                wrapped=re.fullmatch(r"(Some|Ok)\s*\(\s*(?:ref\s+)?(?:mut\s+)?([A-Za-z_]\w*)\s*\)",part)
                if wrapped is None:continue
                resolved=_expression_receiver_type(value,bindings,owner,fields,code,arrow)
                prefix="__Option<" if wrapped.group(1)=="Some" else "__Result<"
                inner=(resolved[len(prefix):-1]
                       if resolved is not None and resolved.startswith(prefix) and resolved.endswith(">")
                       else None)
                output[wrapped.group(2)]=(arrow,inner)
    return output

def _bindings(
    code: str,
    position: int,
    target: str,
    owner: str | None,
    fields: dict[tuple[str, str], str],
    *, initial_bindings: dict[str, str | None] | None = None,
) -> dict[str, str | None]:
    function_start = _function_start(code, position)
    scope = code[function_start : position]
    bindings = dict(initial_bindings or {})
    parameter_scope = scope
    if scope.startswith("fn ") and "(" in scope:
        opening = scope.find("(")
        closing = _end(scope, opening, "(", ")")
        parameter_scope = scope[opening + 1:closing]
    for name, annotation in _declared_fields(parameter_scope):
        bindings[name] = _scoped_annotation_type(annotation,target,code,function_start)
    closures = _closure_parameter_bindings(code, position, target, owner, fields)
    for name, (_, value) in closures.items():
        bindings[name] = value
    destructured = _destructured_self_bindings(code, position, owner, fields)
    for name, (_, value) in destructured.items():
        bindings[name] = value
    assignments = [(start, name, annotation, expression, None)
                   for start, name, annotation, expression in _let_assignments(scope)]
    assignments.extend(_tuple_let_assignments(scope))
    assignments.extend(_struct_let_assignments(code[function_start:], len(scope)))
    assignments.extend(_variant_let_assignments(code[function_start:], len(scope)))
    assignments.extend(_control_pattern_assignments(code, function_start, position))
    assignments.extend(_enum_match_assignments(code, function_start, position))
    assignments.extend(_finite_option_reassignments(code,function_start,position,assignments))
    tuple_values = {}
    pattern_values = {}
    for start, name, annotation, expression, variant in sorted(assignments):
        scope_start=(int(variant.split(":",1)[1]) if variant and variant.startswith("OptionAssignment:") else start)
        declaration_scope = _scope_at(scope, scope_start)
        call_scope = _scope_at(scope, len(scope))
        if call_scope[:len(declaration_scope)] != declaration_scope:
            continue
        absolute_start = function_start + start
        if name in closures and absolute_start < closures[name][0]:
            continue
        if name in destructured and absolute_start < destructured[name][0]:
            continue
        if variant and variant.startswith("OptionAssignment:"):
            prior=_bindings(code,absolute_start,target,owner,fields,initial_bindings=initial_bindings)
            value=_expression_receiver_type(expression,prior,owner,fields,code,absolute_start)
            bindings[name]=(value if prior.get(name)=="__None" and value and value.startswith("__Option<")
                            and _fully_proved_type(value) else None)
            continue
        if variant in {"Pattern", "IterablePattern"}:
            if start not in pattern_values:
                value=_expression_receiver_type(expression,bindings,owner,fields,code,absolute_start)
                # Preserve the source proof before projecting its element. An
                # explicit proved iterator is independent of the outer binder;
                # direct-container shadowing remains outside the finite rule.
                iterator_proved=bool(value and value.startswith(("__Iterator<","__ZippedIterator<")))
                if variant == "IterablePattern": value = _standard_iterated_type(value)
                pattern_values[start]=_bind_finite_pattern(
                    annotation,value,owner,fields,shadowed=frozenset(bindings))
                if variant == "IterablePattern" and not iterator_proved:
                    for local in pattern_values[start].keys() & bindings.keys():
                        pattern_values[start][local] = None
            bindings[name]=pattern_values[start].get(name)
            continue
        if variant is not None and variant.startswith("Enum:"):
            enum_owner = owner if annotation == "Self" else annotation
            matched = _expression_receiver_type(expression, bindings, owner, fields, code, absolute_start)
            values = (getattr(fields, "enum_payloads", {}).get((enum_owner, variant[5:]), set())
                      if enum_owner is not None and matched == enum_owner else set())
            value = next(iter(values)) if len(values) == 1 and None not in values else None
            bindings[name] = (value if value and (value == target or value.startswith(("Nominal_", "Foreign_", "__Option<", "__Result<"))) else None)
            continue
        if variant is not None and variant.startswith("Tuple:"):
            # Every component sees the one initializer evaluated before any
            # binding from this tuple is introduced into the local scope.
            if start not in tuple_values:
                tuple_values[start] = (_scoped_annotation_type(annotation,target,code,absolute_start) if annotation else
                    _expression_receiver_type(expression, bindings, owner, fields, code, absolute_start))
            value = tuple_values[start]
            index, arity = map(int, variant.split(":")[1:])
            parts = _signature_parts(value[8:-1]) if value and value.startswith("__Tuple<") and value.endswith(">") else []
            component = parts[index] if len(parts) == arity else None
            bindings[name] = component if component and (component == target or component.startswith(("Nominal_", "Foreign_", "__Option<", "__Result<"))) else None
            continue
        if variant is not None:
            value = _expression_receiver_type(expression, bindings, owner, fields, code, absolute_start)
            prefix = "__Option<" if variant == "Some" else "__Result<"
            bindings[name] = value[len(prefix):-1] if variant in {"Some", "Ok"} and value and value.startswith(prefix) and value.endswith(">") else None
            continue
        if annotation:
            bindings[name] = _scoped_annotation_type(annotation,target,code,absolute_start)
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
                _expression_receiver_type(argument.group(1), bindings, owner, fields, code, absolute_start)
                if argument
                else None
            )
            continue
        literal = re.match(r"\s*((?:[A-Za-z_]\w*::)*[A-Z][A-Za-z_0-9]*)\s*\{", expression)
        if literal:
            bindings[name] = owner if literal.group(1) == "Self" else literal.group(1)
            continue
        constructor = re.match(
            r"((?:[A-Za-z_]\w*::)*[A-Za-z_]\w*)\s*::\s*(\w+)\s*\(", expression
        )
        if constructor:
            bindings[name] = _expression_receiver_type(expression, bindings, owner, fields, code, absolute_start)
            continue
        alias = re.fullmatch(
            r"\s*&?\s*(?:mut\s+)?((?:[A-Za-z_]\w*)(?:\s*\.\s*\w+)*?)(?:\s*\.\s*(?:clone|as_ref|borrow|deref)\s*\(\s*\))?\s*",
            expression,
        )
        bindings[name] = _expression_receiver_type(
            expression, bindings, owner, fields, code, absolute_start
        )
    option_bindings = _option_match_bindings(code, position, bindings, owner, fields)
    for name, (arm_start, value) in option_bindings.items():
        # The complete pattern pass already used the pre-shadow scrutinee.
        # Re-reading a same-named Some binding here would unwrap it twice.
        if any(local == name and function_start + start == arm_start
               and kind in {"Pattern", "Unknown"}
               for start, local, _, _, kind in assignments):
            continue
        later_local = any(
            local == name and function_start + start > arm_start
            and _scope_at(scope, len(scope))[:len(_scope_at(scope, start))] == _scope_at(scope, start)
            for start, local, _, _ in _let_assignments(scope)
        )
        if not later_local:
            bindings[name] = value
    return bindings


def has_authority_call(
    code: str, target: str, method: str, fields: AuthorityFields, *, source_path: str | None = None
) -> bool:
    if getattr(fields, "nominal_variants", None) is not None and source_path is not None:
        if source_path in getattr(fields, "test_only_paths", ()):
            return False
        if source_path not in fields.nominal_variants:
            raise UnresolvedTypedReceiver("unexpected missing nominal source context")
        results = []
        for normalized, words in zip(fields.nominal_variants[source_path], fields.nominal_word_sets[source_path]):
            if method in words and not fields.possible_source_names.isdisjoint(words):
                try:
                    results.append(has_authority_call(normalized, "AuthorityTarget", method, fields))
                except UnresolvedTypedReceiver as error:
                    raise UnresolvedTypedReceiver(
                        re.sub(r"\bAuthorityTarget\b", target, str(error))
                    ) from error
        return any(results)
    code = _normalize_qualified(code, target, fields.qualified_paths)
    code = _normalize_aliases(code, target, fields.aliases)
    for declaration in re.finditer(r"\buse\s+([^;]+);", code):
        if getattr(fields, "nominal_variants", None) is None and target in declaration.group(1) and "::" in declaration.group(1):
            raise UnresolvedTypedReceiver("unexpected unproved authority import route")
    # Check after alias normalization. Every qualified or receiver match below
    # contains this literal method, so only impossible matches end here.
    if method not in code:
        return False
    # The field index is derived from type declarations, including declarations
    # in a parent module. A typed variable/impl must name either the authority
    # or an indexed field owner. Avoid parsing unrelated crates' homonyms.
    type_names = {target, *fields.aliases, *(owner for owner, _ in fields)}
    type_names.update(fields.possible_method_owners)
    type_names.update(getattr(fields,"possible_factory_names",()))
    type_names.update(_unproved_type_names_used(code, getattr(fields, "unresolved_names", ())))
    if not any(re.search(rf"\b{re.escape(name)}\b", code) for name in type_names):
        return False
    # A qualified method used as a function item carries the same authority.
    # Match its complete identifier; same-name dot receivers still resolve below.
    qualified = rf"\b((?:[A-Za-z_]\w*\s*::\s*)*{re.escape(target)})\s*::\s*{re.escape(method)}\b"
    found = False
    for name in getattr(fields, "unresolved_names", ()):
        if re.search(rf"\b(?:[A-Za-z_]\w*\s*::\s*)*{re.escape(name)}\s*::\s*{re.escape(method)}\b", code):
            raise UnresolvedTypedReceiver("unexpected unproved nominal authority path")
    for reference in re.finditer(qualified, code):
        if re.sub(r"\s+", "", reference.group(1)) != target:
            raise UnresolvedTypedReceiver(f"unproved qualified {target}::{method} path")
        found = True
    for at, annotation in _angle_method_references(code, method):
        nominal_owner = _impl_owner(code, at)
        if nominal_owner is not None:
            annotation = re.sub(r"\bSelf\b", nominal_owner, annotation)
        value = _simple_signature_type(annotation)
        if value == target:
            found = True
        elif value is not None and (value.startswith("__HashMap<") or
                method=="new" and value.startswith("__Sequence<") and
                re.match(r"(?:std|alloc)::vec::Vec\s*<",annotation)):
            # A qualified static method names the proved standard map itself,
            # not one of its generic value types.
            continue
        elif value is None or re.search(r"\b" + re.escape(target) + r"\b", value) or not value.startswith(("Nominal_", "Foreign_")):
            # An unproved generic/trait-qualified spelling cannot hide a caller.
            raise UnresolvedTypedReceiver("unresolved angle-qualified authority type")
    potential = re.compile(rf"\.\s*{re.escape(method)}\s*\(")
    for call in potential.finditer(code):
        owner = _impl_owner(code, call.start())
        bindings = _bindings(code, call.start(), target, owner, fields)
        receiver = _finite_receiver_expression(code, call.start())
        resolved = (_extended_receiver_type(receiver, bindings, owner, fields, code, call.start())
                    if receiver is not None else None)
        if resolved == target:
            found = True
        elif (resolved and resolved.startswith("__FiniteArray<") and resolved.endswith(">")
                and getattr(fields, "concrete_target_declaration", False)):
            # An explicit built-in array receiver is distinct from its element
            # and from a proved struct/enum target. Its elements stay unknown.
            continue
        elif not _fully_proved_type(resolved) or re.search(r"\b"+re.escape(target)+r"\b", resolved) or resolved.split("::")[-1] in getattr(fields, "unresolved_names", ()) or resolved.split("::")[-1] in fields.aliases or resolved.endswith("::" + target):
            alternatives=_finite_field_alternative_receivers(code,call.start(),target,owner,fields,receiver)
            if alternatives and all(
                    _fully_proved_type(value) and not re.search(r"\b"+re.escape(target)+r"\b",value)
                    and value.split("::")[-1] not in getattr(fields,"unresolved_names",())
                    and value.split("::")[-1] not in fields.aliases
                    and not value.endswith("::"+target) for value in alternatives):
                continue
            raise UnresolvedTypedReceiver(
                f"unresolved possible {target}::{method} receiver"
            )
    return found

def _simple_signature_type(raw: str) -> str | None:
    """Retain an explicit outer nominal type; never choose a generic argument."""
    if re.search(r"\b__UnresolvedLocalStandard_\w*", raw):
        return None
    raw = re.sub(r"^\s*&\s*(?:'\w+\s*)?(?:mut\s+)?", "", raw).strip()
    if raw.startswith("impl "): raw = raw[5:].strip()
    if raw.startswith("dyn "):
        bounds = [part.strip() for part in raw[4:].split("+")]
        traits = [part for part in bounds
                  if part not in {"Send", "Sync", "Unpin", "std::marker::Send",
                                  "std::marker::Sync", "std::marker::Unpin"}
                  and re.fullmatch(r"'[A-Za-z_]\w*", part) is None]
        if len(traits) != 1 or re.fullmatch(r"[\w:]+", traits[0]) is None:
            return None
        return traits[0]
    if raw.startswith("(") and raw.endswith(")"):
        if _end(raw, 0, "(", ")") != len(raw) - 1:
            return None
        parts = _signature_parts(raw[1:-1])
        values = [_simple_signature_type(part) for part in parts]
        if any(value is None for value in values):
            return None
        if len(values) == 1 and not raw[1:-1].rstrip().endswith(","):
            return values[0]
        return "__Tuple<" + ",".join(values) + ">"
    if raw.startswith("[") and raw.endswith("]"):
        inside = raw[1:-1].split(";", 1)[0].strip()
        value = _simple_signature_type(inside)
        wrapper = "__FiniteArray<" if ";" in raw[1:-1] else "__Sequence<"
        return wrapper + (value or "__Unknown") + ">"
    plain = re.fullmatch(r"[\w:]+", raw)
    if plain:
        return raw
    generic = re.match(r"([\w:]+)\s*<", raw)
    if generic is None or not raw.endswith(">"):
        return None
    level = 0
    for i, char in enumerate(raw[generic.end()-1:]):
        if char == "<": level += 1
        elif char == ">":
            level -= 1
            if level == 0 and generic.end()-1+i != len(raw)-1: return None
            if level < 0:return None
    if level: return None
    outer = generic.group(1)
    inner = raw[generic.end():-1]
    arguments = _signature_parts(inner)
    if outer in {"Arc", "Rc", "Box", "std::sync::Arc", "std::rc::Rc", "std::boxed::Box", "alloc::sync::Arc", "alloc::rc::Rc", "alloc::boxed::Box"}:
        return _simple_signature_type(arguments[0]) if len(arguments)==1 else None
    if outer == "__ExternalAnyhowResult":
        # This tag is emitted only for the uniquely resolved public alias.
        # Its declaration permits Result<T> and Result<T,E>, preserving T.
        value = _simple_signature_type(arguments[0]) if len(arguments) in {1,2} else None
        return "__Result<" + value + ">" if value else None
    if outer in {"Option","std::option::Option","core::option::Option"}:
        value = _simple_signature_type(arguments[0]) if len(arguments)==1 else None
        return "__Option<"+value+">" if value else None
    if outer in {"Result","std::result::Result","core::result::Result","std::io::Result"}:
        arity = 1 if outer == "std::io::Result" else 2
        value = _simple_signature_type(arguments[0]) if len(arguments)==arity else None
        return "__Result<"+value+">" if value else None
    if outer == "std::collections::HashMap":
        value = _simple_signature_type(arguments[1]) if len(arguments) in {2,3} else None
        return "__HashMap<" + (value or "__Unknown") + ">" if len(arguments) in {2,3} else None
    wrappers = {"std::vec::Vec": "__Sequence", "alloc::vec::Vec": "__Sequence",
                "std::sync::Mutex": "__Mutex", "std::sync::MutexGuard": "__MutexGuard",
                "tokio::sync::Mutex": "__TokioMutex", "tokio::sync::MutexGuard": "__MutexGuard"}
    if outer in wrappers:
        values = [part for part in arguments if re.fullmatch(r"\'[A-Za-z_]\w*", part) is None]
        value = _simple_signature_type(values[0]) if len(values) == 1 else None
        return wrappers[outer] + "<" + value + ">" if value else None
    # A concrete generic nominal owner retains its own identity. Its type
    # arguments never become the receiver or a substitute authority.
    if outer == "AuthorityTarget" or outer.startswith(("Nominal_", "Foreign_")):
        return outer
    # Preserve arguments on an unresolved alias. Its declaration must prove
    # how (or whether) those arguments become the eventual receiver.
    return raw

def _signature_parts(text: str):
    parts=[];start=0;stack=[]
    for i,char in enumerate(text):
        if char in "(<[{":stack.append(char)
        elif char in ")>]}":
            if char==">" and i and text[i-1]=="-":continue
            if stack and stack[-1]=={")":"(",">":"<","]":"[","}":"{"}[char]:stack.pop()
        elif char=="," and not stack:
            parts.append(text[start:i].strip());start=i+1
    parts.append(text[start:].strip())
    return [p for p in parts if p]

def _declared_fields(body: str):
    for part in _signature_parts(body):
        # Attributes have already had literal/comment contents masked.
        part=re.sub(r"^(?:\s*#\[[^\]]*\]\s*)+", "", part)
        match=re.fullmatch(r"\s*(?:pub(?:\([^)]*\))?\s+)?(?:mut\s+)?([A-Za-z_]\w*)\s*:\s*(.+)", part, re.S)
        if match:yield match.group(1),match.group(2).strip()

def _type(raw: str, target: str) -> str | None:
    return _simple_signature_type(raw)


def _declared_type_routes(source_index: dict[str, str], target: str):
    """Index explicit fields and zero-argument signatures across split modules."""
    fields = {}
    returns = {}
    traits = set()
    possible_owners = set()
    impl_pattern = re.compile(
        r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{"
    )
    # Follow only declarations that can carry this exact authority type.
    # Unrelated Rust implementations cannot supply a receiver for this target.
    # A relevant malformed declaration still reaches _end and fails closed.
    names = {target}
    selected = {}
    words = getattr(source_index, "word_sets", None)
    if words is None:
        words = {path: set(re.findall(r"\b[A-Za-z_]\w*\b", code)) for path, code in source_index.items()}
    while True:
        added = {
            path: code for path, code in source_index.items()
            if path not in selected and not names.isdisjoint(words[path])
        }
        if not added:
            break
        selected.update(added)
        for code in added.values():
            for declaration in re.finditer(
                r"\b(struct|trait)\s+(\w+)([^{};]*)\{", code
            ):
                end = _end(code, declaration.end()-1, "{", "}")
                header = declaration.group(3)
                body = code[declaration.end():end]
                carries = any(
                    re.search(rf"\b{re.escape(name)}\b", header)
                    or re.search(rf"\b{re.escape(name)}\b", body)
                    for name in names
                )
                if carries:
                    names.add(declaration.group(2))
            # Include every declaration of an owner whose getter can return
            # the target. This brings conflicting same-named getter signatures
            # into the set; selecting only the returning file hid ambiguity.
            for declaration in impl_pattern.finditer(code):
                end = _end(code, declaration.end()-1, "{", "}")
                body = code[declaration.end():end]
                if re.search(rf"->[^{{;]+\b{re.escape(target)}\b", body):
                    names.add(declaration.group(1).split("::")[-1])
    for code in selected.values():
        for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\{", code):
            end = _end(code, declaration.end() - 1, "{", "}")
            for field_name, field_type in _declared_fields(code[declaration.end():end]):
                value = _simple_signature_type(field_type)
                fields.setdefault((declaration.group(1), field_name), set()).add(value)
        scopes = []
        for declaration in re.finditer(r"\btrait\s+(\w+)[^{};]*\{", code):
            traits.add(declaration.group(1))
            scopes.append((declaration.group(1), declaration.end(), _end(code, declaration.end()-1, "{", "}")))
        for declaration in impl_pattern.finditer(code):
            scopes.append((declaration.group(1).split("::")[-1], declaration.end(), _end(code, declaration.end()-1, "{", "}")))
        for owner, start, end in scopes:
            body = code[start:end]
            for method in re.finditer(
                r"\bfn\s+(\w+)\s*\(\s*&\s*(?:'\w+\s*)?(?:mut\s+)?self\s*\)\s*->\s*([^{};]+)(?=[{;])",
                body,
            ):
                prefix = body[:method.start()]
                if prefix.count("{") != prefix.count("}"):
                    continue
                if re.search(rf"\b{re.escape(target)}\b", method.group(2)):
                    possible_owners.add(owner)
                value = _simple_signature_type(method.group(2))
                if value is not None:
                    value = re.sub(r"\bSelf\b", owner, value)
                    if re.search(r"\basync\s*$", prefix):
                        value = "__Future<" + value + ">"
                returns.setdefault((owner, method.group(1)), set()).add(value)
    for path, code in selected.items():
        if path in getattr(source_index, "unproved_derive_paths", ()):
            continue
        for owner in _derived_clone_routes(code):
            returns.setdefault((owner, "clone"), set()).add(owner)
    declarations = {}
    for path, code in selected.items():
        for kind, name in re.findall(r"\b(struct|enum|trait)\s+(\w+)", code):
            declarations.setdefault(name, set()).add(path)
    ambiguous = {name for name, origins in declarations.items() if len(origins) > 1 and not name.startswith("Nominal_") and name != "AuthorityTarget"}
    for key in returns:
        if key[0] in ambiguous: returns[key].add(None)
    for key in fields:
        if key[0] in ambiguous: fields[key].add(None)
    associated = _associated_routes(selected)
    for (owner, _), values in associated.items():
        if any(value == target for value, _, _ in values): possible_owners.add(owner)
    return fields, returns, traits, possible_owners, associated


def _generic_bounds(code: str, position: int) -> dict[str, set[str]]:
    """Only the enclosing impl and this function can bind its type parameters."""
    headers = []
    for declaration in re.finditer(
        r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{",
        code[:position],
    ):
        if _end(code, declaration.end()-1, "{", "}") >= position:
            headers.append(declaration.group())
    start = _function_start(code, position)
    opening = code.find("(", start)
    if opening >= start:
        headers.append(code[start:opening])
    result = {}
    for header in headers:
        for name, bounds in re.findall(r"\b(\w+)\s*:\s*([^,<>]+)", header):
            values = {
                item.strip()
                for item in bounds.split("+")
                if re.fullmatch(r"\s*[\w:]+\s*", item)
            }
            if values:
                result.setdefault(name, set()).update(values)
    return result


def _route_types(name: str | None, bounds: dict[str, set[str]]) -> set[str | None]:
    return set(bounds.get(name, {name})) if name else {None}


def _expression_receiver_type(expression, bindings, owner, fields, code, position):
    expression=expression.strip()
    if re.match(r"(?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*\s*!\s*\{",expression):
        return _finite_tokio_select_value(expression,bindings,owner,fields,code,position)
    closure = re.match(r"(?:move\b\s*)?\|[^|]*\|\s*->\s*([^{};]+)\s*\{", expression)
    if closure is not None:
        if _end(expression, closure.end()-1, "{", "}") != len(expression)-1: return None
        value = _simple_signature_type(closure.group(1))
        return "__Callable<" + value + ">" if _fully_proved_type(value) else None
    if expression.startswith("{") and _end(expression, 0, "{", "}") == len(expression)-1:
        return _block_tail_value(expression[1:-1], bindings, owner, fields, code, position)
    if expression.startswith("[") and _end(expression, 0, "[", "]") == len(expression)-1:
        parts = _signature_parts(expression[1:-1])
        values = [_expression_receiver_type(part, bindings, owner, fields, code, position) for part in parts]
        value = _join_branch_values(values)
        return "__Sequence<" + value + ">" if _fully_proved_type(value) else "__FiniteArray<__Unknown>"
    if expression.startswith("*"):
        return _known_standard_dereference(expression,bindings,owner,fields,code,position)
    expression=re.sub(r"^\s*&\s*(?:mut\s+)?", "", expression).strip()
    if expression.startswith("(") and _end(expression,0,"(",")")==len(expression)-1:
        parts=_signature_parts(expression[1:-1])
        values=[_expression_receiver_type(part,bindings,owner,fields,code,position) for part in parts]
        return "__Tuple<"+",".join(value or "__Unknown" for value in values)+">" if len(parts)>1 else values[0] if values else None
    if re.match(r"match\b",expression):
        return _finite_match_value(expression,bindings,owner,fields,code,position)
    if expression=="None" and _prelude_value_is_unshadowed(fields,code,"None"):
        return "__None"
    bounds=_generic_bounds(code,position)
    constructor=re.match(r"([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*::\s*(\w+)\s*\(",expression)
    direct = re.match(r"([A-Za-z_]\w*)\s*\(", expression)
    literal = re.match(r"([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*\{", expression)
    prelude = re.match(r"(Some|Ok)\b", expression)
    prelude_open = None
    if prelude:
        at = prelude.end()
        while at < len(expression) and expression[at].isspace(): at += 1
        if expression[at:at+2] == "::":
            at += 2
            while at < len(expression) and expression[at].isspace(): at += 1
            if at < len(expression) and expression[at] == "<":
                at = _end(expression, at, "<", ">") + 1
            else:
                at = len(expression)
        while at < len(expression) and expression[at].isspace(): at += 1
        if at < len(expression) and expression[at] == "(": prelude_open = at
    if expression.startswith("["):
        close = _end(expression, 0, "[", "]")
        value = _expression_receiver_type(expression[:close+1], bindings, owner, fields, code, position)
        if value is None: return None
        values = {value}
        cursor = close + 1
    elif prelude_open is not None:
        if not _prelude_value_is_unshadowed(fields, code, prelude.group(1)): return None
        close = _end(expression, prelude_open, "(", ")")
        arguments = _signature_parts(expression[prelude_open+1:close])
        value = (_expression_receiver_type(arguments[0], bindings, owner, fields, code, position)
                 if len(arguments) == 1 else None)
        if value is None: return None
        wrapper = "__Option<" if prelude.group(1) == "Some" else "__Result<"
        values = {wrapper + value + ">"}
        cursor = close + 1
    elif (constructor and
          _external_function_is(constructor.group(1)+"::"+constructor.group(2),
                                "@external:tokio::task::spawn_blocking", fields, code, position)):
        close = _end(expression, constructor.end()-1, "(", ")")
        arguments = _signature_parts(expression[constructor.end():close])
        value = (_inline_closure_value(arguments[0], [], bindings, owner, fields, code, position)
                 if len(arguments) == 1 else None)
        if value is None: return None
        # Tokio's JoinHandle<R> has Future::Output = Result<R, JoinError>.
        # Keep both the await wrapper and the join Result until consumed.
        values = {"__Future<__Result<" + value + ">>"}
        cursor = close + 1
    elif literal:
        value = owner if literal.group(1) == "Self" else literal.group(1)
        if value is None or not (value == "AuthorityTarget" or value.startswith(("Nominal_", "Foreign_"))):
            return None
        values = {value}
        cursor = _end(expression, literal.end()-1, "{", "}") + 1
    elif direct and getattr(fields, "foreign_types", {}).get(direct.group(1)) == "@external:tokio::time::timeout":
        close = _end(expression, direct.end()-1, "(", ")")
        arguments = _signature_parts(expression[direct.end():close])
        if len(arguments) != 2:
            return None
        future = _expression_receiver_type(arguments[1], bindings, owner, fields, code, position)
        if future is None or not future.startswith("__Future<") or not future.endswith(">"):
            return None
        # Tokio Timeout<F> yields Result<F::Output, Elapsed>. Both wrappers
        # remain explicit until the actual await and ? operators consume them.
        values = {"__Future<__Result<" + future[9:-1] + ">>"}
        cursor = close + 1
    elif direct and direct.group(1) in getattr(fields, "tuple_constructors", {}):
        token = direct.group(1)
        if (token in bindings or _local_route_is_unproved(token, fields, code, position)
                or re.search(r"\bfn\s+" + re.escape(token) + r"\b", code)):
            return None
        close = _end(expression, direct.end()-1, "(", ")")
        arguments = _signature_parts(expression[direct.end():close])
        if fields.tuple_constructors[token] != {len(arguments)}: return None
        values = {token}
        cursor = close + 1
    elif direct:
        name = direct.group(1)
        close = _end(expression, direct.end()-1, "(", ")")
        if name in bindings:
            callable_value = bindings[name]
            value = (callable_value[11:-1] if callable_value
                     and callable_value.startswith("__Callable<") and callable_value.endswith(">") else None)
        else:
            value = _finite_plain_function(name, fields, code, position)
        if value is None: return None
        values = {value}; cursor = close + 1
    elif constructor:
        constructor_owner=owner if constructor.group(1)=="Self" else constructor.group(1)
        cursor=_end(expression,constructor.end()-1,"(",")")+1
        if (constructor_owner in {"std::sync::Arc", "std::rc::Rc", "alloc::sync::Arc", "alloc::rc::Rc"}
                and constructor.group(2) == "clone"):
            arguments = _signature_parts(expression[constructor.end():cursor-1])
            values = {_expression_receiver_type(arguments[0], bindings, owner, fields, code, position)
                      if len(arguments) == 1 else None}
        elif (constructor.group(2) == "new" and
                getattr(fields, "foreign_types", {}).get(constructor_owner) == "@external:std::sync::Arc"):
            arguments = _signature_parts(expression[constructor.end():cursor-1])
            value = (_expression_receiver_type(arguments[0], bindings, owner, fields, code, position)
                     if len(arguments) == 1 else None)
            # Standard Arc owns exactly its one supplied value. The existing
            # nominal model represents the corresponding dereferenced owner.
            values = {value}
        else:
            values=_explicit_constructor_values(constructor_owner,constructor.group(2),fields)
            if (values == {None} and (constructor_owner, constructor.group(2)) not in fields.associated_returns
                    and constructor.group(2) == "default"
                    and constructor_owner in getattr(fields, "derived_defaults", set())
                    and not expression[constructor.end():cursor-1].strip()):
                values = {constructor_owner}
            if values=={None}:
                value=_finite_module_function(constructor_owner,constructor.group(2),fields,code,position)
                values={value}
    else:
        first=re.match(r"(?:self|[A-Za-z_]\w*)",expression)
        if first is None:return None
        values=_route_types(owner if first.group()=="self" else bindings.get(first.group()),bounds)
        cursor=first.end()
    while cursor<len(expression):
        while cursor<len(expression) and expression[cursor].isspace():cursor+=1
        if cursor==len(expression):break
        if expression[cursor]=="?":
            next_values=set()
            for value in values:
                if value and value.startswith(("__Option<","__Result<")) and value.endswith(">"):
                    next_values.add(value[value.index("<")+1:-1])
                else:next_values.add(None)
            values=next_values;cursor+=1;continue
        member=re.match(r"\.\s*([A-Za-z_]\w*|[0-9]+)",expression[cursor:])
        if member is None:return None
        name=member.group(1);cursor+=member.end()
        while cursor<len(expression) and expression[cursor].isspace():cursor+=1
        call=cursor<len(expression) and expression[cursor]=="("
        argument=None
        if call:
            end=_end(expression,cursor,"(",")")
            argument=expression[cursor+1:end]
            cursor=end+1
        next_values=set()
        for value in values:
            if value is None:next_values.add(None);continue
            if not call:
                if name=="await" and value.startswith("__Future<") and value.endswith(">"):
                    next_values.add(value[9:-1]);continue
                field_owner = value[13:-1] if value.startswith("__MutexGuard<") and value.endswith(">") else value
                candidates=_local_or_registered_field_choices(field_owner,name,fields,code)
                if candidates is not None:
                    for candidate in candidates:next_values.update(_route_types(candidate,bounds))
                else:next_values.add(None)
                continue
            if getattr(fields, "foreign_types", {}).get(value) == "@external:std::fs::DirBuilder":
                next_values.add(_std_directory_builder_return(value, name, fields, code, position))
                continue
            if getattr(fields, "foreign_types", {}).get(value) in {"@external:openssl::ssl::SslConnector", "@external:openssl::ssl::ConnectConfiguration"}:
                next_values.add(_finite_tls_configuration_return(value,name,argument,fields,code,position))
                continue
            if getattr(fields, "foreign_types", {}).get(value) == "@external:sqlx::SqlitePool" and name == "acquire":
                next_values.add(_finite_sqlx_acquire_return(value,name,argument,fields,code,position))
                continue
            standard = _standard_container_method(value, name, argument, bindings, owner, fields, code, position)
            if standard is not None:
                next_values.add(standard)
                continue
            if value.startswith(("__Sequence<", "__Iterator<", "__ZippedIterator<", "__FiniteArray<", "__Mutex<", "__MutexGuard<", "__TokioMutex<", "__HashMap<")):
                next_values.add(None)
                continue
            if value.startswith("__Option<") and value.endswith(">"):
                inner=value[9:-1]
                if name in {"as_ref","as_mut","clone"} and not argument.strip():next_values.add(value)
                elif name=="take" and not argument.strip() and _finite_container_method_unambiguous(name,fields,code):next_values.add(value)
                elif name in {"ok_or","ok_or_else"}:next_values.add("__Result<"+inner+">")
                elif name in {"unwrap","expect"}:next_values.add(inner)
                elif name=="transpose" and not argument.strip() and inner.startswith("__Result<") and inner.endswith(">"):
                    next_values.add("__Result<__Option<"+inner[9:-1]+">>")
                elif name in {"map","and_then"}:
                    mapped=_declared_callback_value(argument,inner,bindings,owner,fields,code,position)
                    if name=="map":next_values.add("__Option<"+mapped+">" if mapped is not None else None)
                    else:next_values.add(mapped if mapped and mapped.startswith("__Option<") and mapped.endswith(">") else None)
                else:next_values.add(None)
                continue
            if value.startswith("__Result<") and value.endswith(">"):
                inner=value[9:-1]
                if name in {"as_ref","as_mut","map_err"}:next_values.add(value)
                elif name in {"unwrap","expect"}:next_values.add(inner)
                else:next_values.add(None)
                continue
            if name == "clone" and value in getattr(fields, "derived_clones", ()):
                next_values.add(_finite_derived_clone_return(value,name,argument,fields,code,position))
                continue
            explicit=fields.method_returns.get((value,name)) if not argument.strip() else None
            if explicit is not None:
                for candidate in explicit:next_values.update(_route_types(_expand_method_value(candidate,value,name,fields),bounds))
                continue
            callbacks = getattr(fields, "callback_returns", {}).get((value,name))
            if callbacks is not None:
                if len(callbacks) == 1 and None not in callbacks:
                    supplied = next(iter(callbacks))
                    next_values.add(_inline_callback_tuple_result(argument, supplied, bindings, owner, fields, code))
                else:
                    next_values.add(None)
                continue
            signatures=fields.associated_returns.get((value,name))
            if not signatures:
                standard = (_std_open_options_return(value,name,fields,code,position)
                            or _finite_std_debug_tuple_return(value,name,fields,code,position)
                            or _finite_external_method_return(value,name,fields))
                if standard is not None:
                    next_values.add(standard)
                    continue
            if signatures:
                for candidate,container,async_fn in signatures:
                    candidate=_expand_method_value(candidate,value,name,fields)
                    if candidate is None:next_values.add(None);continue
                    if container is not None:candidate="__"+container+"<"+candidate+">"
                    if async_fn:candidate="__Future<"+candidate+">"
                    next_values.update(_route_types(candidate,bounds))
            else:next_values.add(None)
        values=next_values
    return next(iter(values)) if len(values)==1 and None not in values else None

def _extended_receiver_type(expression, bindings, owner, fields, code, position):
    return _expression_receiver_type(expression,bindings,owner,fields,code,position)


def nominal_authority_fields(model, target: str, definitions: tuple[str, ...]):
    try:
        index, variants, identities = model.target_view(target, definitions)
    except ValueError as error:
        raise UnresolvedTypedReceiver("unexpected " + str(error)) from error
    fields = _direct_nominal_fields(index)
    fields.concrete_target_declaration = (
        "AuthorityTarget" not in fields.declared_traits
        and any(re.search(r"\b(?:struct|enum)\s+AuthorityTarget\b", text)
                for text in index.values())
    )
    replacement = {model.tokens[identity]: "AuthorityTarget" for identity in identities}
    def rewritten(value):
        if value is None:
            return None
        for token, to in replacement.items():
            value = re.sub(r"\b" + re.escape(token) + r"\b", to, value)
        return value
    for (owner, name), values in _all_nominal_field_declarations(model).items():
        key = (replacement.get(owner, owner), name)
        fields.declared_fields.setdefault(key, set()).update(rewritten(value) for value in values)
    for (owner, name), values in _all_nominal_return_declarations(model).items():
        key = (replacement.get(owner, owner), name)
        fields.associated_returns.setdefault(key, set()).update(
            (rewritten(value), container, asynchronous) for value, container, asynchronous in values)
    fields.possible_method_owners.update(
        replacement.get(token, token)
        for token in _nominal_receiver_owners(model, {model.tokens[item] for item in identities})
    )
    fields.enum_payloads = {}
    for (enum_owner, variant), values in _all_nominal_enum_payloads(model).items():
        key = (replacement.get(enum_owner, enum_owner), variant)
        fields.enum_payloads.setdefault(key, set()).update(rewritten(value) for value in values)
    fields.callback_parameters={}
    for (callback_owner,method,slot),choices in _all_nominal_callback_parameters(model).items():
        key=(replacement.get(callback_owner,callback_owner),method,slot)
        fields.callback_parameters.setdefault(key,set()).update(
            tuple(rewritten(value) for value in values) if values is not None else None for values in choices)
    fields.enum_pointer_payloads={}
    for (enum_owner,variant),values in _all_enum_pointer_payloads(model).items():
        key=(replacement.get(enum_owner,enum_owner),variant)
        fields.enum_pointer_payloads.setdefault(key,set()).update(rewritten(value) for value in values)
    constructors, defaults = _all_finite_constructor_declarations(model)
    fields.tuple_constructors = {replacement.get(token, token): arities for token, arities in constructors.items()}
    fields.derived_defaults = {replacement.get(token, token) for token in defaults}
    fields.enum_named_fields = {}
    for (declared, variant, name), values in _all_enum_named_field_declarations(model).items():
        fields.enum_named_fields.setdefault((replacement.get(declared, declared), variant, name), set()).update(rewritten(value) for value in values)
    fields.derived_clones = {replacement.get(token, token) for token in _all_derived_clone_declarations(model)}
    fields.nominal_model = model
    fields.callback_returns = {}
    for (owner, name), supplied in _all_nominal_callback_declarations(model).items():
        key = (replacement.get(owner, owner), name)
        fields.callback_returns.setdefault(key, set()).update(rewritten(value) for value in supplied)
    fields.foreign_types = {token: identity for identity, token in model.tokens.items()
                            if identity.startswith("@external:")}
    for token, identity in fields.foreign_types.items():
        if identity in {"@external:std::fs::OpenOptions","@external:std::fs::DirBuilder","@external:form_urlencoded::Serializer","@external:url::form_urlencoded::Serializer"}:
            fields.associated_returns.setdefault((token,"new"),set()).add((token,None,False))
    for token,identity in list(fields.foreign_types.items()):
        if identity=="@external:std::fmt::Formatter":
            for member in ("DebugStruct","DebugTuple"):
                derived=model._external("@external:std::fmt",member)
                fields.foreign_types[model.tokens[derived]]=derived
    for token, identity in list(fields.foreign_types.items()):
        if identity == "@external:openssl::ssl::SslConnector":
            derived = model._external("@external:openssl::ssl", "ConnectConfiguration")
            fields.foreign_types[model.tokens[derived]] = derived
    for token, identity in list(fields.foreign_types.items()):
        if identity == "@external:sqlx::SqlitePool":
            derived = model._external("@external:sqlx::pool", "PoolConnection")
            fields.foreign_types[model.tokens[derived]] = derived
    fields.nominal_variants = variants
    fields.nominal_identities = identities
    fields.nominal_word_sets = {
        path: tuple(index.word_sets[path+"#nominal"+str(number)] for number in range(len(codes)))
        for path,codes in variants.items()
    }
    fields.possible_source_names = {"AuthorityTarget",*fields.aliases,*(owner for owner,_ in fields),*fields.possible_method_owners}
    fields.test_only_paths = getattr(model, "test_only_paths", frozenset())
    names = {target}
    names.update(model.original_name(owner) for owner in fields.possible_method_owners if owner != "AuthorityTarget")
    names.update(model.original_name(owner) for owner, _ in fields if owner != "AuthorityTarget")
    fields.unresolved_names = names
    fields.possible_source_names.update(names)
    target_tokens={model.tokens[item] for item in identities}
    target_tokens.update(_nominal_receiver_owners(model,target_tokens))
    fields.possible_factory_names=_factory_names_for(model,target_tokens)
    fields.possible_source_names.update(fields.possible_factory_names)
    return fields
def _return_signature(raw: str, owner: str):
    raw=re.split(r"\bwhere\b",raw,maxsplit=1)[0].strip()
    wrapped=None
    external_alias = re.match(r"__ExternalAnyhowResult\s*<", raw)
    if external_alias is not None:
        if not raw.endswith(">"):return None,None
        arguments = _signature_parts(raw[external_alias.end():-1])
        if len(arguments) not in {1,2}:return None,None
        raw = arguments[0];wrapped = "Result"
    for kind in (() if wrapped is not None else ("Result", "Option")):
        marker=re.match(rf"(?:[\w:]+::)?{kind}\s*<",raw)
        if marker and raw.endswith(">"):
            inner=raw[marker.end():-1]
            arguments=_signature_parts(inner)
            raw=arguments[0] if arguments else "";wrapped=kind
            break
    value=_simple_signature_type(raw)
    generic = re.fullmatch(r"([\w:]+)\s*<[\s\S]*>", raw)
    if generic and value == generic.group(1) and not value.startswith(("Nominal_", "Foreign_")):
        value = raw
    return (re.sub(r"\bSelf\b", owner, value) if value is not None else None, wrapped)

def _associated_routes(source_index: dict[str,str]):
    result={}
    impl=re.compile(r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{")
    for code in source_index.values():
        for declaration in impl.finditer(code):
            owner=declaration.group(1);end=_end(code,declaration.end()-1,"{","}")
            body=code[declaration.end():end]
            for fn in re.finditer(r"\bfn\s+(\w+)(?:\s*<[^{}]*>)?\s*\(",body):
                before=body[:fn.start()]
                if before.count("{")!=before.count("}"):continue
                closing=_end(body,fn.end()-1,"(",")")
                tail=body[closing+1:]
                signature=re.match(r"\s*->\s*([^{};]+)",tail)
                if signature is None:continue
                value,container=_return_signature(signature.group(1),owner)
                async_fn=bool(re.search(r"\basync\s*$",before))
                result.setdefault((owner,fn.group(1)),set()).add((value,container,async_fn))
    return result

def _constructor_result(expression: str, match, fields: AuthorityFields, enclosing_owner):
    owner,method=match.group(1),match.group(2)
    if owner == "Self": owner = enclosing_owner
    opening=match.end()-1
    closing=_end(expression,opening,"(",")")
    tail=expression[closing+1:].strip()
    values=set()
    for value,container,async_fn in fields.associated_returns.get((owner,method),()):
        suffix=tail
        if async_fn:
            if not suffix.startswith(".await"):continue
            suffix=suffix[len(".await"):].strip()
        if container is not None:
            if suffix.startswith(".map_err"):
                m=re.match(r"\.map_err\s*\(",suffix)
                if m is None:continue
                e=_end(suffix,m.end()-1,"(",")");suffix=suffix[e+1:].strip()
            if suffix!="?":continue
        elif suffix:continue
        values.add(value)
    return next(iter(values)) if len(values)==1 and None not in values else None

def _scope_at(code: str, position: int):
    stack=[]
    for i,c in enumerate(code[:position]):
        if c=="{":stack.append(i)
        elif c=="}":
            if stack:stack.pop()
    return tuple(stack)

def _direct_nominal_fields(index):
    target="AuthorityTarget"
    fields=AuthorityFields(frozenset())
    for path,code in index.items():
        if target not in index.word_sets[path]:continue
        for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\{",code):
            end=_end(code,declaration.end()-1,"{","}")
            for field_name, field_type in _declared_fields(code[declaration.end():end]):
                if _type(field_type,target)==target:fields[declaration.group(1),field_name]=target
    fields.declared_fields,fields.method_returns,fields.declared_traits,fields.possible_method_owners,fields.associated_returns=_declared_type_routes(index,target)
    for key,values in fields.declared_fields.items():
        if len(values)!=1 or None in values:fields.pop(key,None)
    return fields


def _let_assignments(scope: str):
    header = re.compile(r"\blet\s+(?:mut\s+)?(\w+)\b")
    for match in header.finditer(scope):
        cursor = match.end()
        while cursor < len(scope) and scope[cursor].isspace(): cursor += 1
        annotation = None
        if cursor < len(scope) and scope[cursor] == ":" and scope[cursor:cursor+2] != "::":
            begin = cursor + 1
            cursor = begin
            stack = []
            while cursor < len(scope):
                char = scope[cursor]
                if char == "=" and not stack: break
                if char == ";" and not stack: break
                if char in "(<[{": stack.append(char)
                elif char in ")>]}":
                    if char == ">" and cursor and scope[cursor-1] == "-":
                        cursor += 1
                        continue
                    if not stack or stack[-1] != {")":"(",">":"<","]":"[","}":"{"}[char]:
                        break
                    stack.pop()
                cursor += 1
            if stack: continue
            annotation = scope[begin:cursor].strip()
        if cursor >= len(scope) or scope[cursor] != "=": continue
        begin = cursor + 1
        stack = []
        for end in range(begin,len(scope)):
            char=scope[end]
            if char in "([{":stack.append(char)
            elif char in ")]}":
                if not stack:break
                expected={")":"(","]":"[","}":"{"}[char]
                if stack[-1]!=expected:break
                stack.pop()
            elif char==";" and not stack:
                yield match.start(),match.group(1),annotation,scope[begin:end].strip()
                break

def _control_pattern_assignments(code, function_start, position):
    """Bind a proved conditional pattern only after its successful RHS."""
    header = re.compile(r"(?:\b(if|while)\s+let\s+(.+?)\s*=\s*|(&&)\s*let\s+(.+?)\s*=\s*|\bfor\b\s*(.+?)\s*\bin\b\s*)", re.S)
    for match in header.finditer(code, function_start, position):
        conditional=bool(match.group(1) or match.group(3))
        pattern=(match.group(2) if match.group(1) else match.group(4) if match.group(3) else match.group(5)).strip()
        if any(char in pattern for char in "{};"):
            continue
        stack=[];opening=None;chain=None
        for offset in range(match.end(),len(code)):
            char=code[offset]
            if char=="{" and not stack:
                opening=offset
                break
            if char in "([":
                stack.append(char)
            elif char in ")]":
                if not stack or stack[-1]!={")":"(","]":"["}[char]:
                    break
                stack.pop()
            elif char==";" and not stack:
                break
            elif conditional and not stack and code.startswith("&&",offset) and chain is None:
                chain=offset
        if opening is None or _end(code,opening,"{","}")<position:
            continue
        # A let-chain's names are visible in the later conjunctions and body,
        # never in that pattern's own initializer or in the failed branch.
        in_body=opening<position
        in_later_condition=conditional and chain is not None and chain+2<=position<opening
        if not (in_body or in_later_condition):
            continue
        rhs_end=chain if conditional and chain is not None else opening
        expression=code[match.end():rhs_end].strip()
        mode="Pattern" if conditional else "IterablePattern"
        for name in _pattern_names(pattern):
            yield match.start()-function_start,name,pattern,expression,mode


def _variant_let_assignments(scope, position=None):
    """Bind a complete tuple/variant let pattern after its initializer and else."""
    limit = len(scope) if position is None else position
    header = re.compile(r"\blet\s+([\w:]+)\s*\(")
    for match in header.finditer(scope, 0, limit):
        if re.search(r"(?:\b(?:if|while)|&&)\s*$", scope[:match.start()]):
            continue
        opening = match.end() - 1
        closing = _end(scope, opening, "(", ")")
        if closing >= limit:
            continue
        assignment = re.match(r"\s*=\s*", scope[closing + 1:])
        if assignment is None:
            continue
        begin = closing + 1 + assignment.end()
        pattern = scope[match.start() + 3:closing + 1].strip()
        stack = []
        expression_end = None
        for end in range(begin, len(scope)):
            char = scope[end]
            if not stack and re.match(r"\belse\s*\{", scope[end:]):
                block = scope.find("{", end)
                block_end = _end(scope, block, "{", "}")
                if block_end < limit and re.match(r"\s*;", scope[block_end + 1:]):
                    expression_end = end
                break
            if char in "([{":
                stack.append(char)
            elif char in ")]}":
                if not stack or stack[-1] != {")":"(", "]":"[", "}":"{"}[char]:
                    break
                stack.pop()
            elif char == ";" and not stack:
                if end < limit:
                    expression_end = end
                break
        if expression_end is not None:
            expression = scope[begin:expression_end].strip()
            for name in _pattern_names(pattern):
                yield match.start(), name, pattern, expression, "Pattern"

def _derived_clone_routes(code: str):
    # Macro-use imports precede the language prelude. Unresolved macro origins
    # cannot certify the built-in Clone derive, including in child modules.
    if re.search(r"#\s*!?\s*\[\s*(?:macro_use|no_implicit_prelude)\b", code):
        return set()
    # An explicitly imported Clone or a glob is not proof of the prelude derive.
    uses=re.findall(r"\buse\s+([^;]+);",code)
    if any(re.search(r"\bClone\b|\*",item) for item in uses):
        return set()
    owners=set()
    for declaration in re.finditer(r"\b(?:struct|enum)\s+(\w+)",code):
        prefix=code[:declaration.start()]
        anchor=max(prefix.rfind(";"),prefix.rfind("}"),prefix.rfind("{"))
        attrs=prefix[anchor+1:]
        for derive in re.finditer(r"#\s*!?\s*\[\s*derive\s*\(([^)]*)\)\s*\]",attrs):
            if "Clone" in [part.strip() for part in derive.group(1).split(",")]:
                owners.add(declaration.group(1))
    return owners
def _closure_parameter_bindings(code, position, target, owner=None, fields=None):
    result={}
    # Bodies here are either a braced expression or an explicitly braced match.
    # Do not infer untyped callback parameters from variable names.
    for match in re.finditer(r"(?:\bmove\s*)?\|([^|]*)\|\s*(?:(?:->[^{};]+)?\{|match\s+[^{};]+\{)",code[:position]):
        opening=match.end()-1
        try:closing=_end(code,opening,"{","}")
        except UnresolvedTypedReceiver:continue
        if closing<position:continue
        parts=_signature_parts(match.group(1))
        supplied=(_associated_callback_parameters(code,opening,parts,owner,fields)
                  if fields is not None else None)
        for index,part in enumerate(parts):
            parameter=re.fullmatch(r"\s*(?:mut\s+)?([A-Za-z_]\w*)\s*(?::\s*(.+))?",part,re.S)
            if parameter:
                result[parameter.group(1)]=(opening,_type(parameter.group(2),target) if parameter.group(2) else supplied[index] if supplied else None)
            else:
                # Tuple and reference patterns still shadow outer parameters.
                pattern = re.split(r"(?<!:):(?!:)", part, maxsplit=1)[0]
                names = set(re.findall(r"(?<!:)\b[a-z_][A-Za-z_0-9]*\b(?!\s*::)", pattern))
                for name in names - {"ref","mut","self","crate","super","_"}:
                    result[name] = (opening, None)
    return result


def _all_nominal_field_declarations(model):
    """Read explicit fields once, retaining each complete module identity."""
    cached = getattr(model, "_all_declared_fields_v61", None)
    if cached is not None:
        return cached
    result = {}
    for path, variants in model._normal.items():
        if path in getattr(model, "test_only_paths", ()):
            continue
        for code in variants:
            for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\{", code):
                end = _end(code, declaration.end() - 1, "{", "}")
                for name, annotation in _declared_fields(code[declaration.end():end]):
                    result.setdefault((declaration.group(1), name), set()).add(_simple_signature_type(annotation))
            for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\(",code):
                end=_end(code,declaration.end()-1,"(",")")
                if not re.match(r"\s*;",code[end+1:]):continue
                for index,annotation in enumerate(_signature_parts(code[declaration.end():end])):
                    annotation=re.sub(r"^\s*pub(?:\s*\([^)]*\))?\s+","",annotation)
                    result.setdefault((declaration.group(1),str(index)),set()).add(_simple_signature_type(annotation))
    model._all_declared_fields_v61 = result
    return result

def _destructured_self_bindings(code, position, owner, fields):
    """Only a named field pattern on this impl's actual Self is supported."""
    result = {}
    if owner is None:
        return result
    start = _function_start(code, position)
    scope = code[start:position]
    for match in re.finditer(r"\blet\s+Self\s*\{([^{}]*)\}\s*=\s*(?:&\s*(?:mut\s+)?)?self\s*;", scope, re.S):
        at = _scope_at(scope, match.start())
        if _scope_at(scope, len(scope))[:len(at)] != at:
            continue
        for part in _signature_parts(match.group(1)):
            if part.strip() == "..":
                continue
            entry = re.fullmatch(r"\s*(?:ref\s+)?(?:mut\s+)?([A-Za-z_]\w*)(?:\s*:\s*(?:ref\s+)?(?:mut\s+)?([A-Za-z_]\w*))?\s*", part)
            if entry:
                values = fields.declared_fields.get((owner, entry.group(1)), {None})
                result[entry.group(2) or entry.group(1)] = (start + match.start(), next(iter(values)) if len(values) == 1 else None)
    return result

def _unproved_type_names_used(code, names):
    """Same-spelled value variants are not declarations of receiver types."""
    names = set(names)
    used = set()
    def add(annotation):
        used.update(names.intersection(re.findall(r"\b[A-Za-z_]\w*\b", annotation)))
    for use in re.finditer(r"\buse\s+([^;]+);", code):
        add(use.group(1))
    for declaration in re.finditer(r"\b(?:struct|enum|trait|type)\s+(\w+)", code):
        add(declaration.group(1))
    for declaration in re.finditer(r"\bimpl\b([^{}]+)\{", code):
        add(declaration.group(1))
    for fn in re.finditer(r"\bfn\s+\w+(?:\s*<[^{};]*>)?\s*\(", code):
        try:
            end = _end(code, fn.end()-1, "(", ")")
        except UnresolvedTypedReceiver:
            continue
        for _, annotation in _declared_fields(code[fn.end():end]):
            add(annotation)
    for annotation in re.finditer(r"\blet\s+(?:mut\s+)?\w+\s*:\s*([^=;]+)", code):
        add(annotation.group(1))
    for name in names:
        if re.search(r"\b"+re.escape(name)+r"\s*::\s*[A-Za-z_]\w*\s*\(", code):
            used.add(name)
    return used


def _callback_output_routes(source_index):
    """Recognize one explicit Result<T> / FnOnce -> Result<T> relationship."""
    result = {}
    impl = re.compile(r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{")
    for code in source_index.values():
        for declaration in impl.finditer(code):
            owner = declaration.group(1)
            end = _end(code, declaration.end()-1, "{", "}")
            body = code[declaration.end():end]
            for fn in re.finditer(r"\bfn\s+(\w+)(?:\s*<([^{}]*)>)?\s*\(", body):
                before = body[:fn.start()]
                if before.count("{") != before.count("}"):
                    continue
                close = _end(body, fn.end()-1, "(", ")")
                signature = re.match(r"\s*->\s*([^{};]+)", body[close+1:])
                key = (owner, fn.group(1))
                record = None
                generic = (fn.group(2) or "").strip()
                arguments = _signature_parts(body[fn.end():close])
                if (signature and re.fullmatch(r"[A-Za-z_]\w*", generic)
                        and len(arguments) == 2
                        and re.fullmatch(r"&\s*(?:mut\s+)?self", arguments[0])
                        and not re.search(r"\basync\s*$", before)):
                    callback = re.fullmatch(r"[A-Za-z_]\w*\s*:\s*impl\s+FnOnce\s*\(([^()]*)\)\s*->\s*(.+)", arguments[1], re.S)
                    output, container = _return_signature(signature.group(1), owner)
                    if (callback and output == generic and container == "Result"
                            and re.sub(r"\s+", "", callback.group(2)) == re.sub(r"\s+", "", signature.group(1))):
                        supplied = _simple_signature_type(callback.group(1))
                        if supplied and supplied.startswith(("Nominal_", "Foreign_", "AuthorityTarget")):
                            record = supplied
                result.setdefault(key, set()).add(record)
    return {key: values for key, values in result.items() if values != {None}}


def _all_nominal_callback_declarations(model):
    cached = getattr(model, "_all_callback_declarations", None)
    if cached is None:
        index = {path+"#nominal"+str(i): code
                 for path, variants in model._normal.items()
                 if path not in getattr(model, "test_only_paths", ())
                 for i, code in enumerate(variants)}
        cached = _callback_output_routes(index)
        model._all_callback_declarations = cached
    return cached


def _callback_ok_is_prelude(fields, code):
    """No explicit/local/imported or opaque glob value may impersonate Ok."""
    model = getattr(fields, "nominal_model", None)
    if model is None:
        return False
    contexts = [path for path, variants in fields.nominal_variants.items() if code in variants]
    if not contexts:
        return False
    cached = getattr(model, "_result_ok_paths", None)
    if cached is None:
        cached = {}
        model._result_ok_paths = cached
    def module_unshadowed(module, seen):
        if module in seen:
            return True
        info = model.modules.get(module)
        if info is None or module.startswith("@external:"):
            return False
        if any("Ok" in info.get(kind, {}) for kind in ("types", "aliases", "uses", "children")):
            return False
        path = info["path"]
        raw = model.sources.get(path, "")
        # These forms can create a value without a nominal type declaration.
        if re.search(r"\b(?:fn|const|static)\s+(?:r#)?Ok\b|\bmacro_rules\s*!|\binclude\s*!|#\s*\[\s*no_implicit_prelude", raw):
            return False
        for route in info.get("globs", ()):
            parents = model.resolve(module, route)
            if not parents or not all(module_unshadowed(parent, seen|{module}) for parent in parents):
                return False
        return True
    for path in contexts:
        if path not in cached:
            raw = model.sources[path]
            # Value parameters, local patterns and aliases also shadow the
            # prelude constructor; only call/destructuring spellings survive.
            local_ok = all(re.match(r"\s*\(", raw[hit.end():])
                           for hit in re.finditer(r"\bOk\b", raw))
            cached[path] = bool(local_ok and all(
                module_unshadowed(module, frozenset())
                for module, _, _ in model.file_contexts[path]))
        if not cached[path]:
            return False
    return True


def _inline_callback_tuple_result(argument, supplied, bindings, owner, fields, code):
    argument = argument.strip().removesuffix(",").rstrip()
    opening = re.match(r"(?:move\s+)?\|\s*([A-Za-z_]\w*)\s*\|\s*\{", argument)
    if opening is None:
        return None
    close = _end(argument, opening.end()-1, "{", "}")
    if argument[close+1:].strip():
        return None
    body = argument[opening.end():close]
    # Other success returns and nested control flow need their own proof.
    if re.search(r"\breturn\b", body) or not _callback_ok_is_prelude(fields, code):
        return None
    stack = []
    tail = 0
    for i, char in enumerate(body):
        if char in "([{":
            stack.append(char)
        elif char in ")]}":
            if not stack or stack[-1] != {")":"(", "]":"[", "}":"{"}[char]:
                return None
            stack.pop()
        elif char == ";" and not stack:
            tail = i+1
    value = body[tail:].strip()
    wrapper = re.match(r"Ok\s*\(", value)
    if wrapper is None:
        return None
    end = _end(value, wrapper.end()-1, "(", ")")
    if value[end+1:].strip():
        return None
    tuple_value = value[wrapper.end():end].strip()
    if not tuple_value.startswith("(") or _end(tuple_value, 0, "(", ")") != len(tuple_value)-1:
        return None
    elements = _signature_parts(tuple_value[1:-1])
    if len(elements) < 2:
        return None
    synthetic = "fn __callback_scope() {" + body + "}"
    end_position = len("fn __callback_scope() {") + tail
    initial = dict(bindings)
    initial[opening.group(1)] = supplied
    local = _bindings(synthetic, end_position, "AuthorityTarget", owner, fields, initial_bindings=initial)
    values = [_expression_receiver_type(part, local, owner, fields, synthetic, end_position) for part in elements]
    if any(value is None for value in values):
        return None
    return "__Result<__Tuple<" + ",".join(values) + ">>"



def _all_nominal_enum_payloads(model):
    """Index explicit tuple slots of concrete or lifetime-only enums."""
    cached = getattr(model, "_all_concrete_enum_payloads", None)
    if cached is not None:
        return cached
    result = {}
    lifetime_parameters = r"(?:\s*<\s*'[A-Za-z_]\w*(?:\s*,\s*'[A-Za-z_]\w*)*\s*,?\s*>)?"
    for path, variants in model._normal.items():
        if path in getattr(model, "test_only_paths", ()):
            continue
        for code in variants:
            for declaration in re.finditer(r"\benum\s+(\w+)" + lifetime_parameters + r"\s*\{", code):
                end = _end(code, declaration.end()-1, "{", "}")
                for part in _signature_parts(code[declaration.end():end]):
                    variant = re.match(r"\s*(\w+)\b", part)
                    if variant is None:
                        continue
                    complete = re.fullmatch(r"\s*(\w+)\s*\(([\s\S]*)\)\s*", part)
                    value = None
                    if complete:
                        arguments = _signature_parts(complete.group(2))
                        values = [_simple_signature_type(argument) for argument in arguments]
                        if len(values) == 1:
                            value = values[0]
                        elif values:
                            value = "__EnumSlots<" + ",".join(item or "__Unknown" for item in values) + ">"
                    result.setdefault((declaration.group(1), variant.group(1)), set()).add(value)
    model._all_concrete_enum_payloads = result
    return result


def _match_arm_ranges(code, opening, closing):
    """Read direct arm boundaries; unsupported arm shapes remain unproved."""
    cursor = opening + 1
    while cursor < closing:
        while cursor < closing and (code[cursor].isspace() or code[cursor] == ","):
            cursor += 1
        left = cursor
        stack = []
        arrow = None
        while cursor < closing:
            char = code[cursor]
            if not stack and code.startswith("=>", cursor):
                arrow = cursor
                break
            if char in "([{":
                stack.append(char)
            elif char in ")]}":
                if not stack or stack[-1] != {")":"(","]":"[","}":"{"}[char]:
                    return
                stack.pop()
            cursor += 1
        if arrow is None:
            return
        begin = arrow + 2
        while begin < closing and code[begin].isspace():
            begin += 1
        if begin < closing and code[begin] == "{":
            right = _end(code, begin, "{", "}")
        else:
            stack = []
            right = closing
            last_block_end = None
            for at in range(begin, closing):
                char = code[at]
                if not stack and char == ",":
                    right = at
                    break
                if not stack and code.startswith("=>", at):
                    # Rust allows a comma to be omitted after a block-like
                    # arm. Its complete top-level block still delimits scope.
                    if last_block_end is None:
                        return
                    right = last_block_end
                    break
                if char in "([{":
                    stack.append(char)
                elif char in ")]}":
                    if not stack or stack[-1] != {")":"(","]":"[","}":"{"}[char]:
                        return
                    stack.pop()
                    if char == "}" and not stack:
                        last_block_end = at
        yield left, arrow, begin, right
        cursor = right + 1


def _enum_match_assignments(code, function_start, position):
    """Bind each active arm from its one pre-pattern scrutinee."""
    for match in re.finditer(r"\bmatch\b\s*",code[function_start:position]):
        begin=function_start+match.end();opening=code.find("{",begin,position)
        if opening<0:continue
        closing=_end(code,opening,"{","}")
        if closing<position:continue
        expression=code[begin:opening].strip()
        for left,arrow,body,right in _match_arm_ranges(code,opening,closing):
            if not body<=position<=right:continue
            pattern=code[left:arrow].strip()
            supported=not re.match(r"(?:if|match|loop|while|for|unsafe|async)\b",code[body:right+1])
            binding_pattern=_finite_tuple_equality_pattern(pattern) or pattern
            for name in _pattern_names(binding_pattern):
                yield arrow-function_start,name,pattern,expression,"Pattern" if supported else "Unknown"


def _all_nominal_return_declarations(model):
    cached = getattr(model, "_all_declared_returns", None)
    if cached is not None:
        return cached
    index = {path + "#nominal" + str(number): code
             for path, variants in model._normal.items()
             if path not in getattr(model, "test_only_paths", ())
             for number, code in enumerate(variants)}
    result = _associated_routes(index)
    # UFCS calls on a trait use its explicit return contract.
    for code in index.values():
        for declaration in re.finditer(r"\btrait\s+(\w+)[^{};]*\{", code):
            owner = declaration.group(1)
            end = _end(code, declaration.end()-1, "{", "}")
            body = code[declaration.end():end]
            for fn in re.finditer(r"\bfn\s+(\w+)(?:\s*<[^{}]*>)?\s*\(", body):
                prefix = body[:fn.start()]
                if prefix.count("{") != prefix.count("}"):
                    continue
                close = _end(body, fn.end()-1, "(", ")")
                signature = re.match(r"\s*->\s*([^{};]+)", body[close+1:])
                if signature:
                    value, container = _return_signature(signature.group(1), owner)
                    asynchronous = bool(re.search(r"\basync\s*$", prefix))
                    result.setdefault((owner, fn.group(1)), set()).add((value, container, asynchronous))
    model._all_declared_returns = result
    return result

def _finite_receiver_expression(code, position):
    """Read one balanced field/call chain immediately before a dot method."""
    stack=[];start=position
    for index in range(position-1,-1,-1):
        char=code[index]
        if char in ")]}": stack.append(char)
        elif char in "([{":
            if not stack: break
            if stack[-1] != {"(":")","[":"]","{":"}"}[char]: break
            stack.pop()
        elif not stack and char in ";,=+*/%&|!<>":
            break
        start=index
    tail=code[start:position].strip()
    for root in re.finditer(r"\b[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*", tail):
        candidate=tail[root.start():]
        first=re.match(r"[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*",candidate)
        cursor=first.end()
        while cursor<len(candidate) and candidate[cursor].isspace():cursor+=1
        if cursor<len(candidate) and candidate[cursor]=="(":
            cursor=_end(candidate,cursor,"(",")")+1
        elif cursor<len(candidate) and candidate[cursor]=="{":
            cursor=_end(candidate,cursor,"{","}")+1
        while cursor<len(candidate):
            while cursor<len(candidate) and candidate[cursor].isspace():cursor+=1
            if cursor==len(candidate):return candidate
            if candidate[cursor]=="?":cursor+=1;continue
            member=re.match(r"\.\s*(?:[A-Za-z_]\w*|[0-9]+)",candidate[cursor:])
            if member is None:break
            cursor+=member.end()
            while cursor<len(candidate) and candidate[cursor].isspace():cursor+=1
            if cursor<len(candidate) and candidate[cursor]=="(":
                cursor=_end(candidate,cursor,"(",")")+1
        if cursor==len(candidate):return candidate
    return None

def _explicit_constructor_values(owner, method, fields):
    values=set()
    for value,container,asynchronous in fields.associated_returns.get((owner,method),()):
        value=_expand_method_value(value,owner,method,fields)
        if value is not None and container is not None:value="__"+container+"<"+value+">"
        if value is not None and asynchronous:value="__Future<"+value+">"
        values.add(value)
    return values or {None}

def _std_open_options_return(value, name, fields, code, position=None):
    # This identity is created only through explicit std imports/module paths.
    if getattr(fields,"foreign_types",{}).get(value)!="@external:std::fs::OpenOptions":
        return None
    if name in {"read","write","append","truncate","create","create_new"}:
        return value
    if name in {"custom_flags", "mode", "share_mode", "access_mode"}:
        expected = ({"@external:std::os::unix::fs::OpenOptionsExt"} if name == "mode"
                    else {"@external:std::os::windows::fs::OpenOptionsExt"} if name in {"share_mode","access_mode"}
                    else {"@external:std::os::unix::fs::OpenOptionsExt",
                          "@external:std::os::windows::fs::OpenOptionsExt"})
        model=getattr(fields,"nominal_model",None)
        modules=_flat_source_modules(fields,code)
        if not modules:
            context=_finite_source_context_at(fields,code,position)
            if context is None:
                return None
            modules,code,position=context
        if model is None or not modules:
            return None
        imports = _finite_visible_imports(code, position)
        if imports is None:
            return None
        # Grouped imports are expanded by the lexical module index.
        # Every module must name an exact standard trait; ambiguous imports
        # and local aliases do not establish that identity.
        module_import=all(bool(found:=model.resolve(module,"OpenOptionsExt"))
                          and found <= expected for module in modules)
        explicit_import=any(identity in expected and any(re.fullmatch(re.escape(token) + r"\s*", item.group(1).strip())
                                for item in imports)
                            for token,identity in fields.foreign_types.items())
        if not (module_import or explicit_import):
            return None
        if re.search(r"\bfn\s+"+re.escape(name)+r"\b",code):
            return None
        if not _finite_module_globs_safe(model,modules,code,name):
            return None
        for declared,method in fields.associated_returns:
            if method==name and re.search(r"\b"+re.escape(declared)+r"\b",code):
                return None
        # These exact locked Windows imports are constants, extern functions,
        # structs, or aliases; none supplies an extension method.
        non_traits = {
            "@external:anyhow::Result",
            "@external:sha2::Sha256",
            "@external:tokio_util::sync::CancellationToken",
            "@external:libc::O_CLOEXEC",
            "@external:libc::O_NOFOLLOW",
            "@external:libc::O_DIRECTORY",
            "@external:windows_sys::Win32::Foundation::HLOCAL",
            "@external:windows_sys::Win32::Foundation::LocalFree",
            "@external:windows_sys::Win32::Security::ACCESS_ALLOWED_ACE",
            "@external:windows_sys::Win32::Security::ACE_HEADER",
            "@external:windows_sys::Win32::Security::ACL",
            "@external:windows_sys::Win32::Security::ACL_SIZE_INFORMATION",
            "@external:windows_sys::Win32::Security::AclSizeInformation",
            "@external:windows_sys::Win32::Security::Authorization::EXPLICIT_ACCESS_W",
            "@external:windows_sys::Win32::Security::Authorization::GetSecurityInfo",
            "@external:windows_sys::Win32::Security::Authorization::SET_ACCESS",
            "@external:windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT",
            "@external:windows_sys::Win32::Security::Authorization::SetEntriesInAclW",
            "@external:windows_sys::Win32::Security::Authorization::SetSecurityInfo",
            "@external:windows_sys::Win32::Security::Authorization::TRUSTEE_IS_SID",
            "@external:windows_sys::Win32::Security::Authorization::TRUSTEE_W",
            "@external:windows_sys::Win32::Security::CONTAINER_INHERIT_ACE",
            "@external:windows_sys::Win32::Security::CheckTokenMembership",
            "@external:windows_sys::Win32::Security::DACL_SECURITY_INFORMATION",
            "@external:windows_sys::Win32::Security::EqualSid",
            "@external:windows_sys::Win32::Security::GENERIC_MAPPING",
            "@external:windows_sys::Win32::Security::GetAce",
            "@external:windows_sys::Win32::Security::GetAclInformation",
            "@external:windows_sys::Win32::Security::GetLengthSid",
            "@external:windows_sys::Win32::Security::INHERIT_ONLY_ACE",
            "@external:windows_sys::Win32::Security::IsValidSid",
            "@external:windows_sys::Win32::Security::MapGenericMask",
            "@external:windows_sys::Win32::Security::OBJECT_INHERIT_ACE",
            "@external:windows_sys::Win32::Storage::FileSystem::BY_HANDLE_FILE_INFORMATION",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_READ_ATTRIBUTES",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ",
            "@external:windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE",
            "@external:windows_sys::Win32::Storage::FileSystem::GetFileInformationByHandle",
            "@external:windows_sys::Win32::Storage::FileSystem::READ_CONTROL",
            "@external:windows_sys::Win32::Storage::FileSystem::SYNCHRONIZE",
            "@external:windows_sys::Win32::Storage::FileSystem::WRITE_DAC",
        }
        # Exact reviewed public trait method sets and all Self supertraits
        # contain none of these four filesystem extension methods.
        method_disjoint_traits={"@external:serde::Serialize","@external:serde::Deserialize",
                                "@external:sha2::Digest"}
        for imported in imports:
            body=imported.group(1)
            for route in re.finditer(r"\b(Foreign_[A-Za-z0-9_]+)((?:::[A-Za-z_]\w*)*)",body):
                identity=fields.foreign_types.get(route.group(1))
                if identity is None:
                    return None
                identity+=route.group(2)
                if (not identity.startswith("@external:std::") and identity not in non_traits
                        and identity not in method_disjoint_traits
                        and not _finite_open_import_is_disjoint(identity,name)):
                    return None
        return value
    return None


def _nominal_receiver_owners(model, targets):
    """Include holders through explicit nominal fields/returns before filtering."""
    reverse = getattr(model, "_receiver_owner_predecessors_with_enums", None)
    if reverse is None:
        reverse = {}
        for (owner, _), values in _all_nominal_field_declarations(model).items():
            for value in values:
                if value is None:
                    continue
                for token in re.findall(r"\b(?:Nominal|Foreign)_[A-Za-z_0-9]+\b", value):
                    reverse.setdefault(token, set()).add(owner)
        for (owner, _), values in _all_nominal_return_declarations(model).items():
            for value, _, _ in values:
                if value is None:
                    continue
                for token in re.findall(r"\b(?:Nominal|Foreign)_[A-Za-z_0-9]+\b", value):
                    reverse.setdefault(token, set()).add(owner)
        for (enum_owner, _), values in _all_nominal_enum_payloads(model).items():
            for value in values:
                if value is not None:
                    for token in re.findall(r"\b(?:Nominal|Foreign)_[A-Za-z_0-9]+\b", value):
                        reverse.setdefault(token, set()).add(enum_owner)
        model._receiver_owner_predecessors_with_enums = reverse
    seen = set(targets)
    pending = list(targets)
    while pending:
        for owner in reverse.get(pending.pop(), ()):
            if owner not in seen:
                seen.add(owner)
                pending.append(owner)
    return seen

def _tuple_let_assignments(scope):
    """Bind flat tuple patterns only after a complete initializer."""
    for match in re.finditer(r"\blet\s*\(", scope):
        if re.search(r"(?:\b(?:if|while)|&&)\s*$", scope[:match.start()]):
            continue
        opening = match.end() - 1
        try:
            closing = _end(scope, opening, "(", ")")
        except UnresolvedTypedReceiver:
            continue
        tail = re.match(r"\s*(?::\s*([^=;]+))?=\s*", scope[closing + 1:])
        if tail is None:
            continue
        annotation = tail.group(1)
        begin = closing + 1 + tail.end()
        stack = []
        end = None
        for offset in range(begin, len(scope)):
            char = scope[offset]
            if char in "([{":
                stack.append(char)
            elif char in ")]}":
                if not stack or stack[-1] != {")":"(", "]":"[", "}":"{"}[char]:
                    break
                stack.pop()
            elif char == ";" and not stack:
                end = offset
                break
        if end is None:
            continue
        parts = _signature_parts(scope[opening + 1:closing])
        simple = [re.fullmatch(r"\s*(?:ref\s+)?(?:mut\s+)?([A-Za-z_]\w*)\s*", part) for part in parts]
        expression = scope[begin:end].strip()
        if all(simple):
            for index, item in enumerate(simple):
                if item.group(1) != "_":
                    yield match.start(), item.group(1), annotation, expression, "Tuple:" + str(index) + ":" + str(len(parts))
        else:
            for name in sorted(set(re.findall(r"(?<!:)\b[a-z_][A-Za-z_0-9]*\b(?!\s*::)", scope[opening + 1:closing])) - {"ref","mut","self","crate","super","_"}):
                yield match.start(), name, None, expression, "Unknown"


def _angle_method_references(code, method):
    """Retain angle-qualified inherent calls, including a complete turbofish owner."""
    for match in re.finditer(r">\s*::\s*" + re.escape(method) + r"\b", code):
        closing = match.start()
        depth = 1
        opening = None
        for offset in range(closing - 1, -1, -1):
            char = code[offset]
            if char == ">":
                depth += 1
            elif char == "<":
                depth -= 1
                if depth == 0:
                    opening = offset
                    break
            elif char in ";{}" and depth == 1:
                break
        if opening is None:
            raise UnresolvedTypedReceiver("unresolved angle-qualified authority context")
        annotation = code[opening + 1:closing].strip()
        # In Type::<Args>::method the angle contents are arguments, not Self.
        # Preserve the complete owner so normal nominal resolution decides it.
        prefix = re.search(r"([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*::\s*$", code[:opening])
        if prefix is not None:
            annotation = prefix.group(1) + "<" + annotation + ">"
            opening = prefix.start(1)
        yield opening, annotation

def _pattern_names(pattern):
    return sorted(set(re.findall(r"(?<!:)\b[a-z_][A-Za-z_0-9]*\b(?!\s*::)", pattern))
                  - {"ref","mut","self","crate","super","_","if"})

def _proved_value(value):
    return value if value and (value == "AuthorityTarget" or value.startswith(
        ("Nominal_", "Foreign_", "__Option<", "__Result<", "__Tuple<", "__Future<", "__Sequence<", "__Iterator<", "__ZippedIterator<", "__FiniteArray<", "__Mutex<", "__MutexGuard<", "__TokioMutex<", "__HashMap<"))) else None

def _bind_finite_pattern(pattern, value, owner, fields, depth=0, *, shadowed=frozenset()):
    """Project a complete scrutinee identity; unsupported binders stay unknown."""
    pattern=pattern.strip()
    guarded=_finite_tuple_equality_pattern(pattern)
    if guarded is not None:pattern=guarded
    unknown={name:None for name in _pattern_names(pattern)}
    if depth > 12 or " if " in pattern or "|" in pattern or "@" in pattern:
        return unknown
    simple=re.fullmatch(r"(?:ref\s+)?(?:mut\s+)?([A-Za-z_]\w*)",pattern)
    if simple:
        name=simple.group(1)
        if name=="_":return {}
        return {name:_proved_value(value)} if name[0].islower() or name.startswith("_") else unknown
    if pattern.startswith("(") and _end(pattern,0,"(",")")==len(pattern)-1:
        parts=_signature_parts(pattern[1:-1])
        values=(_signature_parts(value[8:-1])
                if value and value.startswith("__Tuple<") and value.endswith(">") else [])
        result={}
        for index,part in enumerate(parts):
            result.update(_bind_finite_pattern(part, values[index] if len(values)==len(parts) else None,
                                              owner, fields, depth+1, shadowed=shadowed))
        return result
    wrapped=re.fullmatch(r"(Some|Ok)\s*\(([\s\S]*)\)",pattern)
    if wrapped:
        prefix="__Option<" if wrapped.group(1)=="Some" else "__Result<"
        inner=value[len(prefix):-1] if value and value.startswith(prefix) and value.endswith(">") else None
        return _bind_finite_pattern(wrapped.group(2),inner,owner,fields,depth+1,shadowed=shadowed)
    variant=re.fullmatch(r"([\w:]+)::(\w+)\s*\(([\s\S]*)\)",pattern)
    if variant:
        declared=owner if variant.group(1)=="Self" else variant.group(1)
        choices=(getattr(fields,"enum_payloads",{}).get((declared,variant.group(2)),set())
                 if value==declared else set())
        payload=next(iter(choices)) if len(choices)==1 and None not in choices else None
        components=_signature_parts(variant.group(3))
        if payload and payload.startswith("__EnumSlots<") and payload.endswith(">"):
            slots=_signature_parts(payload[12:-1])
        else:
            slots=[payload]
        result={}
        for index,component in enumerate(components):
            projected=_bind_finite_pattern(component, slots[index] if len(slots)==len(components) else None,
                                           owner, fields, depth+1, shadowed=shadowed)
            if component.lstrip().startswith("("):
                # A nested positional payload may introduce fresh binders,
                # but may not reuse a pre-pattern lexical proof.
                for local in projected.keys() & shadowed:
                    projected[local]=None
            result.update(projected)
        return result
    structure=re.fullmatch(r"([\w:]+)\s*\{([^{}]*)\}",pattern,re.S)
    if structure:
        declared=owner if structure.group(1)=="Self" else structure.group(1)
        enum_route = declared.rsplit("::", 1) if "::" in declared else None
        result={}
        for part in _signature_parts(structure.group(2)):
            if part=="..":continue
            entry=re.fullmatch(r"(?:ref\s+)?(?:mut\s+)?(\w+)(?:\s*:\s*((?:ref\s+)?(?:mut\s+)?\w+))?",part)
            if entry is None:return unknown
            if value == declared:
                choices = fields.declared_fields.get((declared, entry.group(1)), set())
            elif enum_route is not None and value == enum_route[0]:
                choices = getattr(fields, "enum_named_fields", {}).get((enum_route[0], enum_route[1], entry.group(1)), set())
            else:
                choices = set()
            component=next(iter(choices)) if len(choices)==1 and None not in choices else None
            result.update(_bind_finite_pattern(entry.group(2) or entry.group(1),component,owner,fields,depth+1,shadowed=shadowed))
        return result
    return unknown

def _struct_let_assignments(scope, position=None):
    limit = len(scope) if position is None else position
    for match in re.finditer(r"\blet\s+([\w:]+\s*\{[^{}]*\})\s*=\s*",scope[:limit],re.S):
        if re.search(r"(?:\b(?:if|while)|&&)\s*$",scope[:match.start()]):continue
        stack=[];end=None
        for at in range(match.end(),len(scope)):
            char=scope[at]
            if not stack and re.match(r"else\s*\{",scope[at:]):
                opening=scope.find("{",at);closing=_end(scope,opening,"{","}")
                if closing>=limit or not re.match(r"\s*;",scope[closing+1:]):break
                end=at
                break
            if char in "([{":stack.append(char)
            elif char in ")]}":
                if not stack or stack[-1]!={")":"(","]":"[","}":"{"}[char]:break
                stack.pop()
            elif char==";" and not stack:
                if at<limit:end=at
                break
        if end is not None:
            for name in _pattern_names(match.group(1)):
                yield match.start(),name,match.group(1),scope[match.end():end].strip(),"Pattern"

def _all_nominal_callback_parameters(model):
    cached=getattr(model,"_all_callback_parameters_v68",None)
    if cached is not None:return cached
    result={}
    impl=re.compile(r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{")
    for path,variants in model._normal.items():
        if path in getattr(model,"test_only_paths",()):continue
        for code in variants:
            for declaration in impl.finditer(code):
                owner=declaration.group(1)
                end=_end(code,declaration.end()-1,"{","}")
                body=code[declaration.end():end]
                for fn in re.finditer(r"\bfn\s+(\w+)(?:\s*<[^{}]*>)?\s*\(",body):
                    before=body[:fn.start()]
                    if before.count("{")!=before.count("}"):continue
                    close=_end(body,fn.end()-1,"(",")")
                    arguments=_signature_parts(body[fn.end():close])
                    for index,argument in enumerate(arguments):
                        record=None
                        callback=re.search(r":\s*impl\s+(?:FnOnce|Fn)\s*\(",argument)
                        if callback is not None:
                            closing=_end(argument,callback.end()-1,"(",")")
                            values=tuple(re.sub(r"\bSelf\b", owner, value) if value is not None else None
                                         for value in (_simple_signature_type(part) for part in _signature_parts(argument[callback.end():closing])))
                            if values and any(_fully_proved_type(value) for value in values):
                                # A generic sibling slot cannot erase the
                                # separately declared Self/nominal argument.
                                record=tuple(value if _fully_proved_type(value) else None
                                             for value in values)
                        result.setdefault((owner,fn.group(1),index),set()).add(record)
    result={key:values for key,values in result.items() if values!={None}}
    model._all_callback_parameters_v68=result
    return result

def _associated_callback_parameters(code, opening, names, owner, fields):
    """Bind a closure parameter to the exact declared call argument slot."""
    if getattr(fields,"_callback_parameter_depth",0)>=16:return None
    fields._callback_parameter_depth=getattr(fields,"_callback_parameter_depth",0)+1
    try:
        answers=[]
        calls=[]
        for call in re.finditer(r"\b([\w:]+)::(\w+)\s*\(",code[:opening]):
            declared=owner if call.group(1)=="Self" else call.group(1)
            calls.append((call.start(),call.end(),declared,call.group(2),0))
        for call in re.finditer(r"\.\s*(\w+)\s*\(",code[:opening]):
            end=_end(code,call.end()-1,"(",")")
            if end<opening:continue
            expression=_finite_receiver_expression(code,call.start())
            if expression is None:continue
            local=_bindings(code,call.start(),"AuthorityTarget",owner,fields)
            declared=_expression_receiver_type(expression,local,owner,fields,code,call.start())
            if declared is not None:
                calls.append((call.start(),call.end(),declared,call.group(1),1))
        for start,call_end,declared,method,offset in calls:
            end=_end(code,call_end-1,"(",")")
            if end<opening:continue
            arguments=_call_argument_parts(code[call_end:end])
            if arguments is None:continue
            cursor=call_end
            for index,argument in enumerate(arguments):
                begin=code.find(argument,cursor,end)
                if begin<0:break
                finish=begin+len(argument);cursor=finish
                if not begin<=opening<finish:continue
                closure=re.match(r"(?:move\b\s*)?\|([^|]*)\|\s*\{",argument)
                if closure is None or begin+closure.end()-1!=opening:continue
                values=getattr(fields,"callback_parameters",{}).get((declared,method,index+offset),set())
                if len(values)==1 and None not in values:
                    types=next(iter(values))
                    if len(types)==len(names):answers.append(types)
        return answers[0] if len(answers)==1 else None
    finally:
        fields._callback_parameter_depth-=1

def _fully_proved_type(value):
    if value is None:return False
    if value=="AuthorityTarget" or value.startswith(("Nominal_","Foreign_")):return True
    for wrapper in ("__Option<","__Result<","__Future<","__Sequence<","__Iterator<","__Mutex<","__MutexGuard<","__TokioMutex<","__HashMap<"):
        if value.startswith(wrapper) and value.endswith(">"):
            return _fully_proved_type(value[len(wrapper):-1])
    if value.startswith("__Tuple<") and value.endswith(">"):
        return all(_fully_proved_type(part) for part in _signature_parts(value[8:-1]))
    return False

def _flat_source_modules(fields, code):
    original = getattr(fields, "_synthetic_origins", {}).get(id(code))
    if original is not None:
        code = original
    model = getattr(fields, "nominal_model", None)
    if model is None:
        return ()
    index = getattr(fields, "_flat_code_locations_v85", None)
    if index is None:
        index = {}
        for path, variants in fields.nominal_variants.items():
            for number, variant in enumerate(variants):
                index.setdefault(id(variant), []).append((path, number))
        fields._flat_code_locations_v85 = index
    declarations = getattr(model, "_flat_variant_modules_v85", None)
    if declarations is None:
        declarations = {}
        model._flat_variant_modules_v85 = declarations
    result = set()
    for path, number in index.get(id(code), ()):
        if path not in declarations:
            contexts = model.file_contexts.get(path, ())
            size = len(model.sources[path])
            # This finite contract still excludes inline module scopes.
            # Several whole-file registrations are kept separate by their
            # exact normalized variant, never merged by a basename.
            if not contexts or any(start != 0 or end != size for _, start, end in contexts):
                declarations[path] = ()
            else:
                normalized = {
                    module: model._normal_range(path, module, start, end, contexts)
                    for module, start, end in contexts
                }
                declarations[path] = tuple(
                    tuple(sorted(module for module, value in normalized.items() if value == variant))
                    for variant in model._normal[path]
                )
        choices = declarations[path]
        if number >= len(choices) or not choices[number]:
            return ()
        result.update(choices[number])
    return tuple(sorted(result))

def _module_item_text(model, module):
    info=model.modules.get(module)
    if info is None or info["path"] not in model.sources:return None
    path=info["path"]
    contexts=[(start,end) for item,start,end in model.file_contexts[path] if item==module]
    if len(contexts)!=1:return None
    start,end=contexts[0]
    return model.sources[path][start:end]

def _scoped_alias_value(model, module, name, seen=frozenset()):
    key=(module,name)
    if key in seen or len(seen)>=12:return None
    seen=seen|{key}
    info=model.modules.get(module)
    if info is None:return None
    values=model.resolve(module,name)
    tokens={model.tokens[item] for item in values if item in model.tokens}
    if len(tokens)==1 and len(values)==1:return next(iter(tokens))
    if len(values)>1:return None
    code=_module_item_text(model,module)
    if code is None:return None
    candidates=[]
    for declaration in re.finditer(r"\btype\s+"+re.escape(name)+r"\s*=\s*([^;]+);",code):
        prefix=code[:declaration.start()]
        if prefix.count("{")!=prefix.count("}"):continue
        normalized=model._normal_piece(module,declaration.group(1))
        value=_simple_signature_type(normalized)
        candidates.append(_expand_scoped_value(model,module,value,seen))
    if candidates:return candidates[0] if len(candidates)==1 else None
    routes=list(info.get("uses",{}).get(name,()))
    for glob in info.get("globs",()):
        for parent in model.resolve(module,glob):
            if parent in model.modules:
                value=_scoped_alias_value(model,parent,name,seen)
                if value is not None:candidates.append(value)
    for route in routes:
        if "::" in route:
            parent,leaf=route.rsplit("::",1)
            for resolved in model.resolve(module,parent):
                value=_scoped_alias_value(model,resolved,leaf,seen)
                if value is not None:candidates.append(value)
        else:
            value=_scoped_alias_value(model,module,route,seen)
            if value is not None:candidates.append(value)
    return candidates[0] if len(candidates)==1 else None

def _expand_scoped_value(model, module, value, seen=frozenset()):
    if value is None:return None
    if value in {"Self", "AuthorityTarget"} or value.startswith(("Nominal_","Foreign_")):return value
    for wrapper in ("__Option<","__Result<","__Future<"):
        if value.startswith(wrapper) and value.endswith(">"):
            inner=_expand_scoped_value(model,module,value[len(wrapper):-1],seen)
            return wrapper+inner+">" if inner is not None else None
    if value.startswith("__Tuple<") and value.endswith(">"):
        parts=[_expand_scoped_value(model,module,part,seen)
               for part in _signature_parts(value[8:-1])]
        return "__Tuple<"+",".join(part or "__Unknown" for part in parts)+">"
    generic = re.fullmatch(r"([\w:]+)\s*<([\s\S]*)>", value)
    if generic is not None:
        return _scoped_generic_alias_value(model, module, generic.group(1), _signature_parts(generic.group(2)), seen)
    if re.fullmatch(r"[A-Za-z_]\w*",value):
        return _scoped_alias_value(model,module,value,seen)
    return None

def _replace_target_tokens(value,fields):
    if value is None:return None
    model=fields.nominal_model
    for identity in fields.nominal_identities:
        value=re.sub(r"\b"+re.escape(model.tokens[identity])+r"\b","AuthorityTarget",value)
    return value

def _all_method_definition_modules(model):
    cached=getattr(model,"_method_definition_modules_v55",None)
    if cached is not None:return cached
    result={}
    impl=re.compile(r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{")
    for path,variants in model._normal.items():
        contexts=model.file_contexts[path]
        if path in getattr(model,"test_only_paths",()) or len(contexts)!=1:continue
        module,start,end=contexts[0]
        if start!=0 or end!=len(model.sources[path]):continue
        for code in variants:
            for declaration in impl.finditer(code):
                finish=_end(code,declaration.end()-1,"{","}")
                body=code[declaration.end():finish]
                for fn in re.finditer(r"\bfn\s+(\w+)(?:\s*<[^{}]*>)?\s*\(",body):
                    before=body[:fn.start()]
                    if before.count("{")==before.count("}"):
                        result.setdefault((declaration.group(1),fn.group(1)),set()).add(module)
    model._method_definition_modules_v55=result
    return result

def _expand_method_value(value, owner, method, fields):
    if value is None or _fully_proved_type(value):return value
    model=getattr(fields,"nominal_model",None)
    if model is None:return value
    owners=([model.tokens[item] for item in fields.nominal_identities]
            if owner=="AuthorityTarget" else [owner])
    modules=set()
    index=_all_method_definition_modules(model)
    for item in owners:modules.update(index.get((item,method),()))
    if not modules:return value
    expanded={_replace_target_tokens(_expand_scoped_value(model,module,value),fields) for module in modules}
    return next(iter(expanded)) if len(expanded)==1 else None


def _all_finite_free_returns(model):
    cached=getattr(model,"_finite_free_returns_v65",None)
    if cached is not None:return cached
    result={};borrowed=set();counts={}
    for contexts in model.file_contexts.values():
        for module,start,end in contexts:
            counts[module]=counts.get(module,0)+1
    for path,contexts in model.file_contexts.items():
        if path in getattr(model,"test_only_paths",()):continue
        source=model.sources[path]
        for module,start,end in contexts:
            # Reused sources have distinct nominal declarations. Alternative
            # files for the same module still have no single proved return.
            if start!=0 or end!=len(source) or counts.get(module)!=1:continue
            previous=getattr(model,"_resolution_overrides",{})
            previous_scope=getattr(model,"_resolution_scope",None)
            overrides=dict(previous)
            context=getattr(model,"_module_context_infos",{}).get((path,module,start,end))
            if context is not None:overrides[module]=context
            model._resolution_overrides=overrides
            model._resolution_scope=(path,module,start,end)
            try:
                for fn in re.finditer(r"\bfn\s+(\w+)(?:\s*<[^{}]*>)?\s*\(",source):
                    before=source[:fn.start()]
                    if before.count("{")!=before.count("}"):continue
                    close=_end(source,fn.end()-1,"(",")")
                    signature=re.match(r"\s*->\s*([^{};]+)",source[close+1:])
                    value=None
                    if signature:
                        raw=re.split(r"\bwhere\b",signature.group(1),maxsplit=1)[0]
                        if raw.lstrip().startswith("&"):borrowed.add((module,fn.group(1)))
                        normalized=model._normal_piece(module,raw)
                        value=_simple_signature_type(normalized)
                        if value is None:
                            alias=re.fullmatch(r"\s*([\w:]+)\s*<([\s\S]*)>\s*",normalized)
                            if alias is not None:
                                value=_scoped_generic_alias_value(model,module,alias.group(1),
                                                                  _signature_parts(alias.group(2)))
                        value=_expand_scoped_value(model,module,value)
                        if value is not None and re.search(r"\basync\s*$",before):
                            value="__Future<"+value+">"
                    result.setdefault((module,fn.group(1)),set()).add(value)
            finally:
                model._resolution_overrides=previous
                model._resolution_scope=previous_scope
    model._finite_free_borrowed_v65=borrowed
    model._finite_free_returns_v65=result
    return result

def _finite_module_function(route, method, fields, code, position):
    """Follow a qualified module route to its one explicit free-fn signature."""
    if route.startswith(("Nominal_","Foreign_")) or route in {"AuthorityTarget","Self"}:return None
    model=getattr(fields,"nominal_model",None)
    if model is None:return None
    if _local_route_is_unproved(route,fields,code,position):return None
    modules=set()
    for context in _flat_source_modules(fields,code):
        modules.update(item for item in model.resolve(context,route)
                       if item in model.modules and not item.startswith("@external:"))
    if len(modules)!=1:return None
    choices=_all_finite_free_returns(model).get((next(iter(modules)),method),set())
    if len(choices)!=1 or None in choices:return None
    value=_replace_target_tokens(next(iter(choices)),fields)
    return value if _fully_proved_type(value) else None

def _factory_names_for(model, tokens):
    index=getattr(model,"_finite_factory_names_v55",None)
    if index is None:
        index={}
        for (_,name),values in _all_finite_free_returns(model).items():
            for value in values:
                for token in re.findall(r"\bNominal_[0-9a-f]+\b",value or ""):
                    index.setdefault(token,set()).add(name)
        model._finite_factory_names_v55=index
    result=set()
    for token in tokens:result.update(index.get(token,()))
    return result

def _finite_external_method_return(value, name, fields):
    identity=getattr(fields,"foreign_types",{}).get(value)
    if identity=="@external:std::fmt::Formatter" and name=="debug_struct":
        values=[token for token,item in fields.foreign_types.items()
                if item=="@external:std::fmt::DebugStruct"]
        return values[0] if len(values)==1 else None
    if identity=="@external:std::fmt::DebugStruct" and name=="field":
        return value
    return None

def _standard_pointer_annotation(annotation):
    annotation=annotation.strip()
    reference=re.match(r"^&\s*(?:'\w+\s*)?(?:mut\s+)?",annotation)
    if reference:return _simple_signature_type(annotation)
    boxed=re.fullmatch(r"(?:Box|std::boxed::Box|alloc::boxed::Box)\s*<([\s\S]*)>",annotation)
    return _simple_signature_type(boxed.group(1)) if boxed else None

def _all_enum_pointer_payloads(model):
    cached=getattr(model,"_enum_pointer_payloads_v56",None)
    if cached is not None:return cached
    result={}
    for path,variants in model._normal.items():
        if path in getattr(model,"test_only_paths",()):continue
        for code in variants:
            for enum in re.finditer(r"\benum\s+(\w+)\s*\{",code):
                end=_end(code,enum.end()-1,"{","}")
                for part in _signature_parts(code[enum.end():end]):
                    variant=re.fullmatch(r"(\w+)\s*\(([\s\S]*)\)",part)
                    if variant is None:continue
                    args=_signature_parts(variant.group(2))
                    value=_standard_pointer_annotation(args[0]) if len(args)==1 else None
                    result.setdefault((enum.group(1),variant.group(1)),set()).add(value)
    model._enum_pointer_payloads_v56=result
    return result

def _known_standard_dereference(expression,bindings,owner,fields,code,position):
    operand=expression[1:].strip()
    if operand.startswith("&"):
        return _expression_receiver_type(operand,bindings,owner,fields,code,position)
    if re.fullmatch(r"[A-Za-z_]\w*",operand) is None:return None
    value=_expression_receiver_type(operand,bindings,owner,fields,code,position)
    if value is None:return None
    start=_function_start(code,position);scope=code[start:position];events=[]
    opening=scope.find("(")
    if opening>=0:
        closing=_end(scope,opening,"(",")")
        for name,annotation in _declared_fields(scope[opening+1:closing]):
            if name==operand:events.append((start,_standard_pointer_annotation(annotation)))
    call_scope=_scope_at(scope,len(scope))
    for at,name,annotation,initializer in _let_assignments(scope):
        if name!=operand or call_scope[:len(_scope_at(scope,at))]!=_scope_at(scope,at):continue
        proved=_standard_pointer_annotation(annotation) if annotation else None
        if proved is None and initializer.lstrip().startswith("&"):
            proved=_expression_receiver_type(initializer,bindings,owner,fields,code,start+at)
        events.append((start+at,proved))
    other=list(_tuple_let_assignments(scope))
    other.extend(_struct_let_assignments(scope))
    other.extend(_variant_let_assignments(code[start:],len(scope)))
    other.extend(_control_pattern_assignments(code,start,position))
    other.extend(_enum_match_assignments(code,start,position))
    for at,name,annotation,initializer,kind in other:
        if name!=operand or call_scope[:len(_scope_at(scope,at))]!=_scope_at(scope,at):continue
        proved=None
        if kind=="Pattern" and annotation:
            pattern=re.fullmatch(r"([\w:]+)::(\w+)\s*\(\s*(?:ref\s+)?(?:mut\s+)?"+re.escape(operand)+r"\s*\)",annotation)
            if pattern:
                declared=owner if pattern.group(1)=="Self" else pattern.group(1)
                choices=getattr(fields,"enum_pointer_payloads",{}).get((declared,pattern.group(2)),set())
                if len(choices)==1 and None not in choices:proved=next(iter(choices))
        events.append((start+at,proved))
    for name,(at,_) in _closure_parameter_bindings(code,position,"AuthorityTarget").items():
        if name==operand:events.append((at,None))
    if not events:return None
    latest=max(at for at,_ in events)
    choices={candidate for at,candidate in events if at==latest}
    return value if choices=={value} and _fully_proved_type(value) else None

def _prelude_value_is_unshadowed(fields, code, name):
    model=getattr(fields,"nominal_model",None)
    if model is None:return False
    original=getattr(fields,"_synthetic_origins",{}).get(id(code),code)
    modules=_flat_source_modules(fields,original)
    if not modules:return False
    def inspect(module,seen):
        if module in seen or len(seen)>12:return False
        info=model.modules.get(module)
        if info is None or module.startswith("@external:"):return False
        if any(name in info.get(kind,{}) for kind in ("types","aliases","uses","children")):return False
        if info["path"] in model.unproved_derive_paths(): return False
        raw=model.sources.get(info["path"],"")
        if re.search(r"\b(?:fn|const|static)\s+"+re.escape(name)+r"\b|\bmacro_rules\s*!|\binclude\s*!|#\s*!?\s*\[\s*(?:no_implicit_prelude|macro_use)",raw):
            return False
        if name in {"Some","Ok","Err"}:
            for hit in re.finditer(r"\b"+re.escape(name)+r"\b",raw):
                if re.match(r"\s*(?:\(|::<)",raw[hit.end():]) is not None:continue
                # A direct .map(Some) argument is a use of a value, not a
                # declaration/import/pattern binding that shadows the prelude.
                if (name=="Some" and re.search(r"\.\s*map\s*\(\s*$",raw[:hit.start()])
                        and re.match(r"\s*\)",raw[hit.end():])):continue
                return False
        elif re.search(r"\blet\s+(?:mut\s+)?None\b|\bNone\s*:(?!:)",raw):
            return False
        for route in info.get("globs",()):
            parents=model.resolve(module,route)
            if not parents or not all(inspect(parent,seen|{module})for parent in parents):return False
        return True
    return all(inspect(module,frozenset())for module in modules)

def _block_tail_value(body, bindings, owner, fields, code, position):
    """Read one block tail; only explicit prelude Err early returns are allowed."""
    for hit in re.finditer(r"\breturn\b",body):
        tail=body[hit.end():].lstrip()
        if not re.match(r"Err\s*\(",tail) or not _prelude_value_is_unshadowed(fields,code,"Err"):
            return None
        close=_end(tail,tail.find("("),"(",")")
        if not re.match(r"\s*;",tail[close+1:]):return None
    stack=[];tail=0;diverges=False
    for at,char in enumerate(body):
        if not stack and re.match(r"return\b",body[at:]):diverges=True
        if char in "([{":stack.append(char)
        elif char in ")]}":
            if not stack or stack[-1]!={")":"(","]":"[","}":"{"}[char]:return None
            stack.pop()
        elif char==";" and not stack:tail=at+1
    value=body[tail:].strip()
    if not value:return "__Never" if diverges else None
    prefix="fn __finite_block() {"
    synthetic=prefix+body+"}"
    origins=getattr(fields,"_synthetic_origins",None)
    if origins is None:origins={};fields._synthetic_origins=origins
    origin=origins.get(id(code),code)
    origins[id(synthetic)]=origin
    contexts=getattr(fields,"_synthetic_resolution_contexts",None)
    if contexts is None:contexts={};fields._synthetic_resolution_contexts=contexts
    contexts[id(synthetic)]=tuple(contexts.get(id(code),()))+((code,position),)
    try:
        at=len(prefix)+tail
        local=_bindings(synthetic,at,"AuthorityTarget",owner,fields,initial_bindings=bindings)
        return _expression_receiver_type(value,local,owner,fields,synthetic,at)
    finally:
        contexts.pop(id(synthetic),None)
        origins.pop(id(synthetic),None)

def _inline_closure_value(argument, supplied, bindings, owner, fields, code, position):
    argument=argument.strip().removesuffix(",").rstrip()
    match=re.match(r"(?:move\b\s*)?\|([^|]*)\|\s*",argument)
    if match is None:return None
    parts=_signature_parts(match.group(1))
    if len(parts)!=len(supplied):return None
    local=dict(bindings)
    for part,value in zip(parts,supplied):
        name=re.fullmatch(r"(?:mut\s+)?([A-Za-z_]\w*)",part)
        if name is None:return None
        if name.group(1)!="_":local[name.group(1)]=value
    body=argument[match.end():].strip()
    if body.startswith("{") and _end(body,0,"{","}")==len(body)-1:
        return _block_tail_value(body[1:-1],local,owner,fields,code,position)
    if re.search(r"\b(?:return|if|match|loop|while|for)\b",body):return None
    return _expression_receiver_type(body,local,owner,fields,code,position)

def _declared_callback_value(argument, supplied, bindings, owner, fields, code, position):
    if re.match(r"\s*(?:move\b\s*)?\|",argument):
        return _inline_closure_value(argument,[supplied],bindings,owner,fields,code,position)
    function=re.fullmatch(r"\s*([\w:]+)::(\w+)\s*",argument)
    if function is None:return None
    declared=owner if function.group(1)=="Self" else function.group(1)
    choices=_explicit_constructor_values(declared,function.group(2),fields)
    return next(iter(choices)) if len(choices)==1 and None not in choices else None

def _external_function_is(route, expected, fields, code, position):
    model=getattr(fields,"nominal_model",None)
    if model is None or _local_route_is_unproved(route,fields,code,position):return False
    identities=set()
    for context in _flat_source_modules(fields,code):
        identities.update(model.resolve(context,route))
    return identities=={expected}

def _join_branch_values(values):
    if not values or any(value is None for value in values):return None
    values=[value for value in values if value!="__Never"]
    if not values:return "__Never"
    unique=set(values)
    if len(unique)==1:return values[0]
    optional={value for value in unique if value!="__None"}
    if "__None" in unique and len(optional)==1:
        value=next(iter(optional))
        return value if value.startswith("__Option<") and value.endswith(">") else None
    if all(value.startswith("__Tuple<") and value.endswith(">")for value in values):
        rows=[_signature_parts(value[8:-1])for value in values]
        if len({len(row)for row in rows})!=1:return None
        parts=[_join_branch_values(list(column))or"__Unknown" for column in zip(*rows)]
        return "__Tuple<"+",".join(parts)+">"
    return None

def _finite_match_value(expression,bindings,owner,fields,code,position):
    head=re.match(r"match\b\s*",expression)
    if head is None:return None
    opening=expression.find("{",head.end())
    if opening<0 or _end(expression,opening,"{","}")!=len(expression)-1:return None
    scrutinee=_expression_receiver_type(expression[head.end():opening],bindings,owner,fields,code,position)
    values=[]
    for left,arrow,begin,right in _match_arm_ranges(expression,opening,len(expression)-1):
        pattern=expression[left:arrow].strip()
        local=dict(bindings)
        local.update(_bind_finite_pattern(pattern,scrutinee,owner,fields,shadowed=frozenset(bindings)))
        body=expression[begin:right+1] if expression[begin]=="{" else expression[begin:right]
        body=body.strip()
        if _finite_match_arm_returns(body,fields,code):
            value="__Never"
        elif body.startswith("{") and _end(body,0,"{","}")==len(body)-1:
            value=_block_tail_value(body[1:-1],local,owner,fields,code,position)
        elif re.fullmatch(r"\*\s*[A-Za-z_]\w*",body):
            value=_finite_pattern_deref_value(pattern,scrutinee,body,local,owner,fields)
        else:value=_expression_receiver_type(body,local,owner,fields,code,position)
        values.append(value)
    return _join_branch_values(values)

def _local_route_is_unproved(route, fields, code, position):
    """Retain enclosing lexical items when a finite block is inspected alone."""
    prefix=route.split("::")[0]
    if prefix in {"crate","self","super"}:return False
    contexts=tuple(getattr(fields,"_synthetic_resolution_contexts",{}).get(id(code),()))
    if len(contexts)>32:return True
    for source,at in (*contexts,(code,position)):
        start=_function_start(source,at)
        scope=source[start:at]
        # Rust local items may be used before their textual declaration.
        # Inspect the complete enclosing function conservatively; an inner
        # item with the same name is never silently promoted to a crate route.
        if re.match(r"fn\s+\w+",source[start:]):
            opening=source.find("(",start)
            if opening>=0:
                close=_end(source,opening,"(",")")
                brace=source.find("{",close)
                if brace>=0 and brace<=at:scope=source[start:_end(source,brace,"{","}")+1]
        if re.search(r"\b(?:mod|type|struct|enum|trait|fn|const|static)\s+"+re.escape(prefix)+r"\b",scope):
            return True
        if re.search(r"\b(?:use|extern\s+crate)\b[^;{}]*\b"+re.escape(prefix)+r"\b",scope):
            return True
        if "::" not in route and re.search(
            r"\blet\s+(?:mut\s+)?"+re.escape(prefix)+r"\b|\|[^|;{}]*\b"+re.escape(prefix)+r"\b[^|;{}]*\|",
            source[start:at]):
            return True
    return False

def _all_finite_constructor_declarations(model):
    """Index tuple constructors and an unshadowed built-in Default derive."""
    cached = getattr(model, "_finite_constructor_declarations_v61", None)
    if cached is not None: return cached
    tuples = {}; defaults = set()
    unproved = model.unproved_derive_paths()
    for path, variants in model._normal.items():
        if path in getattr(model, "test_only_paths", ()): continue
        raw = model.sources[path]
        derive_safe = (path not in unproved
                       and not re.search(r"#\s*!?\s*\[\s*(?:macro_use|no_implicit_prelude)\b|\bmacro_rules\s*!", raw)
                       and not any(re.search(r"\bDefault\b|\*", use)
                                   for use in re.findall(r"\buse\s+([^;]+);", raw)))
        for code in variants:
            for declaration in re.finditer(r"\bstruct\s+(Nominal_\w+)(?:\s*<[^{};]*>)?\s*\(", code):
                end = _end(code, declaration.end()-1, "(", ")")
                if not re.match(r"\s*;", code[end+1:]): continue
                arity = len(_signature_parts(code[declaration.end():end]))
                tuples.setdefault(declaration.group(1), set()).add(arity)
            if not derive_safe: continue
            for declaration in re.finditer(r"\b(?:struct|enum)\s+(Nominal_\w+)", code):
                prefix = code[:declaration.start()]
                anchor = max(prefix.rfind(";"), prefix.rfind("}"), prefix.rfind("{"))
                attrs = prefix[anchor+1:]
                for derive in re.finditer(r"#\s*!?\s*\[\s*derive\s*\(([^)]*)\)\s*\]", attrs):
                    if "Default" in [part.strip() for part in derive.group(1).split(",")]:
                        defaults.add(declaration.group(1))
    model._finite_constructor_declarations_v61 = tuples, defaults
    return tuples, defaults

def _finite_plain_function(name, fields, code, position):
    """Resolve a declared free function in this module or explicit imports."""
    model = getattr(fields, "nominal_model", None)
    if model is None or _local_route_is_unproved(name, fields, code, position): return None
    declarations = _all_finite_free_returns(model)
    def visit(module, selected, seen):
        key = (module, selected)
        if key in seen or len(seen) > 16: return {None}
        info = model.modules.get(module)
        if info is None or module.startswith("@external:"): return {None}
        if key in declarations:
            # Preserve the original checker contract for bare borrowed-return
            # helpers. Owned factory results are the finite addition here.
            if key in getattr(model, "_finite_free_borrowed_v65", set()): return {None}
            return declarations[key]
        routes = info.get("uses", {}).get(selected, set())
        found = set()
        if routes:
            for route in routes:
                if "::" not in route: return {None}
                prefix, method = route.rsplit("::", 1)
                modules = model.resolve(module, prefix)
                if not modules: return {None}
                for parent in modules: found.update(visit(parent, method, seen | {key}))
            return found or {None}
        for route in info.get("globs", ()):
            modules = model.resolve(module, route)
            if not modules: return {None}
            for parent in modules:
                if parent.startswith("@external:"): return {None}
                if (parent, selected) in declarations or selected in model.modules[parent].get("uses", {}):
                    found.update(visit(parent, selected, seen | {key}))
        return found
    choices = set()
    for module in _flat_source_modules(fields, code):
        choices.update(visit(module, name, frozenset()))
    if len(choices) != 1 or None in choices: return None
    value = _replace_target_tokens(next(iter(choices)), fields)
    return value if _fully_proved_type(value) else None

def _all_enum_named_field_declarations(model):
    cached = getattr(model, "_enum_named_fields_v63", None)
    if cached is not None: return cached
    result = {}
    for path, variants in model._normal.items():
        if path in getattr(model, "test_only_paths", ()): continue
        for code in variants:
            for declaration in re.finditer(r"\benum\s+(\w+)(?:\s*<[^{};]*>)?\s*\{", code):
                end = _end(code, declaration.end()-1, "{", "}")
                for part in _signature_parts(code[declaration.end():end]):
                    variant = re.fullmatch(r"\s*(\w+)\s*\{([\s\S]*)\}\s*", part)
                    if variant is None: continue
                    for name, annotation in _declared_fields(variant.group(2)):
                        result.setdefault((declaration.group(1), variant.group(1), name), set()).add(_simple_signature_type(annotation))
    model._enum_named_fields_v63 = result
    return result

def _standard_iterated_type(value):
    if value and value.startswith("__ZippedIterator<") and value.endswith(">"):
        inner = value[17:-1]
        return inner if inner.startswith("__Tuple<") and inner.endswith(">") else None
    for wrapper in ("__Sequence<", "__Iterator<", "__FiniteArray<"):
        if value and value.startswith(wrapper) and value.endswith(">"):
            inner = value[len(wrapper):-1]
            return inner if _fully_proved_type(inner) else None
    return None

def _standard_container_method(value, name, argument, bindings, owner, fields, code, position):
    if value.startswith("__MutexGuard<") and value.endswith(">"):
        inner=value[13:-1]
        if (inner.startswith("__Option<") and inner.endswith(">")
                and name in {"as_ref","as_mut","take"} and not argument.strip()
                and _finite_container_method_unambiguous(name,fields,code,position)):
            # The proved standard guard dereferences to its actual protected T.
            # Option's borrowed view or take preserves the same nominal payload.
            return inner
        return _standard_container_method(inner,name,argument,bindings,owner,fields,code,position)
    if value.startswith("__TokioMutex<") and value.endswith(">"):
        if name not in {"lock","try_lock"} or argument.strip() or not _finite_container_method_unambiguous(name,fields,code,position):
            return None
        inner=value[13:-1]
        return ("__Future<__MutexGuard<"+inner+">>" if name=="lock"
                else "__Result<__MutexGuard<"+inner+">>")
    if value.startswith("__HashMap<") and value.endswith(">"):
        if not _finite_container_method_unambiguous(name,fields,code,position):return None
        inner=value[10:-1]
        if name=="get_mut" and len(_signature_parts(argument))==1:return "__Option<"+inner+">"
        if name=="values_mut" and not argument.strip():return "__Iterator<"+inner+">"
        return None
    if value.startswith("__Mutex<") and value.endswith(">"):
        inner = value[8:-1]
        if name in {"try_lock", "lock"} and not argument.strip():
            return "__Result<__MutexGuard<" + inner + ">>"
        return None
    inner = _standard_iterated_type(value)
    if inner is None: return None
    if name in {"iter", "iter_mut", "into_iter"} and not argument.strip():
        return "__Iterator<" + inner + ">"
    if value.startswith("__Sequence<") and name in {"clone", "as_slice", "as_mut_slice", "to_vec"} and not argument.strip():
        return value
    if name in {"first", "last"} and not argument.strip():
        return "__Option<" + inner + ">"
    if value.startswith(("__Iterator<", "__ZippedIterator<")) and name == "zip":
        other = _expression_receiver_type(argument, bindings, owner, fields, code, position)
        second = _standard_iterated_type(other)
        if second is None and other == "__FiniteArray<__Unknown>":
            second = "__Unknown"
        if second is not None:
            pair = "__Tuple<" + inner + "," + second + ">"
            wrapper = "__Iterator<" if _fully_proved_type(pair) else "__ZippedIterator<"
            return wrapper + pair + ">"
    return None


def _call_argument_parts(text):
    """Split a finite call without treating closure parameter commas as args."""
    parts=[];start=0;stack=[];index=0
    while index<len(text):
        char=text[index]
        if not stack and char=="|" and re.fullmatch(r"\s*(?:move\s*)?",text[start:index]):
            close=text.find("|",index+1)
            if close<0 or any(char in text[index+1:close] for char in "{};"):
                return None
            index=close+1
            continue
        if char in "(<[{":stack.append(char)
        elif char in ")>]}":
            if char==">" and index and text[index-1]=="-":
                index+=1;continue
            if stack and stack[-1]=={")":"(",">":"<","]":"[","}":"{"}[char]:
                stack.pop()
        elif char=="," and not stack:
            parts.append(text[start:index].strip());start=index+1
        index+=1
    parts.append(text[start:].strip())
    return [part for part in parts if part]

def _impl_header_self_type(header: str) -> str | None:
    """Read an explicit self path before top-level where, without using bounds."""
    header = header.strip()
    tokens = list(re.finditer(r"->|[A-Za-z_]\w*|::|[^\s]", header))
    stack = []
    parameters_end = 0
    for_end = 0
    limit = len(header)
    begins_with_parameters = header.startswith("<")
    pairs = {")": "(", ">": "<", "]": "[", "}": "{"}
    for token in tokens:
        text = token.group()
        if text == "->":
            continue
        if text in "(<[{":
            stack.append(text)
        elif text in pairs:
            if not stack or stack[-1] != pairs[text]:
                return None
            stack.pop()
            if begins_with_parameters and not stack and not parameters_end:
                parameters_end = token.end()
        elif not stack and text == "where":
            limit = token.start()
            break
        elif not stack and text == "for":
            for_end = token.end()
    if stack or (begins_with_parameters and not parameters_end):
        return None
    self_type = header[for_end or parameters_end:limit].strip()
    path = re.match(r"(?:[A-Za-z_]\w*\s*::\s*)*[A-Za-z_]\w*", self_type)
    if path is None:
        return None
    suffix = self_type[path.end():].strip()
    if suffix:
        if not suffix.startswith("<"):
            return None
        stack = []
        for token in re.finditer(r"->|[^\s]", suffix):
            text = token.group()
            if text == "->":
                continue
            if text in "(<[{":
                stack.append(text)
            elif text in pairs:
                if not stack or stack[-1] != pairs[text]:
                    return None
                stack.pop()
                if not stack and token.end() != len(suffix):
                    return None
        if stack or not suffix.endswith(">"):
            return None
    return re.sub(r"\s+", "", path.group())

def _std_directory_builder_return(value, name, fields, code, position):
    """Prove the standard builder's finite mode/recursive chain."""
    if getattr(fields, "foreign_types", {}).get(value) != "@external:std::fs::DirBuilder" or name not in {"mode","recursive"}:
        return None
    model = getattr(fields, "nominal_model", None)
    modules = _flat_source_modules(fields, code)
    if model is None or not modules or not _finite_module_globs_safe(model,modules,code,name):
        return None
    if name == "mode":
        expected = "@external:std::os::unix::fs::DirBuilderExt"
        traits = [token for token, identity in fields.foreign_types.items() if identity == expected]
        if len(traits) != 1:
            return None
        module_import = all(model.resolve(module, "DirBuilderExt") == {expected} for module in modules)
        local_import = _visible_explicit_import(code, position, traits[0])
        if not (module_import or local_import) or _local_route_is_unproved("DirBuilderExt", fields, code, position):
            return None
    if re.search(r"\bfn\s+" + re.escape(name) + r"\b", code):
        return None
    if _finite_source_method_competes(fields,code,position,name,value):
        return None
    # Exact already-bound declarations: the two serde traits have no
    # directory-builder methods; CancellationToken is a struct, not a trait.
    method_disjoint={"@external:serde::Serialize","@external:serde::Deserialize",
                     "@external:tokio_util::sync::CancellationToken"}
    for imported in re.finditer(r"\buse\s+([^;]+);", code):
        for token, identity in fields.foreign_types.items():
            if (not identity.startswith("@external:std::") and identity not in method_disjoint
                    and re.search(r"\b" + re.escape(token) + r"\b", imported.group(1))):
                return None
    return value

def _all_derived_clone_declarations(model):
    cached = getattr(model, "_all_proved_derived_clones_v77", None)
    if cached is not None:
        return cached
    blocked = model.unproved_derive_paths()
    result = set()
    for path, variants in model._normal.items():
        if path in blocked or path in getattr(model, "test_only_paths", ()):
            continue
        for code in variants:
            candidate=code
            if re.search(r"\buse\b[^;]*\*",code):
                contexts=model.file_contexts.get(path,())
                if len(contexts)!=1 or contexts[0][1:]!=(0,len(model.sources[path])):
                    continue
                modules=(contexts[0][0],)
                if (not _finite_module_globs_safe(model,modules,code,"clone")
                        and not _finite_glob_derive_origin(model,modules)):
                    continue
                candidate=re.sub(r"\buse\s+[^;]*\*\s*;",lambda item:" "*len(item.group()),code)
            result.update(_derived_clone_routes(candidate))
    model._all_proved_derived_clones_v77 = frozenset(result)
    return model._all_proved_derived_clones_v77


def _finite_derived_clone_return(value, name, argument, fields, code, position):
    """Follow an unambiguous built-in Clone derive across its actual module."""
    if name != "clone" or argument.strip() or value not in getattr(fields, "derived_clones", ()):
        return None
    modules=_flat_source_modules(fields,code)
    if not modules or not _finite_module_globs_safe(fields.nominal_model,modules,code,"clone"):
        return None
    if re.search(r"\bfn\s+clone\b|#\s*!?\s*\[\s*macro_use\b", code):
        return None
    if _finite_source_method_competes(fields,code,position,"clone",value):
        return None
    # Exact locked declarations: Serialize defines only serialize and has no
    # supertraits; the remaining items are structs, modules, or a macro.
    known_no_clone = {
        "@external:serde::Serialize", "@external:serde::Deserialize",
        "@external:ed25519_dalek::Signer", "@external:uuid::Uuid",
        "@external:tokio::sync::Notify", "@external:tokio::sync::mpsc",
        "@external:tokio::sync::watch", "@external:tokio_util::sync::CancellationToken",
        "@external:tracing::warn",
    }
    for imported in re.finditer(r"\buse\s+([^;]+);", code):
        for token, identity in getattr(fields, "foreign_types", {}).items():
            if (not identity.startswith("@external:std::") and identity not in known_no_clone
                    and re.search(r"\b" + re.escape(token) + r"\b", imported.group(1))):
                return None
    return value

def _scoped_generic_alias_value(model, module, route, arguments, seen=frozenset()):
    """Expand only one explicit type parameter through its declared alias."""
    key = (module, route, tuple(arguments))
    if key in seen or len(seen) >= 12 or len(arguments) != 1:
        return None
    seen = seen | {key}
    if "::" in route:
        parent, leaf = route.rsplit("::", 1)
        values = [_scoped_generic_alias_value(model, target, leaf, arguments, seen)
                  for target in model.resolve(module, parent) if target in model.modules]
        return values[0] if len(values) == 1 else None
    info = model.modules.get(module)
    code = _module_item_text(model, module)
    if info is None or code is None:
        return None
    candidates = []
    for declaration in re.finditer(r"\btype\s+" + re.escape(route) + r"\s*<\s*([A-Za-z_]\w*)\s*>\s*=\s*([^;]+);", code):
        prefix = code[:declaration.start()]
        if prefix.count("{") != prefix.count("}"):
            continue
        rhs = model._normal_piece(module, declaration.group(2))
        rhs = re.sub(r"\b" + re.escape(declaration.group(1)) + r"\b", lambda _: arguments[0], rhs)
        value = _simple_signature_type(rhs)
        if value is not None and re.fullmatch(r"[\w:]+\s*<[\s\S]*>", rhs) and value == rhs.split("<", 1)[0].strip() and not value.startswith(("Nominal_", "Foreign_")):
            value = rhs
        candidates.append(_expand_scoped_value(model, module, value, seen))
    if candidates:
        return candidates[0] if len(candidates) == 1 else None
    for imported in info.get("uses", {}).get(route, ()):
        candidates.append(_scoped_generic_alias_value(model, module, imported, arguments, seen))
    for glob in info.get("globs", ()):
        for parent in model.resolve(module, glob):
            if parent in model.modules:
                value = _scoped_generic_alias_value(model, parent, route, arguments, seen)
                if value is not None:
                    candidates.append(value)
    return candidates[0] if len(candidates) == 1 else None

def _finite_tls_configuration_return(value, name, argument, fields, code, position):
    """Use only the reviewed external connector's three inherent return types."""
    identity = getattr(fields, "foreign_types", {}).get(value)
    connector = "@external:openssl::ssl::SslConnector"
    configuration = "@external:openssl::ssl::ConnectConfiguration"
    count = len(_signature_parts(argument)) if argument.strip() else 0
    if (identity, name, count) not in {
        (connector, "configure", 0),
        (configuration, "use_server_name_indication", 1),
        (configuration, "verify_hostname", 1),
    } or not _flat_source_modules(fields, code):
        return None
    if re.search(r"\bfn\s+" + re.escape(name) + r"\b|\buse\b[^;]*\*", code):
        return None
    for (declared, method) in fields.associated_returns:
        if method == name and re.search(r"\b" + re.escape(declared) + r"\b", code):
            return None
    # These exact imports are structs/enums in the pinned external declarations.
    # An unproved external trait could compete with a borrowed receiver.
    non_traits = {
        "@external:openssl::error::ErrorStack", "@external:openssl::hash::MessageDigest",
        "@external:openssl::nid::Nid", "@external:openssl::pkcs12::Pkcs12",
        "@external:openssl::pkey::PKey", "@external:openssl::pkey::Private",
        "@external:openssl::ssl::MidHandshakeSslStream", "@external:openssl::ssl::SslAcceptor",
        connector, configuration, "@external:openssl::ssl::SslContextBuilder",
        "@external:openssl::ssl::SslMethod", "@external:openssl::ssl::SslVerifyMode",
        "@external:openssl::ssl::SslVersion", "@external:openssl::ssl::SslOptions",
        "@external:openssl::x509::store::X509StoreBuilder",
        "@external:openssl::x509::X509VerifyResult", "@external:openssl::x509::X509",
        "@external:openssl_probe::ProbeResult",
    }
    for imported in re.finditer(r"\buse\s+([^;]+);", code):
        for token, imported_identity in fields.foreign_types.items():
            if not imported_identity.startswith("@external:std::") and imported_identity not in non_traits and re.search(r"\b" + re.escape(token) + r"\b", imported.group(1)):
                return None
    values = [token for token, item in fields.foreign_types.items() if item == configuration]
    if len(values) != 1:
        return None
    return "__Result<" + values[0] + ">" if name == "configure" else values[0]

def _finite_tuple_equality_pattern(pattern):
    """Only a nonbinding equality guard on names bound by this tuple."""
    match=re.fullmatch(r"(\([\s\S]*\))\s+if\s+&?\s*([A-Za-z_]\w*)\s*\.\s*([A-Za-z_]\w*)\s*==\s*&?\s*([A-Za-z_]\w*)",pattern.strip())
    if match is None:
        return None
    plain=match.group(1)
    if _end(plain,0,"(",")")!=len(plain)-1:
        return None
    names=set(_pattern_names(plain))
    return plain if match.group(2) in names and match.group(4) in names else None

def _local_or_registered_field_choices(owner, name, fields, code):
    """Use the declaration in this exact source alternative, if present."""
    cache=getattr(fields,"_local_field_cache_v90",None)
    if cache is None:
        cache={}
        fields._local_field_cache_v90=cache
    entry=cache.get(id(code))
    if entry is None or entry[0] is not code:
        declarations={};present=set()
        for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\{",code):
            token=declaration.group(1);present.add(token)
            end=_end(code,declaration.end()-1,"{","}")
            for field,annotation in _declared_fields(code[declaration.end():end]):
                declarations.setdefault((token,field),set()).add(_simple_signature_type(annotation))
        for declaration in re.finditer(r"\bstruct\s+(\w+)(?:\s*<[^{};]*>)?\s*\(",code):
            end=_end(code,declaration.end()-1,"(",")")
            if not re.match(r"\s*;",code[end+1:]):continue
            token=declaration.group(1);present.add(token)
            for index,annotation in enumerate(_signature_parts(code[declaration.end():end])):
                annotation=re.sub(r"^\s*pub(?:\s*\([^)]*\))?\s+","",annotation)
                declarations.setdefault((token,str(index)),set()).add(_simple_signature_type(annotation))
        if len(cache)>=8:
            del cache[next(iter(cache))]
        entry=(code,present,declarations);cache[id(code)]=entry
    _,present,declarations=entry
    choices=(declarations.get((owner,name),{None}) if owner in present
             else fields.declared_fields.get((owner,name)))
    choices=_finite_declared_field_alias_choices(owner,choices,fields)
    selected=getattr(fields,"_finite_field_choice_overrides",{}).get((owner,name))
    if selected is not None:
        if (choices is None or not 2<=len(choices)<=4 or selected not in choices
                or not all(_fully_proved_type(value) for value in choices)):
            return {None}
        return {selected}
    return choices


def _finite_container_method_unambiguous(name, fields, code, position=0):
    """Reject visible competing methods and unproved external trait imports."""
    if not _flat_source_modules(fields,code):
        return False
    if re.search(r"\bfn\s+"+re.escape(name)+r"\b",code):
        return False
    if re.search(r"\buse\b[^;]*\*",code):
        model=getattr(fields,"nominal_model",None)
        modules=_flat_source_modules(fields,code)
        if (name not in {"lock","try_lock","take","as_ref","as_mut"} or model is None
                or not _finite_module_globs_safe(model,modules,code,name)):
            return False
        if _finite_source_method_competes(fields,code,position,name):
            return False
        for imported in re.finditer(r"\buse\s+([^;]+);",code):
            for route in re.finditer(r"\b(Foreign_[A-Za-z0-9_]+)((?:::[A-Za-z_]\w*)*)",imported.group(1)):
                identity=fields.foreign_types.get(route.group(1))
                if identity is None or not _finite_container_import_is_disjoint(identity+route.group(2),name):
                    return False
        return True
    for declared,method in fields.associated_returns:
        if method==name and re.search(r"\b"+re.escape(declared)+r"\b",code):
            return False
    non_traits={"@external:tokio::sync::Mutex","@external:tokio::sync::MutexGuard",
                "@external:tokio::sync::Notify","@external:tokio::sync::mpsc",
                "@external:tokio::sync::watch","@external:tokio_util::sync::CancellationToken"}
    for imported in re.finditer(r"\buse\s+([^;]+);",code):
        for token,identity in getattr(fields,"foreign_types",{}).items():
            if (not identity.startswith("@external:std::") and identity not in non_traits
                    and re.search(r"\b"+re.escape(token)+r"\b",imported.group(1))):
                return False
    return True


def _visible_explicit_import(code, position, token):
    """Accept only a preceding exact import in an enclosing lexical block."""
    for item in re.finditer(r"\buse\s+"+re.escape(token)+r"\s*;",code):
        if item.end()>position:
            continue
        stack=[]
        for at,char in enumerate(code[:item.start()]):
            if char=="{":stack.append(at)
            elif char=="}" and stack:stack.pop()
        if not stack or position<_end(code,stack[-1],"{","}"):
            return True
    return False

def _finite_sqlx_acquire_return(value, name, argument, fields, code, position):
    """Use the locked SQLite pool's inherent zero-argument acquisition."""
    if (getattr(fields,"foreign_types",{}).get(value)!="@external:sqlx::SqlitePool"
            or name!="acquire" or argument.strip() or not _flat_source_modules(fields,code)):
        return None
    if re.search(r"\bfn\s+acquire\b|\buse\b[^;]*\*",code):
        return None
    for (declared,method) in fields.associated_returns:
        if method=="acquire" and re.search(r"\b"+re.escape(declared)+r"\b",code):
            return None
    # Row has only row-access methods and marker supertraits in SQLx 0.9;
    # the other exact imported identities are concrete SQLite types.
    no_acquire={"@external:sqlx::Row","@external:sqlx::SqlitePool",
                "@external:sqlx::SqliteConnection","@external:sqlx::sqlite::SqliteRow"}
    for imported in re.finditer(r"\buse\s+([^;]+);",code):
        for token,identity in fields.foreign_types.items():
            if (not identity.startswith("@external:std::") and identity not in no_acquire
                    and re.search(r"\b"+re.escape(token)+r"\b",imported.group(1))):
                return None
    values=[token for token,identity in fields.foreign_types.items()
            if identity=="@external:sqlx::pool::PoolConnection"]
    return "__Future<__Result<"+values[0]+">>" if len(values)==1 else None

def _finite_namespace_surface(code):
    """Keep declaration headers and imports, excluding nested item bodies."""
    output=list(code);depth=0
    for at,char in enumerate(code):
        if char=="{":
            if depth:output[at]=" "
            depth+=1
        elif char=="}":
            depth-=1
            if depth:output[at]=" "
        elif depth:
            output[at]=" "
    return "".join(output) if depth==0 else None

def _finite_module_namespace(model,module):
    """One exact declaration context; competing registrations stay unknown."""
    cache=getattr(model,"_finite_namespace_items_v100",None)
    if cache is None:cache={};model._finite_namespace_items_v100=cache
    if module in cache:return cache[module]
    rows=[(key,info)for key,info in getattr(model,"_module_context_infos",{}).items() if key[1]==module]
    if len(rows)!=1:return None
    (path,_,start,end),info=rows[0]
    code=model.sources[path][start:end]
    surface=_finite_namespace_surface(code)
    if surface is None:return None
    items={}
    for hit in re.finditer(r"\b(struct|enum|trait|type|fn|const|static)\s+([A-Za-z_]\w*)",surface):
        kind,name=hit.groups()
        header=body=""
        if kind=="trait":
            opening=code.find("{",hit.end())
            if opening<0:return None
            close=_end(code,opening,"{","}")
            header=code[hit.end():opening];body=code[opening+1:close]
        items.setdefault(name,[]).append((kind,header,body))
    for name,declarations in _finite_local_macro_type_items(model,module,code,surface,info).items():
        items.setdefault(name,[]).extend(declarations)
    for name,declarations in _finite_pin_project_type_items(model,module,code,surface,info).items():
        items.setdefault(name,[]).extend(declarations)
    result=(info,items,surface)
    if len(cache)>=64:cache.pop(next(iter(cache)))
    cache[module]=result
    return result



def _finite_namespace_route_safe(model,module,route,method,seen,budget):
    """Follow explicit imports to a declaration, never a basename match."""
    key=("route",module,route,method)
    if key in seen or len(seen)>=32 or budget[0]>=4096:return False
    budget[0]+=1;seen=seen|{key}
    values=model.resolve(module,route)
    if len(values)>1:
        # The reviewed derive is a macro namespace entry; the other exact
        # declaration must be the same-named source trait that reexports it.
        macros = {value for value in values
                  if value in _FINITE_REVIEWED_DERIVE_MACRO_IDENTITIES}
        local = values - macros
        if method not in {"debug_tuple", "field"} or len(macros) != 1 or len(local) != 1:
            return False
        identity = next(iter(local))
        if not _finite_dual_derive_route(model, module, route, next(iter(macros)), identity):
            return False
        values = frozenset(local)
    if len(values)==1:
        identity=next(iter(values))
        if identity.startswith("@external:"):
            if method in {"debug_tuple", "field"} and identity in _FINITE_REVIEWED_DERIVE_MACRO_IDENTITIES:
                if not _finite_single_derive_import_route(model, module, route, identity, method):
                    return False
            if _finite_open_import_is_disjoint(identity,method):return True
            if _finite_format_import_is_disjoint(identity,method):return True
            if _finite_container_import_is_disjoint(identity,method):return True
            # Importing a module does not import its extension traits.
            if identity in model.modules:return True
            exact={
                "@external:std::collections::BTreeMap","@external:std::collections::BTreeSet",
                "@external:std::fs::File","@external:std::path::Path","@external:std::path::PathBuf",
                "@external:std::io","@external:std::time::Instant",
                # These exact installed standard declarations are two structs,
                # one atomic type alias, and one enum, not extension traits.
                "@external:std::sync::Arc","@external:std::sync::Mutex",
                "@external:std::sync::atomic::AtomicBool","@external:std::sync::atomic::Ordering",
                "@external:std::error::Error","@external:std::fmt::Debug","@external:std::fmt::Display",
                "@external:std::io::Write","@external:serde::Serialize",
                "@external:serde::Deserialize","@external:ed25519_dalek::Signer",
                "@external:uuid::Uuid","@external:tokio::sync::Notify",
                "@external:tokio_util::sync::CancellationToken","@external:tracing::warn",
            }
            return identity in exact and method in {"clone","mode","recursive","custom_flags","share_mode","access_mode"}
        if identity in model.modules:return True
        parent,separator,name=identity.rpartition("::")
        return bool(separator) and _finite_namespace_member_safe(model,parent,name,method,seen,budget)
    prefix,separator,name=route.rpartition("::")
    if separator:
        parents=model.resolve(module,prefix)
        if len(parents)!=1:return False
        parent=next(iter(parents))
        return parent in model.modules and not parent.startswith("@external:") and _finite_namespace_member_safe(model,parent,name,method,seen,budget)
    return _finite_namespace_member_safe(model,module,route,method,seen,budget)







def _finite_namespace_member_safe(model,module,name,method,seen,budget):
    key=("member",module,name,method)
    if key in seen or len(seen)>=32 or budget[0]>=4096:return False
    budget[0]+=1;seen=seen|{key}
    record=_finite_module_namespace(model,module)
    if record is None:return False
    info,items,_=record
    declarations=items.get(name,())
    if declarations:
        if len(declarations)!=1:return False
        kind,header,body=declarations[0]
        if kind!="trait":return True
        attribute = _finite_reviewed_trait_attribute(model, module, name, body, method)
        if attribute is False:
            return False
        surface=_finite_namespace_surface(body)
        if surface is None or re.search(r"\bfn\s+"+re.escape(method)+r"\b|\b[A-Za-z_]\w*(?:::\w+)*\s*!",surface):
            return False
        if method in {"debug_tuple", "field"}:
            routes = _finite_supertrait_routes(header)
            if routes is None:
                return False
            for bound in routes:
                if _finite_standard_marker(model, module, bound) or _finite_fmt_standard_supertrait(model, module, bound, method):
                    continue
                if not _finite_namespace_route_safe(model,module,bound,method,seen,budget):
                    return False
            return True
        header=header.strip()
        if header.startswith("<"):
            header=header[_end(header,0,"<",">")+1:].strip()
        if "where" in header:return False
        if not header:return True
        if not header.startswith(":"):return False
        for bound in header[1:].split("+"):
            bound=bound.strip()
            if bound == "'static":continue
            if _finite_standard_marker(model,module,bound):continue
            if not re.fullmatch(r"[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*",bound):return False
            if not _finite_namespace_route_safe(model,module,bound,method,seen,budget):return False
        return True
    if _finite_reviewed_named_kind(model, module, name, method):
        return True
    routes=info["uses"].get(name,())
    if routes:
        return len(routes)==1 and _finite_namespace_route_safe(model,module,next(iter(routes)),method,seen,budget)
    if name in info["aliases"]:return True
    return name in info["children"]

_FINITE_REVIEWED_STARLARK_DERIVE_INPUTS = ({'name': 'ValueValueError', 'source': '#[derive(Debug, thiserror::Error)]\nenum ValueValueError {\n    #[error("Expected value of type `{0}` but got `{1}`")]\n    WrongType(&\'static str, String),\n}', 'source_sha256': '579dd70259ef5408b48ebf8b23877ab81c8afde581f4c64c0829217694a42001', 'macros': {'thiserror::Error': '@external:thiserror::Error'}, 'generated_names': []}, {'name': 'Value', 'source': "#[derive(Clone_, Copy_, Dupe_, ProvidesStaticType, Allocative)]\n#[allocative(skip)] // Value is owned by heap.\n// One possible change: moving to Forward during GC.\npub struct Value<'v>(pub(crate) Pointer<'v>);", 'source_sha256': 'cfc63740eb8895bfaab33b0d734cac089817790ad7d70a5dd2c808deebbd5f7f', 'macros': {'Clone_': '@external:dupe::Clone_', 'Copy_': '@external:dupe::Copy_', 'Dupe_': '@external:dupe::Dupe_', 'ProvidesStaticType': '@external:starlark_derive::ProvidesStaticType', 'Allocative': '@external:allocative::Allocative'}, 'generated_names': ['__implicit_dupe_check_for_fields_of_Value']}, {'name': 'FrozenValue', 'source': "#[derive(Clone, Copy, Dupe, ProvidesStaticType, Allocative, pagable::PagablePanic)]\n// One possible change: moving from Blackhole during GC\npub struct FrozenValue(\n    #[allocative(skip)] // Because it is owned by the heap.\n    pub(crate)  FrozenPointer<'static>,\n);", 'source_sha256': '9f3e87defac4163de76f8974c192b83c6046400ad70a83b251f493707fba52db', 'macros': {'Dupe': '@external:dupe::Dupe', 'ProvidesStaticType': '@external:starlark_derive::ProvidesStaticType', 'Allocative': '@external:allocative::Allocative', 'pagable::PagablePanic': '@external:pagable_derive::PagablePanic'}, 'generated_names': ['__implicit_dupe_check_for_fields_of_FrozenValue']}, {'name': 'IntegerTooBigError', 'source': '#[derive(thiserror::Error, Debug)]\n#[error("Integer value is too big to fit in {integer_type}: {value}")]\npub(crate) struct IntegerTooBigError {\n    pub(crate) integer_type: &\'static str,\n    pub(crate) value: String,\n}', 'source_sha256': '4e59233b298667befee20320358e89b482be3140dfd756df2d352d53ee696f57', 'macros': {'thiserror::Error': '@external:thiserror::Error'}, 'generated_names': []}, {'name': 'ToJsonCycleError', 'source': '#[derive(Debug, thiserror::Error)]\n#[error("Cycle detected when serializing value of type `{0}` to JSON")]\nstruct ToJsonCycleError(&\'static str);', 'source_sha256': '398d822031d04124f0ad40d5106ef6bce9424e6dd7e4473f94cbf4077539d767', 'macros': {'thiserror::Error': '@external:thiserror::Error'}, 'generated_names': []})

_FINITE_REVIEWED_DERIVE_MACRO_IDENTITIES = frozenset(['@external:starlark_derive::ProvidesStaticType', '@external:starlark_derive::Coerce', '@external:starlark_derive::Trace', '@external:starlark_derive::UnpackValue', '@external:starlark_derive::StarlarkTypeRepr', '@external:starlark_derive::Freeze'])

def _finite_visible_imports(code, position):
    """Imports in the expression's lexical block and its ancestor blocks only.

    code is the reader's non-code-blanked, normalized source variant; position
    is an offset in that same variant (including an inline-context slice).
    Raw-source offsets and unblanked literals/comments are not valid inputs.
    """
    if not isinstance(position, int) or not 0 <= position <= len(code):
        return None
    stack = []
    expression_scope = None
    imports = []
    hits = {match.start(): match for match in re.finditer(r"\buse\s+([^;]+);", code)}
    for at, char in enumerate(code):
        if at == position:
            expression_scope = tuple(stack)
        if at in hits:
            imports.append((tuple(stack), hits[at]))
        if char == "{":
            stack.append(at)
        elif char == "}":
            if not stack:
                return None
            stack.pop()
    if position == len(code):
        expression_scope = tuple(stack)
    if stack or expression_scope is None:
        return None
    return [match for scope, match in imports
            if expression_scope[:len(scope)] == scope]



def _finite_supertrait_routes(header):
    """Extract named Self supertraits without treating their arguments as Self."""
    header = header.strip()
    if header.startswith("<"):
        header = header[_end(header, 0, "<", ">") + 1:].strip()
    if not header:
        return ()
    if not header.startswith(":") or re.search(r"\bwhere\b", header):
        return None
    parts = []
    start = 1
    depth = 0
    for at, char in enumerate(header[1:], 1):
        if char == "<":
            depth += 1
        elif char == ">":
            depth -= 1
            if depth < 0:
                return None
        elif char == "+" and depth == 0:
            parts.append(header[start:at].strip())
            start = at + 1
    if depth:
        return None
    parts.append(header[start:].strip())
    routes = []
    for part in parts:
        if re.fullmatch(r"'[A-Za-z_]\w*", part):
            continue
        match = re.match(r"(?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*", part)
        if match is None:
            return None
        tail = part[match.end():].strip()
        if tail:
            if not tail.startswith("<") or _end(tail, 0, "<", ">") != len(tail) - 1:
                return None
            if any(char in tail for char in "{};!"):
                return None
        routes.append(match.group())
    return tuple(routes)


def _finite_reviewed_derive_namespace(model, module, method):
    """Only the five reviewed derive inputs and their exact macro origins.

    This proves absence of extension methods from those outputs. It does not
    classify receivers or authorize a caller.
    """
    if method not in {"debug_tuple", "field"} or module not in model.modules or "::@file:" in module:
        return False
    contexts = [(key, info) for key, info in getattr(model, "_module_context_infos", {}).items()
                if key[1] == module]
    if len(contexts) != 1:
        return False
    (path, _, start, end), info = contexts[0]
    raw = model.raw[path][start:end]
    code = model.sources[path][start:end]
    covered = []
    for contract in _FINITE_REVIEWED_STARLARK_DERIVE_INPUTS:
        source = contract["source"]
        offsets = [hit.start() for hit in re.finditer(re.escape(source), raw)]
        if len(offsets) > 1:
            return False
        if not offsets:
            continue
        begin = offsets[0]
        if not code[begin:begin + len("#[derive(")] == "#[derive(":
            return False
        if _finite_namespace_surface(code) is None or not _finite_namespace_surface(code)[begin:].startswith("#[derive("):
            return False
        for route, identity in contract["macros"].items():
            values = model.resolve(module, route)
            if values == {identity}:
                continue
            if route != "ProvidesStaticType" or identity not in values or len(values) != 2:
                return False
            local = next(iter(values - {identity}))
            parent, separator, member = local.rpartition("::")
            record = _finite_module_namespace(model, parent) if separator else None
            if record is None or member != "ProvidesStaticType":
                return False
            declarations = record[1].get(member, ())
            if len(declarations) != 1 or declarations[0][0] != "trait":
                return False
            if not _finite_namespace_member_safe(model, parent, member, method, frozenset(), [0]):
                return False
        for generated in contract["generated_names"]:
            record = _finite_module_namespace(model, module)
            if record is None or generated in record[1] or any(
                    generated in info[k] for k in ("types", "aliases", "uses", "children")):
                return False
        covered.append((begin, begin + len(source)))
    if not covered:
        return False
    builtin = {"Clone", "Copy", "Debug", "Default", "Eq", "PartialEq", "Ord", "PartialOrd", "Hash"}
    inert = {"cfg", "path", "allow", "warn", "deny", "forbid", "doc", "deprecated",
             "must_use", "repr", "non_exhaustive"}
    exact_inert_cfg = {
        "cfg_attr(rust_nightly,allow(internal_features))",
        "cfg_attr(rust_nightly,feature(const_type_id))",
        "cfg_attr(rust_nightly,feature(core_intrinsics))",
        "cfg_attr(rust_nightly,feature(cfg_sanitize))",
        "cfg_attr(rust_nightly,feature(cold_path))",
        "cfg_attr(rust_nightly,feature(const_type_name))",
    }
    root = info["root"]
    scope = module
    seen = set()
    while True:
        if scope in seen or len(seen) >= 32:
            return False
        seen.add(scope)
        record = _finite_module_namespace(model, scope)
        if record is None:
            return False
        scope_info, _, surface = record
        if scope_info["globs"] or re.search(
                r"\b[A-Za-z_]\w*(?:::\w+)*\s*!|#\s*!?\s*\[\s*(?:macro_use|no_implicit_prelude)\b", surface):
            return False
        for hit in re.finditer(r"#\s*!?\s*\[", surface):
            close = _end(surface, hit.end() - 1, "[", "]")
            attribute = surface[hit.end():close].strip()
            name = re.match(r"[A-Za-z_]\w*", attribute)
            if name is None or attribute[name.end():].lstrip().startswith("::"):
                return False
            kind = name.group()
            if scope == module and any(a <= hit.start() < b for a, b in covered):
                # Every helper attribute and field attribute belongs to the
                # entire reviewed raw item, not to an arbitrary derive name.
                continue
            if kind == "derive":
                names = re.fullmatch(r"derive\s*\(([^()]*)\)", attribute)
                if names is None:
                    return False
                values = {item.strip() for item in names.group(1).split(",") if item.strip()}
                if not values or not values <= builtin:
                    return False
                for value in values:
                    resolved = model.resolve(scope, value)
                    if resolved and not (value == "Debug" and resolved == {"@external:std::fmt::Debug"}):
                        return False
            elif kind == "cfg_attr":
                if re.sub(r"\s+", "", attribute) not in exact_inert_cfg:
                    return False
            elif kind not in inert:
                return False
        # Builtin derives in the reviewed items must not be replaced by a
        # same-named imported macro. The explicit Debug trait is the standard one.
        if scope == module:
            for name in ("Clone", "Copy", "Debug"):
                resolved = model.resolve(scope, name)
                if resolved and not (name == "Debug" and resolved == {"@external:std::fmt::Debug"}):
                    return False
        if scope == root:
            break
        scope, separator, _ = scope.rpartition("::")
        if not separator or scope not in model.modules:
            return False
    return True


_FINITE_REVIEWED_STARLARK_SOURCE_CONTRACT = {'source_sha256': {'codex-rs/third_party/paste-compat/src/lib.rs': '1b4a24e9aa1295942032cbae2438b2b11e0d6fc56d342d74f312fb674b2f3fd3', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/__derive_refs.rs': 'de71b1e95916d45c48ba120d4d2ec10e38c6709e24e8286fe91f204fcc1d6474', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/cast.rs': '12871e454403ae7ff6dcd45e02eaffdc903fe4cc965863fed3051d3a5c101b45', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs': '56d6cedab6408f19331de17cf1c8c6ced6fbfee471514c83796b1675bc9b4b40', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/macros.rs': '696964a565e6983467e9001b9ad5a422ba615fe9cb2abb1904b505b0c78d8370', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/pagable.rs': 'c6dc58d64fd18d6233299d5cb58de4f70baf7547ff747d95b84ad70a3fb0a910', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/pagable/static_value.rs': 'd724f4d926f730c7509bfd53a604490d53bfe8069f07a6914b889dd89a35d69c', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/pagable/static_value/static_starlark_value.rs': 'acff3a53c10da3d947a53b702db8ff85b3d053ffad0d99a67abb6f9b74debec4', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values.rs': '77e968c2da2784bb39e17df873e3d8b060d4b95a7086c84fc42588894a9719d3', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/value.rs': 'a0bc73e4e573370586994d80eee08f42c4de68837c307d8abd7348ce0e1c2f78', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types.rs': '33ade8a7bbe270120181a24aea47f2152bbc492fd3b66f79df27feec78726630', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/dict.rs': '61717121aa3b2610958d6ca94465ddc358df8f2ae777631900779a90ca2a533d', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/dict/value.rs': 'f048fe759c6029b71bc44a0ce10c3923ae1842a3d538be27a2e22db396a11752', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/enumeration.rs': '1b2752fa1a9dee569d3dd8e66e3e47dc524017bc6512866b24fcbe64eb111193', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/enumeration/value.rs': 'cdf01910f1e78cddd2928afa283296c84fafe4d37584dc356380facca6a1927a', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/function.rs': '37f9f8d8cd95e222e06fe1d94fa4cc6ae6fee2d89467945416a68180d1c1a176', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/list.rs': '680a25ce694899a2b7ba5956f9c37e34cf9cdb1b3b73a1d9892bfd1d362ef334', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/list/value.rs': 'faab92b654d9d19da4ee0eae5127377a433ed88ff53c4d27b4fc6edcaddb1112', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/none.rs': '5677a1310b5d3cd77fa187afe03d6a2222469aeb26a4b75f5db668685c491661', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/none/none_type.rs': '1213fbc33b9f5edaae674d7047005797b2b60100009c04bfb6a4e23bdf8dca02', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/record.rs': 'a402d0a9522fb4009f17fdb45645646352b3139cb90d0acb9d8dc1b75106a927', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/record/instance.rs': '82afa7dd20cd9096a0811bbcf30595f3f8110df7b33f0c63b2f436ca4ab78538', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/structs.rs': 'e35372d0de6227de0b5cfd5d8169f7479caa3837f709a96c09c9e70a005b7895', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/structs/value.rs': '3a9f814f717f1511ccf7809e5b258d8c9df4f25e2ab2a02e70668b729ac3b429', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/tuple.rs': 'caeb597e1fffa79428211c3b6b1808b484c7ec38e82e2b3f19d8f400ca095353', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/tuple/value.rs': 'fdf4db00e9a2974f34496a9a6adad8742a74440f907cd527a22c04ca73ead4c1', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/coerce.rs': '1c2146273772f6eba1fda5252a9bb71c65e0580aa72bde2cbb7635c1891b76eb', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout.rs': '7daec8b0aea2d0cc6210d42167537be4253d324781a8d7e4a950f13b7d48fd6f', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/avalue.rs': 'db1366dea6b6b58db368315a1e08532b72d9449fdba9487f06069275ec755436', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/typed.rs': 'e5bec0fb7737c91c2a15ea2b4e10c738beb38e19e966aa8820e7e2e0506ceb00', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/typed/string.rs': 'ba60c42dce98e42a45bb906c517a5a3b0ca4735c8ed3e7f3135ecf8dc8818612', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/value_lifetimeless.rs': 'c040900afcb0acaefa7f2aef331e5be16900275ede9f0cf5c04557a8e41986f8', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/trace.rs': '1ab6603350ee82561870591d34d611d12f2bf44cc85bf47a524b978b5592618b', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/type_repr.rs': 'b57caf26e2be48785abe396783658338bb1e06e34d15faab4bb9b37e3f26afe5', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/unpack.rs': '5bce6ef85efe4484f2a7e374f1c0da0f3398abfca52181d4d4a5e0de9834776a', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/sealed.rs': 'f52514a519dce05d8b8e6331433ef9fc42b107f74fe3b6af946e58a4f4a34683', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/any.rs': '742f771518809dbbf276a03f0f0a91a71b22f525e1385fcdfe570fcfc6d229bd', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/freeze.rs': '5300cb7d044a622e88338b3e437921fbc2a16fd906a44a303a53e0f0ecce2cf9', 'codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/error.rs': '257db5bfa16dc32f0b427840e934896151e00cfe1ef773d45c9a4fb0b0cc8ded', 'codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/lib.rs': 'b75e1060d1fc5d523b7f51e1787fca01b44a61a61f58efc80c9e7cff6bc418c9', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/pagable/starlark_deserialize.rs': '141d5a7f76f7fd678823c4f540a551befb2794d1c19e64abff1fe30aee9369ac', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/traits.rs': '5017b2cc096cf76d60d1461b76860a1acfa064dcd8230765c824e509cbdc9e13'}, 'contexts': {'codex-rs/third_party/paste-compat/src/lib.rs': [['@codex-rs/third_party/paste-compat/src/lib.rs', 0, 380]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/__derive_refs.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::__derive_refs', 0, 2928], ['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::__derive_refs::serde', 930, 1023]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/cast.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::cast', 0, 1589]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs', 0, 16887], ['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::__macro_refs', 16771, 16861]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/macros.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::macros', 0, 8392]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/pagable.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::pagable', 0, 3312], ['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::pagable::__private', 3170, 3259]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/pagable/static_value.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::pagable::static_value', 0, 1445]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/pagable/static_value/static_starlark_value.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::pagable::static_value::static_starlark_value', 0, 4221]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values', 0, 6255]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/value.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout::value', 0, 53741]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types', 0, 1187]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/dict.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::dict', 0, 1231]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/dict/value.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::dict::value', 0, 18287]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/enumeration.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::enumeration', 0, 1600]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/enumeration/value.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::enumeration::value', 0, 4990]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/function.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::function', 0, 12659]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/list.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::list', 0, 1076]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/list/value.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::list::value', 0, 18982]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/none.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::none', 0, 807]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/none/none_type.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::none::none_type', 0, 3357]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/record.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::record', 0, 1817]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/record/instance.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::record::instance', 0, 4996]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/structs.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::structs', 0, 1714]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/structs/value.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::structs::value', 0, 9141]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/tuple.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::tuple', 0, 1086]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/tuple/value.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::tuple::value', 0, 9147]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/coerce.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::coerce', 0, 6753]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout', 0, 1232]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/avalue.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout::avalue', 0, 10283]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/typed.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout::typed', 0, 17167]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/typed/string.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout::typed::string', 0, 7841]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/layout/value_lifetimeless.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout::value_lifetimeless', 0, 1161]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/trace.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::trace', 0, 8019]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/type_repr.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::type_repr', 0, 4819]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/unpack.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::unpack', 0, 9609]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/sealed.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::sealed', 0, 870]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/any.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::any', 0, 11003], ['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::any::seal', 3757, 3959]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/freeze.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::freeze', 0, 8651]], 'codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/error.rs': [['@codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/lib.rs::error', 0, 12953]], 'codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/lib.rs': [['@codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/lib.rs', 0, 1435]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/pagable/starlark_deserialize.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::pagable::starlark_deserialize', 0, 2803]], 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/traits.rs': [['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::traits', 0, 34455]]}, 'routes': [{'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::__macro_refs', 'route': 'item', 'values': ['@external:pastey::item']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::__derive_refs', 'route': 'inventory', 'values': ['@external:inventory']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values', 'route': 'Trace', 'values': ['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::trace::Trace', '@external:starlark_derive::Trace']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values', 'route': 'UnpackValue', 'values': ['@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::unpack::UnpackValue', '@external:starlark_derive::UnpackValue']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::traits', 'route': 'starlark_internal_vtable', 'values': ['@external:starlark_derive::starlark_internal_vtable']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::traits', 'route': 'Serialize', 'values': ['@external:erased_serde::Serialize']}], 'manifest_sha256': {'codex-rs/Cargo.lock': '4e1d9a8381e3fd2494450d284728cd22af25cb05a4693f2163715b68c2ec3196', 'codex-rs/Cargo.toml': '1a99b019eb568b0e35a94b963de7db7b4b20bdf5d5f88f014450f960979d7262', 'codex-rs/third_party/paste-compat/Cargo.toml': '022313abe42f66ae1fc60c265727608a02247c9a70057eb4d295012a895a16d3', 'codex-rs/third_party/starlark-0.14.2-blake3-backport/Cargo.toml': 'a2262e73e477feab4cfb791b0c1ad64a38c5caffb0bf115e9b015ed39e33f3d6', 'codex-rs/third_party/starlark_syntax-0.14.2-maintained/Cargo.toml': 'a37de0fddcde3c41fcc00839dba4ce5cdb568833f202d5a9f35c73f68e92c611'}}
_FINITE_REVIEWED_STARLARK_NAMED_KINDS = ({'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/function.rs', 'name': 'FrozenBoundMethod', 'kind': 'type_alias', 'invocation': 'starlark_complex_value!(pub(crate) BoundMethod)', 'macro': 'starlark_complex_value', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::function'}, {'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/enumeration/value.rs', 'name': 'FrozenEnumValue', 'kind': 'type_alias', 'invocation': 'starlark_complex_value!(pub EnumValue)', 'macro': 'starlark_complex_value', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::enumeration::value'}, {'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/record/instance.rs', 'name': 'FrozenRecord', 'kind': 'type_alias', 'invocation': 'starlark_complex_value!(pub Record)', 'macro': 'starlark_complex_value', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::record::instance'}, {'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/structs/value.rs', 'name': 'FrozenStruct', 'kind': 'type_alias', 'invocation': "starlark_complex_value!(pub(crate) Struct<'v>)", 'macro': 'starlark_complex_value', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::structs::value'}, {'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/dict/value.rs', 'name': 'VALUE_EMPTY_FROZEN_DICT', 'kind': 'static', 'invocation': 'static_starlark_value!(\n    pub(crate) VALUE_EMPTY_FROZEN_DICT: DictGen<FrozenDictData> = DictGen(FrozenDictData {\n        content: SmallMap::new(),\n    })\n)', 'macro': 'static_starlark_value', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::dict::value'}, {'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/list/value.rs', 'name': 'VALUE_EMPTY_FROZEN_LIST', 'kind': 'static', 'invocation': 'static_starlark_value!(pub(crate) VALUE_EMPTY_FROZEN_LIST: ListGen<FrozenListData> = unsafe { ListGen(FrozenListData::new(0)) })', 'macro': 'static_starlark_value', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::list::value'}, {'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/tuple/value.rs', 'name': 'VALUE_EMPTY_TUPLE', 'kind': 'static', 'invocation': 'static_starlark_value!(pub(crate) VALUE_EMPTY_TUPLE: FrozenTuple = unsafe { FrozenTuple::new(0) })', 'macro': 'static_starlark_value', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::tuple::value'}, {'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/values/types/none/none_type.rs', 'name': 'VALUE_NONE', 'kind': 'static', 'invocation': 'static_starlark_value!(pub(crate) VALUE_NONE: NoneType = NoneType)', 'macro': 'static_starlark_value', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::types::none::none_type'}, {'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/cast.rs', 'name': 'transmute', 'kind': 'macro', 'invocation': 'macro_rules! transmute', 'macro': 'transmute', 'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::cast'}, {'path': 'codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/lib.rs', 'name': 'value_error', 'kind': 'macro', 'definition_path': 'codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/error.rs', 'invocation': 'macro_rules! value_error', 'macro': 'value_error', 'module': '@codex-rs/third_party/starlark_syntax-0.14.2-maintained/src/lib.rs'})
_FINITE_REVIEWED_STARLARK_PRELUDE = ({'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout::avalue', 'names': ['Sized']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::unpack', 'names': ['Sized']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout::value_lifetimeless', 'names': ['Eq', 'Copy', 'Default', 'Sized']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::layout::typed::string', 'names': ['Default', 'Eq', 'Ord', 'Copy', 'Clone']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::pagable::starlark_deserialize', 'names': ['Sized']}, {'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::traits', 'names': ['Sized']})
_FINITE_REVIEWED_STARLARK_TRAIT_ATTRIBUTES = ({'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::values::traits', 'name': 'StarlarkValue', 'route': 'starlark_internal_vtable', 'identity': '@external:starlark_derive::starlark_internal_vtable', 'methods': ['get_type_value_static', 'get_type_starlark_repr', 'please_use_starlark_type_macro', 'is_special', 'type_matches_value', 'get_methods', 'documentation', 'typechecker_ty', 'eval_type', 'collect_repr', 'collect_repr_cycle', 'collect_str', 'name_for_call_stack', 'to_bool', 'write_hash', 'get_hash', 'equals', 'compare', 'invoke', 'at', 'at2', 'slice', 'iterate_collect', 'iterate', 'iter_size_hint', 'iter_next', 'iter_stop', 'length', 'attr_ty', 'get_attr', 'get_attr_hashed', 'has_attr', 'dir_attr', 'is_in', 'plus', 'minus', 'radd', 'add', 'sub', 'rmul', 'mul', 'div', 'percent', 'floor_div', 'bit_and', 'bit_or', 'bit_xor', 'bit_not', 'left_shift', 'right_shift', 'bin_op_ty', 'rbin_op_ty', 'export_as', 'set_at', 'set_attr', 'provide', 'try_freeze_directly']},)

def _finite_bind_reviewed_source_inputs(model, root):
    """Freeze repository manifests used by the reviewed source-kind contracts."""
    result = {}
    for relative in _FINITE_REVIEWED_STARLARK_SOURCE_CONTRACT["manifest_sha256"]:
        try:
            result[relative] = (root / relative).read_bytes()
        except (OSError, ValueError):
            # Missing or unreadable provenance cannot prove a declaration kind.
            continue
    model.finite_reviewed_manifest_bytes = result


def _finite_reviewed_source_contract_holds(model):
    """Recheck complete repository sources, registrations, and dependency routes.

    These pins bind independently reviewed macro output/declaration semantics.
    They never classify an authority receiver or permit a caller.
    """
    import hashlib
    contract = _FINITE_REVIEWED_STARLARK_SOURCE_CONTRACT
    manifests = getattr(model, "finite_reviewed_manifest_bytes", {})
    for path, digest in contract["manifest_sha256"].items():
        data = manifests.get(path)
        if not isinstance(data, bytes) or hashlib.sha256(data).hexdigest() != digest:
            return False
    for path, digest in contract["source_sha256"].items():
        raw = model.raw.get(path)
        if not isinstance(raw, str) or hashlib.sha256(raw.encode()).hexdigest() != digest:
            return False
        contexts = sorted([list(row) for row in model.file_contexts.get(path, ())])
        if contexts != contract["contexts"].get(path):
            return False
        if not contexts or any("::@file:" in row[0] for row in contexts):
            return False
        for module, start, end in contexts:
            key = (path, module, start, end)
            if key not in getattr(model, "_module_context_infos", {}):
                return False
    for row in contract["routes"]:
        if model.resolve(row["module"], row["route"]) != set(row["values"]):
            return False
    return True


def _finite_reviewed_named_kind(model, module, name, method):
    """Only the ten exact reviewed aliases, statics, and expression macros."""
    if method not in {"debug_tuple", "field"}:
        return False
    matches = [row for row in _FINITE_REVIEWED_STARLARK_NAMED_KINDS
               if row["module"] == module and row["name"] == name]
    if len(matches) != 1:
        return False
    row = matches[0]
    if row["kind"] not in {"type_alias", "static", "macro"}:
        return False
    if not _finite_reviewed_source_contract_holds(model):
        return False
    source = model.raw.get(row.get("definition_path", row["path"]), "")
    if source.count(row["invocation"]) != 1:
        return False
    info = model.modules.get(module, {})
    return info.get("path") == row["path"]


def _finite_fmt_standard_supertrait(model, module, bound, method):
    """Use exact standard trait identities or a proved prelude binding."""
    if method not in {"debug_tuple", "field"}:
        return False
    standard = {
        "Sized": "marker::Sized", "Send": "marker::Send", "Sync": "marker::Sync",
        "Unpin": "marker::Unpin", "Copy": "marker::Copy", "Clone": "clone::Clone",
        "Eq": "cmp::Eq", "PartialEq": "cmp::PartialEq", "Ord": "cmp::Ord",
        "PartialOrd": "cmp::PartialOrd", "Default": "default::Default",
    }
    values = model.resolve(module, bound)
    exact = {"@external:" + prefix + "::" + tail
             for prefix in ("std", "core") for tail in standard.values()}
    if len(values) == 1 and next(iter(values)) in exact:
        return True
    if values or bound not in standard:
        return False
    if _finite_marker_name_absent(model, module, bound):
        return True
    # The pinned source review established these specific unshadowed prelude
    # uses in complete Self headers. Unknown sources and future edits refuse.
    rows = [row for row in _FINITE_REVIEWED_STARLARK_PRELUDE
            if row["module"] == module and bound in row["names"]]
    return len(rows) == 1 and _finite_reviewed_source_contract_holds(model)


def _finite_dual_derive_route(model, module, route, macro, trait, visited=frozenset()):
    """Follow explicit same-name macro/type reexports, including a parent."""
    key = (module, route)
    if key in visited or len(visited) >= 24:
        return False
    visited = visited | {key}
    owner, separator, name = trait.rpartition("::")
    declaration = _finite_module_namespace(model, owner) if separator else None
    if declaration is None or not macro.endswith("::" + name):
        return False
    own = declaration[1].get(name, ())
    if len(own) != 1 or own[0][0] != "trait":
        return False
    prefix, separator, imported = route.rpartition("::")
    if separator:
        values = model.resolve(module, prefix)
        if len(values) != 1:
            return False
        scope = next(iter(values))
    else:
        scope, imported = module, route
    record = _finite_module_namespace(model, scope)
    if record is None:
        return False
    info, items, surface = record
    if not _finite_derive_import_scope_safe(model, scope, record, "debug_tuple"):
        return False
    routes = info["uses"].get(imported, ())
    definitions = items.get(imported, ())
    if scope == owner and imported == name and definitions == own and len(routes) == 1:
        return model.resolve(scope, next(iter(routes))) == {macro}
    if definitions or imported in info["aliases"] or imported in info["children"]:
        return False
    resolved = [model.resolve(scope, item) for item in routes]
    if len(routes) == 2 and {frozenset(v) for v in resolved} == {frozenset({macro}), frozenset({trait})}:
        return imported == name
    if len(routes) == 1 and resolved[0] == {macro, trait}:
        return _finite_dual_derive_route(model, scope, next(iter(routes)), macro, trait, visited)
    return False



def _finite_reviewed_trait_attribute(model, module, name, body, method):
    """The exact vtable attribute preserves methods and adds only HAS_* constants."""
    if method not in {"debug_tuple", "field"}:
        return None
    rows = [row for row in _FINITE_REVIEWED_STARLARK_TRAIT_ATTRIBUTES
            if row["module"] == module and row["name"] == name]
    if not rows:
        return None
    if len(rows) != 1 or not _finite_reviewed_source_contract_holds(model):
        return False
    row = rows[0]
    if model.resolve(module, row["route"]) != {row["identity"]}:
        return False
    surface = _finite_namespace_surface(body)
    if surface is None:
        return False
    methods = re.findall(r"\bfn\s+([A-Za-z_]\w*)\s*(?:<|\()", surface)
    return methods == row["methods"] and method not in methods


_FINITE_REVIEWED_STARLARK_SCOPE_MACROS = ({'module': '@codex-rs/third_party/starlark-0.14.2-blake3-backport/src/lib.rs::any', 'path': 'codex-rs/third_party/starlark-0.14.2-blake3-backport/src/any.rs', 'name': 'any_lifetime', 'definition': "macro_rules! any_lifetime {\n    ( $t:ty ) => {\n        unsafe impl<'a> $crate::any::ProvidesStaticType<'a> for $t {\n            type StaticType = $t;\n        }\n    };\n}", 'invocations': ['any_lifetime!(());', 'any_lifetime!(bool);', 'any_lifetime!(u8);', 'any_lifetime!(u16);', 'any_lifetime!(u32);', 'any_lifetime!(u64);', 'any_lifetime!(u128);', 'any_lifetime!(usize);', 'any_lifetime!(i8);', 'any_lifetime!(i16);', 'any_lifetime!(i32);', 'any_lifetime!(i64);', 'any_lifetime!(i128);', 'any_lifetime!(isize);', 'any_lifetime!(f32);', 'any_lifetime!(f64);', 'any_lifetime!(String);', 'any_lifetime!(str);'], 'output': 'Only an impl of the existing ProvidesStaticType trait with its StaticType associated type; no module-level trait, macro, import, or free function.'},)

def _finite_derive_import_scope_safe(model, scope, record, method):
    """No unproved item/macro/attribute can contribute a same-name trait."""
    info, items, surface = record
    if info["globs"] or re.search(r"#\s*!?\s*\[\s*(?:macro_use|no_implicit_prelude|cfg_attr)\b", surface):
        return False
    macro_names = re.findall(r"\b([A-Za-z_]\w*(?:::\w+)*)\s*!", surface)
    if macro_names:
        rows = [row for row in _FINITE_REVIEWED_STARLARK_SCOPE_MACROS
                if row["module"] == scope]
        if len(rows) != 1 or not _finite_reviewed_source_contract_holds(model):
            return False
        row = rows[0]
        raw = model.raw.get(row["path"], "")
        if raw.count(row["definition"]) != 1:
            return False
        if any(raw.count(invocation) != 1 for invocation in row["invocations"]):
            return False
        if macro_names != ["macro_rules"] + [row["name"]] * len(row["invocations"]):
            return False
    # Reuse the complete previously reviewed derive-input proof in this
    # lexical scope; never infer safety from an attribute name alone.
    if re.search(r"#\s*\[\s*derive\s*\(", surface):
        active = getattr(model, "_finite_import_derive_checks", frozenset())
        key = (scope, method)
        if key not in active:
            model._finite_import_derive_checks = active | {key}
            try:
                if _finite_reviewed_derive_namespace(model, scope, method):
                    return True
            finally:
                model._finite_import_derive_checks = active
    for hit in re.finditer(r"#\s*!?\s*\[", surface):
        close = _end(surface, hit.end() - 1, "[", "]")
        attribute = surface[hit.end():close].strip()
        match = re.match(r"[A-Za-z_]\w*", attribute)
        if match is None or attribute[match.end():].lstrip().startswith("::"):
            return False
        if match.group() in {"cfg", "path", "allow", "warn", "deny", "forbid", "doc",
                              "deprecated", "must_use", "repr", "non_exhaustive", "inline"}:
            continue
        rows = [row for row in _FINITE_REVIEWED_STARLARK_TRAIT_ATTRIBUTES
                if row["module"] == scope and row["route"] == attribute]
        if len(rows) != 1:
            return False
        declarations = items.get(rows[0]["name"], ())
        if len(declarations) != 1 or declarations[0][0] != "trait":
            return False
        if _finite_reviewed_trait_attribute(model, scope, rows[0]["name"],
                                            declarations[0][2], method) is not True:
            return False
    return True


def _finite_single_derive_import_route(model, module, route, macro, method, visited=frozenset()):
    """An explicit macro import must not conceal an unproved glob type import."""
    key = (module, route)
    if key in visited or len(visited) >= 24 or model.resolve(module, route) != {macro}:
        return False
    visited = visited | {key}
    prefix, separator, name = route.rpartition("::")
    if separator:
        parents = model.resolve(module, prefix)
        if len(parents) != 1:
            return False
        scope = next(iter(parents))
        if scope.startswith("@external:"):
            return True
    else:
        scope, name = module, route
    record = _finite_module_namespace(model, scope)
    if record is None or not _finite_derive_import_scope_safe(model, scope, record, method):
        return False
    info, items, _ = record
    if items.get(name) or name in info["aliases"] or name in info["children"]:
        return False
    routes = info["uses"].get(name, ())
    return len(routes) == 1 and _finite_single_derive_import_route(
        model, scope, next(iter(routes)), macro, method, visited)


def _finite_source_namespace_safe(model,module,method,seen=frozenset(),budget=None):
    key=("namespace",module,method)
    if budget is None:budget=[0]
    if key in seen or len(seen)>=32 or budget[0]>=4096:return False
    budget[0]+=1;seen=seen|{key}
    record=_finite_module_namespace(model,module)
    if record is None:return False
    info,items,surface=record
    # An opaque namespace macro could create an extension trait or a derive.
    if re.search(r"\b[A-Za-z_]\w*(?:::\w+)*\s*!|#\s*!?\s*\[\s*(?:macro_use|no_implicit_prelude|cfg_attr)\b",surface):
        return False
    reviewed_derives = _finite_reviewed_derive_namespace(model, module, method)
    builtin={"Clone","Copy","Debug","Default","Eq","PartialEq","Ord","PartialOrd","Hash"}
    for attribute in re.finditer(r"#\s*!?\s*\[\s*([A-Za-z_]\w*)([^\]]*)\]",surface):
        name,body=attribute.groups()
        if body.lstrip().startswith("::"):return False
        if name=="derive":
            values={value.strip()for value in body.strip().strip("()").split(",")}
            if not values:return False
            if not values<=builtin and not reviewed_derives and not _finite_serde_namespace_attributes_safe(model,module,method):return False
        elif reviewed_derives and name in {"allocative", "error"}:
            continue
        elif name=="serde":
            if not _finite_serde_namespace_attributes_safe(model,module,method):return False
        elif name not in {"cfg","path","allow","warn","deny","forbid","doc","deprecated","must_use","repr","non_exhaustive"}:
            return False
    names=set(info["types"])|set(info["aliases"])|set(info["uses"])|set(info["children"])
    if names&builtin:
        if not (reviewed_derives and names & builtin == {"Debug"}
                and model.resolve(module, "Debug") == {"@external:std::fmt::Debug"}):
            return False
    for name in names:
        if not _finite_namespace_member_safe(model,module,name,method,seen,budget):return False
    for route in info["globs"]:
        targets=model.resolve(module,route)
        if len(targets)!=1:return False
        target=next(iter(targets))
        if target.startswith("@external:") or not _finite_source_namespace_safe(model,target,method,seen,budget):return False
    return True

def _finite_module_globs_safe(model,modules,code,method):
    matches=list(re.finditer(r"\buse\s+([^;]*\*)\s*;",code))
    if not matches:return True
    if not modules:return False
    for item in matches:
        # Local glob imports are outside this explicitly module-only contract.
        prefix=code[:item.start()]
        if prefix.count("{")!=prefix.count("}"):return False
        route=item.group(1).strip()
        if not re.fullmatch(r"(?:crate|self|super)(?:::[A-Za-z_]\w*)*::\*",route):return False
        for module in modules:
            targets=model.resolve(module,route[:-3])
            if len(targets)!=1:return False
            target=next(iter(targets))
            if target.startswith("@external:") or not _finite_source_namespace_safe(model,target,method):return False
    return True

def _finite_source_method_competes(fields,code,position,method,receiver=None):
    model=getattr(fields,"nominal_model",None)
    for declared,name in fields.associated_returns:
        if name!=method or not re.search(r"\b"+re.escape(declared)+r"\b",code):continue
        if declared==receiver:return True
        if declared=="Box" and not _local_route_is_unproved("Box",fields,code,position):
            # The standard container's unrelated inherent/trait implementation
            # is not an imported extension trait for a different receiver.
            continue
        identities=(list(getattr(fields,"nominal_identities",())) if declared=="AuthorityTarget" else
                    [identity for identity in getattr(model,"declarations",{}).get(model.original_name(declared),())
                     if model.tokens.get(identity)==declared]) if model is not None else []
        if len(identities)!=1:return True
        parent,_,member=identities[0].rpartition("::")
        record=_finite_module_namespace(model,parent)
        declarations=record[1].get(member,()) if record else ()
        if len(declarations)!=1 or declarations[0][0]=="trait":return True
    return False

def _scoped_annotation_type(annotation,target,code,position):
    """Self belongs to the exact lexical impl, including an inner impl."""
    if re.search(r"\bSelf\b",annotation):
        nominal=_impl_owner(code,position)
        if nominal is None:return None
        annotation=re.sub(r"\bSelf\b",nominal,annotation)
    return _type(annotation,target)

def _finite_pattern_deref_value(pattern,scrutinee,body,bindings,owner,fields):
    """A direct match-arm dereference retains its proved pointer payload."""
    variant=re.fullmatch(r"([\w:]+)::(\w+)\s*\(\s*(?:mut\s+)?([A-Za-z_]\w*)\s*\)",pattern.strip())
    deref=re.fullmatch(r"\*\s*([A-Za-z_]\w*)",body.strip())
    if variant is None or deref is None or deref.group(1)!=variant.group(3):return None
    declared=owner if variant.group(1)=="Self" else variant.group(1)
    if scrutinee!=declared:return None
    choices=getattr(fields,"enum_pointer_payloads",{}).get((declared,variant.group(2)),set())
    if len(choices)!=1 or None in choices:return None
    value=next(iter(choices))
    if bindings.get(variant.group(3))!=value or not _fully_proved_type(value):return None
    if (value,"deref") in fields.associated_returns:return None
    return value

def _finite_match_arm_returns(body, fields=None, code=""):
    """Discard only complete call-return statements or bare loop exits."""
    body=body.strip()
    for hit in re.finditer(r"\breturn\b", body):
        remainder=body[hit.end():].lstrip()
        if not remainder or remainder[0] in ";}":
            continue
        call=re.match(r"((?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*\(",remainder)
        if call is None:
            return False
        if (call.group(1) in {"Ok","Err"} and (fields is None
                or not _prelude_value_is_unshadowed(fields,code,call.group(1)))):
            return False
        # The complete return exits this function even when the callee's
        # result is opaque; it supplies no nominal receiver evidence.
        closing=_end(remainder,call.end()-1,"(",")")
        suffix=remainder[closing+1:].lstrip()
        if suffix and suffix[0] not in ";}":
            return False
    if body.startswith("{") and _end(body,0,"{","}")==len(body)-1:
        body=body[1:-1].strip()
        stack=[];start=0;statements=[]
        for at,char in enumerate(body):
            if char in "([{":stack.append(char)
            elif char in ")]}":
                if not stack or stack[-1]!={")":"(","]":"[","}":"{"}[char]:return False
                stack.pop()
            elif char==";" and not stack:
                statements.append(body[start:at].strip());start=at+1
        if stack:return False
        tail=body[start:].strip()
        if tail:statements.append(tail)
        if not statements:return False
        body=statements[-1]
    return body in {"break","continue"} or re.match(r"return(?:\s|$)",body) is not None

def _finite_marker_name_absent(model,module,name,seen=frozenset()):
    """Prove a prelude marker has no source/import/macro shadow."""
    if module in seen or len(seen)>=32:return False
    record=_finite_module_namespace(model,module)
    if record is None:return False
    info,items,surface=record
    if name in items or any(name in info[k]for k in ("types","aliases","uses","children")):return False
    root=model.modules.get(info["root"],{})
    root_source=model.sources.get(root.get("path",""),"")
    if re.search(r"#\s*!?\s*\[\s*(?:no_implicit_prelude|macro_use|cfg_attr)\b|\bmacro_rules\s*!|\binclude\s*!",surface+root_source):
        return False
    if re.search(r"\b[A-Za-z_]\w*(?:::\w+)*\s*!",surface):return False
    builtin={"Clone","Copy","Debug","Default","Eq","PartialEq","Ord","PartialOrd","Hash"}
    for attribute in re.finditer(r"#\s*!?\s*\[\s*([A-Za-z_]\w*)([^\]]*)\]",surface):
        kind,body=attribute.groups()
        if kind=="derive":
            values={value.strip()for value in body.strip().strip("()").split(",")}
            if not values or not values<=builtin:return False
        elif kind not in {"cfg","path","allow","warn","deny","forbid","doc","deprecated","must_use","repr","non_exhaustive"}:
            return False
    for route in info["globs"]:
        values=model.resolve(module,route)
        if len(values)!=1:return False
        target=next(iter(values))
        if target.startswith("@external:") or not _finite_marker_name_absent(model,target,name,seen|{module}):
            return False
    return True

def _finite_standard_marker(model,module,route):
    """Accept only the standard marker identity or an unshadowed prelude name."""
    markers={"Send","Sync","Sized","Unpin"}
    resolved=model.resolve(module,route)
    exact={"@external:"+prefix+"::marker::"+name for prefix in ("std","core")for name in markers}
    if len(resolved)==1 and next(iter(resolved)) in exact:return True
    if resolved:return False
    return route in markers and _finite_marker_name_absent(model,module,route)

def _finite_option_reassignments(code,function_start,position,assignments):
    """One explicit Some assignment may constrain a visible mutable None binding."""
    scope=code[function_start:position]
    candidates=[row for row in assignments
                if row[2] is None and row[3]=="None" and row[4] is None
                and re.match(r"let\s+mut\s+"+re.escape(row[1])+r"\b",scope[row[0]:])]
    if len(candidates)>8:return []
    result=[]
    for declared,name,_,_,_ in candidates:
        # Unknown rebinding patterns never inherit the outer variable's type.
        if sum(local==name for _,local,_,_,_ in assignments)!=1:continue
        rest=scope[declared:]
        if re.search(r"\|[^|;{}]*\b"+re.escape(name)+r"\b[^|;{}]*\|",rest):continue
        if re.search(r"&\s*mut\s+"+re.escape(name)+r"\b",rest):continue
        if re.search(r"!\s*[\(\[{][^;\n]*\b"+re.escape(name)+r"\b",rest):continue
        matches=[]
        for write in re.finditer(r"\b"+re.escape(name)+r"\s*=(?!=|>)",scope):
            if write.start()<=declared:continue
            before=scope[:write.start()].rstrip()
            if re.search(r"\blet(?:\s+mut)?$",before):continue
            if before.endswith((".",":","*","&")):continue
            matches.append(write)
        if len(matches)!=1:continue
        write=matches[0]
        original_scope=_scope_at(scope,declared)
        write_scope=_scope_at(scope,write.start())
        if write_scope[:len(original_scope)]!=original_scope:continue
        if _function_start(code,function_start+write.start())!=function_start:continue
        # An assignment inside an opaque closure is not this finite contract.
        opaque=False
        for opening in write_scope[len(original_scope):]:
            prefix=scope[max(0,opening-240):opening]
            if re.search(r"\|[^;{}]*\|\s*(?:->[^{}]+)?\s*$",prefix):
                opaque=True;break
        if opaque:continue
        parsed=next(_let_assignments("let "+scope[write.start():]),None)
        if parsed is None or parsed[0]!=0 or parsed[1]!=name or parsed[2] is not None:continue
        expression=parsed[3]
        if not re.match(r"Some\s*\(",expression):continue
        result.append((write.start(),name,None,expression,"OptionAssignment:"+str(declared)))
    return result

def _finite_local_macro_type_items(model,module,code,surface,info):
    """Classify only a local single-ident macro's explicit tuple struct item.
    This supplies a declaration kind, not expanded methods or caller evidence.
    """
    result={}
    if info["path"] in model.unproved_derive_paths():return result
    builtin={"Clone","Copy","Debug","Default","Eq","PartialEq","Ord","PartialOrd","Hash"}
    scopes={module,info["root"]}
    for scope in scopes:
        origin=model.modules.get(scope)
        if origin is None:return result
        if any(set(origin.get(kind,{}))&builtin for kind in ("types","aliases","uses","children")):
            return result
        if origin.get("globs"):return result
    definitions=list(re.finditer(r"\bmacro_rules\s*!\s*([A-Za-z_]\w*)\s*\{",surface))
    if len(definitions)>16:return result
    for definition in definitions:
        macro=definition.group(1)
        if sum(item.group(1)==macro for item in definitions)!=1:continue
        if any(macro in info.get(kind,{})for kind in ("types","aliases","uses","children")):continue
        anchor=max(surface.rfind(";",0,definition.start()),surface.rfind("}",0,definition.start()))
        if surface[anchor+1:definition.start()].strip():continue
        opening=definition.end()-1
        closing=_end(code,opening,"{","}")
        body=code[opening+1:closing]
        if len(body)>12000:continue
        arm=re.fullmatch(r"\s*\(\s*\$([A-Za-z_]\w*)\s*:\s*ident\s*\)\s*=>\s*(\{[\s\S]*\})\s*;?\s*",body)
        if arm is None:continue
        expansion=arm.group(2)
        if _end(expansion,0,"{","}")!=len(expansion)-1:continue
        parameter=arm.group(1);template=expansion[1:-1].strip()
        word=r"\$"+re.escape(parameter)+r"\b"
        if re.sub(word,"",template).count("$"):continue
        shape=re.match(r"((?:#\s*\[\s*derive\s*\([^\]]*\)\s*\]\s*)*)"
                       r"pub\s+struct\s+"+word+r"\s*\([^{};!$]*\)\s*;\s*"
                       r"impl\s+"+word+r"\s*\{",template)
        if shape is None:continue
        end=_end(template,shape.end()-1,"{","}")
        if template[end+1:].strip():continue
        if re.search(r"\b(?:trait|mod|use|type|extern|macro_rules)\b|!",template[shape.end():end]):continue
        if any(not set(part.strip()for part in hit.group(1).split(","))<=builtin
               for hit in re.finditer(r"#\s*\[\s*derive\s*\(([^)]*)\)\s*\]",shape.group(1))):continue
        calls=list(re.finditer(r"(?<![\w:])"+re.escape(macro)+r"\s*!\s*\(\s*([A-Za-z_]\w*)\s*\)\s*;",surface))
        if len(calls)>64:continue
        for call in calls:
            if call.start()<=closing:continue
            boundary=max(surface.rfind(";",0,call.start()),surface.rfind("}",0,call.start()))
            if surface[boundary+1:call.start()].strip():continue
            name=call.group(1)
            result.setdefault(name,[]).append(("struct","",""))
    return result

def _finite_tokio_select_value(expression,bindings,owner,fields,code,position):
    """A proved Tokio select with one unguarded, directly returned binding."""
    head=re.match(r"((?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*!\s*\{",expression)
    if head is None or not _external_function_is(head.group(1),"@external:tokio::select",fields,code,position):
        return None
    opening=head.end()-1;closing=_end(expression,opening,"{","}")
    if closing!=len(expression)-1:return None
    content=expression[opening+1:closing].lstrip()
    if content.startswith("biased;"):content=content[len("biased;"):]
    arms="{"+content+"}"
    records=list(_match_arm_ranges(arms,0,len(arms)-1))
    if not records:return None
    producing=[];cursor=1
    for left,arrow,begin,right in records:
        if arms[cursor:left].strip(" \t\r\n,") or right>=len(arms):return None
        header=arms[left:arrow].strip()
        pieces=_signature_parts(header)
        if not pieces or len(pieces)>2:return None
        branch=re.fullmatch(r"([^=]+?)\s*=\s*(.+)",pieces[0],re.S)
        if branch is None:return None
        if len(pieces)==2 and not re.fullmatch(r"if\s+.+",pieces[1],re.S):return None
        pattern,future=branch.groups();pattern=pattern.strip()
        body=arms[begin:right+1] if arms[begin:begin+1]=="{" else arms[begin:right]
        body=body.strip()
        if _finite_match_arm_returns(body,fields,code):
            cursor=right+1
            continue
        if (len(pieces)!=1 or not re.fullmatch(r"[a-z_][A-Za-z_0-9]*",pattern)
                or pattern in {"_","self"} or body!=pattern):
            return None
        # An identifier pattern must be a fresh binding, not an imported or
        # locally declared constant, variant, or macro-generated name.
        model=getattr(fields,"nominal_model",None)
        modules=_flat_source_modules(fields,code)
        if model is None or not modules:return None
        if re.search(r"\b(?:const|static)\s+"+re.escape(pattern)+r"\b|#\s*!?\s*\[\s*macro_use\b",code):
            return None
        for module in modules:
            record=_finite_module_namespace(model,module)
            if record is None:return None
            info,items,_=record
            if (info["globs"] or pattern in items or pattern in info["uses"]
                    or pattern in info["aliases"] or pattern in info["children"]):
                return None
        value=_expression_receiver_type(future,bindings,owner,fields,code,position)
        if value is None or not value.startswith("__Future<") or not value.endswith(">"):return None
        produced=value[9:-1]
        if not _fully_proved_type(produced):return None
        producing.append(produced)
        cursor=right+1
    if arms[cursor:len(arms)-1].strip(" \t\r\n,") or len(producing)!=1:return None
    return producing[0]

def _finite_field_alternative_receivers(code,position,target,owner,fields,receiver):
    """Exclude a target only after every known alternative proves disjoint."""
    if (receiver is None or not _fully_proved_type(owner)
            or getattr(fields,"_finite_field_choice_overrides",None)):
        return None
    function_start=_function_start(code,position)
    names=set(re.findall(r"\bself\s*\.\s*([A-Za-z_]\w*)",code[function_start:position]))
    ambiguous=[]
    for name in sorted(names):
        choices=_local_or_registered_field_choices(owner,name,fields,code)
        if choices is None or len(choices)<2:continue
        if not 2<=len(choices)<=4 or not all(
                value is not None and (value==target or value.startswith(("Nominal_","Foreign_")))
                and _fully_proved_type(value) for value in choices):
            return None
        ambiguous.append((name,choices))
    # Multiple varying fields require correlated configurations, which this
    # bounded rule deliberately does not infer or select.
    if len(ambiguous)!=1:return None
    name,choices=ambiguous[0]
    import copy
    results=set()
    for choice in sorted(choices):
        alternate=copy.copy(fields)
        alternate._finite_field_choice_overrides={(owner,name):choice}
        bindings=_bindings(code,position,target,owner,alternate)
        value=_extended_receiver_type(receiver,bindings,owner,alternate,code,position)
        if not _fully_proved_type(value):return None
        results.add(value)
    return results
def _finite_source_context_at(fields, code, position):
    """Recover one exact inline module scope from the normalized source."""
    model=getattr(fields,"nominal_model",None)
    if model is None or position is None or not 0<=position<len(code):
        return None
    # Synthetic expression buffers do not preserve the source byte offsets.
    if id(code) in getattr(fields,"_synthetic_origins",{}):
        return None
    locations=getattr(fields,"_flat_code_locations_v85",None)
    if locations is None:
        locations={}
        for path,variants in fields.nominal_variants.items():
            for number,variant in enumerate(variants):
                locations.setdefault(id(variant),[]).append((path,number))
        fields._flat_code_locations_v85=locations
    matches=[]
    for path,_ in locations.get(id(code),()):
        contexts=model.file_contexts.get(path,())
        source=model.sources[path]
        roots=[item for item in contexts if item[1]==0 and item[2]==len(source)]
        if not roots or len(roots)>4:
            return None
        def render(module,start,end,offset,depth):
            if depth>24:
                raise ValueError("inline module nesting exceeds finite scope")
            previous=getattr(model,"_resolution_overrides",{})
            previous_scope=getattr(model,"_resolution_scope",None)
            overrides=dict(previous)
            info=getattr(model,"_module_context_infos",{}).get((path,module,start,end))
            if info is None:
                raise ValueError("missing exact module context")
            overrides[module]=info
            model._resolution_overrides=overrides
            model._resolution_scope=(path,module,start,end)
            try:
                children=[item for item in contexts if item[0].startswith(module+"::")
                          and item[1]>=start and item[2]<=end]
                direct=[item for item in children if not any(other[1]<item[1] and other[2]>item[2] for other in children)]
                chunks=[];spans=[];cursor=start;size=0
                for child,a,b in sorted(direct,key=lambda item:item[1]):
                    if a<cursor or b<a or b>end:
                        raise ValueError("overlapping inline module contexts")
                    piece=_replace_target_tokens(model._normal_piece(module,source[cursor:a]),fields)
                    chunks.append(piece);size+=len(piece)
                    piece,child_spans=render(child,a,b,offset+size,depth+1)
                    chunks.append(piece);size+=len(piece);spans.extend(child_spans);cursor=b
                piece=_replace_target_tokens(model._normal_piece(module,source[cursor:end]),fields)
                chunks.append(piece);size+=len(piece)
                spans.append((module,offset,offset+size))
                return "".join(chunks),spans
            finally:
                model._resolution_overrides=previous
                model._resolution_scope=previous_scope
        for module,start,end in roots:
            try:
                normalized,spans=render(module,start,end,0,0)
            except (ValueError,KeyError,IndexError):
                return None
            if normalized!=code:
                continue
            containing=[item for item in spans if item[1]<=position<item[2]]
            if not containing:
                return None
            narrowest=min(item[2]-item[1] for item in containing)
            selected=[item for item in containing if item[2]-item[1]==narrowest]
            if len(selected)!=1:
                return None
            matches.append(selected[0])
    if not matches or len({(start,end) for _,start,end in matches})!=1:
        return None
    start,end=matches[0][1:]
    return tuple(sorted({module for module,_,_ in matches})),code[start:end],position-start
def _finite_declared_field_alias_choices(owner, choices, fields):
    """Resolve a field alias only in its nominal declaration's module."""
    model=getattr(fields,"nominal_model",None)
    if model is None or choices is None:
        return choices
    if owner=="AuthorityTarget":
        identities=getattr(fields,"nominal_identities",())
    else:
        identities=[identity for identity in model.declarations.get(model.original_name(owner),())
                    if model.tokens.get(identity)==owner]
    modules={identity.rpartition("::")[0] for identity in identities}
    if not modules or len(modules)>4:
        return choices
    wrappers=("__Option<","__Result<","__Future<","__Sequence<","__Mutex<",
              "__MutexGuard<","__TokioMutex<","__HashMap<")
    def expand(module,value,depth=0):
        if value is None or _fully_proved_type(value):
            return value
        if depth>12:
            return None
        for wrapper in wrappers:
            if value.startswith(wrapper) and value.endswith(">"):
                inner=expand(module,value[len(wrapper):-1],depth+1)
                return wrapper+inner+">" if inner is not None else None
        record=_finite_module_namespace(model,module)
        if record is None:
            return None
        info,items,_=record
        name=value.split("<",1)[0].strip()
        declarations=[row for row in items.get(name,()) if row[0]=="type"]
        if len(declarations)>1:
            return None
        if not declarations and name not in info["aliases"] and name not in info["uses"]:
            return value
        resolved=_expand_scoped_value(model,module,value)
        return _replace_target_tokens(resolved,fields) if resolved is not None else None
    return {expand(module,value) for module in modules for value in choices}


def _finite_format_import_is_disjoint(identity, method):
    """Only reviewed exact public kinds/trait method sets for two fmt methods."""
    if method not in {"debug_tuple", "field"}:
        return False
    non_traits = {
        "@external:std::fmt", "@external:std::fmt::Formatter",
        "@external:std::fmt::DebugTuple", "@external:std::borrow::Cow",
        "@external:std::sync::Arc", "@external:std::time::Duration",
        "@external:std::fs::File", "@external:std::sync::Mutex",
        "@external:std::sync::MutexGuard",
        "@external:std::any", "@external:std::cmp::Ordering",
        "@external:either::Either", "@external:num_bigint::BigInt",
        "@external:dupe::Clone_", "@external:dupe::Copy_", "@external:dupe::Dupe_",
        "@external:starlark_derive::ProvidesStaticType", "@external:starlark_derive::Coerce",
        "@external:starlark_derive::Trace", "@external:starlark_derive::UnpackValue",
        "@external:starlark_derive::Freeze",
        "@external:starlark_derive::StarlarkTypeRepr",
        "@external:pagable_derive::PagablePanic", "@external:thiserror::Error",
        "@external:aws_runtime::user_agent::ApiMetadata",
        "@external:aws_runtime::user_agent::AwsUserAgent",
        "@external:aws_runtime::user_agent::UserAgentInterceptor",
        "@external:aws_types::os_shim_internal::Env", "@external:http::Uri",
        "@external:aws_smithy_runtime_api::box_error::BoxError",
        "@external:aws_smithy_runtime_api::client::auth::AuthSchemeOptionResolverParams",
        "@external:aws_smithy_runtime_api::client::endpoint::EndpointFuture",
        "@external:aws_smithy_runtime_api::client::endpoint::EndpointResolverParams",
        "@external:aws_smithy_runtime_api::client::interceptors::context::InterceptorContext",
        "@external:aws_smithy_runtime_api::client::orchestrator::HttpRequest",
        "@external:aws_smithy_runtime_api::client::orchestrator::Metadata",
        "@external:aws_smithy_runtime_api::client::orchestrator::OrchestratorError",
        "@external:aws_smithy_runtime_api::client::orchestrator::SensitiveOutput",
        "@external:aws_smithy_runtime_api::client::result::ConnectorError",
        "@external:aws_smithy_runtime_api::client::result::SdkError",
        "@external:aws_smithy_runtime_api::client::retries::classifiers::RetryAction",
        "@external:aws_smithy_runtime_api::client::retries::classifiers::SharedRetryClassifier",
        "@external:aws_smithy_runtime_api::client::runtime_components::RuntimeComponentsBuilder",
        "@external:aws_smithy_runtime_api::client::runtime_plugin::SharedRuntimePlugin",
    }
    # Complete Self supertrait closures are standard markers/Debug, or
    # Error's Debug+Display and FromStr's Sized; none adds either method.
    disjoint_traits = {
        "@external:std::fmt::Debug", "@external:std::fmt::Display",
        "@external:serde::Serialize", "@external:serde::Serializer",
        "@external:erased_serde::Serialize",
        "@external:std::borrow::Borrow", "@external:core::borrow::Borrow",
        "@external:dupe::Dupe", "@external:dupe::IterDupedExt", "@external:dupe::OptionDupedExt",
        "@external:allocative::Allocative", "@external:equivalent::Equivalent",
        "@external:std::error::Error", "@external:std::str::FromStr",
        "@external:aws_smithy_runtime_api::client::endpoint::ResolveEndpoint",
        "@external:aws_smithy_runtime_api::client::retries::classifiers::ClassifyRetry",
        "@external:aws_smithy_runtime_api::client::runtime_plugin::RuntimePlugin",
    }
    return identity in non_traits or identity in disjoint_traits


def _finite_std_debug_tuple_return(value, name, fields, code, position):
    """The exact Formatter/DebugTuple chain, with visible competitors rejected."""
    identity = getattr(fields, "foreign_types", {}).get(value)
    if not ((identity == "@external:std::fmt::Formatter" and name == "debug_tuple")
            or (identity == "@external:std::fmt::DebugTuple" and name == "field")):
        return None
    model = getattr(fields, "nominal_model", None)
    modules = _flat_source_modules(fields, code)
    if not modules:
        context = _finite_source_context_at(fields, code, position)
        if context is None:
            return None
        modules, code, position = context
    if model is None or not modules:
        return None
    if re.search(r"\bfn\s+" + re.escape(name) + r"\b|\bmacro_rules\s*!|#\s*!?\s*\[\s*macro_use\b", code):
        return None
    if not all(_finite_source_namespace_safe(model, module, name) for module in modules):
        return None
    if not _finite_module_globs_safe(model, modules, code, name):
        return None
    if _finite_source_method_competes(fields, code, position, name, value):
        return None
    imports = _finite_visible_imports(code, position)
    if imports is None:
        return None
    for imported in imports:
        for route in re.finditer(r"\b(Foreign_[A-Za-z0-9_]+)((?:::[A-Za-z_]\w*)*)", imported.group(1)):
            resolved = fields.foreign_types.get(route.group(1))
            if resolved is None or not _finite_format_import_is_disjoint(resolved + route.group(2), name):
                return None
    if name == "field":
        return value
    found = [token for token, foreign in fields.foreign_types.items()
             if foreign == "@external:std::fmt::DebugTuple"]
    return found[0] if len(found) == 1 else None

def _finite_container_import_is_disjoint(identity, method):
    """Exact reviewed imports for the protected Mutex/Option return chain."""
    if method not in {"lock","try_lock","take","as_ref","as_mut"}:
        return False
    non_traits = {
        "@external:std::collections::BTreeSet", "@external:std::collections::HashSet",
        "@external:std::sync::Arc", "@external:std::sync::Mutex",
        "@external:std::sync::OnceLock", "@external:std::sync::atomic::AtomicI64",
        "@external:std::time::Instant", "@external:std::path::Path",
        "@external:std::path::PathBuf", "@external:std::ffi::CString",
        "@external:std::fs", "@external:std::fs::File", "@external:std::fs::OpenOptions",
        "@external:tokio::sync::Mutex", "@external:tokio::sync::MutexGuard",
        "@external:tokio::sync::Notify", "@external:tokio::sync::mpsc",
        "@external:tokio::sync::watch", "@external:tokio_util::sync::CancellationToken",
        "@external:sqlx::QueryBuilder", "@external:sqlx::Sqlite",
        "@external:sqlx::SqliteConnection", "@external:sqlx::SqlitePool",
        "@external:serde_json::Value", "@external:uuid::Uuid", "@external:sha2::Sha256",
    }
    # Full public method sets and their Self supertraits were inspected.
    # No associated-type bound is treated as an extra trait on Self.
    disjoint_traits = {
        "@external:sqlx::Connection", "@external:sqlx::Row", "@external:sha2::Digest",
        "@external:std::os::fd::AsRawFd", "@external:std::os::fd::FromRawFd",
        "@external:std::os::unix::ffi::OsStrExt", "@external:std::os::unix::fs::MetadataExt",
    }
    return identity in non_traits or identity in disjoint_traits


def _finite_pin_project_type_items(model, module, code, surface, info):
    """Kinds from bounded macro inputs; opaque item generation remains unknown."""
    result = {}
    current = module
    visited = set()
    while current and current not in visited:
        visited.add(current)
        contexts = [(key, value) for key, value in getattr(model, "_module_context_infos", {}).items()
                    if key[1] == current]
        if len(contexts) != 1:
            return {}
        (path, _, start, end), scope_info = contexts[0]
        scope = model.sources[path][start:end]
        if scope_info.get("globs") or re.search(r"#\s*!?\s*\[[^\]]*\bmacro_use\b|\bmacro_rules\s*!|\binclude\s*!|\buse\s+[^;]*\binclude\b", scope):
            return {}
        scope_surface = _finite_namespace_surface(scope)
        if scope_surface is None:
            return {}
        for attribute in re.finditer(r"#\s*!?\s*\[", scope_surface):
            end = _end(scope_surface, attribute.end() - 1, "[", "]")
            value = scope_surface[attribute.end():end].strip()
            name = re.match(r"[A-Za-z_]\w*", value)
            if name is None or value[name.end():].lstrip().startswith("::"):
                return {}
            if name.group() == "cfg_attr":
                if not re.fullmatch(r"cfg_attr\s*\(\s*docsrs\s*,\s*feature\s*\(\s*doc_cfg\s*\)\s*\)", value):
                    return {}
            elif name.group() not in {"cfg", "allow", "warn", "deny", "forbid", "doc", "path"}:
                return {}
        for hit in re.finditer(r"\b([A-Za-z_]\w*(?:\s*::\s*[A-Za-z_]\w*)*)\s*!\s*([({\[])", scope_surface):
            route = re.sub(r"\s+", "", hit.group(1))
            if scope[:hit.start()].rstrip().endswith("]"):
                return {}
            if model.resolve(current, route) != {"@external:pin_project_lite::pin_project"}:
                return {}
            opening = hit.end() - 1
            closer = {"(": ")", "{": "}", "[": "]"}[scope[opening]]
            close = _end(scope, opening, scope[opening], closer)
            inner = scope[opening + 1:close]
            declaration = re.match(r"\s*(#\s*\[\s*project\s*=\s*[A-Za-z_]\w*\s*\]\s*)?"
                                   r"(?:pub(?:\([^)]*\))?\s+)?(struct|enum)\s+([A-Za-z_]\w*)\s*\{", inner)
            if declaration is None:
                return {}
            project, kind, name = declaration.groups()
            if project and kind != "enum":
                return {}
            end = _end(inner, declaration.end() - 1, "{", "}")
            if inner[end + 1:].strip():
                return {}
            body = inner[declaration.end():end]
            if any(value.strip() != "pin" for value in re.findall(r"#\s*!?\s*\[([^\]]*)\]", body)):
                return {}
            if current == module and kind == "struct":
                result.setdefault(name, []).append(("struct", "", ""))
        if "::" not in current:
            break
        current = current.rsplit("::", 1)[0]
    return result




def _finite_glob_derive_origin(model, modules):
    """Prove a definition-site Clone macro name without importing trait methods."""
    if not modules:
        return False
    builtin = {"Clone", "Copy", "Debug", "Default", "Eq", "PartialEq", "Ord", "PartialOrd", "Hash"}
    inert = {"cfg", "path", "allow", "warn", "deny", "forbid", "doc",
             "deprecated", "must_use", "repr", "non_exhaustive"}
    for module in modules:
        # This additional proof requires a real, unique registration. Retained
        # histories have their own registered module graph; an orphan stays unknown.
        if "::@file:" in module or module not in model.modules:
            return False
        if not _finite_marker_name_absent(model, module, "Clone"):
            return False
        root = model.modules[module]["root"]
        scope = module
        visited = set()
        while True:
            if scope in visited or len(visited) >= 32:
                return False
            visited.add(scope)
            record = _finite_module_namespace(model, scope)
            if record is None:
                return False
            _, _, surface = record
            # Textual macros and opaque attributes in an ancestor can inject a
            # derive name. Named imports alone do not import their defining namespace.
            if re.search(r"\b[A-Za-z_]\w*(?:::\w+)*\s*!|#\s*!?\s*\[\s*(?:macro_use|no_implicit_prelude|cfg_attr)\b", surface):
                return False
            for attribute in re.finditer(r"#\s*!?\s*\[\s*([A-Za-z_]\w*)([^\]]*)\]", surface):
                name, body = attribute.groups()
                if body.lstrip().startswith("::"):
                    return False
                if name == "derive":
                    values = {part.strip() for part in body.strip().strip("()").split(",")}
                    if not values or not values <= builtin:
                        return False
                    if any(model.resolve(scope, item) for item in values):
                        return False
                elif name not in inert:
                    return False
            if scope == root:
                break
            parent, separator, _ = scope.rpartition("::")
            if not separator or parent not in model.modules:
                return False
            scope = parent
    return True

def _finite_open_import_is_disjoint(identity, method):
    """Exact reviewed kinds and full trait method sets for file extensions."""
    if method not in {"mode", "recursive", "custom_flags", "share_mode", "access_mode"}:
        return False
    # These imports name declarations, not their defining namespaces or traits.
    if identity in {
        "@external:std::fs::OpenOptions", "@external:std::ffi::OsString",
        "@external:std::os::fd::OwnedFd", "@external:std::os::unix::net::UnixStream",
        "@external:tempfile::NamedTempFile", "@external:rand::rngs::OsRng",
        "@external:http::HeaderMap", "@external:http::HeaderName",
        "@external:http::HeaderValue",
    }:
        return True
    # anyhow::Context has only context/with_context and an empty sealed
    # supertrait. rand::RngCore reexports the four-method rand_core trait,
    # which has no supertrait. Neither method set contains a file extension.
    return identity in {"@external:anyhow::Context", "@external:rand::RngCore"}


def _finite_serde_namespace_attributes_safe(model, module, method):
    """Prove the bounded Serde derive output envelope and its macro origins."""
    if method not in {"mode", "recursive", "custom_flags", "share_mode", "access_mode"}:
        return False
    builtin = {"Clone", "Copy", "Debug", "Default", "Eq", "PartialEq", "Ord", "PartialOrd", "Hash"}
    inert = {"cfg", "path", "allow", "warn", "deny", "forbid", "doc",
             "deprecated", "must_use", "repr", "non_exhaustive"}
    known = {"@external:serde::Serialize", "@external:serde::Deserialize"}
    if module not in model.modules or "::@file:" in module:
        return False
    root = model.modules[module]["root"]
    scope = module
    visited = set()
    found = False
    while True:
        if scope in visited or len(visited) >= 32:
            return False
        visited.add(scope)
        record = _finite_module_namespace(model, scope)
        if record is None:
            return False
        info, _, surface = record
        # Unknown item macros, aliases of include!, and textual macro imports
        # can introduce a competing derive or extension trait.
        if re.search(r"\b[A-Za-z_]\w*(?:::\w+)*\s*!|#\s*!?\s*\[\s*(?:macro_use|no_implicit_prelude|cfg_attr)\b", surface):
            return False
        groups = []
        for group in re.finditer(
            r"((?:\s*#\s*\[[^\]]*\])+)\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum)\s+[A-Za-z_]\w*",
            surface,
        ):
            attributes = list(re.finditer(r"#\s*\[\s*([A-Za-z_]\w*)([^\]]*)\]", group.group(1)))
            serde_derive = False
            for attribute in attributes:
                kind, body = attribute.groups()
                if body.lstrip().startswith("::"):
                    return False
                if kind != "derive":
                    continue
                if not re.fullmatch(r"\s*\([^()]*\)\s*", body):
                    return False
                values = [part.strip() for part in body.strip()[1:-1].split(",") if part.strip()]
                if not values:
                    return False
                for value in values:
                    if not re.fullmatch(r"(?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*", value):
                        return False
                    resolved = model.resolve(scope, value)
                    if value in builtin and not resolved:
                        continue
                    if len(resolved) != 1 or next(iter(resolved)) not in known:
                        return False
                    serde_derive = True
            if serde_derive:
                groups.append((group.start(1), group.end(1)))
                found = True
        for attribute in re.finditer(r"#\s*!?\s*\[\s*([A-Za-z_]\w*)([^\]]*)\]", surface):
            name, body = attribute.groups()
            if body.lstrip().startswith("::"):
                return False
            if name == "derive":
                values = {value.strip() for value in body.strip().strip("()").split(",") if value.strip()}
                if values and values <= builtin and not any(model.resolve(scope, value) for value in values):
                    continue
                if not any(start <= attribute.start() < end for start, end in groups):
                    return False
            elif name == "serde":
                # The exact macro declares this helper attribute. It is accepted
                # only on that same derived item and for these observed options.
                if not any(start <= attribute.start() < end for start, end in groups):
                    return False
                if not re.fullmatch(r"\s*\((?:\s*(?:deny_unknown_fields|(?:tag|rename)\s*=\s*)\s*,?)+\)\s*", body):
                    return False
            elif name not in inert:
                return False
        if scope == root:
            break
        parent, separator, _ = scope.rpartition("::")
        if not separator or parent not in model.modules:
            return False
        scope = parent
    return found
