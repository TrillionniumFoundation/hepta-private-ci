#!/usr/bin/env python3
"""Inventory literal Rust module reachability, without compilation or qualification.

Reads immutable Git blobs. All cfg alternatives are retained. Macro expansion,
generated modules and inline-module directory semantics need manual follow-up.
"""
import argparse
import collections
import json
import posixpath
import re
import subprocess
import tomllib
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args])


def norm(*parts):
    return posixpath.normpath(posixpath.join(*parts))


def read_blobs(oids):
    ordered = list(dict.fromkeys(oids))
    data = subprocess.run(["git", "cat-file", "--batch"],
                          input=("\n".join(ordered) + "\n").encode(),
                          stdout=subprocess.PIPE, check=True).stdout
    result, cursor = {}, 0
    for oid in ordered:
        end = data.index(b"\n", cursor)
        actual, kind, length = data[cursor:end].split()
        assert actual.decode() == oid and kind == b"blob"
        length, cursor = int(length), end + 1
        result[oid] = data[cursor:cursor + length].decode("utf-8", errors="replace")
        cursor += length + 1
    return result


LITERAL = re.compile(r"//[^\n]*|/\*|(?:br|r)\#*\"|b?\"|'(?:\\.|[^\\'\n])'")
MOD = re.compile(r"\bmod\s+([A-Za-z_][A-Za-z_0-9]*)\s*;")
INCLUDE = re.compile(r"\binclude\s*!\s*\(")


def mask_literals(text):
    """Preserve offsets/newlines but exclude comments and embedded source strings."""
    chunks, cursor = [], 0
    while match := LITERAL.search(text, cursor):
        begin, end = match.span()
        token = match.group()
        if token == "/*":
            depth = 1
            while depth:
                opening, closing = text.find("/*", end), text.find("*/", end)
                if closing < 0:
                    end = len(text)
                    break
                if 0 <= opening < closing:
                    depth, end = depth + 1, opening + 2
                else:
                    depth, end = depth - 1, closing + 2
        elif token.startswith(('r', 'br')):
            terminator = '"' + '#' * token.count('#')
            closing = text.find(terminator, end)
            end = len(text) if closing < 0 else closing + len(terminator)
        elif token.endswith('"'):
            while True:
                closing = text.find('"', end)
                if closing < 0:
                    end = len(text)
                    break
                slash = closing - 1
                while slash >= begin and text[slash] == '\\':
                    slash -= 1
                end = closing + 1
                if (closing - slash - 1) % 2 == 0:
                    break
        chunks.extend((text[cursor:begin], re.sub(r"[^\n]", " ", text[begin:end])))
        cursor = end
    chunks.append(text[cursor:])
    return "".join(chunks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", default="HEAD")
    parser.add_argument("--before", default="651d4f14b456de6fad7a12f8cef55c2d0bcda503")
    parser.add_argument("--merge", default="0fc372b25f383d25154414779d0cb57e5d0159d9")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    snapshot = git("rev-parse", args.snapshot).decode().strip()
    tree = {}
    for entry in git("ls-tree", "-rz", snapshot).split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            _mode, kind, oid = meta.split()
            if kind == b"blob":
                tree[path.decode()] = oid.decode()
    added = [p for p in git("diff", "--name-only", "--diff-filter=A", args.before,
                           args.merge).decode().splitlines() if p.endswith(".rs")]

    def crate_for(path):
        parent = posixpath.dirname(path)
        while parent:
            if parent + "/Cargo.toml" in tree:
                return parent
            parent = posixpath.dirname(parent)
        return None

    crates = sorted({crate_for(p) for p in added} - {None})
    sources = {p: oid for p, oid in tree.items()
               if p.endswith(".rs") and any(p.startswith(c + "/") for c in crates)}
    configs = {p: tree[p] for c in crates for p in (c + "/Cargo.toml", c + "/BUILD.bazel")
               if p in tree}
    blobs = read_blobs([*sources.values(), *configs.values()])
    roots = collections.defaultdict(list)
    for crate in crates:
        manifest = tomllib.loads(blobs[tree[crate + "/Cargo.toml"]])
        package = manifest.get("package", {})

        def root(path, kind, declaration):
            path = norm(crate, path)
            if path in sources:
                roots[path].append({"kind": kind, "declaration": declaration})

        lib = manifest.get("lib", {})
        if lib or package.get("autolib", True):
            root(lib.get("path", "src/lib.rs"), "lib", crate + "/Cargo.toml")
        if package.get("autobins", True):
            root("src/main.rs", "bin", "Cargo automatic main")
        build = package.get("build", "build.rs")
        if isinstance(build, str):
            root(build, "build", crate + "/Cargo.toml")
        for kind, folder, auto in (("bin", "src/bin", "autobins"),
                                   ("test", "tests", "autotests"),
                                   ("example", "examples", "autoexamples"),
                                   ("bench", "benches", "autobenches")):
            for target in manifest.get(kind, []):
                if "path" in target:
                    root(target["path"], kind, crate + "/Cargo.toml")
                elif "name" in target:
                    for suffix in (target["name"] + ".rs", target["name"] + "/main.rs"):
                        root(folder + "/" + suffix, kind, crate + "/Cargo.toml")
                    if kind == "bin" and target["name"] == package.get("name"):
                        root("src/main.rs", kind, crate + "/Cargo.toml")
            if package.get(auto, True):
                prefix = crate + "/" + folder + "/"
                for path in sources:
                    if path.startswith(prefix):
                        remainder = path[len(prefix):].split("/")
                        if len(remainder) == 1 or (len(remainder) == 2 and remainder[1] == "main.rs"):
                            root(folder + "/" + "/".join(remainder), kind, "Cargo automatic target")
        bazel = crate + "/BUILD.bazel"
        if bazel in configs:
            text = re.sub(r"(?m)^\s*#.*$", "", blobs[tree[bazel]])
            for path in re.findall(r'crate_root\s*=\s*"([^"]+\.rs)"', text):
                root(path, "bazel_crate_root", bazel)

    outgoing, incoming, unresolved = collections.defaultdict(list), collections.defaultdict(list), []
    for source, oid in sources.items():
        text = blobs[oid]
        code = mask_literals(text)
        parent, stem = posixpath.dirname(source), posixpath.basename(source)[:-3]
        default = parent if stem in ("lib", "main", "mod") or source in roots else parent + "/" + stem

        def edge(target, line, kind, declaration):
            target = norm(target)
            if target in sources:
                item = {"source": source, "target": target, "line": line,
                        "kind": kind, "declaration": declaration.strip()}
                outgoing[source].append(item)
                incoming[target].append(item)
                return True
            return False

        for match in MOD.finditer(code):
            start = match.start()
            boundary = max(code.rfind(char, 0, start) for char in ";{}")
            paths = []
            for attr in re.finditer(r"\bpath\s*=", code[boundary + 1:start]):
                literal = re.match(r'\s*"([^"]+)"', text[boundary + 1 + attr.end():start])
                if literal:
                    paths.append(literal.group(1))
            name, line = match.group(1), text.count("\n", 0, start) + 1
            candidates = ([norm(parent, path) for path in paths] if paths else
                          [norm(base, name + suffix) for base in dict.fromkeys((default, parent))
                           for suffix in (".rs", "/mod.rs")])
            found = [edge(path, line, "path_attribute" if paths else "literal_mod", match.group())
                     for path in dict.fromkeys(candidates)]
            if not any(found):
                unresolved.append({"source": source, "line": line, "module": name,
                                   "candidates": candidates})
        for match in INCLUDE.finditer(code):
            index, depth = match.end(), 1
            while index < len(code) and depth:
                depth += (code[index] == "(") - (code[index] == ")")
                index += 1
            body = text[match.end():index - 1]
            strings = re.findall(r'"([^"\n]*)"', body)
            target = None
            if len(strings) == 1 and strings[0].endswith(".rs"):
                target = norm(parent, strings[0])
            elif strings and strings[0] == "CARGO_MANIFEST_DIR":
                target = norm(crate_for(source), "".join(strings[1:]).lstrip("/"))
            if target:
                edge(target, text.count("\n", 0, match.start()) + 1, "literal_include", body)

    witness = {p: {"root": p, "root_kinds": sorted({r["kind"] for r in declarations}), "edges": []}
               for p, declarations in roots.items()}
    queue = collections.deque(roots)
    while queue:
        source = queue.popleft()
        for declaration in outgoing[source]:
            target = declaration["target"]
            if target not in witness:
                before = witness[source]
                witness[target] = {"root": before["root"], "root_kinds": before["root_kinds"],
                                   "edges": before["edges"] + [declaration]}
                queue.append(target)
    reachable_blobs = collections.defaultdict(list)
    for path in witness:
        reachable_blobs[sources[path]].append(path)
    rows = []
    for path in added:
        rescue = "/rollup-rescue/" in path
        counterpart = path.replace("/rollup-rescue/", "/") if rescue else None
        rows.append({"path": path, "crate": crate_for(path), "snapshot_blob": tree.get(path),
                     "rescue": rescue, "literal_reachable": path in witness,
                     "witness": witness.get(path), "incoming": incoming[path],
                     "exact_reachable_copies": [p for p in reachable_blobs[tree.get(path)] if p != path],
                     "canonical_counterpart": counterpart if counterpart in tree else None,
                     "counterpart_same_blob": bool(counterpart in tree and tree.get(path) == tree[counterpart])})
    summary = {"introduced_rust": len(rows), "scanned_rust": len(sources), "declared_roots": len(roots),
               "reachable_current_files": len(witness),
               "introduced_literal_reachable": sum(r["literal_reachable"] for r in rows),
               "introduced_unrooted": sum(not r["literal_reachable"] for r in rows),
               "introduced_rescue": sum(r["rescue"] for r in rows),
               "rescue_exact_canonical_duplicates": sum(r["rescue"] and r["counterpart_same_blob"] for r in rows),
               "unresolved_literal_mod_declarations": len(unresolved)}
    report = {"snapshot": snapshot, "introduced_by": {"before": args.before, "merge": args.merge},
              "method": "Conservative literal mod/path/include graph over declared Cargo and Bazel roots; all cfg alternatives retained. No macro expansion, compilation, runtime or qualification claim.",
              "limits": "Inline-module directory semantics, generated modules and expanded macros require manual review. A reachable file is not evidence that its API is used or its feature works.",
              "scope": {"affected_crates": crates, "cross_crate_limit": "Crates with no introduced file are not traversed. A cross-crate module outside this source inventory requires manual review."},
              "summary": summary, "introduced_files": rows, "unresolved_literal_modules": unresolved,
              "reachable_current_files": sorted(witness)}
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
