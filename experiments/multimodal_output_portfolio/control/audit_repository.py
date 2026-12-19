"""Read-only source inventory at a fixed revision; not a test-pass claim."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess

BASE = "b49ecb2b7b88c95a855572b815bc514ac8413ca2"


def inventory(repo, revision):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    tree = git("ls-tree", "-r", "--full-tree", revision)
    entries = []
    for line in tree.decode().splitlines():
        metadata, path = line.split("\t", 1)
        mode, kind, oid = metadata.split()
        entries.append({"path": path, "mode": mode, "kind": kind, "oid": oid})
    paths = [row["path"] for row in entries]
    binding_path = "docs/modules/SOURCE_BINDINGS.json"
    bindings = json.loads(git("show", f"{revision}:{binding_path}"))["bindings"]
    modules = []
    for binding in bindings:
        roots = binding["declaredRoots"]
        matches = [p for p in paths if any(p == root or p.startswith(root + "/") for root in roots)]
        modules.append({"module": binding["module"],
                        "registered_status": binding["sourceStatus"],
                        "registered_production": binding["production_implementation"],
                        "declared_roots": roots,
                        "tracked_entries": len(matches),
                        "rust_source_files": sum(p.endswith(".rs") for p in matches),
                        "test_named_rust_files": sum(p.endswith(".rs") and
                                                     ("test" in Path(p).name or "/tests/" in p)
                                                     for p in matches)})
    return {"schema": "hepta.output-control.source-inventory.v1",
            "base_commit": revision,
            "tree_sha": git("rev-parse", f"{revision}^{{tree}}").decode().strip(),
            "tree_listing_sha256": sha256(tree).hexdigest(),
            "tracked_entries": len(entries),
            "entry_kinds": dict(Counter(e["kind"] for e in entries)),
            "top_level_entries": dict(sorted(Counter(p.split("/")[0] for p in paths).items())),
            "hia_extension_files": sum(p.endswith(".hia") for p in paths),
            "registered_modules": len(modules),
            "registered_production_true": sum(m["registered_production"] for m in modules),
            "interpretation": "Inventory and registry declarations; not completeness percentages, activation, or executed-test results. Test counts are filenames, not test cases. HIA absence in this tree does not describe external runtime capabilities.",
            "modules": modules}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=".")
    parser.add_argument("--revision", default=BASE)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = inventory(args.repo, args.revision)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "modules"}, ensure_ascii=False))
