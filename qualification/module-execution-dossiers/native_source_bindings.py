"""Observe registered native sources in the actual committed checkout.

Manifest blob IDs describe historical observations. Current identity comes from
Git HEAD, its tree and the bytes inspected here; neither proves product use.
"""

import hashlib
import io
import json
import re
import subprocess
import tokenize
from pathlib import Path
from typing import Any


class BindingError(ValueError):
    """A registered source cannot be bound to this committed checkout."""


def git(root: Path, *args: str) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, timeout=30
    )
    if result.returncode:
        raise BindingError("native binding Git read failed: " + " ".join(args))
    return result.stdout


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def rust_code(source: str) -> str:
    """Mask comments/literals for bounded navigation, preserving brace positions."""
    out = list(source)
    raw = re.compile(r'(?:br|cr|r)(#{0,255})"')
    char = re.compile(r"'(?:\\(?:u\{[0-9A-Fa-f_]+\}|x[0-9A-Fa-f]{2}|.)|[^'\\\n])'")
    index = 0
    while index < len(source):
        end = None
        if source.startswith("//", index):
            end = source.find("\n", index)
            if end < 0:
                end = len(source)
        elif source.startswith("/*", index):
            end, depth = index + 2, 1
            while end < len(source) and depth:
                if source.startswith("/*", end):
                    depth += 1
                    end += 2
                elif source.startswith("*/", end):
                    depth -= 1
                    end += 2
                else:
                    end += 1
            if depth:
                raise BindingError("unterminated Rust block comment")
        else:
            literal = raw.match(source, index)
            if literal:
                closing = '"' + literal.group(1)
                finish = source.find(closing, literal.end())
                if finish < 0:
                    raise BindingError("unterminated Rust raw string")
                end = finish + len(closing)
            elif source[index] == '"':
                end = index + 1
                while end < len(source):
                    if source[end] == "\\":
                        end += 2
                    elif source[end] == '"':
                        end += 1
                        break
                    else:
                        end += 1
                else:
                    raise BindingError("unterminated Rust string")
            elif source[index] == "'":
                literal = char.match(source, index)
                if literal:
                    end = literal.end()
        if end is None:
            index += 1
        else:
            out[index:end] = ["\n" if ch == "\n" else " " for ch in source[index:end]]
            index = end
    return "".join(out)


def identifiers(path: Path, data: bytes) -> set[str]:
    source = data.decode("utf-8")
    if path.suffix == ".py":
        return {
            token.string
            for token in tokenize.generate_tokens(io.StringIO(source).readline)
            if token.type == tokenize.NAME
        }
    if path.suffix == ".rs":
        return set(re.findall(r"\b[A-Za-z_]\w*\b", rust_code(source)))
    # Exclude comments and quoted strings from observed-identifier checks.
    # Compiler/native tests, rather than this structural check, own API validity.
    quoted = r"'(?:\\.|[^'\\\n])*'" if path.suffix != ".rs" else r"'(?:\\.|[^'\\])'"
    source = re.sub(
        r'//[^\n]*|/\*[\s\S]*?\*/|(?:br|r)(?P<marks>#+)"[\s\S]*?"(?P=marks)'
        r'|"(?:\\.|[^"\\])*"|' + quoted,
        " ",
        source,
    )
    return set(re.findall(r"\b[A-Za-z_]\w*\b", source))


def mask_rust_macro_tokens(source: str) -> str:
    """Hide unexpanded token trees after comments and literals have been masked.

    Function-like macros, definitions and attribute arguments are not visible
    item declarations. Generated methods require separate compiler evidence.
    """
    identifier = r"(?:r#)?[^\W\d]\w*"
    pattern = re.compile(
        rf"(?<!\w)(?:(?P<definition>macro_rules\s*!\s*{identifier}"
        rf"|macro\s+{identifier})|{identifier}\s*!|#\s*!?(?=\s*\[))"
        r"\s*(?P<opening>[({\[])"
    )
    pairs = {"(": ")", "[": "]", "{": "}"}

    def tree_end(start):
        closing = []
        for index in range(start, len(source)):
            token = source[index]
            if token in pairs:
                closing.append(pairs[token])
            elif token in ")]}":
                if not closing or closing.pop() != token:
                    raise BindingError("mismatched Rust macro token-tree delimiter")
                if not closing:
                    return index + 1
        raise BindingError("unterminated Rust macro token tree")

    out, index = list(source), 0
    while match := pattern.search(source, index):
        end = tree_end(match.start("opening"))
        # `macro name(args) { body }` has two adjacent token trees.
        if (match.group("definition") or "").split()[:1] == ["macro"] and match.group(
            "opening"
        ) == "(":
            body = end
            while body < len(source) and source[body].isspace():
                body += 1
            if source[body : body + 1] != "{":
                raise BindingError("Rust macro definition is missing its body")
            end = tree_end(body)
        out[match.start() : end] = [
            "\n" if ch == "\n" else " " for ch in source[match.start() : end]
        ]
        index = end
    return "".join(out)


def entrypoint_exists(path: Path, data: bytes, symbol: str) -> bool:
    """Observe atomic names or inherent Rust Owner::method declarations.

    Qualified methods must occur directly inside the named inherent impl, not
    merely as unrelated identifiers, nested helpers or macro tokens. This remains source
    navigation; cfg selection, type checking and product execution need their
    separate native tests.
    """
    if not isinstance(symbol, str):
        return False
    if symbol.isidentifier():
        return symbol in identifiers(path, data)
    qualified = re.fullmatch(r"([A-Za-z_]\w*)::([A-Za-z_]\w*)", symbol)
    if path.suffix != ".rs" or qualified is None:
        return False
    owner, method = qualified.groups()
    source = mask_rust_macro_tokens(rust_code(data.decode("utf-8")))
    pattern = (
        rf"\bimpl(?:\s*<[^{{}};]*>)?\s+{re.escape(owner)}\b"
        r"(?:\s*<[^{};]*>)?(?:\s+where\b[^{};]*)?\s*\{"
    )
    for implementation in re.finditer(pattern, source):
        direct, depth = [], 1
        for token in source[implementation.end() :]:
            if token == "{":
                depth += 1
            elif token == "}":
                depth -= 1
                if depth == 0:
                    break
            direct.append(token if depth == 1 and token != "}" else " ")
        if depth:
            raise BindingError("unterminated Rust impl")
        if re.search(
            rf"\bfn\s+{re.escape(method)}\b(?:\s*<[^{{}};]*>)?\s*\(", "".join(direct)
        ):
            return True
    return False


def observe_native_bindings(
    root: Path, rows: list[dict[str, Any]], expected_modules: list[str]
) -> dict[str, Any]:
    """Bind each registered path, owner and observed symbol to one actual HEAD."""
    root = root.resolve()
    if (
        Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve()
        != root
    ):
        raise BindingError("complete repository root required")
    source = git(root, "rev-parse", "HEAD").decode().strip()
    tree = git(root, "rev-parse", source + "^{tree}").decode().strip()
    registry_path = "docs/modules/SOURCE_BINDINGS.json"
    registry_data = git(root, "show", f"{source}:{registry_path}")
    if (root / registry_path).read_bytes() != registry_data:
        raise BindingError("uncommitted module ownership registry")
    ownership = {
        row["module"]: row["declaredRoots"]
        for row in json.loads(registry_data)["bindings"]
    }
    if (
        any(not isinstance(row, dict) for row in rows)
        or [row.get("module") for row in rows] != expected_modules
        or len(set(expected_modules)) != len(expected_modules)
    ):
        raise BindingError("native binding module coverage mismatch")
    observations = []
    for row in rows:
        module, relative = row["module"], row.get("path")
        historical, symbols = row.get("blobSha"), row.get("exports")
        if (
            not isinstance(relative, str)
            or Path(relative).is_absolute()
            or ".." in Path(relative).parts
            or not isinstance(historical, str)
            or re.fullmatch(r"[0-9a-f]{40}", historical) is None
            or not isinstance(symbols, list)
            or not symbols
            or any(
                not isinstance(symbol, str) or not symbol.isidentifier()
                for symbol in symbols
            )
        ):
            raise BindingError(f"{module}: invalid native binding row")
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not any(
            path.is_relative_to((root / owned).resolve())
            for owned in ownership.get(module, [])
        ):
            raise BindingError(
                f"{module}: source outside declared module roots: {relative}"
            )
        data = path.read_bytes()
        if data != git(root, "show", f"{source}:{relative}"):
            raise BindingError(f"{module}: uncommitted native source: {relative}")
        missing = set(symbols) - identifiers(path, data)
        if missing:
            raise BindingError(
                f"{module}: missing native symbols in {relative}: {sorted(missing)}"
            )
        observations.append(
            {
                "module": module,
                "path": relative,
                "blobSha": git_blob(data),
                "historicalBlobSha": historical,
                "exports": symbols,
            }
        )
    if git(root, "rev-parse", "HEAD").decode().strip() != source:
        raise BindingError("checkout changed during native source observation")
    return {
        "sourceSha": source,
        "sourceTree": tree,
        "observations": observations,
        "consumerCallsitesProved": False,
        "productExecutionProved": False,
    }
