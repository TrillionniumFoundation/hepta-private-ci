"""Create a public, byte-bound derivative of retained qualification evidence.

This program reads recorded bytes only. It never imports a candidate, invokes a
native service, generates a model query, or re-runs a reference solver.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile


RAW_SHA = "2184f3e22130dcf9f5e2f766ebb18d0eac699e991a5c71cd364a678d366548b1"
PACKAGE = "tools/hcsn/integer_mass_bellman_native_20261231/"
RESEARCH = "research/integer_mass_bellman_native_qualification_20261231/"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def sanitized(value, path="", removed=None):
    """Drop only run-specific artifact locators, retaining content identities."""
    if removed is None:
        removed = []
    if isinstance(value, list):
        return [sanitized(v, path + "/" + str(i), removed) for i, v in enumerate(value)]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        pointer = path + "/" + key
        if key == "uri" or (key == "id" and isinstance(item, str) and item.startswith(("a-", "ctx-"))):
            removed.append(pointer)
        else:
            result[key] = sanitized(item, pointer, removed)
    return result


def make_archive(path, members):
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, raw in sorted(members.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 31, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("original_zip", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("lattice_review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assert identity(args.original_zip.read_bytes()) == {"bytes": 4740185, "sha256": RAW_SHA}
    args.output.mkdir(parents=True, exist_ok=False)
    public = {}
    evidence = {}
    transformations = {}
    originals = {}
    with zipfile.ZipFile(args.original_zip) as z:
        manifest = json.loads(z.read("ARCHIVE_MANIFEST.json"))
        assert len(manifest) == 6606 and len(z.namelist()) == 6607

        def read(name):
            raw = z.read(name)
            assert identity(raw) == manifest[name]
            originals[name] = identity(raw)
            return raw

        def derive(source, destination, transform=None):
            raw = read(source)
            if transform is None:
                value, removed = json.loads(raw), []
                value = sanitized(value, removed=removed)
            else:
                value, removed = transform(json.loads(raw))
            derived = encode(value)
            evidence[destination] = derived
            transformations[destination] = {"original_member": source, "original": identity(raw), "derived": identity(derived), "removed_json_pointers": removed}
            return value

        for name in z.namelist():
            if name.startswith("prepared/source/" + PACKAGE):
                public[name.removeprefix("prepared/source/")] = read(name)
            if name.startswith("prepared/plan/"):
                evidence["frozen_plan/" + name.removeprefix("prepared/plan/")] = read(name)

        def protocol_transform(value):
            del value["execution_policy"]
            return value, ["/execution_policy"]

        derive("prepared/PROTOCOL.json", "PROTOCOL.public.json", protocol_transform)
        evidence["ORIGINAL_FROZEN.json"] = read("prepared/FROZEN.json")
        evidence["ADMISSION.json"] = read("prepared/ADMISSION.json")
        result = json.loads(read("actual_run/RESULT.json"))
        evidence["RESULT.json"] = read("actual_run/RESULT.json")
        derive("actual_run/native/BUILD_DONE.json", "BUILD_DONE.public.json")
        derive("actual_run/native/measurements.json", "measurements.public.json")
        derive("actual_run/native/evaluation_receipt.json", "evaluation_receipt.public.json")

        def close_transform(value):
            del value["owner"]
            return value, ["/owner"]

        derive("actual_run/native/OWNER_CLOSED.json", "OWNER_CLOSED.public.json", close_transform)

        def import_transform(value):
            del value["client_alias"]
            del value["platform"]
            del value["selected_client"]["path"]
            del value["selected_service"]["path"]
            return value, ["/client_alias", "/platform", "/selected_client/path", "/selected_service/path"]

        derive("import_preflight/IMPORT_RESULT.json", "import_preflight/IMPORT_RESULT.public.json", import_transform)
        evidence["import_preflight/mechanical/RESULT.json"] = read("import_preflight/mechanical/RESULT.json")
        evidence["import_preflight/mechanical/stdout.txt"] = read("import_preflight/mechanical/stdout.txt")
        evidence["import_preflight/mechanical/stderr.txt"] = read("import_preflight/mechanical/stderr.txt")
        evidence["integer_mass_bellman.so"] = read("actual_run/native/integer_mass_bellman.so")
        records = []
        for sequence in range(1, 521):
            prefix = f"actual_run/native/calls/{sequence:04d}/"
            comparison = json.loads(read(prefix + "COMPARISON.json"))
            intent = json.loads(read(prefix + "INTENT.json"))
            done = json.loads(read(prefix + "DONE.json"))
            receipt_raw = read(prefix + "RECEIPT.json")
            removed = []
            receipt = sanitized(json.loads(receipt_raw), removed=removed)
            buffers = {}
            for filename in ("config.bin", "query.bin", "before.bin", "returned_0.bin", "returned_1.bin", "returned_2.bin"):
                raw = read(prefix + filename)
                ident = identity(raw)
                target = "buffers/" + ident["sha256"] + ".bin"
                if target in evidence:
                    assert evidence[target] == raw
                else:
                    evidence[target] = raw
                buffers[filename] = {**ident, "member": target}
            assert comparison["sequence"] == intent["sequence"] == done["sequence"] == sequence
            assert identity(read(prefix + "INTENT.json")) == done["intent"]
            assert identity(receipt_raw) == done["receipt"]
            assert comparison["after"] == done["after"] == {k: buffers["returned_2.bin"][k] for k in ("bytes", "sha256")}
            assert type(receipt["values"][0]) is int and receipt["values"] == [done["status"]]
            assert receipt["termination_confirmed"] is True
            records.append({
                "sequence": sequence, "comparison": comparison, "receipt_public": receipt,
                "buffers": buffers,
                "originals": {f: manifest[prefix + f] for f in ("INTENT.json", "RECEIPT.json", "DONE.json", "COMPARISON.json")},
                "removed_receipt_json_pointers": removed,
                "intent_fields": {k: v for k, v in intent.items() if k != "request_key"},
                "done_fields": {k: v for k, v in done.items() if k != "request_key"},
                "removed_intent_and_done_json_pointers": ["/request_key"],
            })
        evidence["RECORDS.public.jsonl"] = b"".join(encode(row) for row in records)
        counts = {}
        for row in records:
            key = row["comparison"]["kind"]
            counts[key] = counts.get(key, 0) + 1
        assert counts == result["categories"] == {"retained": 480, "width": 8, "rejection": 32}
        provenance = {
            "schema": "hepta.integer-mass-bellman-public-derivative.v1",
            "original_archive": {"bytes": 4740185, "sha256": RAW_SHA, "members": 6607, "manifest_members": 6606, "source_bytes_excluding_manifest": 297736788},
            "original_protocol_sha256": result["protocol_sha256"],
            "original_runtime_identity": result["runtime_identity"],
            "method": "post-execution extraction of recorded bytes only; this derivative is not a replacement frozen runtime or execution protocol",
            "all_model_native_reference_calls_during_extraction": 0,
            "omitted_categories": ["host absolute paths and path-derived import alias", "Library identifiers and private tool job metadata", "service database and service-instance artifact/context locators", "request-key and owner labels"],
            "preserved": ["exact qualified module source bytes", "complete frozen numerical input plan and retained answers", "all 520 actual config/query/before/returned buffer bytes", "all 520 decoded comparisons and numeric receipt fields", "actual image bytes and static installation identities", "build-admission numeric measurements", "original byte identities and explicit JSON-field removals"],
            "transformations": transformations,
            "original_members_used": originals,
            "derivative_members": {name: identity(raw) for name, raw in evidence.items()},
        }
        evidence["PROVENANCE.json"] = encode(provenance)

    forbidden = (b"/home/alex/", b"/workspace/scratch/", b"libfile_", b"hia://", b"pocket4", b"ctx-03f5066", b"a-8ca424b4517444578162d77ca85ef9b5")
    for name, raw in evidence.items():
        if name.endswith((".json", ".jsonl", ".py", ".md", ".txt")):
            for pattern in forbidden:
                assert pattern not in raw, (name, pattern)
    root_review = "research/integer_mass_bellman_native_root_review_20261231/"
    for path in sorted((args.project / root_review).iterdir()):
        if path.is_file():
            public[root_review + path.name] = path.read_bytes()
    lattice = "research/lattice_stopping_independent_review_20261231/"
    for name in ("REVIEW_ZH.md", "SOURCE_BINDING.json"):
        public[lattice + name] = (args.lattice_review / name).read_bytes()
    for name, raw in public.items():
        if name.endswith((".json", ".py", ".md", ".txt", ".hepta")):
            for pattern in forbidden:
                assert pattern not in raw, (name, pattern)
        path = args.output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    research = args.output / RESEARCH
    research.mkdir(parents=True, exist_ok=True)
    make_archive(research / "NUMERIC_EVIDENCE.zip", evidence)
    (research / "RESULT.json").write_bytes(evidence["RESULT.json"])
    (research / "PROTOCOL.public.json").write_bytes(evidence["PROTOCOL.public.json"])
    summary = {
        key: value for key, value in provenance.items()
        if key not in ("original_members_used", "derivative_members", "transformations")
    }
    summary["numeric_evidence"] = identity((research / "NUMERIC_EVIDENCE.zip").read_bytes())
    summary["numeric_members"] = len(evidence)
    summary["complete_provenance_member"] = "PROVENANCE.json"
    (research / "DERIVATION.json").write_bytes(encode(summary))
    shutil.copyfile(__file__, research / "derive_public.py")
    print(json.dumps({"stage": str(args.output), "public_files": len(list(args.output.rglob('*.*'))), "numeric_evidence": summary["numeric_evidence"], "numeric_members": len(evidence), "native_or_model_calls": 0}))


if __name__ == "__main__":
    main()
