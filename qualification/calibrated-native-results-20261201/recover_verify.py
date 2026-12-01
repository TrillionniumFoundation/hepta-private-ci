"""Restore the complete qualification bytes without running any model or test."""
import hashlib, io, json, resource, sys, tarfile, time
from pathlib import Path, PurePosixPath

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def document(path):
    return json.loads(path.read_bytes())

def verify_inventory(root, filename, allow_self=True):
    raw=(root/filename).read_bytes()
    entries=json.loads(raw)
    present={str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()}
    if allow_self:
        require(present==set(entries)|{filename}, "complete inventory")
    for name, pin in entries.items():
        relative=PurePosixPath(name)
        require(not relative.is_absolute() and ".." not in relative.parts and "\\" not in name, "inventory path")
        data=(root/name).read_bytes()
        require(len(data)==pin["bytes"] and sha(data)==pin["sha256"], "inventory bytes: "+name)
    return len(entries)

def main():
    start=time.perf_counter(); cpu=resource.getrusage(resource.RUSAGE_SELF)
    require(len(sys.argv)==4, "usage: recover_verify.py ARCHIVE PACKAGING_JSON NEW_OUTPUT")
    archive_path, metadata_path, output=map(Path, sys.argv[1:])
    metadata=document(metadata_path)
    raw=archive_path.read_bytes()
    require(len(raw)==metadata["bytes"] and sha(raw)==metadata["sha256"], "whole archive")
    output.mkdir(exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as archive:
        members=archive.getmembers()
        require(len(members)==metadata["tar_members"]<=512, "member count")
        require(sum(x.size for x in members)==metadata["uncompressed_bytes"]<=20*1024*1024, "expansion bound")
        require(len({x.name for x in members})==len(members), "duplicate members")
        for item in members:
            relative=PurePosixPath(item.name)
            require(item.isfile() and not relative.is_absolute() and ".." not in relative.parts
                and "\\" not in item.name, "safe archive member")
            target=output.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(archive.extractfile(item).read())
    require(sha((output/"MANIFEST.json").read_bytes())==metadata["manifest_sha256"], "manifest pin")
    total=verify_inventory(output,"MANIFEST.json")
    require(total==metadata["manifest_entries"], "manifest cardinality")
    require(verify_inventory(output/"prior-attempts", "CAPTURE_MANIFEST.json")==26, "failure inventory")
    report=document(output/"CROSS_HOST_READBACK.json")
    for host in ("desktop","ci"):
        base=output/host/"EXECUTION"
        require(sha((base/"MANIFEST.json").read_bytes())==report[host]["manifest_sha256"], "execution pin")
        require(verify_inventory(base,"MANIFEST.json")==25, "complete native execution")
        execution=document(base/"EXECUTION.json")
        require(execution["status"]=="passed" and execution["public_data_read"] is False
            and execution["final_source_read"] is False and execution["tests_after_fix_or_format"] is False, "scope")
        for name, expected in (("example-controls","7 tests run: 7 passed, 0 skipped"),
                               ("crate-tests","239 tests run: 239 passed, 0 skipped")):
            require(expected in (base/"logs"/(name+".log")).read_text(), "actual control log")
        require([x["name"] for x in execution["commands"]]==["example-controls","crate-tests","release-build",
            "old-command-nongrid","new-command-out-of-range","scoped-fix","final-format","diff-check"], "order")
        require(all(x["exit_code"]==x["expected_exit_code"] for x in execution["commands"]), "exit status")
    source=document(output/"desktop/EXECUTION/SOURCE.json")
    require(len(source["files"])==94 and source["commit"]=="ab5d15b93dc148e6afac88d36c9c52d0d5dca3db", "pinned source")
    for name, pin in source["files"].items():
        require(sha((output/"source-before-tools"/name).read_bytes())==pin, "original source byte")
    for name in ("digits_kernel_router.rs","calibrated_tests.rs"):
        require((output/"desktop/EXECUTION/SOURCE_AFTER_TOOLS"/name).read_bytes()
            ==(output/"ci/EXECUTION/SOURCE_AFTER_TOOLS"/name).read_bytes(), "cross-host final formatting")
    binary=(output/"binaries/desktop-digits_kernel_router").read_bytes()
    require(len(binary)==report["desktop"]["binary"]["bytes"] and sha(binary)==report["desktop"]["binary"]["sha256"], "actual local ELF")
    ci_zip=(output/"CI_ORIGINAL.zip").read_bytes()
    require(len(ci_zip)==report["ci_zip"]["bytes"] and sha(ci_zip)==report["ci_zip"]["sha256"], "original CI ZIP")
    after=resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps(dict(schema="hepta.calibrated-native.archive-recovery.v1", status="passed",
        archive_sha256=sha(raw), all_members_verified=len(members), manifest_entries=total,
        execution_manifest_entries=50, source_files=94, failure_manifest_entries=26,
        actual_local_elf_verified=True, ci_elf_retained=False,
        native_tests_rerun=False, native_models_executed=False, public_data_read=False, final_source_read=False,
        wall_seconds=time.perf_counter()-start,
        cpu_seconds=after.ru_utime+after.ru_stime-cpu.ru_utime-cpu.ru_stime)), flush=True)

if __name__=="__main__":
    main()
