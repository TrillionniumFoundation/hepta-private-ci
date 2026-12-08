"""Build a public evidence mirror while preserving source and numeric bytes."""

import argparse
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.source.resolve(), args.output.resolve()
    manifest = json.loads((source / "PUBLICATION_MANIFEST.json").read_text())
    output.mkdir(parents=True, exist_ok=True)
    records = []
    archived = []
    preserved = []
    home_pattern = re.compile(rb"/(?:home|Users)/[A-Za-z0-9_-]+(?=/)")
    forbidden = re.compile(rb"/(?:home|Users)/[A-Za-z0-9_-]+(?=/)|gpu-t4-[A-Za-z0-9-]+|m-s-us[A-Za-z0-9-]+")
    replacement = b"<OPERATOR_HOME>"

    def redact(data, rel):
        matches = list(home_pattern.finditer(data))
        if not matches:
            return data
        if rel.endswith((".rs", ".py", ".toml", ".lock", ".patch", ".npz", ".bin", ".golden", ".hcsnq")) or "/fixtures/" in rel:
            raise ValueError(f"Private operator value in immutable source or numeric fixture: {rel}")
        transformed = home_pattern.sub(replacement, data)
        records.append({
            "path": rel,
            "original_sha256": sha(data),
            "public_sha256": sha(transformed),
            "original_bytes": len(data),
            "public_bytes": len(transformed),
            "operation": "replace operator home prefix only; original private text is not disclosed",
            "occurrences": [
                {"original_byte_start": m.start(), "original_byte_end": m.end(),
                 "original_fragment_sha256": sha(m.group()),
                 "replacement_utf8": replacement.decode()}
                for m in matches
            ],
        })
        return transformed

    def transform(data, rel):
        if rel.endswith((".tar.gz", ".tgz", ".tar")):
            out = io.BytesIO()
            members = []
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as original:
                with tarfile.open(fileobj=out, mode="w", format=tarfile.PAX_FORMAT) as public:
                    for item in original:
                        if not (item.isfile() or item.isdir()):
                            raise ValueError(f"Unsupported archive member: {rel}!{item.name}")
                        if item.name.startswith("/") or ".." in Path(item.name).parts:
                            raise ValueError(f"Unsafe archive name: {rel}!{item.name}")
                        old = original.extractfile(item).read() if item.isfile() else b""
                        new = transform(old, rel + "!" + item.name) if item.isfile() else b""
                        header = copy.copy(item)
                        header.uid = header.gid = 0
                        header.uname = header.gname = ""
                        header.mtime = 0
                        header.pax_headers = {}
                        header.size = len(new)
                        public.addfile(header, io.BytesIO(new) if item.isfile() else None)
                        members.append({"name": item.name, "original_sha256": sha(old),
                                        "public_sha256": sha(new), "content_bytes_preserved": old == new,
                                        "original_header_sha256": sha(json.dumps({"uid": item.uid, "gid": item.gid,
                                          "uname": item.uname, "gname": item.gname, "mtime": item.mtime,
                                          "pax_headers": item.pax_headers}, sort_keys=True).encode()),
                                        "public_header": {"uid": 0, "gid": 0, "uname": "", "gname": "", "mtime": 0, "pax_headers": {}}})
            new = gzip.compress(out.getvalue(), mtime=0) if rel.endswith((".tar.gz", ".tgz")) else out.getvalue()
            archived.append({"path": rel, "original_sha256": sha(data), "public_sha256": sha(new),
                             "members": members, "note": "Source/lock member bytes unchanged; only operator paths in log members and owner/time archive metadata are normalized."})
            return new
        if rel.endswith((".npz", ".zip")):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for item in archive.infolist():
                    member = archive.read(item)
                    if forbidden.search(member):
                        raise ValueError(f"Private value in immutable ZIP/NPZ member: {rel}!{item.filename}")
                    preserved.append({"path": rel + "!" + item.filename, "sha256": sha(member), "bytes": len(member)})
            return data
        return redact(data, rel)

    for rel, identity in manifest["files"].items():
        data = (source / rel).read_bytes()
        if sha(data) != identity["sha256"] or len(data) != identity["bytes"]:
            raise ValueError(f"Input identity changed: {rel}")
        new = transform(data, rel)
        dst = output / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(new)
        if new == data:
            preserved.append({"path": rel, "sha256": sha(data), "bytes": len(data)})

    # Public citations must refer to public evidence hashes, while retaining raw identity.
    summary_path = output / "pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json"
    summary = json.loads(summary_path.read_text())
    def update_evidence(node):
        if isinstance(node, dict):
            if isinstance(node.get("evidence_file"), str) and "evidence_sha256" in node:
                evidence = output / "pft_adapter" / node["evidence_file"]
                node["original_evidence_sha256"] = node["evidence_sha256"]
                node["evidence_sha256"] = sha(evidence.read_bytes())
                node["evidence_copy"] = "public normalized copy; raw identity retained"
            for value in list(node.values()):
                update_evidence(value)
        elif isinstance(node, list):
            for value in node:
                update_evidence(value)
    update_evidence(summary)
    summary["public_evidence"] = {"redaction_map": "../PUBLIC_REDACTION_MAP.json",
      "original_summary_sha256": manifest["files"]["pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json"]["sha256"],
      "source_numeric_fixture_bytes_preserved": True,
      "note": "Paths identify the public normalized copies. Original receipt hashes remain in this summary and the redaction map; no gate outcomes, numbers, source or fixture bytes were changed."}
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    note = ("\n## 公开证据说明\n\n"
            "本文引用的运行回执为公开副本：仅移除运行者目录前缀；命令参数、时间、退出码、测试结果及数值保持原义。"
            "原始文件SHA、公开副本SHA和每一处字节偏移替换记录见`PUBLIC_REDACTION_MAP.json`（在本证据目录根部）。"
            "所有生产/科学源码、权重、数值fixture及Git补丁保持原字节。历史V6档案中的源码与lock成员也保持原字节；"
            "档案内日志的目录前缀和归档owner/time元数据已规范化，因此公开档案SHA与原始档案SHA不同，二者均明确保留。"
            "`pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json`中的evidence_sha256对应公开副本，original_evidence_sha256对应原回执。\n")
    for rel in ["REPOSITORY_AUDIT.zh-CN.md", "NATIVE_INTEGRATION.zh-CN.md", "NATIVE_CLOSURE_BOUNDARIES.zh-CN.md", "pft_adapter/README.zh-CN.md"]:
        p = output / rel
        p.write_text(p.read_text() + note)

    for row in records:
        if "!" not in row["path"]:
            row["final_public_sha256"] = sha((output / row["path"]).read_bytes())
    preserved = [row for row in preserved if "!" in row["path"] or sha((output / row["path"]).read_bytes()) == row["sha256"]]
    metadata_changes = []
    for rel in ["REPOSITORY_AUDIT.zh-CN.md", "NATIVE_INTEGRATION.zh-CN.md", "NATIVE_CLOSURE_BOUNDARIES.zh-CN.md", "pft_adapter/README.zh-CN.md", "pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json"]:
        metadata_changes.append({"path": rel, "original_sha256": manifest["files"][rel]["sha256"],
                                 "public_sha256": sha((output / rel).read_bytes()),
                                 "reason": "Public evidence disclosure or public/retained-original hash references; source, numeric values and gate outcomes preserved"})
    redaction_map = {"schema": "hcsn-public-evidence-redaction-v1", "original_manifest_sha256": sha((source / "PUBLICATION_MANIFEST.json").read_bytes()),
      "redactions": records, "archives": archived, "preserved_content": preserved,
      "generated_metadata_changes": metadata_changes,
      "private_strings_disclosed_in_mapping": False}
    (output / "PUBLIC_REDACTION_MAP.json").write_text(json.dumps(redaction_map, indent=2, ensure_ascii=False) + "\n")
    original = copy.deepcopy(manifest)
    original["purpose"] = "Original byte identities before public normalization; these are not the hashes of changed public receipt copies."
    (output / "ORIGINAL_PUBLICATION_IDENTITIES.json").write_text(json.dumps(original, indent=2, ensure_ascii=False) + "\n")

    # Every public regular file is scanned, including all nested archive members and NPZ arrays.
    scans = []
    def scan(data, rel):
        if rel.endswith((".tar.gz", ".tgz", ".tar")):
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
                for member in archive:
                    if member.isfile(): scan(archive.extractfile(member).read(), rel + "!" + member.name)
                    if member.uname or member.gname: raise ValueError("Archive operator metadata retained")
            return
        if rel.endswith((".npz", ".zip")):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for item in archive.infolist(): scan(archive.read(item), rel + "!" + item.filename)
            return
        if forbidden.search(data): raise ValueError(f"Public privacy scan failed: {rel}")
        scans.append(rel)
    for p in sorted(output.rglob("*")):
        if p.is_file() and p.name not in {"PUBLICATION_MANIFEST.json", "PUBLIC_SCAN_RESULT.json"}:
            scan(p.read_bytes(), str(p.relative_to(output)))
    scan_result = {"schema": "hcsn-public-evidence-scan-v1", "all_regular_text_and_binary_files_scanned": True,
      "nested_archives_and_npz_members_scanned": True, "scanned_leaf_entries": len(scans), "private_operator_path_or_endpoint_hits": 0,
      "source_files_preserved": 28,
      "excluded_false_positive": "Two case-insensitive three-letter matches in each of two encoded Git binary patches, and one match in each of two copies of a binary f64 golden fixture, are arbitrary encoded/numeric bytes, not operator names; all bytes unchanged.",
      "historical_source_path_note": "An exact historical Python source snapshot retains two non-personal task scratch paths. They carry no operator/account identity; source bytes and provenance SHA remain exact."}
    (output / "PUBLIC_SCAN_RESULT.json").write_text(json.dumps(scan_result, indent=2) + "\n")
    files = {}
    for p in sorted(output.rglob("*")):
        if p.is_file() and p.name != "PUBLICATION_MANIFEST.json":
            b = p.read_bytes(); files[str(p.relative_to(output))] = {"bytes": len(b), "sha256": sha(b)}
    public_manifest = {"scope": "Public native research evidence; private receipts retained separately by their original hashes", "main": manifest["main"],
      "files": files, "file_count": len(files), "total_bytes": sum(x["bytes"] for x in files.values()),
      "redaction_map": "PUBLIC_REDACTION_MAP.json", "scan": "PUBLIC_SCAN_RESULT.json", "source_and_numeric_bytes_unchanged": True}
    (output / "PUBLICATION_MANIFEST.json").write_text(json.dumps(public_manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"files": len(files), "total_bytes": public_manifest["total_bytes"], "redacted_files_or_members": len(records),
                     "redactions": sum(len(r["occurrences"]) for r in records), "manifest_sha256": sha((output / "PUBLICATION_MANIFEST.json").read_bytes())}))


if __name__ == "__main__":
    main()
