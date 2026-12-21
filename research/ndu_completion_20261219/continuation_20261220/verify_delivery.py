"""Read-only delivery identity checks; no training, provider, or model calls."""

import argparse
import ast
import gzip
import hashlib
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out is not None and args.out.exists():
        raise FileExistsError("choose a new delivery-check output")
    manifest = json.loads((HERE / "DELIVERY_MANIFEST.json").read_text())
    files, syntax, links = 0, 0, 0
    for row in manifest["files"]:
        path = (REPO / row["path"]).resolve()
        require(path.is_relative_to(REPO), "manifest path outside repository")
        raw = path.read_bytes()
        require(len(raw) == row["bytes"], "byte mismatch: " + row["path"])
        require(hashlib.sha256(raw).hexdigest() == row["sha256"],
                "identity mismatch: " + row["path"])
        files += 1
        if path.suffix == ".py":
            ast.parse(raw.decode(), filename=row["path"])
            syntax += 1
        if path.suffix == ".md":
            for target in re.findall(r"\]\(([^\s)]+)\)", raw.decode()):
                if ":" in target or target.startswith("#"):
                    continue
                destination = (path.parent / target.split("#", 1)[0]).resolve()
                require(destination.exists(), "missing local link: " + target)
                links += 1

    inventory = json.loads((HERE / "REPOSITORY_INVENTORY.json").read_text())
    for filename, key in (("MAIN_TREE.tsv.gz", "main"),
                          ("CANDIDATE_TREE.tsv.gz", "candidate")):
        raw = gzip.decompress((HERE / filename).read_bytes())
        require(hashlib.sha256(raw).hexdigest() == inventory[key]["tree_tsv_sha256"],
                "decompressed tree identity")
        require(len(raw.splitlines()) == inventory[key]["files"], "tree count")
    raw = gzip.decompress((HERE / "REMOTE_HEADS.tsv.gz").read_bytes())
    require(hashlib.sha256(raw).hexdigest() == inventory["remote_branch_inventory"]["sha256"],
            "branch inventory identity")
    require(len(raw.splitlines()) == inventory["remote_branch_inventory"]["count"],
            "branch inventory count")

    review = json.loads((HERE / "REPORT_REVIEW.json").read_text())
    require(review["consolidated_report_sha256"] == digest(HERE / "REPORT_ZH.md"),
            "consolidated report/review identity mismatch")

    binding_count = 0
    figure = json.loads((HERE / "figures/FIGURE_SOURCES.json").read_text())
    require(digest(HERE / "plot_critic.py") == figure["script_sha256"],
            "figure script identity")
    for source, expected in figure["sources"].items():
        require(digest(HERE.parent / source) == expected, "figure/input mismatch")
        binding_count += 1
    for filename, source_key in (("multi_event/RESULTS_qualified.json", "source"),
                                 ("multi_event/PORTFOLIO_RESULTS.json", "source"),
                                 ("theory/verification_results.json", "source_sha256")):
        path = HERE / filename
        bindings = json.loads(path.read_text())[source_key]
        require(bool(bindings), "empty source binding")
        for source, expected in bindings.items():
            require(digest(path.parent / source) == expected, "result/source mismatch")
            binding_count += 1
    for dirname, manifest_name, path_key in (
        (HERE / "runtime", "MANIFEST.json", "name"),
        (HERE / "cpu_autograd_followup", "DELIVERABLE_MANIFEST.json", "filename"),
        (HERE.parent / "generative_controller/critic_semantic_audit_20261220",
         "DELIVERABLE_MANIFEST.json", "path"),
    ):
        inner = json.loads((dirname / manifest_name).read_text())
        for row in inner["files"]:
            path = dirname / row[path_key]
            require(path.stat().st_size == row["bytes"] and digest(path) == row["sha256"],
                    "component manifest mismatch: " + row[path_key])
            binding_count += 1
        for row in inner.get("source_files", []):
            path = REPO / row["path"]
            require(path.stat().st_size == row["bytes"] and digest(path) == row["sha256"],
                    "prior qualification source mismatch: " + row["path"])
            binding_count += 1
    result = {
        "schema": "hepta.ndu.continuation-delivery-check.v1",
        "scope": "Read-only identities, AST, local links and source bindings; no experiment rerun.",
        "files_verified": files,
        "python_ast_parsed": syntax,
        "local_markdown_links_checked": links,
        "component_and_result_source_bindings": binding_count,
        "decompressed_inventories_checked": 3,
        "report_review_identity_checked": True,
        "manifest_sha256": digest(HERE / "DELIVERY_MANIFEST.json"),
        "passed": True,
    }
    output = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out is not None:
        with args.out.open("x") as handle:
            handle.write(output)
    print(output, end="")


if __name__ == "__main__":
    main()
