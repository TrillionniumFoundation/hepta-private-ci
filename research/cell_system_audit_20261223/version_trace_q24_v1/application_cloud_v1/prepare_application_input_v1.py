"""Package exact retained bytes for one future application qualification; execute no candidate code."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import stat
import tarfile

ROOT = Path("/home/qian-qi/hepta-cell-fcf2-version-trace-q24-20261223-v1")
RETAINED = ROOT / "cloud-build-retained-v1"
DEST = ROOT / "application-preparation-v1"
SOURCE_SHA = "f0b9e2f6803e8173b0fe06746ba975b8f8f455e128473f6c8932a673bf20bb03"
PINS = {
    "build/BUILD_RESULT.json": ("raw/build/BUILD_RESULT.json", "493f0d73aa75440f483f80e73fdd6c9d937149fea501b723f58b9834a007719c"),
    "build/BUILD_INPUT.json": ("raw/build/BUILD_INPUT.json", "1c63131e43da671c5166f65612c819b05b1bc9df861d0fef23da20047afbe4a6"),
    "build/COMPILER.stdout": ("raw/build/COMPILER.stdout", "1585ca36f607b7d6cce1b71051a0930dd07fb7d7a3387d79cdaa9068fd77f12b"),
    "build/OBJECT_INSPECTION.json": ("raw/build/OBJECT_INSPECTION.json", "1e738f3eafe7e05833904148207fab0ed6beac800f3aa87a1dac9192be0a5bcb"),
    "build/trace.o": ("raw/build/trace.o", "98f5fb74931f65c830df6246c29200ed5cdd2fa183788c23f18f0d4328875485"),
    "build/libversion_trace.so": ("raw/build/libversion_trace.so", "160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668"),
    "review/FRAME_CHECK_V1.json": ("frame-review-v1/FRAME_CHECK_V1.json", "a69069f7719fe9326dd30f79add968d505ab1ed9b8b7cea472a671e09c23f8d9"),
    "review/STACK_CALL_PROJECTION_V1.json": ("frame-review-v1/STACK_CALL_PROJECTION_V1.json", "8880a9085b17d79543e84ef842006fdf12db2abfb3d54c8a186c7ea2d0ad9233"),
    "review/ARTIFACT_CHECK_V1.json": ("ARTIFACT_CHECK_V1.json", "7c69f7766fe41e7cadaa6b051baa820b283fe322162f489b1f0acc8973e8cb11"),
    "origin/NORMAL_EXECUTE_RESULT_V1.json": ("../cloud-build-v2/NORMAL_EXECUTE_RESULT_V1.json", "780d3c0be2d091f1f8f2f23051148c7284adc6cf7c8b987b683378e8e28cbfb2"),
    "origin/NORMAL_COLLECT_RESULT_V1.json": ("../cloud-build-v2/NORMAL_COLLECT_RESULT_V1.json", "5ab00c20aaaa0fd4eb0e55c3a45dd70a18e2049e47b220127a5c218698336f38"),
    "origin/VERSION_TRACE_BUILD_ARCHIVE.json": ("artifacts/VERSION_TRACE_BUILD_ARCHIVE.json", "461ece75986557ff5e880d9be29e9fb5722137869668e30835ae864c136133bc"),
    "origin/VERSION_TRACE_BUILD_RESULT.json": ("artifacts/VERSION_TRACE_BUILD_RESULT.json", "4b464b40ca7488c45e09c40ab90a8debf8aa3286db2c4ea2f734fe2586e26e2d"),
    "origin/VERSION_TRACE_BUILD_TERMINAL.json": ("artifacts/VERSION_TRACE_BUILD_TERMINAL.json", "50672be26434223c69dbb302ebe0df6bbb05391fef9d91ed2857363311d9d385"),
    "origin/hepta-input-attestation.json": ("artifacts/hepta-input-attestation.json", "1027fcf5efc3f8518abf010b5039576b0b78f7d2b8aa61303bd3d73d30f5d603"),
    "origin/hepta-process-resources.json": ("artifacts/hepta-process-resources.json", "8cb56f246da2b44c870b1f93b0334d9f92f2e699b0dd8c3ec36bd554c1ce147a"),
    "rendered/BUILD_RESULT.json": ("raw/rendered/BUILD_RESULT.json", "425fe3e879016649ca6acddbded3a40ab9d2e5544ee3c550b6d0001f15305a9a"),
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "not an ordinary single-link source")
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) and len(raw) == after.st_size,
            "source changed while copying")
    return raw


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def main():
    require(__debug__, "optimized packing is not allowed")
    DEST.mkdir(mode=0o700)
    files, origins = {}, {}
    original_manifest = RETAINED / "raw/candidate/SOURCE_MANIFEST_V1.json"
    manifest_raw = read(original_manifest)
    require(digest(manifest_raw) == SOURCE_SHA, "candidate manifest changed")
    files["candidate/SOURCE_MANIFEST_V1.json"] = manifest_raw
    origins["candidate/SOURCE_MANIFEST_V1.json"] = str(original_manifest)
    manifest = json.loads(manifest_raw)
    require(len(manifest["source_files"]) == 17, "source count changed")
    for row in manifest["source_files"]:
        require(Path(row["path"]).name == row["path"], "source filename differs")
        original = RETAINED / "raw/candidate/source" / row["path"]
        raw = read(original)
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "candidate source differs")
        name = "candidate/source/" + row["path"]
        files[name], origins[name] = raw, str(original)
    for name, (relative, expected) in PINS.items():
        original = RETAINED / relative
        raw = read(original)
        require(digest(raw) == expected, "retained artifact differs: " + relative)
        files[name], origins[name] = raw, str(original)
    require(len(files) == 35, "fixed copied member count differs")
    inventory = [{"path": name, "bytes": len(raw), "sha256": digest(raw), "origin": origins[name]}
                 for name, raw in sorted(files.items())]
    content = {"schema": "hepta.version_trace_q24.application_input.v1",
               "scope": "exact retained scientific source and actual build artifacts; no candidate import or execution",
               "source_manifest_sha256": SOURCE_SHA, "members": inventory,
               "new_compiler_f0": 0, "new_application_f0": 0, "new_numerical_cases": 0}
    manifest_name = "INPUT_CONTENT_MANIFEST_V1.json"
    files[manifest_name] = json_bytes(content)
    for name, raw in sorted(files.items()):
        put(DEST / "input" / name, raw)
    archive_buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=archive_buffer, mode="wb", filename="", mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as archive:
            for name, raw in sorted(files.items()):
                member = tarfile.TarInfo(name)
                member.size, member.mode, member.mtime = len(raw), 0o600, 0
                archive.addfile(member, io.BytesIO(raw))
    archive_raw = archive_buffer.getvalue()
    require(len(archive_raw) <= 4194304, "private input single-file profile bound exceeded")
    require(sum(map(len, files.values())) <= 2097152, "declared input expansion exceeded")
    with tarfile.open(fileobj=io.BytesIO(archive_raw), mode="r:gz") as archive:
        members = archive.getmembers()
        require(len(members) == 36 and {x.name for x in members} == set(files), "archive member inventory differs")
        for member in members:
            require(member.isfile() and archive.extractfile(member).read() == files[member.name],
                    "archive bytes differ")
    for name, original in origins.items():
        require(read(Path(original)) == files[name], "origin changed during artifact-only packing")
    archive_name = "APPLICATION_INPUT_V1.tar.gz"
    put(DEST / archive_name, archive_raw)
    put(DEST / manifest_name, files[manifest_name])
    result = {"status": "PASS_ARTIFACT_ONLY", "archive": {"path": str(DEST / archive_name),
              "bytes": len(archive_raw), "sha256": digest(archive_raw),
              "git_blob_sha1": hashlib.sha1(b"blob " + str(len(archive_raw)).encode() + b"\0" + archive_raw).hexdigest()},
              "content_manifest": {"path": str(DEST / manifest_name), "bytes": len(files[manifest_name]),
              "sha256": digest(files[manifest_name])}, "archive_members": 36,
              "expanded_logical_bytes": sum(map(len, files.values())), "copied_originals": 35,
              "all_origin_bytes_unchanged": True, "new_compiler_f0": 0, "new_application_f0": 0,
              "new_numerical_cases": 0, "application_execution_authorized": False}
    put(DEST / "PACK_RESULT_V1.json", json_bytes(result))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
