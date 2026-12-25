"""One same-commit compile-time data addition to the exact warm checkout."""
import json
import os
import byte_inputs as bio
from byte_inputs import require, check_time, read_file, file_identity, blob_id, write_new
import worker_inputs as inputs

COMMIT = "3681dd297fe6b30b1bd27ca13b20e4d78c5ab655"
RELATIVE = "docs/modules/MODULES.json"
PIN = {"bytes": 60117, "sha256": "be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5"}
GIT_BLOB = "e4a5965a06b0af917130bd929158e714684a91bc"
SELECTION_PIN = {"bytes": 769, "sha256": "7507375948b2bcf04070ae77599ec71c0b5748bc251bb1599bbc73c8d5ca40a4"}
CATALOG_PIN = {"mode": "100644", "bytes": 14778,
    "sha256": "1372843a06d3aaefaad74b6adcd22a5720189e8f43f35cb59c26c336e6cd56fd"}
STATE = {"schema": "ndu.worker.same-commit-compile-resource.v1",
    "commit": COMMIT, "path": RELATIVE, "pin": PIN, "git_blob": GIT_BLOB,
    "started": False, "write_completed": False, "readback_completed": False,
    "after_completed": False, "files_added": 0, "bytes_written": 0,
    "directories_created": [], "before_tree_files": None, "after_tree_files": None,
    "first_error": None, "IO": []}


def add(prior, expected, deadline):
    inputs.INPUTS["compile_resource"] = STATE
    before_io = dict(bio.IO)
    try:
        require(not STATE["started"], "single_create_only_resource_addition")
        STATE["started"] = True
        selection_pin, selection_raw, _ = read_file(
            bio.SOURCE / "SOURCE_SELECTION.json", deadline, SELECTION_PIN["bytes"], keep=True)
        require(selection_pin == SELECTION_PIN and
                prior["source_before"][str(bio.ROOT / "source_v1/SOURCE_SELECTION.json")] ==
                SELECTION_PIN, "original_actual_source_selection_pin")
        selection = json.loads(selection_raw)
        require(selection["commit"] == COMMIT and selection["selectors"] == [".cargo", "codex-rs"] and
                selection["files"] == 10451 and selection["bytes"] == 110200544,
                "same_original_commit_and_omitted_docs_selection")
        require(len(expected) == 10460 and sum(v["bytes"] for v in expected.values()) == 110331776 and
                expected["codex-rs/hepta-fleet/src/module_catalog.rs"] == CATALOG_PIN and
                RELATIVE not in expected, "exact_warm_tree_before_resource")
        STATE["before_tree_files"] = len(expected)
        observed, data, _ = read_file(bio.SOURCE / "MODULES.json", deadline, PIN["bytes"], keep=True)
        require(observed == PIN and blob_id(data) == GIT_BLOB, "same_commit_full_resource_bytes")
        target = inputs.TREE / RELATIVE
        require(inputs.TREE.resolve(strict=True) == inputs.TREE and
                not os.path.lexists(inputs.TREE / "docs") and not os.path.lexists(target),
                "create_only_root_docs_resource")
        successor = dict(expected)
        successor[RELATIVE] = dict(PIN, mode="100644")
        require(len(successor) == 10461 and sum(v["bytes"] for v in successor.values()) == 110391893,
                "exact_resource_successor_tree_count_bytes")
        for directory in (inputs.TREE / "docs", inputs.TREE / "docs/modules"):
            check_time(deadline)
            directory.mkdir(mode=0o700)
            STATE["directories_created"].append(str(directory))
            require(directory.resolve(strict=True) == directory, "canonical_resource_directory")
        check_time(deadline)
        write_new(target, data)
        STATE.update(write_completed=True, files_added=1, bytes_written=len(data))
        os.chmod(target, 0o644)
        require(file_identity(target, deadline, PIN["bytes"]) == PIN and
                not target.stat().st_mode & 0o111, "resource_exact_whole_readback")
        STATE.update(readback_completed=True, after_tree_files=len(successor))
        return successor
    except BaseException as exc:
        STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        STATE["IO"].append({k: bio.IO[k] - before_io[k] for k in before_io})


def after(deadline):
    before_io = dict(bio.IO)
    try:
        require(STATE["readback_completed"] and
                file_identity(inputs.TREE / RELATIVE, deadline, PIN["bytes"]) == PIN,
                "resource_final_full_identity")
        STATE["after_completed"] = True
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        STATE["IO"].append({k: bio.IO[k] - before_io[k] for k in before_io})
