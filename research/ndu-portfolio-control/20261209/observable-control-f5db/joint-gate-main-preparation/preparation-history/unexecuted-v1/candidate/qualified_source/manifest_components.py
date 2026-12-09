"""Pure source-admission regressions for the map/list compatibility defect."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True

from manifest_validation import read, require, sha, verify_manifest


def main(output):
    rows = []
    with tempfile.TemporaryDirectory(prefix="hepta-manifest-components-") as temporary:
        root = Path(temporary)
        member = root / "member.py"
        member.write_bytes(b"VALUE = 1\n")
        entry = {"path": member.name, "bytes": member.stat().st_size, "sha256": sha(member)}

        def check(label, schema, payload, *, rejected=False, extra=None):
            manifest = root / "MANIFEST.json"
            manifest.write_text(json.dumps(payload, sort_keys=True) + "\n")
            if extra is not None:
                extra()
            try:
                result = verify_manifest(root, manifest.name, sha(manifest), schema=schema)
            except ValueError as error:
                require(rejected, "A valid source fixture was refused")
                rows.append({"case": label, "rejected": True, "message": str(error)})
            else:
                require(not rejected, "An invalid source fixture was admitted")
                rows.append({"case": label, "rejected": False, "members": result["members"]})

        mapping, listed = {"files": {member.name: entry["sha256"]}}, {"files": [entry]}
        check("valid_hash_map", "hash_map", mapping)
        check("valid_size_hash_list", "size_hash_list", listed)
        check("list_not_coerced_to_map", "hash_map", listed, rejected=True)
        check("map_not_coerced_to_list", "size_hash_list", mapping, rejected=True)
        check("duplicate_list_names", "size_hash_list", {"files": [entry, entry]}, rejected=True)
        wrong = deepcopy(listed)
        wrong["files"][0]["bytes"] += 1
        check("wrong_declared_size", "size_hash_list", wrong, rejected=True)
        wrong = deepcopy(listed)
        wrong["files"][0]["path"] = "../member.py"
        check("unsafe_list_path", "size_hash_list", wrong, rejected=True)
        check("unsafe_map_path", "hash_map", {"files": {"/member.py": entry["sha256"]}}, rejected=True)
        check("changed_member", "hash_map", mapping, rejected=True, extra=lambda: member.write_bytes(b"VALUE = 2\n"))
        member.write_bytes(b"VALUE = 1\n")
        extra = root / "extra"
        check("undeclared_member", "hash_map", mapping, rejected=True, extra=lambda: extra.write_bytes(b"extra"))
        extra.unlink()
        check("symlink_member", "hash_map", mapping, rejected=True, extra=lambda: extra.symlink_to(member))
        extra.unlink()
    here = Path(__file__).resolve().parent
    pinned = read(here / "ORIGINAL_DEPENDENCIES.json")["frozen_math"]["files"]["MANIFEST.json"]["sha256"]
    actual = verify_manifest(here / "frozen_math", "MANIFEST.json", pinned, schema="size_hash_list")
    result = {"schema": "hepta.joint-gate.manifest-schema-components.v1", "status": "passed", "cases": rows,
              "actual_unchanged_a733_manifest": actual, "neural_forwards": 0, "optimizer_updates": 0,
              "qualification_or_primary_OS_issues": 0, "alpha_reserved": False,
              "source_sha256": {name: sha(here / name) for name in ("manifest_validation.py", "manifest_components.py")}}
    with Path(output).open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": True, "cases": len(rows), "actual_a733_original_members": actual["members"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)
