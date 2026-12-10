#!/usr/bin/env python3
"""Seal existing test receipts only; does not compile or rerun any test."""
import collections
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile

CFG = json.loads(r'''{"root":"/home/qian-qi/hepta-standalone-audit-60d150e3","source_root":"/home/qian-qi/hepta-standalone-source-60d150e3","package_name":"evidence-package-v1","executed_source":"0c8d346059a5ccbe5eb1a7b9d0d4c9bcbfa79306","integrated_source":"e4900ed9ccbce2d0b82f908c7b53eaa563cfd2fd","integrated_tree":"72f44ddd98e1eb36f3bd274bd2fa792c3e44bba2","base":"f95c3c6e2b9f3f4dc49b6cfeb4bcbe3f390d62d1","top_files":["BEHAVIOR_RUN_RESULT.json","ENVIRONMENT.json","R20_RERUN_RESULT.json","R20_RUN_RESULT.json","RUN_RESULT.json","build-native_financial_r20_20261101.stderr","build-native_financial_r20_20261101.stdout","build-native_kernel_r19_20261101.stderr","build-native_kernel_r19_20261101.stdout","build-native_owner_r18_20261101.stderr","build-native_owner_r18_20261101.stdout","build-native_owner_r19_20261101.stderr","build-native_owner_r19_20261101.stdout","build-native_runtime_r20_20261101.stderr","build-native_runtime_r20_20261101.stdout","build-r12.stderr","build-r12.stdout","create-venv.stderr","create-venv.stdout","fetch.stderr","fetch.stdout","financial-cdf-smoke.json","install-numerics.stderr","install-numerics.stdout","kernel-closed-form.stderr","kernel-closed-form.stdout","owner-seven-cases.stderr","owner-seven-cases.stdout","r12-event-replay.stderr","r12-event-replay.stdout","r12-native-contract.stderr","r12-native-contract.stdout","r20-development-crash-replay-rerun.stderr","r20-development-crash-replay-rerun.stdout","r20-development-crash-replay.stderr","r20-development-crash-replay.stdout","toolchain.stderr","toolchain.stdout"],"known_output_directories":["kernel-closed-form","owner-seven-cases","r12-native-contract","r12-event-replay","r20-development-crash-replay","r20-development-crash-replay-rerun","r20-failed-case-controlled-repeat","build","source/tools/hcsn/unified_cell_r12_20261031/native/evidence/build"],"inputs":[{"name":"standalone-source-restoration.json","bytes":54271,"sha256":"bf56bd9402860a3f6d0cfbaad1653008e5abf026910ba7db77ada8a422a345df"},{"name":"standalone-archive-audit.json","bytes":24185,"sha256":"3343b6af841596f633b4135ae39c2528d7f5eb68f5d890e6cf296028bc67859e"},{"name":"API_SOURCE_PREIMAGE.json","bytes":170929,"sha256":"b6a09ad7ae5560445174cf8c98cab34cbf3ab067b00f4d922526f33b851ad34d"}],"expected_results":[{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/R20_RERUN_RESULT.json","bytes":888,"sha256":"526226b488396b89b8c020e101272b07fc15a6b58406b3b6854fd6f4eec99ddc"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/RUN_RESULT.json","bytes":5823,"sha256":"d9f1ac70b0f0425f2e45c829b39b43adb3958910dd6c6fe24bcf777ca707dd26"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/R20_RUN_RESULT.json","bytes":881,"sha256":"b3fc1300da1e946b048d51e36365d2a770e413f20a99e82426e3686e9dc3bffc"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/BEHAVIOR_RUN_RESULT.json","bytes":3645,"sha256":"d7db17bc4222a20f151fa0775302da165bb392927a11150930454dba5b0d6f27"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/owner-seven-cases/RESULT.json","bytes":1524,"sha256":"c4d6460b9af4bc772129ebbee63696eb401a29ddd8ae28f9aa871624a7110874"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/owner-seven-cases/six_original_cases/RESULT.json","bytes":1257,"sha256":"48126fbaa1eb5ae581306a3b2255b61f6864c0570af1d84cbe443e8c28e9d6e6"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/r20-development-crash-replay-rerun/RESULT.json","bytes":74906,"sha256":"89d8690c6ef654f7cdac443825b1cd04c078655c605e53072c0218985ef01d96"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/r12-native-contract/RESULTS.json","bytes":1005395,"sha256":"63aadb4c3a40a7c0a9f2feb4d1f14917034223b68ef0ec6fd06d0f8d46ceea13"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/r20-failed-case-controlled-repeat/RESULT.json","bytes":1120,"sha256":"b9a23fd7e4d53c169e1e4e286d650093d1a80fda70b3961ba77e7ce829d03873"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/r12-event-replay/RESULTS.json","bytes":385835,"sha256":"31c840e8418dc1d4ca1b9d2f8ece83915cbacb348c404ce1aaacaf5781ca1fd3"},{"path":"/home/qian-qi/hepta-standalone-source-60d150e3/kernel-closed-form/RESULT.json","bytes":88256,"sha256":"8060fed2c384df1b3171c944ec7785952e1b87e425f3258c85dce069b6f4c389"}],"verifier":"#!/usr/bin/env python3\n\"\"\"Read-only verification of standalone restoration execution evidence.\"\"\"\nimport gzip\nimport hashlib\nimport io\nimport json\nfrom pathlib import Path, PurePosixPath\nimport tarfile\n\ndef digest(data):\n    return hashlib.sha256(data).hexdigest()\n\ndef relative(name):\n    p = PurePosixPath(name)\n    if not p.parts or p.is_absolute() or \"..\" in p.parts or \"\\\\\" in name:\n        raise ValueError(\"Unsafe path: \" + name)\n    return p\n\ndef checked(root, record):\n    p = root / relative(record[\"path\"])\n    if p.is_symlink() or not p.is_file():\n        raise ValueError(\"Expected regular evidence file: \" + record[\"path\"])\n    data = p.read_bytes()\n    if len(data) != record[\"bytes\"] or digest(data) != record[\"sha256\"]:\n        raise ValueError(\"Evidence file differs: \" + record[\"path\"])\n    if len(data) > 512000:\n        raise ValueError(\"Physical evidence file exceeds unchanged blob policy\")\n    return data\n\ndef main():\n    root = Path(__file__).resolve().parent\n    manifest = json.loads((root / \"MANIFEST.json\").read_text())\n    members = []\n    for part in manifest[\"member_indexes\"]:\n        members.extend(json.loads(checked(root, part)))\n    expected = {item[\"path\"]: item for item in members}\n    if len(expected) != len(members) or len(members) != manifest[\"member_count\"]:\n        raise ValueError(\"Duplicate or inconsistent member inventory\")\n    for name in expected:\n        relative(name)\n    excluded = []\n    for part in manifest[\"excluded_indexes\"]:\n        excluded.extend(json.loads(checked(root, part)))\n    if len(excluded) != manifest[\"excluded_count\"]:\n        raise ValueError(\"Excluded artifact inventory differs\")\n    compressed = b\"\".join(checked(root, part) for part in manifest[\"payload\"][\"chunks\"])\n    if len(compressed) != manifest[\"payload\"][\"bytes\"] or digest(compressed) != manifest[\"payload\"][\"sha256\"]:\n        raise ValueError(\"Compressed payload differs\")\n    verified = set()\n    raw_bytes = 0\n    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode=\"rb\") as gz:\n        with tarfile.open(fileobj=gz, mode=\"r|\") as archive:\n            for item in archive:\n                relative(item.name)\n                if not item.isfile() or item.name not in expected or item.name in verified:\n                    raise ValueError(\"Unexpected, duplicate, or nonregular archive member\")\n                record = expected[item.name]\n                if item.size != record[\"bytes\"]:\n                    raise ValueError(\"Member size differs: \" + item.name)\n                reader = archive.extractfile(item)\n                h = hashlib.sha256()\n                size = 0\n                while True:\n                    block = reader.read(1048576)\n                    if not block:\n                        break\n                    h.update(block)\n                    size += len(block)\n                if size != record[\"bytes\"] or h.hexdigest() != record[\"sha256\"]:\n                    raise ValueError(\"Member content differs: \" + item.name)\n                verified.add(item.name)\n                raw_bytes += size\n    if verified != set(expected) or raw_bytes != manifest[\"raw_member_bytes\"]:\n        raise ValueError(\"Missing or inconsistent members\")\n    for item in manifest[\"readable_receipts\"] + manifest[\"supporting_files\"]:\n        checked(root, item)\n    print(json.dumps({\"status\": \"passed\", \"verified_members\": len(verified),\n                      \"excluded_artifacts_hashed\": len(excluded),\n                      \"raw_member_bytes\": raw_bytes,\n                      \"payload_sha256\": manifest[\"payload\"][\"sha256\"],\n                      \"executed_source\": manifest[\"executed_source\"],\n                      \"integrated_source\": manifest[\"integrated_source\"]}, sort_keys=True))\n\nif __name__ == \"__main__\":\n    main()\n","readme":"# Standalone Rust source restoration and actual execution evidence\n\n## Source identity and integration\n\nThe tests recorded here ran the restored source at commit\n`0c8d346059a5ccbe5eb1a7b9d0d4c9bcbfa79306`.\nIts tree is `24789063264823cf84bec39d768cb75e66079094`,\nand its restoration baseline is\n`93508b1a3681c97b6213fd0236f164b428e72e56`.\n\nThe source integration object is\n`e4900ed9ccbce2d0b82f908c7b53eaa563cfd2fd`, with ordered parents\n`f95c3c6e2b9f3f4dc49b6cfeb4bcbe3f390d62d1` and\n`0c8d346059a5ccbe5eb1a7b9d0d4c9bcbfa79306`.\nIts tree is `72f44ddd98e1eb36f3bd274bd2fa792c3e44bba2`.\n\nThe complete `tools` and `.github` subtrees of f95 are identical to\nthe corresponding subtrees of the 935 baseline. The executed restoration changes\nonly these two root entries, with `tools` changing only `hcsn`\nand `.github` changing only its blob-size allowlist. The integration\ntherefore applies the exact tested restored subtrees while preserving the rest\nof f95. The baseline, executed-source, current, and predicted new root trees\nwere independently serialized and checked against Git SHA1. This is an explicit\nwhole-subtree preimage proof; the API proof does not pretend a local\n`git merge-tree` command was executed.\n\nThe exact delta contains 238 files: 237 additions, including 21 Rust sources,\nand one allowlist modification. There are no deletions or changed HIA paths.\nThe original recovery audit identifies 234 files in five recovered research\ndirectories. The tested candidate also adds the R15 law, R11 numerical kernel,\nand R12 cell Python dependencies required by the recovered verifiers.\nThe R12 `PROTOCOL.json` differs from its original preserved blob only\nby one trailing newline; parsed JSON and all nontrailing-whitespace bytes agree.\n\nAll pre-existing allowlist content is preserved byte for byte. Only these two\nexact immutable archive paths were appended, with their actual SHA256 comments:\n\n- `tools/hcsn/unified_cell_r12_20261031/evidence/NATIVE_EVIDENCE.tar.gz`\n  (671870 bytes; SHA256\n  `dfa3b7c4bd8bbf32f5c4e339217bb8e6191a589571186a0697eebe51151f781c`).\n- `tools/hcsn/unified_cell_r12_20261031/evidence/TRAINING_ARTIFACTS.tar.gz`\n  (904750 bytes; SHA256\n  `c78a2991a82534478587c90486017e149e919f8e400202d6fcd062d080354af7`).\n\nThe existing 512000-byte policy threshold is unchanged. No broad glob was added.\nThis package's physical files are each below that threshold.\n\n## What actually ran\n\n`RUN_RESULT.json` records successful direct Rust compilation of the\nfinancial R20, kernel R19, owner R18, owner R19, and runtime R20 executables using\nRust 1.96.0, edition 2024, and `-D warnings`.\nIt also records the R12 native build and the kernel closed-form probe.\n`BEHAVIOR_RUN_RESULT.json` records all seven original owner R19 cases,\nthe pinned numerical environment setup, and the R12 native numerical contract\nand event replay tests. The original individual command outputs and result\nfiles are preserved in the raw payload.\n\nThe numerical behavior tests used the newly created virtual environment with\nNumPy 2.3.5, SciPy 1.17.0, and mpmath 1.3.0, as recorded by the command receipt\nand installation output. `ENVIRONMENT.json` describes the initial\nglobal Python environment (NumPy 1.26.4 with SciPy/mpmath absent); it must not be\npresented as the environment used by the subsequent numerical tests.\n\nThe R20 executions are separate evidence:\n\n1. **First full attempt failed.** `R20_RUN_RESULT.json` records exit 1\n   after 20.332 seconds in namespace 20261209, with 16 generic worlds and\n   4 financial worlds. The wrapper assertion failure, complete failed case\n   output directory, and underlying runtime logs are retained. The parent\n   diagnosis identified the 02_02 owner-restart read timeout/EAGAIN; any matching\n   raw witness is indexed in `RESULT_SUMMARIES.json`. This failure is\n   not erased by later successful runs, and no source fix is claimed for it.\n2. **Controlled repetition of the failed case passed three times.** The\n   recorded repetitions used the same binary, inputs, and assertions.\n   Their `RESULT.json` reports three results, each with 3 effects,\n   fee 120, and the same owner/provider journal hashes. This is three repeats\n   of one case, not three complete campaigns.\n3. **A fresh complete run passed.** `R20_RERUN_RESULT.json` records\n   exit 0 after 105.436 seconds with the same source, binary, namespace,\n   world counts, and assertions, using a fresh output directory. The full\n   `RESULT.json` reports 180 recovery cases, 15 negative/intervention\n   cases, 605 native processes (581 owner/provider and 24 identification\n   processes), 20 total worlds, and `passed: true`.\n\nThe R20 binary SHA256 is\n`297835e191bf70e30a0231c8d9c0da731c0e7f64237dc105564f991b883fae95`.\nRaw output and executable hashes bind the receipts to the tested artifacts.\n\nThese are actual engineering validation runs on the stated restored source.\nThe historical source and archives retain their original scientific claims\nand limits. This work does not claim to have rerun historical scientific\ncampaigns, establish production admission, cover hostile writers, paired\nrollback, power loss, or prove behaviors outside the recorded local\nLinux IPv4/fsync process-death profile.\n\n## Evidence layout and verification\n\n`MANIFEST.json` binds all compressed chunks, member-index shards,\nexcluded-artifact indexes, readable receipts, and supporting files.\n`payload/` contains consecutive chunks of one deterministic gzip tar\nstream. Member indexes record the exact path, length, and SHA256 of every\nretained raw file. The raw stream includes only the known validation output\ndirectories, original top-level test logs, fresh R12 build receipts, original\nsource/archive audits, and the explicit integration preimage proof.\n\nGenerated executable contents, the virtual environment, and negative-control\n`alternate_artifact` / `identical_artifact` contents are not\narchived. Generated executables and excluded control artifacts are inventoried\nwith their actual sizes and SHA256. Other negative-control output remains\nretained. The broad checked-out source directory is excluded because its exact\nGit objects are restored by the source commit; only the exact fresh R12 build\noutput directory is inspected for execution receipts and binary hashes.\nAny nonregular runtime objects are recorded separately and never extracted.\n\nRun this read-only verifier from any checkout containing this package:\n\n```sh\npython3 qualification/rust_consolidation_20261209/standalone_source_restore/verify_evidence.py\n```\n\nThe verifier hashes every physical chunk and index, checks every raw tar member\nwithout extracting or executing it, rejects duplicate or unsafe paths, checks\nall readable receipts, and reports the verified counts. It does not rerun\ncompilation or scientific experiments. The sealing procedure itself is retained\nas `BUILD_PACKAGE.py` for review; it is not needed for verification.\n"}''')
ROOT = Path(CFG["root"])
SOURCE = Path(CFG["source_root"])
PACKAGE = ROOT / CFG["package_name"]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def stable_read(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        first = os.fstat(fd)
        if not stat.S_ISREG(first.st_mode):
            raise ValueError("Not regular: " + str(path))
        with os.fdopen(os.dup(fd), "rb") as stream:
            data = stream.read()
        last = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if fields(first) != fields(last) or len(data) != first.st_size:
            raise ValueError("Input changed during read: " + str(path))
        return data
    finally:
        os.close(fd)

def record(path, data):
    return {"path": path, "bytes": len(data), "sha256": sha(data)}

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")

def compact(value, depth=0):
    if isinstance(value, list):
        return {"count": len(value)}
    if isinstance(value, dict):
        if depth >= 2:
            return {"keys": list(value), "scalars": {k:v for k,v in value.items()
                    if not isinstance(v, (dict, list))}}
        return {k:compact(v, depth+1) for k,v in value.items()}
    return value

if PACKAGE.exists():
    raise SystemExit("Refuse to replace an existing package")
for item in CFG["expected_results"]:
    data = stable_read(Path(item["path"]))
    assert len(data) == item["bytes"] and sha(data) == item["sha256"], item["path"]
for item in CFG["inputs"]:
    data = stable_read(ROOT / "inputs" / item["name"])
    assert len(data) == item["bytes"] and sha(data) == item["sha256"], item["name"]

paths = []
for name in CFG["top_files"]:
    p = SOURCE / name
    assert p.is_file() and not p.is_symlink(), name
    paths.append(p)
special = []
for folder in CFG["known_output_directories"]:
    base = SOURCE / folder
    assert base.is_dir() and not base.is_symlink(), folder
    for parent, dirs, files in os.walk(base, followlinks=False):
        for name in list(dirs):
            p = Path(parent) / name
            if p.is_symlink():
                dirs.remove(name)
                special.append({"path": p.relative_to(SOURCE).as_posix(),
                                "reason": "Symlink directory content excluded",
                                "target": os.readlink(p)})
        for name in files:
            paths.append(Path(parent) / name)
paths = sorted(set(paths))
members = []
sources = {}
excluded = []
failure_witnesses = []
for p in paths:
    rel = p.relative_to(SOURCE).as_posix()
    st = p.lstat()
    if not stat.S_ISREG(st.st_mode):
        special.append({"path": rel, "mode": oct(st.st_mode),
                        "reason": "Nonregular runtime object excluded"})
        continue
    data = stable_read(p)
    item = record("raw/" + rel, data)
    exclusion = None
    if any(part in {"alternate_artifact", "identical_artifact"}
           for part in p.relative_to(SOURCE).parts):
        exclusion = "Negative-control artifact content excluded; actual hash retained"
    elif data.startswith(b"\x7fELF") or data[:4] in {
            b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",
            b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe"}:
        exclusion = "Generated executable content excluded; actual hash retained"
    if exclusion:
        item["reason"] = exclusion
        excluded.append(item)
    else:
        members.append(item)
        sources[item["path"]] = p
        if rel.startswith("r20-development-crash-replay/") and (
                b"EAGAIN" in data or b"Resource temporarily unavailable" in data
                or b"WouldBlock" in data or b"os error 11" in data):
            failure_witnesses.append({**item,
                "excerpt": data[:8192].decode("utf-8", errors="replace")})
for item in CFG["inputs"]:
    p = ROOT / "inputs" / item["name"]
    data = stable_read(p)
    member = record("audit/" + item["name"], data)
    members.append(member)
    sources[member["path"]] = p

result_paths = [
    "RUN_RESULT.json", "BEHAVIOR_RUN_RESULT.json", "ENVIRONMENT.json",
    "R20_RUN_RESULT.json", "R20_RERUN_RESULT.json", "financial-cdf-smoke.json",
    "kernel-closed-form/RESULT.json", "owner-seven-cases/RESULT.json",
    "owner-seven-cases/six_original_cases/RESULT.json",
    "r12-native-contract/RESULTS.json", "r12-event-replay/RESULTS.json",
    "r20-development-crash-replay-rerun/RESULT.json",
    "r20-failed-case-controlled-repeat/RESULT.json",
]
result_summaries = {}
for name in result_paths:
    p = SOURCE / name
    data = stable_read(p)
    result_summaries[name] = {**record(name, data),
                              "summary": compact(json.loads(data))}
full = json.loads(stable_read(SOURCE / "r20-development-crash-replay-rerun/RESULT.json"))
assert full["passed"] is True and full["cases"] == 180
assert len(full["cases_detail"]) == 180
assert full["negative_and_intervention_cases"] == 15
assert full["native_processes"] == 605
repeat = json.loads(stable_read(SOURCE / "r20-failed-case-controlled-repeat/RESULT.json"))
first = json.loads(stable_read(SOURCE / "R20_RUN_RESULT.json"))
rerun = json.loads(stable_read(SOURCE / "R20_RERUN_RESULT.json"))
assert first["returncode"] == 1 and rerun["returncode"] == 0
for name in ["RUN_RESULT.json", "BEHAVIOR_RUN_RESULT.json"]:
    report = json.loads(stable_read(SOURCE / name))
    assert report["source_commit"] == CFG["executed_source"]
    assert all(r["returncode"] == 0 for r in report["records"])
assert first["source_commit"] == rerun["source_commit"] == CFG["executed_source"]
binary = SOURCE / "build/native_runtime_r20_20261101"
if not binary.exists():
    matching = [p for p in (SOURCE / "build").iterdir() if "native_runtime_r20" in p.name]
    assert len(matching) == 1
    binary = matching[0]
assert sha(stable_read(binary)) == full["binary_sha256"]
assert full["binary_sha256"] == "297835e191bf70e30a0231c8d9c0da731c0e7f64237dc105564f991b883fae95"
summary = {
    "executed_source": CFG["executed_source"],
    "integrated_source": CFG["integrated_source"],
    "integrated_tree": CFG["integrated_tree"],
    "records": result_summaries,
    "first_r20_failure_witnesses": failure_witnesses,
    "r20_full_rerun_summary": compact(full),
    "controlled_repeat": repeat,
    "r20_binary": record(binary.relative_to(SOURCE).as_posix(), stable_read(binary)),
    "scope": "Original existing receipts sealed without rerunning tests; engineering validation only.",
    "environment_note": "ENVIRONMENT.json is initial global Python; numerical tests use the pinned numerical-venv recorded in BEHAVIOR_RUN_RESULT.json.",
}
summary_path = ROOT / "SEALED_RESULT_SUMMARIES_v1.json"
write_json(summary_path, summary)
summary_data = stable_read(summary_path)
members.append(record("audit/RESULT_SUMMARIES.json", summary_data))
sources["audit/RESULT_SUMMARIES.json"] = summary_path
special_report = {
    "nonregular_objects": special,
    "excluded_directories": [
        "numerical-venv",
        "source, except the exact fresh R12 native/evidence/build output directory"
    ],
    "input_roots": CFG["known_output_directories"],
    "top_level_files": CFG["top_files"],
    "unknown_top_level_entries_not_read": sorted(
        p.name for p in SOURCE.iterdir()
        if p.name not in set(CFG["top_files"]) |
        {x.split("/")[0] for x in CFG["known_output_directories"]} |
        {"numerical-venv", "source"}),
}
special_path = ROOT / "SEALED_EXCLUSIONS_v1.json"
write_json(special_path, special_report)
members.append(record("audit/SPECIAL_AND_DIRECTORY_EXCLUSIONS.json", stable_read(special_path)))
sources["audit/SPECIAL_AND_DIRECTORY_EXCLUSIONS.json"] = special_path

members.sort(key=lambda x:x["path"])
excluded.sort(key=lambda x:x["path"])
assert len({m["path"] for m in members}) == len(members)
PACKAGE.mkdir()
compressed_path = ROOT / "sealed-standalone-payload-v1.tar.gz"
with compressed_path.open("xb") as raw:
    with gzip.GzipFile(filename="", mode="wb", compresslevel=9, mtime=0, fileobj=raw) as zipped:
        with tarfile.open(fileobj=zipped, mode="w|", format=tarfile.PAX_FORMAT) as archive:
            for item in members:
                data = stable_read(sources[item["path"]])
                assert len(data) == item["bytes"] and sha(data) == item["sha256"], item["path"]
                entry = tarfile.TarInfo(item["path"])
                entry.size = len(data)
                entry.mode = 0o644
                entry.uid = entry.gid = entry.mtime = 0
                entry.uname = entry.gname = ""
                archive.addfile(entry, io.BytesIO(data))
compressed = stable_read(compressed_path)
chunks = []
for offset in range(0, len(compressed), 360 * 1024):
    index = offset // (360 * 1024)
    name = "payload/stream.tar.gz.part-%04d" % index
    data = compressed[offset:offset+360*1024]
    path = PACKAGE / name
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(data)
    chunks.append(record(name, data))
indexes = []
for offset in range(0, len(members), 400):
    name = "indexes/members-%04d.json" % (offset // 400)
    path = PACKAGE / name
    write_json(path, members[offset:offset+400])
    indexes.append(record(name, stable_read(path)))
excluded_indexes = []
for offset in range(0, len(excluded), 400):
    name = "indexes/excluded-%04d.json" % (offset // 400)
    path = PACKAGE / name
    write_json(path, excluded[offset:offset+400])
    excluded_indexes.append(record(name, stable_read(path)))

readable_names = [
    "RUN_RESULT.json", "BEHAVIOR_RUN_RESULT.json", "R20_RUN_RESULT.json",
    "R20_RERUN_RESULT.json", "ENVIRONMENT.json",
    "r20-development-crash-replay.stderr",
    "r20-development-crash-replay-rerun/RESULT.json",
    "r20-failed-case-controlled-repeat/RESULT.json",
    "owner-seven-cases/RESULT.json", "install-numerics.stdout", "toolchain.stdout",
]
receipts = []
for name in readable_names:
    data = stable_read(SOURCE / name)
    dest = "receipts/" + name
    path = PACKAGE / dest
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    receipts.append(record(dest, data))
for name, src in [
        ("API_SOURCE_PREIMAGE.json", ROOT / "inputs/API_SOURCE_PREIMAGE.json"),
        ("standalone-source-restoration.json", ROOT / "inputs/standalone-source-restoration.json"),
        ("standalone-archive-audit.json", ROOT / "inputs/standalone-archive-audit.json"),
        ("RESULT_SUMMARIES.json", summary_path),
        ("SPECIAL_AND_DIRECTORY_EXCLUSIONS.json", special_path)]:
    data = stable_read(src)
    dest = "receipts/" + name
    (PACKAGE / dest).write_bytes(data)
    receipts.append(record(dest, data))
for item in failure_witnesses:
    if item["bytes"] > 65536:
        continue
    data = stable_read(sources[item["path"]])
    dest = "receipts/failure-witnesses/" + item["path"].removeprefix("raw/")
    path = PACKAGE / dest
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    receipts.append(record(dest, data))

(PACKAGE / "README.md").write_text(CFG["readme"])
(PACKAGE / "verify_evidence.py").write_text(CFG["verifier"])
(PACKAGE / "BUILD_PACKAGE.py").write_bytes(stable_read(Path(__file__)))
supporting = [record(name, stable_read(PACKAGE / name))
              for name in ["README.md", "verify_evidence.py", "BUILD_PACKAGE.py"]]
manifest = {
    "schema": "hepta-standalone-execution-evidence-v1",
    "executed_source": CFG["executed_source"],
    "integrated_source": CFG["integrated_source"],
    "integrated_tree": CFG["integrated_tree"],
    "integration_base": CFG["base"],
    "payload": {"bytes": len(compressed), "sha256": sha(compressed), "chunks": chunks},
    "member_count": len(members),
    "raw_member_bytes": sum(x["bytes"] for x in members),
    "member_indexes": indexes,
    "excluded_count": len(excluded),
    "excluded_indexes": excluded_indexes,
    "readable_receipts": receipts,
    "supporting_files": supporting,
}
write_json(PACKAGE / "MANIFEST.json", manifest)
physical = []
for p in sorted(PACKAGE.rglob("*")):
    if p.is_file():
        data = stable_read(p)
        assert len(data) <= 512000, str(p)
        physical.append({**record(p.relative_to(PACKAGE).as_posix(), data),
                         "git_blob": blob(data)})
checked = subprocess.run([sys.executable, str(PACKAGE / "verify_evidence.py")],
                         capture_output=True, text=True, check=True)
verification = json.loads(checked.stdout)
index = {
    "package_root": str(PACKAGE), "files": physical,
    "file_count": len(physical), "total_bytes": sum(x["bytes"] for x in physical),
    "max_file_bytes": max(x["bytes"] for x in physical),
    "roundtrip": verification, "first_failure_witnesses": failure_witnesses,
    "result_summary": compact(summary),
}
write_json(ROOT / "evidence-package-v1-index.json", index)
print(json.dumps({"package_root": str(PACKAGE), "files": len(physical),
                  "bytes": index["total_bytes"], "max_file_bytes": index["max_file_bytes"],
                  "roundtrip": verification,
                  "first_failure_witnesses": failure_witnesses,
                  "index_path": str(ROOT / "evidence-package-v1-index.json")},
                 sort_keys=True), flush=True)
