#!/usr/bin/env python3
"""Read fixed Git trees; no build, tests, model execution, or repository writes."""
import hashlib
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent / "hepta-private-ci"
REFS = {
    "main7b19": "7b19b2269f57776d464d0f5364dd601a2765ba2b",
    "rsi043f8c": "8c728bf784c878dd2e7fea5cd66fe2508d843331",
    "checkpoint9": "9994424c0ce73c07d70d6733930e86e60acbf222",
    "integration3ade": "3ade4c445f1994baae54ef4988320e32a5e3a98a",
    "directNeuronEC884": "ec8844c4a4e7ad89dd8b26ecf22407c174db07db",
}

def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)

def read_tree(ref):
    result = {}
    for entry in git("ls-tree", "-rz", "--full-tree", ref).split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        result[path.decode("utf-8")] = {"mode": mode, "type": kind, "oid": oid}
    return result

trees = {name: read_tree(ref) for name, ref in REFS.items()}
target = trees["directNeuronEC884"]
result = {
    "schema": "hepta.read-only-git-tree-comparison.v1",
    "scope": "Exact two-tree byte identity comparison, not GitHub merge-base diff. Commit ancestry is separately recorded in API originals; shallow local graph is not used for ancestry claims.",
    "refs": {}, "comparisons_to_ec884": {},
}
for name, ref in REFS.items():
    result["refs"][name] = {
        "commit": git("rev-parse", ref + "^{commit}").decode().strip(),
        "root_tree": git("rev-parse", ref + "^{tree}").decode().strip(),
        "rust_tree": git("rev-parse", ref + ":codex-rs").decode().strip(),
        "entries": len(trees[name]),
        "agentd_tree": git("rev-parse", ref + ":codex-rs/hepta-agentd").decode().strip(),
        "neuron_tree": git("rev-parse", ref + ":codex-rs/hepta-neuron").decode().strip(),
    }
    if name == "directNeuronEC884":
        continue
    original = trees[name]
    differences = []
    for path in sorted(original.keys() | target.keys()):
        before, after = original.get(path), target.get(path)
        if before == after:
            continue
        differences.append({
            "path": path,
            "status": "added" if before is None else "deleted" if after is None else "modified",
            "before": before, "after": after,
        })
    result["comparisons_to_ec884"][name] = {
        "differences": differences,
        "counts": {k: sum(d["status"] == k for d in differences) for k in ("added", "modified", "deleted")},
        "same_entries": sum(original.get(p) == target.get(p) for p in original.keys() & target.keys()),
        "exact_entry_subset_base_in_ec884": all(target.get(p) == value for p, value in original.items()),
        "exact_entry_subset_ec884_in_base": all(original.get(p) == value for p, value in target.items()),
    }
(ROOT / "TREE_COMPARISON.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
rows = ["status\tpath\tbefore_blob\tafter_blob"]
for item in result["comparisons_to_ec884"]["integration3ade"]["differences"]:
    rows.append("\t".join((item["status"], item["path"], (item["before"] or {}).get("oid", "-"), (item["after"] or {}).get("oid", "-"))))
(ROOT / "3ADE_TO_EC884_EXACT_FILES.tsv").write_text("\n".join(rows) + "\n")
print(json.dumps({"refs": result["refs"], "comparisons": {k: {n: v for n, v in item.items() if n != "differences"} for k, item in result["comparisons_to_ec884"].items()}, "tree_comparison_sha256": hashlib.sha256((ROOT / "TREE_COMPARISON.json").read_bytes()).hexdigest()}, indent=2))
