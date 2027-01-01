"""Prepare exact V18 payloads; perform no Git writes or project execution."""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import argparse
import base64
import hashlib
import json
import posixpath
import re

D = Path(__file__).resolve().parent
PREFIX = "research/decentralized_cell_learning_20261231_ed6d/"
ROOT_REPORT = "Hepta_Decentralized_Learning_Audit_20261231_ZH.md"
MANIFEST = "R2/V18/MANIFEST.json"


def encoded_record(path, data, encoding="utf-8"):
    p = PurePosixPath(path)
    assert not p.is_absolute() and ".." not in p.parts
    return {
        "path": str(p),
        "content": base64.b64encode(data).decode() if encoding == "base64" else data.decode(),
        "encoding": encoding,
        "bytes": len(data),
        "sha": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def verified_bytes(record):
    data = (base64.b64decode(record["content"], validate=True)
            if record.get("encoding") == "base64" else record["content"].encode())
    actual = encoded_record(record["path"], data, record.get("encoding", "utf-8"))
    for key in ("bytes", "sha", "sha256"):
        assert actual[key] == record[key], (record["path"], key)
    return data


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent", required=True)
    parser.add_argument("--parent-tree", required=True)
    args = parser.parse_args()
    old = json.loads((D / "V18_Final_Source_Bundle.json").read_text())
    assert old["commit"] == args.parent
    records = {f["path"]: f for f in old["files"]}
    assert len(records) == len(old["files"])
    for record in records.values():
        verified_bytes(record)
    additional = json.loads((D / "V18_Additional_Source_Files.json").read_text())
    assert len({f["path"] for f in additional}) == len(additional)
    for descriptor in additional:
        path = descriptor["path"]
        assert not path.startswith(PREFIX), path
        data = Path(descriptor["local_path"]).read_bytes()
        record = encoded_record(path, data, descriptor.get("encoding", "utf-8"))
        for key in ("bytes", "sha", "sha256"):
            assert record[key] == descriptor[key], (path, key)
        for key in ("decoded_original", "decoded_bytes", "decoded_sha256"):
            if key in descriptor:
                record[key] = descriptor[key]
        records[path] = record
    report = (D / "Hepta_Decentralized_Learning_Audit_V18_20270101_ZH.md").read_text()
    records[ROOT_REPORT] = encoded_record(ROOT_REPORT, report.encode())
    subreport = report.replace("R2/V18/", "").replace("R2/V17/", "../V17/").replace(
        "R2/CURRENT_STATUS.json", "../CURRENT_STATUS.json")
    records["R2/V18/REPORT_ZH.md"] = encoded_record("R2/V18/REPORT_ZH.md", subreport.encode())
    status = json.loads((D / "V18_Current_Status_Working.json").read_text())
    assert status["all_blockers_closed"] is False
    assert status["publication"]["prior_head"] == args.parent
    records["R2/CURRENT_STATUS.json"] = encoded_record("R2/CURRENT_STATUS.json", json_bytes(status))
    available = set(records)
    with ZipFile(D / "Hepta_V17_Complete_Deliverables_20270101.zip") as archive:
        available.update(archive.namelist())
    links, missing = [], []
    for path in (ROOT_REPORT, "R2/V18/REPORT_ZH.md"):
        text = records[path]["content"]
        for link in re.findall(r"\]\(([^)]+)\)", text):
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", link) or link.startswith("#"):
                continue
            target = link.split("#", 1)[0]
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
            links.append({"from": path, "target": target, "resolved": resolved})
            if resolved not in available:
                missing.append(links[-1])
    assert not missing, missing
    records.pop(MANIFEST, None)
    manifest = {
        "schema": "hepta.decentralized-learning.r2.v18.manifest.v1",
        "state": status["state"],
        "cutoff_utc": status["cutoff_utc"],
        "all_blockers_closed": False,
        "active_started_utc": status["active_started_utc"],
        "elapsed_wall_seconds": status["elapsed_wall_seconds"],
        "base_research_commit": args.parent,
        "self_excluded": MANIFEST,
        "root_identity_and_links_check": {
            "all_payloads_length_sha256_git_checked": True,
            "payloads_excluding_manifest": len(records),
            "relative_links_checked": len(links),
            "identity_errors": [], "missing_links": [],
            "scientific_or_project_executions": 0,
        },
        "files": [{k: v for k, v in f.items() if k != "content"}
                  for _, f in sorted(records.items())],
    }
    records[MANIFEST] = encoded_record(MANIFEST, json_bytes(manifest))
    old_shas = {f["path"]: f["sha"] for f in old["files"]}
    changed = [f for p, f in sorted(records.items()) if old_shas.get(p) != f["sha"]]
    bundle = {"schema": old["schema"], "repository": old["repository"],
              "commit": None, "planned_parent": args.parent,
              "files": [f for _, f in sorted(records.items())]}
    plan = {
        "schema": "hepta.v18.publication-plan.v1",
        "repository": old["repository"], "prefix": PREFIX,
        "branch": status["publication"]["branch"],
        "expected_head": args.parent, "base_tree": args.parent_tree,
        "force": False,
        "files": [{k: v for k, v in f.items() if k != "content"} for f in changed],
        "tree_elements": [{"path": PREFIX + f["path"], "mode": "100644",
                           "type": "blob", "sha": f["sha"]} for f in changed],
    }
    (D / "V18_Pending_Source_Bundle.json").write_bytes(json_bytes(bundle))
    (D / "V18_Pending_Tree_Plan.json").write_bytes(json_bytes(plan))
    print(json.dumps({"total_files": len(records), "changed_files": len(changed),
                      "changed_payload_bytes": sum(f["bytes"] for f in changed),
                      "relative_links_checked": len(links), "missing_links": []}))


if __name__ == "__main__":
    main()
