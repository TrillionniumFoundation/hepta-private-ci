"""Verify a complete changed-tree path inventory without reading source blobs."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tree_digest(entries):
    names = [entry["path"] for entry in entries]
    require(len(names) == len(set(names)), "duplicate immediate tree path")
    require(all(name not in ("", ".", "..") and "/" not in name and "\0" not in name
                for name in names), "invalid immediate tree path")
    ordered = sorted(entries, key=lambda entry: (
        entry["path"] + ("/" if entry["type"] == "tree" else "")).encode())
    payload = b"".join(entry["mode"].lstrip("0").encode() + b" " +
                       entry["path"].encode() + b"\0" + bytes.fromhex(entry["sha"])
                       for entry in ordered)
    return hashlib.sha1(b"tree " + str(len(payload)).encode() + b"\0" + payload).hexdigest()


def verify(metadata_path, prior_path):
    packed = metadata_path.read_bytes()
    raw = gzip.decompress(packed)
    data = json.loads(raw)
    require(data["unexpanded"] == [], "an unexpanded subtree remains")
    prior = {row["repository"]: row for row in json.loads(prior_path.read_text())["repositories"]}
    current = {row["repository"]: row for row in data["heads"]}
    nodes = {(node["repo"], node["path"]): node for node in data["nodes"]}
    require(len(nodes) == len(data["nodes"]), "duplicate changed subtree record")
    visited, checked = set(), set()
    results = []

    def check_tree(repo, expected, response):
        if expected is None:
            require(response is None, "unexpected tree side")
            return []
        require(response is not None and response["truncated"] is False, "incomplete tree")
        require(tree_digest(response["tree"]) == expected, "tree bytes do not match fixed object")
        checked.add((repo, expected))
        return response["tree"]

    for root in data["roots"]:
        repo = root["repository"]
        require(prior[repo]["path_tree"]["status"] == "complete_path_tree", "prior path coverage incomplete")
        require(prior[repo]["head"] == current[repo]["head"], "baseline commit differs")
        leaves, unchanged = [], []

        def walk(path, old_sha, new_sha, old_response, new_response):
            old = {entry["path"]: entry for entry in check_tree(repo, old_sha, old_response)}
            new = {entry["path"]: entry for entry in check_tree(repo, new_sha, new_response)}
            for name in sorted(old.keys() | new.keys()):
                before, after = old.get(name), new.get(name)
                full = path + "/" + name if path else name
                if (before and after and all(before[key] == after[key]
                                             for key in ("sha", "mode", "type"))):
                    unchanged.append(dict(path=full, sha=after["sha"], type=after["type"]))
                    continue
                old_tree = before is not None and before["type"] == "tree"
                new_tree = after is not None and after["type"] == "tree"
                if old_tree or new_tree:
                    key = (repo, full)
                    require(key in nodes and key not in visited, "missing or repeated changed subtree")
                    visited.add(key)
                    node = nodes[key]
                    a, b = before["sha"] if old_tree else None, after["sha"] if new_tree else None
                    require((node["old"], node["new"]) == (a, b), "changed subtree parent binding differs")
                    walk(full, a, b, node["old_tree"], node["new_tree"])
                left, right = before if before and not old_tree else None, after if after and not new_tree else None
                if left or right:
                    leaves.append(dict(path=full, status="modified" if left and right else
                                       "removed" if left else "added", old=left, new=right))

        walk("", prior[repo]["tree_sha"], current[repo]["tree"],
             root["old_root_response"], root["new_root_response"])
        require(len({entry["path"] for entry in leaves}) == len(leaves), "duplicate leaf change")
        counts = {status: sum(entry["status"] == status for entry in leaves)
                  for status in ("added", "removed", "modified")}
        old_count = prior[repo]["path_tree"]["entry_count"]
        results.append(dict(repository=repo, base=current[repo]["head"], head=current[repo]["current_head"],
            old_tree=prior[repo]["tree_sha"], new_tree=current[repo]["tree"],
            complete_changed_path_inventory=True, baseline_file_objects=old_count,
            current_file_objects=old_count + counts["added"] - counts["removed"],
            changed_leaf_paths=len(leaves), counts=counts,
            hcsn_named_changed_paths=[entry["path"] for entry in leaves if "hcsn" in entry["path"].lower()],
            unchanged_prefix_count=len(unchanged), unchanged_prefixes=unchanged, changes=leaves))
    require(visited == set(nodes), "unreferenced tree evidence")
    return dict(schema="hepta.hcsn.changed-tree-metadata-verification.v1", passed=True,
        source_blob_reads=0, semantic_content_audit=False, scientific_experiment_reruns=0,
        changed_subtree_records=len(visited), verified_unique_tree_objects=len(checked),
        metadata_sha256=hashlib.sha256(raw).hexdigest(),
        compressed_metadata_sha256=hashlib.sha256(packed).hexdigest(),
        prior_coverage_sha256=hashlib.sha256(prior_path.read_bytes()).hexdigest(),
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        repositories=results, recovered_transport_errors=data["transport_errors"],
        scope="Exact Git tree identities and complete changed paths relative to the frozen full path baseline; no claim of full semantic review.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--prior", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.metadata, args.prior)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "trees": report["verified_unique_tree_objects"],
        "repositories": [{key: row[key] for key in ("repository", "changed_leaf_paths", "counts", "current_file_objects", "hcsn_named_changed_paths")}
                         for row in report["repositories"]]}))
