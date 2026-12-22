#!/usr/bin/env python3
"""Read-only package byte/tree verification; no Git writes, builds or target access."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
BASE_TREE = "c0caa3c8e69863fd07a7a773ba7b1040a2a9fe9c"
FINAL_TREE = "a9011dbff2edebe2866be063923230df76f92f05"
CODEX_TREE = "39f0429c4a4d630cc5ae7ed99b8725ee638d4987"
PHYSICAL_TREE = "0557677a9e8316062b4730a47a41d51101951d0f"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_json(relative):
    return json.loads((ROOT / relative).read_bytes())


def rows(value):
    result = {}
    for row in value["entries"]:
        path = pathlib.PurePosixPath(row["path"])
        assert not path.is_absolute() and ".." not in path.parts and str(path) == row["path"]
        assert row["path"] not in result
        assert row["mode"] in ("100644", "100755", "120000", "160000")
        result[row["path"]] = {key: row[key] for key in ("mode", "sha", "type")}
    return result


def tree(entries):
    root = {}
    for path, row in entries.items():
        node = root
        parts = path.split("/")
        for part in parts[:-1]:
            child = node.setdefault(part, {})
            assert isinstance(child, dict)
            node = child
        assert parts[-1] not in node
        node[parts[-1]] = (row["mode"], row["sha"], row["type"])

    def walk(node):
        values = []
        for name, item in node.items():
            if isinstance(item, dict):
                mode, oid, kind = "40000", walk(item), "tree"
            else:
                mode, oid, kind = item
            values.append((name, mode, oid, kind))
        values.sort(key=lambda item: (item[0] + ("/" if item[3] == "tree" else "")).encode())
        body = b"".join(
            (mode + " " + name).encode() + b"\0" + bytes.fromhex(oid)
            for name, mode, oid, kind in values
        )
        return hashlib.sha1(b"tree " + str(len(body)).encode() + b"\0" + body).hexdigest()

    return walk(root)


def verify():
    raw_freeze = (ROOT / "candidate/FREEZE.json").read_bytes()
    assert sha(raw_freeze) == "d49e86698170c978b616daf65391a920fa017a44a1669239874583be38998223"
    freeze = json.loads(raw_freeze)
    base = rows(read_json("inventory/MAIN_FULL_TREE_MANIFEST.json"))
    expected = rows(read_json("inventory/CANDIDATE_FULL_TREE_MANIFEST.json"))
    assert len(base) == 17333 and len(expected) == 17454
    assert tree(base) == BASE_TREE
    actual = dict(base)
    before_count = exact_count = 0
    changes = freeze["changed_paths"]
    assert len(changes) == 138 and len({row["path"] for row in changes}) == 138
    for change in changes:
        path = change["path"]
        before = change["before"]
        if before is None:
            assert path not in base and change["decision"] == "add"
        else:
            data = (ROOT / "candidate/before" / path).read_bytes()
            assert len(data) == before["bytes"] and sha(data) == before["sha256"]
            assert blob(data) == before["git_blob"] == base[path]["sha"]
            assert change["decision"] == "modify"
            before_count += 1
        data = (ROOT / "candidate/after" / path).read_bytes()
        after = change["after"]
        assert len(data) == after["bytes"] and sha(data) == after["sha256"]
        assert blob(data) == after["git_blob"]
        actual[path] = {"mode": change["mode"], "sha": blob(data), "type": "blob"}
        exact_count += int(change["old_candidate_exact"])
    assert before_count == 17 and exact_count == 136
    assert actual == expected and tree(actual) == FINAL_TREE
    codex = {path[9:]: row for path, row in actual.items() if path.startswith("codex-rs/")}
    assert len(codex) == 10538 and tree(codex) == CODEX_TREE
    physical = rows(read_json("control/EXECUTION_SOURCE_MANIFEST.json"))
    assert len(physical) == 13291 and tree(physical) == PHYSICAL_TREE
    assert all(actual[path] == row for path, row in physical.items())
    patch = (ROOT / "candidate/MAIN_PORT_CANDIDATE.patch").read_bytes()
    assert len(patch) == 1300306
    assert sha(patch) == "ab14bb061fe09b16143ab4811f30bbd7432720f509404e4d1bb41b0b9a641589"
    return {
        "schema": "hepta.main-port.source-overlay-byte-identity.v1",
        "package_byte_and_metadata_check_passed": True,
        "after_files": len(changes), "before_files": before_count,
        "old_candidate_exact_files": exact_count,
        "base_tree": BASE_TREE, "conceptual_candidate_tree": FINAL_TREE,
        "candidate_codex_tree": CODEX_TREE, "physical_execution_tree": PHYSICAL_TREE,
        "unchanged_base_file_bytes_read_by_this_checker": False,
        "full_main_worktree_materialized_by_this_checker": False,
        "rust_build_or_test_executed": False, "gate_qualified": False,
        "git_objects_index_refs_written": False, "target_accessed": False,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
