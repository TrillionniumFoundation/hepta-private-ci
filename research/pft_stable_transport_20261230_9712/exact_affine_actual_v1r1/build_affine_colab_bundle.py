"""Static byte-only bundle preparation. Does not import any experiment module."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import zipfile

SOURCE_NAMES = ("affine_contract.py", "affine_linear.py", "affine_lift.py",
                "wire_process_cleanup_v2.py", "affine_actual_spec.py",
                "affine_actual_inputs.py", "affine_actual_run.py")
REVIEW_FILES = tuple("source/" + n for n in SOURCE_NAMES) + (
    "affine_colab_operator.py.in", "build_affine_colab_bundle.py",
    "EXECUTION_PROTOCOL.json", "README_ZH.md", "OPERATION_BOUND_ZH.md")
INPUT_PIN = {"bytes": 86463, "sha256": "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"}
CAPSULE_PIN = {"bytes": 42008, "sha256": "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8"}
CORE_SHA = {
    "affine_contract.py": "dd5a40cff35c586a1c3b6a4f882fa310b3196c41cbf8fa6af4ac9d35fa65b060",
    "affine_linear.py": "6d66bd12659b6181f531ea0286e2b66e59f7cfffc2d083dd3796ad3d3a4dc1c2",
    "affine_lift.py": "9fc99cd72ce7923e35a8c8da1a020bfd196b9728f930888b726688a037366c20",
    "wire_process_cleanup_v2.py": "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2",
}
READS = {"attempted": 0, "completed": 0, "bytes": 0}


def need(value, code):
    if not value:
        raise ValueError(code)


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(type(key) is str and key not in result, "DUPLICATE_JSON")
            result[key] = value
        return result
    def reject(unused):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=str, parse_constant=reject)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def read(path, cap):
    READS["attempted"] += 1
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and 0 <= info.st_size <= cap, "READ_FILE_CAP")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            raw = handle.read(cap + 1)
            READS["bytes"] += len(raw)
        after = os.fstat(fd)
        need(len(raw) == info.st_size and len(raw) <= cap and READS["bytes"] <= 2097152,
             "READ_EXTENT_OR_TOTAL_CAP")
        need((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "READ_CHANGED")
        READS["completed"] += 1
        return raw
    finally:
        os.close(fd)


def create(path, raw):
    with path.open("xb") as handle:
        need(handle.write(raw) == len(raw), "SHORT_WRITE")
        handle.flush()
    return ident(raw)


def archive_bytes(members):
    need(len(members) == 10 and sum(map(len, members.values())) <= 1048576,
         "UNPACKED_ROSTER_OR_CAP")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=9, allowZip64=False) as archive:
        for name, raw in sorted(members.items()):
            need("/" not in name and "\\" not in name, "MEMBER_PATH")
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw, compresslevel=9)
    result = buffer.getvalue()
    need(len(result) <= 196608, "COMPRESSED_SOURCE_ARCHIVE_CAP")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--review-sha256", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    root, input_path = Path(args.root).resolve(), Path(args.input).resolve()
    out = Path(args.out).absolute()
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    wall, cpu = time.monotonic(), time.process_time()
    report = {"schema": "pft.exact-affine.bundle-build.v1", "status": "entered",
              "errors": [], "output_files": {}, "core_imports": 0, "core_calls": 0,
              "numeric_array_decodes": 0, "npz_decodes": 0, "model_calls": 0,
              "source_generation_only": True, "automatic_retry": False}
    originals, expected = {}, {}
    code = 2
    try:
        review_path = root / "SOURCE_REVIEW_MANIFEST_V1.json"
        review_raw = read(review_path, 32768)
        need(ident(review_raw)["sha256"] == args.review_sha256, "REVIEW_PIN")
        review = parse(review_raw)
        need(review["schema"] == "pft.exact-affine.actual-source-review.v1" and
             set(review["files"]) == set(REVIEW_FILES), "REVIEW_ROSTER")
        for name in REVIEW_FILES:
            raw = read(root / name, 65536)
            need(ident(raw) == review["files"][name], "REVIEW_FILE_PIN")
            originals[name], expected[name] = raw, ident(raw)
        need(Path(__file__).resolve() == root / "build_affine_colab_bundle.py", "BUILDER_ORIGIN")
        for name, digest in CORE_SHA.items():
            need(expected["source/" + name]["sha256"] == digest, "QUALIFIED_CORE_PIN")
        protocol_raw = originals["EXECUTION_PROTOCOL.json"]
        protocol = parse(protocol_raw)
        need(protocol["schema"] == "pft.exact-affine.existing-data-execution-protocol.v1" and
             protocol["normal_profile"] == "public-ml-600s-work1g-art32m-v1" and
             protocol["normal_contract_sha256"] ==
             "ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc",
             "NORMAL_PROTOCOL_PIN")
        need(protocol["input_pin"] == INPUT_PIN and protocol["capsule_identity"] == CAPSULE_PIN,
             "PROTOCOL_ACTUAL_INPUT_PIN")
        input_raw = read(input_path, 131072)
        need(ident(input_raw) == INPUT_PIN, "ACTUAL_INPUT_BYTES")
        metadata = parse(input_raw)
        need(metadata["schema"] == "pft.exact-affine.actual-reuse-input.v1" and
             metadata["source_audit_accepted"] is True and
             metadata["capsule"]["data_identity"] == CAPSULE_PIN, "ACTUAL_INPUT_METADATA")
        # No base64 decode, Fraction construction, core import or scientific calculation here.
        freeze = {"schema": "pft.exact-affine.actual-freeze.v1",
            "sources": {name: expected["source/" + name] for name in SOURCE_NAMES},
            "inputs": {"AFFINE_INPUT_V1.json": INPUT_PIN}, "protocol": ident(protocol_raw),
            "core_caps": protocol["core_caps"], "limits": protocol["limits"],
            "problem": protocol["problem"], "capsule_identity": CAPSULE_PIN,
            "review_manifest": ident(review_raw), "source_commit": protocol["source_commit"],
            "input_tree": protocol["input_tree"], "input_blob": protocol["input_blob"]}
        freeze_raw = encoded(freeze)
        need(len(freeze_raw) <= 32768, "FREEZE_SIZE")
        members = {name: originals["source/" + name] for name in SOURCE_NAMES}
        members.update({"ACTUAL_FREEZE.json": freeze_raw, "EXECUTION_PROTOCOL.json": protocol_raw,
                        "AFFINE_INPUT_V1.json": input_raw})
        bundle = archive_bytes(members)
        template = originals["affine_colab_operator.py.in"].decode("utf-8")
        replacements = {"@@PAYLOAD_B85@@": base64.b85encode(bundle).decode("ascii"),
                        "@@PAYLOAD_BYTES@@": str(len(bundle)),
                        "@@PAYLOAD_SHA@@": ident(bundle)["sha256"],
                        "@@FREEZE_SHA@@": ident(freeze_raw)["sha256"],
                        "@@REVIEW_SHA@@": ident(review_raw)["sha256"]}
        for marker in replacements:
            need(template.count(marker) == 1, "TEMPLATE_MARKER_MULTIPLICITY")
        for marker in ("@@PAYLOAD_BYTES@@", "@@PAYLOAD_SHA@@", "@@FREEZE_SHA@@", "@@REVIEW_SHA@@"):
            template = template.replace(marker, replacements[marker])
        # Base85 may legitimately contain "@@"; never interpret inserted payload as a template.
        template = template.replace("@@PAYLOAD_B85@@", replacements["@@PAYLOAD_B85@@"])
        entry = template.encode("utf-8")
        need(len(entry) <= 262144, "NORMAL_SOURCE_CAP")
        generated = {"SOURCE_BUNDLE.zip": bundle, "ACTUAL_FREEZE.json": freeze_raw,
                     "NORMAL_COLAB_ENTRY.py": entry}
        request = {"schema": "pft.exact-affine.normal-request-draft.v1",
            "status": "root_must_bind_normal_cli_argv_before_dispatch",
            "request_id": protocol["request_id"], "provider": "colab", "accelerator": "cpu",
            "resource_profile": protocol["normal_profile"],
            "contract_sha256": protocol["normal_contract_sha256"],
            "source": {"local_path": str(out / "NORMAL_COLAB_ENTRY.py"), **ident(entry)},
            "freeze": ident(freeze_raw), "review_manifest": ident(review_raw),
            "artifact_paths": protocol["normal_artifacts"],
            "proposed_phase_keys": {phase: protocol["request_id"] + "-" + phase
                                    for phase in ("plan", "execute", "collect")},
            "automatic_retry": False, "account_override": None,
            "admission_required": "Root source review and exact normal plan/execute/collect requests",
            "qualification_runs": 0, "model_calls": 0, "core_calls_during_build": 0}
        generated["NORMAL_REQUEST_DRAFT.private.json"] = encoded(request)
        for name, raw in generated.items():
            report["output_files"][name] = create(out / name, raw)
        for name, pin in report["output_files"].items():
            need(ident(read(out / name, 262144)) == pin, "OUTPUT_FILE_READBACK")
        report.update(source_and_protocol_before=expected, input_before=INPUT_PIN,
            review_manifest=ident(review_raw), source_archive=ident(bundle),
            source_unpacked_bytes=sum(map(len, members.values())),
            generated_entry=ident(entry), freeze=ident(freeze_raw),
            actual_not_submitted=True, source_cap_checked=True)
        code = 0
    except BaseException as error:
        report["errors"].append({"type": type(error).__name__, "code": str(error)[:512]})
    finally:
        after = {}
        for name, pin in expected.items():
            try:
                after[name] = ident(read(root / name, 65536))
                need(after[name] == pin, "POST_REVIEW_FILE_CHANGED")
            except BaseException as error:
                report["errors"].append({"file": name, "type": type(error).__name__,
                                         "code": str(error)[:240]})
                code = 2
        try:
            report["input_after"] = ident(read(input_path, 131072))
            need(report["input_after"] == INPUT_PIN, "POST_INPUT_CHANGED")
            report["review_manifest_after"] = ident(read(root / "SOURCE_REVIEW_MANIFEST_V1.json", 32768))
            need(report["review_manifest_after"]["sha256"] == args.review_sha256, "POST_REVIEW_CHANGED")
        except BaseException as error:
            report["errors"].append({"type": type(error).__name__, "code": str(error)[:240]})
            code = 2
        report["source_and_protocol_after"] = after
        report["source_and_protocol_unchanged"] = len(expected) == len(REVIEW_FILES) and after == expected
        if not report["source_and_protocol_unchanged"]:
            code = 2
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report.update(status="prepared" if code == 0 and not report["errors"] else "failed",
            file_reads=dict(READS), cost_before_final_serialization={
                "wall_seconds": time.monotonic() - wall, "body_cpu_seconds": time.process_time() - cpu,
                "process_user_cpu_seconds": usage.ru_utime,
                "process_system_cpu_seconds": usage.ru_stime, "peak_rss_kib": usage.ru_maxrss})
        try:
            raw = encoded(report)
            need(len(raw) <= 65536, "BUILD_RECEIPT_CAP")
            create(out / "BUILD_RECEIPT.json", raw)
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
        except BaseException:
            code = 2
            try:
                sys.stdout.buffer.write(encoded(report))
                sys.stdout.buffer.flush()
            except BaseException:
                pass
    return code


if __name__ == "__main__":
    raise SystemExit(main())
