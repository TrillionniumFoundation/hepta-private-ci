import collections
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import zipfile

C = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
B = C / "rust_progress_tail_cold_table_candidate_v4"
O = C / "progress_tail_cold_publication_preparation_v1"
S = C / "progress_tail_cold_table_publication_v1"
PUB = C.parent / "publication-main-20261229-v4"
CAN = "research/ndu_portfolio_continuation_20261229/rust_moment_ndu/progress_tail_cold_table_v1"
PROD = "codex-rs/hepta-bellman-operator/"
MAX_BYTES = 32 * 1024 * 1024
TEXT_SUFFIX = {".py", ".rs", ".md", ".json", ".jsonl", ".tsv", ".txt", ".log", ".stdout", ".stderr", ".diff", ".patch", ".toml"}
records, history, retained = {}, [], []

def digest(data):
    return hashlib.sha256(data).hexdigest()

def identity(data):
    return {"bytes": len(data), "sha256": digest(data), "git_blob_sha1": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}

def raw(path):
    path = Path(path)
    st = path.lstat()
    assert stat.S_ISREG(st.st_mode) and not path.is_symlink() and st.st_size <= MAX_BYTES, str(path)
    return path.read_bytes()

def load(path):
    return json.loads(raw(path))

def exact(path, item):
    data = raw(path)
    assert len(data) == item["bytes"] and digest(data) == item["sha256"], str(path)
    return data

def emit(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert raw(path) == data, str(path)
    else:
        with path.open("xb") as stream:
            stream.write(data)
    return path

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()

def add(source, relative, category, charged_lines=None, prior=None):
    assert relative not in records and not relative.startswith("/") and ".." not in Path(relative).parts, relative
    source = Path(source)
    data = raw(source)
    suffix = source.suffix.lower()
    assert suffix in TEXT_SUFFIX or suffix == ".zip", str(source)
    if suffix != ".zip":
        data.decode("utf-8")
    n = len(data.splitlines()) if suffix in {".py", ".rs", ".md"} else 0
    if charged_lines is not None:
        n = charged_lines
    assert 0 <= n <= 498, (relative, n)
    dest = emit(S / relative, data)
    records[relative] = dict(relative_path=relative, source_path=str(dest), original_path=str(source),
        **identity(data), lines=len(data.splitlines()) if suffix != ".zip" else None,
        handwritten_lines=n, category=category, publication_precondition=prior or "absent")
    return records[relative]

def add_generated(filename, value, category="15_metadata"):
    src = emit(O / filename, json_bytes(value))
    return add(src, CAN + "/metadata/" + filename, category)

def items(directory, dest, category, recurse=True, skip=None):
    directory = Path(directory)
    assert directory.is_dir(), str(directory)
    sequence = sorted(directory.rglob("*") if recurse else directory.iterdir())
    for p in sequence:
        if not p.is_file():
            continue
        rel = p.relative_to(directory).as_posix()
        if skip and skip(rel):
            retained.append({"path": str(p), **identity(raw(p)), "reason": "Retained remote-only; not a publication source."})
            continue
        out = CAN + "/" + dest + "/" + rel
        if p.suffix == ".rs":
            data = raw(p)
            history.append({"path": str(p), "restore_relative_path": out, **identity(data), "lines": len(data.splitlines())})
        else:
            add(p, out, category)

def git(args, input_bytes=None):
    p = subprocess.run(["git", "-C", str(PUB), *args], input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return p.stdout

freeze_path = B / "INTEGRATION_SOURCE_FREEZE_V4_FINAL.json"
freeze_data = raw(freeze_path)
assert digest(freeze_data) == "e48b34999eea424c379d0d27bc0183ededf6a419177e4cd59b73d845593f0618"
freeze = json.loads(freeze_data)
assert len(freeze["all_inputs"]) == 210 and len(freeze["files"]) == 176
for item in freeze["all_inputs"]:
    exact(item["path"], item)
assert git(["status", "--porcelain", "--untracked-files=all"]) == b""
base = git(["rev-parse", "HEAD"]).decode().strip()
production = [
    PROD + "src/progress_tail_table_ndu.rs",
    PROD + "src/progress_tail_table_numeric.rs",
    PROD + "src/progress_tail_table_tests.rs",
    PROD + "examples/progress_tail_table_ndu_probe.rs",
    PROD + "src/lib.rs",
    PROD + "src/loaded_tests.rs",
]
dependencies = {p: x["sha256"] for p, x in freeze["files"].items() if p not in production}
assert len(dependencies) == 170
queries = "".join(base + ":" + p + "\n" for p in dependencies).encode()
batch = io.BytesIO(git(["cat-file", "--batch"], queries))
for p, sha in dependencies.items():
    header = batch.readline().decode().split()
    assert len(header) == 3 and header[1] == "blob", (p, header)
    data = batch.read(int(header[2]))
    assert batch.read(1) == b"\n" and digest(data) == sha, p
assert batch.read() == b""
priors = {
    PROD + "src/lib.rs": (C / "rust_progress_tail_cold_table_candidate_v2/before_integration_lib.rs", "fcebf7fce08fb101a4065c0a3418d56d60723224f5f27c6ea71b75434e118758", "160ef58aecd6867b70ec7ae9c2b547c9b9cfe728"),
    PROD + "src/loaded_tests.rs": (B / "source_history/loaded_tests_v3.rs", "a6e9545cd816b5ad1fc6592c92a988292639554d89f4a2ff882150987c001956", "629b36757ff16637cd85030418afead577849dc5"),
}
for p, (src, sha, oid) in priors.items():
    d = raw(src)
    assert digest(d) == sha and identity(d)["git_blob_sha1"] == oid
    assert git(["rev-parse", base + ":" + p]).decode().strip() == oid
science_manifest_path = B / "science_gates_v1/ARTIFACT_MANIFEST.json"
assert digest(raw(science_manifest_path)) == "075d8569b309a1582704b9f6458e0f129226dc2075014bb045de52d3efe0348c"
science_manifest = load(science_manifest_path)
assert len(science_manifest["files"]) == 496
for row in science_manifest["files"]:
    assert not row["path"].startswith("/") and ".." not in Path(row["path"]).parts
    exact(B / "science_gates_v1" / row["path"], row)
assert digest(raw(B / "build_gates_v1/FINAL_GATE_RECEIPT.json")) == "e3177ce7f18c204c1dc18deac5a85d27dd39850c762222ab4c53e3570f8ead11"
assert digest(raw(B / "science_gates_v1/FINAL_SCIENCE_RECEIPT.json")) == "98ce6fe997b542278ed14038e3eda32f9b001c025079e86b2226fd644ccf4e5c"
assert digest(raw(C / "general_solver_reviews_v1/cold_table_actual_v1/REVIEW.json")) == "141345bb9a0853d27009d868a0ea8f701b0fac4a6a331b39d76390df4754a894"
assert not S.exists()
S.mkdir()
for rel in production:
    prior = None
    if rel in priors:
        src, sha, oid = priors[rel]
        prior = {"kind": "matches_exact_prior_blob", "retained_prior_source": str(src), **identity(raw(src))}
    group = "01_native_solver" if rel.endswith(("progress_tail_table_ndu.rs", "/lib.rs")) else "02_numeric_and_probe" if rel.endswith(("progress_tail_table_numeric.rs", "progress_tail_table_ndu_probe.rs")) else "03_tests"
    charge = 5 if rel.endswith("/lib.rs") else 8 if rel.endswith("/loaded_tests.rs") else None
    add(B / "repo" / rel, rel, group, charge, prior)
items(B / "qualification_source", "qualification", "04_qualification")
for version in ("v1", "v2"):
    items(C / ("progress_tail_cold_table_source_" + version), "history/core_" + version, "05_source_history")
items(C / "progress_tail_cold_table_tests_revision_v3", "history/test_revision_v3", "05_source_history")
for version in ("v2", "v3", "v4"):
    candidate = C / ("rust_progress_tail_cold_table_candidate_" + version)
    items(candidate, "history/candidate_" + version, "06_preparation", recurse=False)
    for sub in ("original_source_snapshot", "preformat_source", "source_history"):
        if (candidate / sub).is_dir():
            items(candidate / sub, "history/candidate_" + version + "/" + sub, "05_source_history")
    if (candidate / "command_logs").is_dir():
        items(candidate / "command_logs", "history/candidate_" + version + "/command_logs", "06_preparation", skip=lambda x: x in {"parent-active-index.stdout.log", "tracked-paths.stdout.log"})
for version in ("v3", "v4"):
    candidate = C / ("rust_progress_tail_cold_table_candidate_" + version)
    for sub in ("build_driver_v1", "build_gates_v1"):
        items(candidate / sub, "build/" + version + "/" + sub, "07_build", skip=lambda x: "retained_binary/" in x)
for sub in ("science_driver_v1", "science_driver_v2", "science_route_v1"):
    items(B / sub, "execution/" + sub, "08_transport")
items(B / "science_gates_v1", "actual", "09_actual")
items(B / "science_review_summary_v1", "actual_summary", "10_summary")
for source, dest in [
    (C / "root_cold_table_source_review_v1", "root_source"),
    (C / "root_cold_table_integrated_source_review_v3", "root_integration"),
    (C / "root_cold_table_transport_source_review_v2", "root_transport"),
    (C / "general_solver_reviews_v1/cold_table_actual_v1", "independent"),
]:
    items(source, "reviews/" + dest, "11_review")
for name in ("CURRENT_MAIN_INTEGRATION.diff", "CURRENT_MAIN_INTEGRATION_RECORD.json"):
    add(O / name, CAN + "/metadata/" + name, "15_metadata")

history.sort(key=lambda x: x["restore_relative_path"])
assert len({r["restore_relative_path"] for r in history}) == len(history)
packs, pack, lines = [], [], 0
for h in history:
    assert h["lines"] <= 498, h
    if pack and lines + h["lines"] > 498:
        packs.append(pack)
        pack, lines = [], 0
    pack.append(h)
    lines += h["lines"]
if pack:
    packs.append(pack)
history_index = []
for index, pack in enumerate(packs, 1):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for row in pack:
            data = exact(row["path"], row)
            member = row["restore_relative_path"]
            zi = zipfile.ZipInfo(member, date_time=(2026, 12, 29, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o100644 << 16
            z.writestr(zi, data)
    data = stream.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None and len(z.infolist()) == len(pack)
        for row in pack:
            assert z.read(row["restore_relative_path"]) == raw(row["path"])
    name = "SOURCE_HISTORY_" + str(index).zfill(2) + ".zip"
    path = emit(O / "source_history_archives" / name, data)
    record = add(path, CAN + "/history_archives/" + name, "05_archive_" + str(index).zfill(2), sum(r["lines"] for r in pack))
    history_index.append({"archive": record["relative_path"], **identity(data), "members": pack, "crc_and_exact_readback": True})
add_generated("SOURCE_HISTORY_ARCHIVE_INDEX_V1.json", {"schema": "hepta.cold-table-source-history.v1", "archives": history_index,
    "purpose": "Exact original Rust source preservation outside rustfmt's input tree; no executable binary or private data.",
    "restore": "Extract the named repository-relative members into a separate reproduction checkout. Qualification originals retain exact frozen bytes, including unformatted Rust files."})
gate = load(B / "build_gates_v1/FINAL_GATE_RECEIPT.json")
science = load(B / "science_gates_v1/FINAL_SCIENCE_RECEIPT.json")
summary = load(B / "science_review_summary_v1/RESULT_SUMMARY.json")
assert gate["all_build_gates_passed"] is True and science["passed"] is True
assert summary["actual_counts"] == {"valid_cases": 48, "malformed_cases": 24, "native_launches_attempted": 72, "exact_policies": 85, "decimal_policies": 106}
assert summary["cleanup"]["echild"] is True and summary["source_and_binary_unchanged"] is True
exact(gate["retained_binary"]["path"], gate["retained_binary"])
retained.append({**gate["retained_binary"], "reason": "Frozen native ELF retained on ROG only; no binary in Git."})
add_generated("RETAINED_ARTIFACTS_V1.json", {"schema": "hepta.cold-table-retained-artifacts.v1", "files": retained,
    "private_payloads_published": False, "scientific_originals_in_publication": "Complete science_gates_v1 file tree; no raw/reference result omitted."})
add_generated("PUBLICATION_BINDING_V1.json", {"schema": "hepta.cold-table-publication-binding.v1",
    "current_main": base, "original_source_freeze": {"path": str(freeze_path), **identity(freeze_data)},
    "build_gate": {"path": str(B / "build_gates_v1/FINAL_GATE_RECEIPT.json"), **identity(raw(B / "build_gates_v1/FINAL_GATE_RECEIPT.json"))},
    "scientific_gate": {"path": str(B / "science_gates_v1/FINAL_SCIENCE_RECEIPT.json"), **identity(raw(B / "science_gates_v1/FINAL_SCIENCE_RECEIPT.json"))},
    "source_input_count": 210, "unchanged_repository_dependencies": dependencies,
    "integration_scope": "Only the reviewed cold module, numeric helper, six tests, example, five lib insertion lines, and eight changed test-output/comment lines.",
    "scientific_reruns": 0, "source_changes": 0})
add(O / "README_ZH.md", CAN + "/README_ZH.md", "12_interpretation")
add(Path(__file__), CAN + "/publication_tools/BUILD_PUBLICATION_V1.py", "13_publication_tool")

grouped = collections.defaultdict(list)
for row in records.values():
    grouped[row["category"]].append(row)
groups = []
for category in sorted(grouped):
    batches, batch, n = [], [], 0
    for row in sorted(grouped[category], key=lambda r: (r["handwritten_lines"] == 0, r["relative_path"])):
        if batch and n + row["handwritten_lines"] > 498:
            batches.append(batch)
            batch, n = [], 0
        batch.append(row)
        n += row["handwritten_lines"]
    if batch:
        batches.append(batch)
    for index, batch in enumerate(batches, 1):
        group = category + ("_" + str(index).zfill(2) if len(batches) > 1 else "")
        for row in batch:
            row["group"] = group
        groups.append({"name": group, "file_count": len(batch), "handwritten_lines": sum(r["handwritten_lines"] for r in batch),
            "message": "research: preserve cold-table " + group.replace("_", " "), "files": [r["relative_path"] for r in batch]})
assert all(g["handwritten_lines"] <= 498 for g in groups)
scientific_files = sorted(p for p in (B / "science_gates_v1").rglob("*") if p.is_file())
qualification_files = [p for p in scientific_files if "qualification_v1" in p.parts]
assert len(qualification_files) == 487, len(qualification_files)
for p in scientific_files:
    dest = CAN + "/actual/" + p.relative_to(B / "science_gates_v1").as_posix()
    assert raw(S / dest) == raw(p), str(p)
for item in freeze["all_inputs"]:
    exact(item["path"], item)
for rel, row in records.items():
    assert exact(S / rel, row) == raw(row["original_path"])
manifest_rel = CAN + "/PUBLICATION_MANIFEST_V1.json"
manifest = {"schema": "hepta.publication-manifest.v1", "stage": "progress-tail-cold-table-v4",
    "source_directory": str(S), "destination_directory": "", "status": "exact_review_candidate_no_new_science",
    "approved_base": base, "files": list(records.values()), "groups": groups,
    "manifest_self_group": groups[-1]["name"], "file_count_excluding_manifest": len(records),
    "total_bytes_excluding_manifest": sum(x["bytes"] for x in records.values()),
    "expected_existing_git_blobs": {p: row[2] for p, row in priors.items()},
    "required_dependency_sha256": dependencies, "scientific_source_freeze_sha256": digest(freeze_data),
    "all_qualification_original_files": len(qualification_files), "all_science_gate_files": len(scientific_files),
    "history_archive_members": len(history), "private_payloads": [], "native_executables_published": []}
mp = emit(S / manifest_rel, json_bytes(manifest))
expected = set(records) | {manifest_rel}
assert {p.relative_to(S).as_posix() for p in S.rglob("*") if p.is_file()} == expected
receipt = {"schema": "hepta.cold-table-publication-preparation.v1", "all_exact": True, "source_directory": str(S),
    "manifest": {"path": str(mp), **identity(raw(mp))}, "readme": {"path": str(S / CAN / "README_ZH.md"), **identity(raw(S / CAN / "README_ZH.md"))},
    "base": base, "file_count_excluding_manifest": len(records), "groups": groups,
    "total_bytes_excluding_manifest": manifest["total_bytes_excluding_manifest"],
    "qualification_original_files": len(qualification_files), "science_gate_original_files": len(scientific_files),
    "frozen_inputs_unchanged": 210, "existing_main_dependencies_verified": 170,
    "source_history_members": len(history), "source_history_archives": len(packs),
    "scientific_executions": 0, "cargo_executions": 0, "git_mutations": 0}
emit(O / "PREPARE_RECEIPT_V1.json", json_bytes(receipt))
print(json.dumps({k: v for k, v in receipt.items() if k != "groups"}, ensure_ascii=False, sort_keys=True))
