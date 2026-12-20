"""Read every fixed-tree blob and index syntax and cell-related Rust structure.

This program executes no repository code. Syntax records are a source census,
not a compiler, macro expansion, type checker, or behavioral qualification.
"""

import argparse
import ast
import collections
import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import time
import tomllib
from pathlib import Path

import tree_sitter
import tree_sitter_rust

TARGET = re.compile(
    r"NeuronOwner|CellUpdatePort|CellRole|SharedEncoderDriver|MemoryCellModelPortV1"
    r"|accumulate_plasticity|accumulate_temporal_credit|sparse_tick"
    r"|objective_frozen_credit|PopulationOwner|CellOwner|LearningRule"
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def field(node, name):
    value = node.child_by_field_name(name)
    return value.text.decode() if value is not None else None


def preceding_attributes(node):
    rows = []
    sibling = node.prev_named_sibling
    while sibling is not None and sibling.type in {
        "attribute_item",
        "line_comment",
        "block_comment",
    }:
        if sibling.type == "attribute_item":
            rows.append(sibling.text.decode())
        sibling = sibling.prev_named_sibling
    return list(reversed(rows))


def ancestry(node):
    rows = []
    while node is not None:
        if node.type in {"mod_item", "impl_item", "function_item", "trait_item"}:
            rows.append(
                {
                    "kind": node.type,
                    "name": field(node, "name"),
                    "type": field(node, "type"),
                    "trait": field(node, "trait"),
                    "attributes": preceding_attributes(node),
                }
            )
        node = node.parent
    return list(reversed(rows))


def rust_index(parser, data):
    tree = parser.parse(data)
    stack = [tree.root_node]
    counts = collections.Counter()
    errors, declarations, calls, mentions = [], [], [], []
    while stack:
        node = stack.pop()
        counts[node.type] += 1
        if node.type == "ERROR" or node.is_missing:
            errors.append(
                {
                    "kind": node.type,
                    "line": node.start_point.row + 1,
                    "column": node.start_point.column + 1,
                    "end_line": node.end_point.row + 1,
                    "missing": node.is_missing,
                }
            )
        if node.type in {"impl_item", "trait_item", "struct_item", "enum_item"}:
            declaration = {
                "kind": node.type,
                "line": node.start_point.row + 1,
                "name": field(node, "name"),
                "type": field(node, "type"),
                "trait": field(node, "trait"),
                "attributes": preceding_attributes(node),
            }
            if node.type == "impl_item" or TARGET.search(json.dumps(declaration)):
                declaration["ancestry"] = ancestry(node.parent)
                declarations.append(declaration)
        if node.type == "call_expression":
            name = field(node, "function") or ""
            if TARGET.search(name):
                calls.append(
                    {
                        "line": node.start_point.row + 1,
                        "function": name,
                        "ancestry": ancestry(node.parent),
                    }
                )
        if node.type in {
            "identifier",
            "type_identifier",
            "scoped_identifier",
            "scoped_type_identifier",
        }:
            name = node.text.decode()
            if TARGET.search(name):
                mentions.append(
                    {"line": node.start_point.row + 1, "kind": node.type, "name": name}
                )
        stack.extend(reversed(node.named_children))
    raw = []
    for number, line in enumerate(data.decode().splitlines(), 1):
        names = sorted(set(TARGET.findall(line)))
        if names:
            raw.append({"line": number, "targets": names})
    return {
        "has_error": tree.root_node.has_error,
        "errors": errors,
        "functions": counts["function_item"],
        "traits": counts["trait_item"],
        "impls": counts["impl_item"],
        "macro_invocations": counts["macro_invocation"],
        "declarations": declarations,
        "target_calls": calls,
        "target_identifiers": mentions,
        "raw_target_lines": raw,
    }


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--git-dir", type=Path, required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.head):
        raise ValueError("full immutable Git commit required")
    args.output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    environment = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    git = ["git", "--git-dir", str(args.git_dir.resolve())]
    listing = subprocess.run(
        git + ["ls-tree", "-r", "-z", "--full-tree", args.head],
        capture_output=True,
        check=True,
        env=environment,
    ).stdout
    rows = []
    for line in listing.split(b"\0"):
        if not line:
            continue
        meta, raw_path = line.split(b"\t", 1)
        mode, kind, oid = meta.decode().split()
        rows.append(
            {
                "mode": mode,
                "kind": kind,
                "git_blob": oid,
                "path": raw_path.decode("utf-8"),
            }
        )
    blobs = [row for row in rows if row["kind"] == "blob"]
    payload = ("\n".join(row["git_blob"] for row in blobs) + "\n").encode()
    response = subprocess.run(
        git + ["cat-file", "--batch"],
        input=payload,
        capture_output=True,
        check=True,
        env=environment,
    ).stdout
    parser = tree_sitter.Parser(tree_sitter.Language(tree_sitter_rust.language()))
    files, syntax, rust = [], [], []
    cursor = 0
    for number, row in enumerate(blobs, 1):
        end = response.index(b"\n", cursor)
        header = response[cursor:end].decode().split()
        if header[:2] != [row["git_blob"], "blob"]:
            raise ValueError("missing or mismatched Git object: " + row["path"])
        size = int(header[2])
        cursor = end + 1
        data = response[cursor : cursor + size]
        cursor += size
        if response[cursor : cursor + 1] != b"\n":
            raise ValueError("invalid batch object boundary")
        cursor += 1
        oid = hashlib.sha1(b"blob " + str(size).encode() + b"\0" + data).hexdigest()
        if oid != row["git_blob"]:
            raise ValueError("Git content identity differs")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        item = dict(
            row,
            bytes=size,
            sha256=digest(data),
            utf8=text is not None,
            lines=(len(text.splitlines()) if text is not None else None),
        )
        files.append(item)
        suffix = Path(row["path"]).suffix
        if text is not None and row["mode"] != "120000":
            record = {"path": row["path"], "sha256": item["sha256"], "language": suffix}
            try:
                if suffix == ".rs":
                    details = rust_index(parser, data)
                    rust.append(dict(record, **details))
                    record["status"] = (
                        "GRAMMAR_ERROR" if details["has_error"] else "PARSED"
                    )
                    record["error_count"] = len(details["errors"])
                elif suffix == ".py":
                    ast.parse(text, filename=row["path"])
                    record["status"] = "PARSED"
                elif suffix == ".toml":
                    tomllib.loads(text)
                    record["status"] = "PARSED"
                elif suffix == ".json":
                    json.loads(text)
                    record["status"] = "PARSED"
                else:
                    record = None
            except (SyntaxError, ValueError) as error:
                record["status"] = "GRAMMAR_ERROR"
                record["error"] = f"{type(error).__name__}: {error}"
            if record is not None:
                syntax.append(record)
        if number % 1000 == 0:
            print(json.dumps({"blobs_read": number}), flush=True)
    if cursor != len(response):
        raise ValueError("unexpected bytes after final Git object")
    write(args.output / "FILES.json", files)
    write(args.output / "SYNTAX.json", syntax)
    write(args.output / "RUST_STRUCTURE.json", rust)
    counts = collections.Counter((r["language"], r["status"]) for r in syntax)
    summary = {
        "schema": "hepta.fixed-tree-source-census.v1",
        "head": args.head,
        "tree_listing_sha256": digest(listing),
        "tracked_entries": len(rows),
        "blobs_read": len(files),
        "unique_blobs": len({r["git_blob"] for r in files}),
        "non_blob_entries": [row for row in rows if row["kind"] != "blob"],
        "total_bytes": sum(r["bytes"] for r in files),
        "utf8_files": sum(r["utf8"] for r in files),
        "utf8_lines": sum(r["lines"] or 0 for r in files),
        "syntax_counts": [
            {"language": k[0], "status": k[1], "count": v}
            for k, v in sorted(counts.items())
        ],
        "rust_functions": sum(r["functions"] for r in rust),
        "rust_impls": sum(r["impls"] for r in rust),
        "rust_target_call_sites": sum(len(r["target_calls"]) for r in rust),
        "tool_versions": {
            x: importlib.metadata.version(x)
            for x in ["tree-sitter", "tree-sitter-rust"]
        },
        "parser_script_sha256": digest(Path(__file__).read_bytes()),
        "wall_seconds": time.perf_counter() - start,
        "scope": "all tracked blobs read; Rust/Python/TOML/JSON syntax and selected Rust source structure",
        "limits": [
            "no code execution or compilation",
            "no Rust macro expansion or name/type resolution",
            "attributes retained, cfg combinations not evaluated",
            "a grammar finding can be an intentional fixture or parser version mismatch",
            "source census does not establish behavioral correctness or full manual semantic review",
        ],
    }
    summary["outputs"] = {
        p.name: digest(p.read_bytes()) for p in args.output.iterdir() if p.is_file()
    }
    write(args.output / "SUMMARY.json", summary)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
