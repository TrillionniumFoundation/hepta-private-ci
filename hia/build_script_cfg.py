"""Scoped, fail-closed configuration evidence for HIA build-script dependencies.

This supports literal include! and outer #[path] modules. A conditional source
edge must be inside an inline module or directly carry cfg on include!/path.
Other guarded constructs containing source edges are refused. This is not a
general Rust parser or authentication against a cooperating owner changing all
source, products and receipts together. Cargo feature evidence is associated
with the existing Lease's source/tool identity; opaque Cargo rustc/path u64
fields are preserved, not independently decoded into compiler or source hashes.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re


RECEIPT_SCHEMA = "codex.hia.direct-build-script.v1"
EVIDENCE_SCHEMA = "codex.hia.build-script-cfg.v1"
RECEIPT_SUFFIX = ".hia-rustc-invocation.json"
FEATURE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*")


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def decode(raw):
    def fields(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate build-script configuration field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=fields)


def tokens(text):
    """Keep literals opaque; comments and literal contents cannot add Rust edges."""
    result, index = [], 0
    while index < len(text):
        if text[index].isspace():
            index += 1
            continue
        if text.startswith("//", index):
            end = text.find("\n", index)
            index = len(text) if end < 0 else end + 1
            continue
        if text.startswith("/*", index):
            depth, index = 1, index + 2
            while depth and index < len(text):
                if text.startswith("/*", index):
                    depth, index = depth + 1, index + 2
                elif text.startswith("*/", index):
                    depth, index = depth - 1, index + 2
                else:
                    index += 1
            require(depth == 0, "unterminated Rust helper comment")
            continue
        raw = re.match(r'(r|br|cr)(#*)"', text[index:])
        if raw:
            start = index + raw.end()
            end = text.find('"' + raw[2], start)
            require(end >= 0, "unterminated Rust helper raw string")
            result.append(("string" if raw[1] == "r" else "literal",
                           text[start:end]))
            index = end + 1 + len(raw[2])
            continue
        prefix = 1 if text[index:index + 2] in ('b"', 'c"') else 0
        if text[index + prefix:index + prefix + 1] == '"':
            start, end = index + prefix, index + prefix + 1
            while end < len(text):
                if text[end] == "\\":
                    end += 2
                elif text[end] == '"':
                    break
                else:
                    end += 1
            require(end < len(text), "unterminated Rust helper string")
            result.append(("encoded" if not prefix else "literal", text[start:end + 1]))
            index = end + 1
            continue
        char = re.match(r"'(?:\\(?:[nrt0\\'\" ]|x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]+\})|[^'\\\n])'", text[index:])
        if char:
            result.append(("literal", char[0]))
            index += char.end()
            continue
        raw_identifier = re.match(r"r#([A-Za-z_][A-Za-z0-9_]*)", text[index:])
        if raw_identifier:
            result.append(("word", raw_identifier[1]))
            index += raw_identifier.end()
            continue
        word = re.match(r"[A-Za-z_][A-Za-z0-9_]*", text[index:])
        if word:
            result.append(("word", word[0]))
            index += word.end()
        else:
            result.append(("punctuation", text[index]))
            index += 1
    return result


def literal(token):
    if token[0] == "string":
        return token[1]
    require(token[0] == "encoded", "Rust dependency requires a literal string")
    try:
        result = json.loads(token[1])
    except (ValueError, TypeError) as error:
        raise ValueError("unsupported Rust dependency string escape") from error
    require(isinstance(result, str), "invalid Rust dependency string")
    return result


def group_end(items, start):
    closing = {"(": ")", "[": "]", "{": "}"}
    require(items[start][1] in closing, "expected Rust helper token group")
    stack = [closing[items[start][1]]]
    for index in range(start + 1, len(items)):
        if items[index][0] != "punctuation":
            continue
        value = items[index][1]
        if value in closing:
            stack.append(closing[value])
        elif value in (")", "]", "}"):
            require(stack and value == stack.pop(), "unbalanced Rust helper token groups")
            if not stack:
                return index
    raise ValueError("unterminated Rust helper token group")


def has_dependency(items):
    for index in range(len(items)):
        if items[index:index + 2] == [("word", "include"), ("punctuation", "!")]:
            return True
        if items[index:index + 2] == [("punctuation", "#"), ("punctuation", "[")]:
            if index + 2 < len(items) and items[index + 2] in (("word", "path"), ("word", "cfg_attr")):
                return True
        if (index + 2 < len(items) and items[index] == ("word", "mod")
                and items[index + 1][0] == "word" and items[index + 2] == ("punctuation", ";")):
            return True
    return False


def predicate(items):
    values = [item[1] for item in items]
    if len(items) == 3 and values[:2] == ["feature", "="]:
        feature = literal(items[2])
        require(FEATURE.fullmatch(feature), "unsupported cfg feature spelling")
        return ("feature", feature)
    if len(items) >= 3 and values[0] in ("all", "any", "not") and values[1] == "(":
        require(group_end(items, 1) == len(items) - 1, "unsupported cfg expression")
        children, start, index = [], 2, 2
        while index < len(items) - 1:
            if values[index] in ("(", "[", "{") and items[index][0] == "punctuation":
                index = group_end(items, index) + 1
                continue
            if values[index] == ",":
                require(index > start, "empty cfg argument")
                children.append(predicate(items[start:index]))
                start = index + 1
            index += 1
        if start < len(items) - 1:
            children.append(predicate(items[start:-1]))
        require(values[0] != "not" or len(children) == 1, "cfg not requires one argument")
        return (values[0], tuple(children))
    raise ValueError("unsupported cfg guard on a Rust helper dependency")


def enabled(condition, features):
    kind, value = condition
    if kind == "feature":
        return value in features
    if kind == "all":
        return all(enabled(child, features) for child in value)
    if kind == "any":
        return any(enabled(child, features) for child in value)
    return not enabled(value[0], features)


def source_edges(text):
    items, edges = tokens(text), []

    def scan(part, inherited=(), depth=0):
        index = 0
        while index < len(part):
            if part[index][0] in ("string", "encoded", "literal"):
                index += 1
                continue
            guards, path = [], None
            while index < len(part) and part[index] == ("punctuation", "#"):
                inner = index + 1 < len(part) and part[index + 1][1] == "!"
                opening = index + 2 if inner else index + 1
                require(opening < len(part) and part[opening][1] == "[", "unsupported Rust helper attribute")
                end = group_end(part, opening)
                attribute = part[opening + 1:end]
                name = attribute[0][1] if attribute else ""
                if name == "cfg_attr":
                    raise ValueError("unsupported cfg_attr on a Rust helper source")
                if name in ("cfg", "path"):
                    require(not inner, "unsupported inner guard/path on a Rust helper source")
                if name == "cfg":
                    require(len(attribute) >= 3 and attribute[1][1] == "("
                            and group_end(attribute, 1) == len(attribute) - 1,
                            "unsupported cfg attribute")
                    guards.append(attribute[2:-1])
                elif name == "path":
                    require(path is None and len(attribute) == 3 and attribute[1][1] == "=",
                            "unsupported Rust path attribute")
                    path = literal(attribute[2])
                index = end + 1
            if index >= len(part):
                require(not guards and path is None, "orphan Rust helper dependency attribute")
                return
            start = index
            if part[index] == ("word", "pub"):
                index += 1
                if index < len(part) and part[index][1] == "(":
                    index = group_end(part, index) + 1
            module = (index + 2 < len(part) and part[index] == ("word", "mod")
                      and part[index + 1][0] == "word")
            include = index + 1 < len(part) and part[index:index + 2] == [("word", "include"), ("punctuation", "!")]
            if module and part[index + 2][1] == "{":
                require(path is None, "inline Rust path modules are unsupported")
                end = group_end(part, index + 2)
                body = part[index + 3:end]
                if has_dependency(body):
                    conditions = inherited + tuple(predicate(guard) for guard in guards)
                    scan(body, conditions, depth + 1)
                index = end + 1
                continue
            if module and part[index + 2][1] == ";":
                require(path is not None and depth == 0, "implicit or nested Rust path modules are unsupported")
                edges.append((path, inherited + tuple(predicate(guard) for guard in guards)))
                index += 3
                continue
            require(path is None, "Rust path attribute does not identify a supported module")
            if include:
                opening = index + 2
                require(opening < len(part) and part[opening][1] == "(", "unsupported Rust include syntax")
                end = group_end(part, opening)
                body = part[opening + 1:end]
                if len(body) == 2 and body[-1][1] == ",":
                    body = body[:-1]
                require(len(body) == 1, "dynamic Rust helper include is unsupported")
                edges.append((literal(body[0]), inherited + tuple(predicate(guard) for guard in guards)))
                index = end + 1
                continue
            if guards:
                # Refuse an over-approximation rather than guess where an unknown
                # guarded Rust expression/item ends. The current guarded runtime
                # call has no source dependencies in the enclosing remainder.
                require(not has_dependency(part[start:]),
                        "unsupported guarded construct contains Rust helper dependencies")
                return
            index = start
            if part[index] == ("word", "macro_rules"):
                require(not has_dependency(part[index:]),
                        "Rust helper dependencies inside macro definitions are unsupported")
            if index + 2 < len(part) and part[index + 1][1] == "!" and part[index + 2][1] in ("(", "[", "{"):
                end = group_end(part, index + 2)
                require(not has_dependency(part[index + 3:end]),
                        "Rust helper dependencies inside opaque macro input are unsupported")
                index = end + 1
                continue
            if part[index][0] == "punctuation" and part[index][1] in ("(", "[", "{"):
                end = group_end(part, index)
                scan(part[index + 1:end], inherited, depth + (part[index][1] == "{"))
                index = end + 1
            else:
                index += 1
    scan(items)
    return edges


class Closure:
    def __init__(self, repo, owner):
        self.repo, self.owner, self.graph = repo, owner, {}
        self._visit((repo / owner).resolve(strict=True))

    def _visit(self, path):
        if path in self.graph:
            return
        require(path.is_relative_to(self.repo), "build helper escapes the frozen source")
        self.graph[path] = []
        for relative, guards in source_edges(path.read_text()):
            child = (path.parent / relative).resolve(strict=True)
            require(child.is_relative_to(self.repo), "build helper escapes the frozen source")
            self.graph[path].append((child, guards))
            self._visit(child)

    @property
    def conditional(self):
        return any(guards for edges in self.graph.values() for _, guards in edges)

    def paths(self, features=None):
        require(features is not None or not self.conditional,
                "conditional HIA build script lacks actual configuration evidence")
        features, found = set(features or ()), set()

        def visit(path):
            if path in found:
                return
            found.add(path)
            for child, guards in self.graph[path]:
                if all(enabled(guard, features) for guard in guards):
                    visit(child)
        visit((self.repo / self.owner).resolve(strict=True))
        return found


def feature_list(value):
    require(isinstance(value, list) and all(isinstance(item, str) and FEATURE.fullmatch(item) for item in value)
            and value == sorted(set(value)), "invalid or noncanonical active feature list")
    return value


def compiler_record(tools, name):
    require(isinstance(tools, dict), "configuration evidence requires the bound compiler")
    path = tools.get("rustc") if name == "rustc" else tools.get("tools", {}).get(name)
    row = tools.get("files", {}).get(path)
    require(isinstance(path, str) and Path(path).is_absolute() and isinstance(row, dict)
            and type(row.get("bytes")) is int and row["bytes"] > 0
            and isinstance(row.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
            "configuration evidence compiler identity is missing")
    return {"path": path, "bytes": row["bytes"], "sha256": row["sha256"]}


def fingerprint_path(dep_name):
    parts = PurePosixPath(dep_name).parts
    require(".." not in parts and len(parts) >= 4 and parts[-3] == "build",
            "unsupported Cargo build-script configuration layout")
    match = re.fullmatch(r"build_script_build-([0-9a-f]{16})\.d", parts[-1])
    require(match and parts[-2].endswith("-" + match[1]),
            "Cargo build-script configuration unit differs")
    return str(PurePosixPath(*parts[:-3], ".fingerprint", parts[-2], "build-script-build-script-build.json"))


def receipt_path(binary):
    return binary + RECEIPT_SUFFIX


def configuration_paths(dep_name, binary):
    candidates = [("rustc-invocation", receipt_path(binary))]
    try:
        candidates.append(("cargo-fingerprint", fingerprint_path(dep_name)))
    except ValueError:
        pass
    return candidates


def unique_configuration(files, dep_name, binary):
    candidates = [(kind, path) for kind, path in configuration_paths(dep_name, binary) if path in files]
    require(len(candidates) == 1, "conditional HIA build script lacks unambiguous actual configuration evidence")
    return candidates[0]


def checked_text(path, text, files):
    require(isinstance(path, str) and not PurePosixPath(path).is_absolute() and ".." not in PurePosixPath(path).parts,
            "configuration witness path escapes the target")
    require(isinstance(text, str), "configuration witness raw bytes are missing")
    raw = text.encode()
    row = files.get(path)
    require(isinstance(row, dict) and row.get("bytes") == len(raw) and row.get("sha256") == digest(raw)
            and "link" not in row, "configuration witness bytes differ from frozen target")
    return {"bytes": len(raw), "sha256": digest(raw)}


def direct_argv(compiler, source_root, target, owner, binary, features):
    require(owner.startswith("codex-rs/"), "direct build-script owner is outside the Rust workspace")
    return [compiler["path"], owner.removeprefix("codex-rs/"), "--edition=2024",
            "--crate-name", "build_script_build", "--emit=dep-info,link",
            "-o", str(Path(target) / binary),
            *[word for feature in feature_list(list(features))
              for word in ("--cfg", 'feature="' + feature + '"')]]


def configuration_record(kind, path, text, *, files, tools, identity, owner,
                         dep_name, dep_text, binary, source_root, target):
    require(kind in ("cargo-fingerprint", "rustc-invocation"), "unknown build-script configuration evidence")
    raw_record = checked_text(path, text, files)
    compiler = compiler_record(tools, "rustc")
    data = decode(text)
    require(isinstance(data, dict), "configuration witness must be an object")
    bound = {"owner": owner, "source_root": source_root, "dep_info": dep_name,
             "dep_info_sha256": digest(dep_text.encode()), "binary": binary,
             "binary_sha256": files[binary]["sha256"], "compiler": compiler,
             "identity_sha256": digest(canonical(identity))}
    cargo = None
    if kind == "cargo-fingerprint":
        require(path == fingerprint_path(dep_name), "Cargo fingerprint belongs to another build-script unit")
        require(isinstance(data.get("features"), str) and isinstance(data.get("declared_features"), str),
                "Cargo fingerprint lacks feature configuration")
        features = feature_list(decode(data["features"]))
        declared = feature_list(decode(data["declared_features"]))
        require(set(features) <= set(declared), "Cargo enabled undeclared feature configuration")
        flags = data.get("rustflags")
        require(isinstance(flags, list) and all(isinstance(flag, str) for flag in flags)
                and not any(flag == "--cfg" or flag.startswith(("--cfg=", "@")) for flag in flags),
                "unsupported Cargo rustflags configuration override")
        expected_local = [{"CheckDepInfo": {"dep_info": str(PurePosixPath(path).with_name(
            "dep-build-script-build-script-build")), "checksum": False}}]
        require(data.get("local") == expected_local
                and data["local"][0]["CheckDepInfo"]["checksum"] is False,
                "Cargo fingerprint local unit binding differs")
        require(binary == str(PurePosixPath(dep_name).with_suffix("")),
                "Cargo fingerprint executable binding differs")
        cargo = compiler_record(tools, "cargo")
    else:
        require(path == receipt_path(binary) and data.get("schema") == RECEIPT_SCHEMA,
                "direct compiler invocation receipt differs")
        argv = data.get("argv")
        require(isinstance(argv, list) and len(argv) >= 8 and all(isinstance(arg, str) for arg in argv),
                "direct compiler invocation argv is missing")
        tail, features = argv[8:], []
        require(len(tail) % 2 == 0, "direct compiler invocation cfg arguments differ")
        for index in range(0, len(tail), 2):
            match = re.fullmatch(r'feature="([A-Za-z0-9_][A-Za-z0-9_.+-]*)"', tail[index + 1])
            require(tail[index] == "--cfg" and match, "unsupported direct compiler cfg argument")
            features.append(match[1])
        feature_list(features)
        wanted = {**bound, "schema": RECEIPT_SCHEMA, "cwd": str(Path(source_root) / "codex-rs"),
                  "target": target, "argv": direct_argv(compiler, source_root, target, owner, binary, features),
                  "returncode": 0}
        require(type(data.get("returncode")) is int and data == wanted,
                "direct invocation configuration binding differs")
    return {"schema": EVIDENCE_SCHEMA, "kind": kind, "path": path, "raw": text,
            **raw_record, **bound, "cargo": cargo, "features": features}


def read_configuration(target, dep_name, binary, **arguments):
    paths = configuration_paths(dep_name, binary)
    inventory = [(kind, path) for kind, path in paths if path in arguments["files"]]
    actual = [(kind, path) for kind, path in paths
              if (target / path).exists() or (target / path).is_symlink()]
    require(actual == inventory, "configuration witness inventory differs from the actual target")
    kind, path = unique_configuration(arguments["files"], dep_name, binary)
    require((target / path).is_file() and not (target / path).is_symlink(),
            "configuration witness must be a regular target file")
    return configuration_record(kind, path, (target / path).read_text(), target=str(target),
                                dep_name=dep_name, binary=binary, **arguments)


def replay_configuration(record, **arguments):
    require(isinstance(record, dict), "conditional HIA build script lacks actual configuration evidence")
    kind, path = unique_configuration(arguments["files"], arguments["dep_name"], arguments["binary"])
    require((record.get("kind"), record.get("path")) == (kind, path),
            "recorded configuration witness differs from the unique frozen candidate")
    expected = configuration_record(kind, path, record.get("raw"), **arguments)
    require(record == expected, "recorded build-script configuration evidence differs")
    return expected
