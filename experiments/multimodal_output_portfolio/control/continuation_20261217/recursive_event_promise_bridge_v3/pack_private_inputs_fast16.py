"""Fast16 data-only packer: exact 25 original bridge inputs, no scientific imports.
Preserve both observed failures: 16MiB default matcher hit CPU28s; fast 1MiB hit 4MiB output cap.
Retain the original 16MiB match window and use the reviewed fast matcher.
Same originals, limits, format and byte roundtrip; no cloud, network or child process.
"""
from pathlib import Path
import hashlib
import io
import json
import lzma
import os
import resource
import signal
import stat
import sys
import time
import zipfile

SCHEMA = "hepta.fixed677d.promise-private-transport.v1"
INNER_TOTAL, XZ_CAP = 47311025, 4 << 20
START = CPU = None
CHECKS, PHASE = 0, "work"


class Limited(Exception):
    pass


def budget():
    wall, cpu = (88, 29) if PHASE == "publication" else (75, 28)
    if time.monotonic()-START > wall or time.process_time()-CPU > cpu:
        raise Limited("bounded_pack_work_or_publication")


def need(ok, reason):
    global CHECKS
    CHECKS += 1
    budget()
    if not ok:
        raise ValueError(reason)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def pairs(rows):
    result = {}
    for key, value in rows:
        need(key not in result, "duplicate_key")
        result[key] = value
    return result


def state(s):
    return tuple(getattr(s, k) for k in
                 ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode"))


def read(path, pin):
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink(), "physical_input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"] <= 4 << 20,
             "regular_bounded_input")
        raw = handle.read((4 << 20)+1)
        after = os.fstat(handle.fileno())
    need(state(before) == state(after) == state(path.lstat()), "stable_input")
    need(identity(raw) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "whole_input_identity")
    return raw, state(before)


def main():
    global START, CPU, PHASE
    START, CPU = time.monotonic(), time.process_time()
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(90)
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(Limited("CPU_soft_limit")))
    for kind, soft, hard in ((resource.RLIMIT_AS, 768 << 20, 768 << 20),
                            (resource.RLIMIT_CPU, 30, 31),
                            (resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
                            (resource.RLIMIT_NOFILE, 32, 32), (resource.RLIMIT_CORE, 0, 0)):
        a, b = resource.getrlimit(kind)
        h = hard if b == resource.RLIM_INFINITY else min(b, hard)
        s = min(soft, h) if a == resource.RLIM_INFINITY else min(a, soft, h)
        resource.setrlimit(kind, (s, h))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    output, files, error, complete = None, {}, None, False
    receipt = {}
    try:
        need(len(sys.argv) == 5, "argv_sourceSHA_inputSHA_dataRoot_output")
        source_path = Path(__file__).resolve()
        source = source_path.read_bytes()
        input_path = source_path.with_name("PACK_INPUT.json")
        input_raw = input_path.read_bytes()
        need(len(source) <= 32768 and len(input_raw) <= 32768
             and identity(source)["sha256"] == sys.argv[1]
             and identity(input_raw)["sha256"] == sys.argv[2], "source_input_identity")
        spec = json.loads(input_raw, object_pairs_hook=pairs,
                          parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        need(spec["schema"] == SCHEMA+".input" and spec["expanded_bytes"] == INNER_TOTAL
             and spec["split_or_profile_change_permitted"] is False, "fixed_pack_scope")
        data, output = Path(sys.argv[3]), Path(sys.argv[4])
        need(data.is_absolute() and data.resolve() == data and data.is_dir()
             and output.is_absolute() and output.parent.resolve() == output.parent
             and not output.exists() and not output.is_symlink(), "physical_create_only_paths")
        output.mkdir(mode=0o700)

        def save(name, raw, cap):
            need(name not in files and len(raw) <= cap <= 4 << 20
                 and sum(x["bytes"] for x in files.values())+len(raw) <= 5 << 20, "bounded_output")
            with (output/name).open("xb") as handle:
                need(handle.write(raw) == len(raw), "full_write")
                handle.flush()
                os.fsync(handle.fileno())
            need((output/name).read_bytes() == raw, "output_readback")
            files[name] = identity(raw)

        save("source.original.py", source, 32768)
        save("input.original.json", input_raw, 32768)
        pins = spec["files"]
        names = [p["path"] for p in pins]
        expected = ["controller.json", "audit.json", "real_tree_manifest.json"] + [
            "graphs/column_"+str(i).zfill(2)+".json" for i in range(22)]
        need(len(pins) == 25 and len(set(names)) == 25 and set(names) == set(expected)
             and sum(p["bytes"] for p in pins) == INNER_TOTAL, "same_25_originals")
        rows, originals = {}, []
        for pin in pins:
            raw, before = read(data/pin["path"], pin)
            rows[pin["path"]] = raw
            originals.append((pin, before))
        memory = io.BytesIO()
        with zipfile.ZipFile(memory, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
            for name in sorted(rows):
                budget()
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                archive.writestr(info, rows[name])
        raw_zip = memory.getvalue()
        need(len(raw_zip) == INNER_TOTAL+22+sum(76+2*len(n.encode()) for n in names),
             "complete_stored_zip_bytes")
        encoder = lzma.LZMACompressor(format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64,
                                     filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 16 << 20,
                                               "mode": lzma.MODE_FAST, "mf": lzma.MF_HC3,
                                               "nice_len": 32}])
        compressed = bytearray()
        for pos in range(0, len(raw_zip), 65536):
            budget()
            compressed.extend(encoder.compress(raw_zip[pos:pos+65536]))
            if len(compressed) > XZ_CAP:
                raise Limited("NO_PACKAGE_WITHIN_CURRENT_PRIVATE_FILE_CAP")
        compressed.extend(encoder.flush())
        if len(compressed) > XZ_CAP:
            raise Limited("NO_PACKAGE_WITHIN_CURRENT_PRIVATE_FILE_CAP")
        compressed = bytes(compressed)
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
        roundtrip, first = bytearray(), True
        while not decoder.eof:
            budget()
            roundtrip.extend(decoder.decompress(compressed if first else b"", max_length=65536))
            first = False
            need(len(roundtrip) <= len(raw_zip) and (decoder.eof or not decoder.needs_input),
                 "bounded_complete_roundtrip")
        need(not decoder.unused_data and decoder.check == lzma.CHECK_CRC64
             and bytes(roundtrip) == raw_zip, "whole_roundtrip_equal")
        with zipfile.ZipFile(io.BytesIO(roundtrip)) as archive:
            need(archive.namelist() == sorted(rows) and not archive.comment, "roundtrip_namespace")
            for name in sorted(rows):
                need(archive.read(name) == rows[name], "roundtrip_crc_and_original_bytes")
        for pin, before in originals:
            _raw, after = read(data/pin["path"], pin)
            need(before == after, "all_originals_unchanged")
        need(source_path.read_bytes() == source and input_path.read_bytes() == input_raw,
             "source_input_unchanged")
        save("originals.zip.xz", compressed, XZ_CAP)
        receipt = {"bundle_pin": {"xz": {"path": "originals.zip.xz", **identity(compressed)},
                   "stored_zip": identity(raw_zip), "inner_count": 25, "expanded_bytes": INNER_TOTAL},
                   "files": pins, "compression": "whole ZIP_STORED then single LZMA2/16MiB/MODE_FAST/MF_HC3/nice_len32/CRC64",
                   "all_originals_unchanged": True, "roundtrip_original_bytes_equal": True}
        complete = True
    except (Exception, MemoryError) as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:2048]}
    PHASE = "publication"
    try:
        if output is None or not output.is_dir():
            print(json.dumps({"complete": False, "error": error, "no_output_namespace_claimed": True}))
            return 2
        receipt.update({"schema": SCHEMA+".receipt", "complete": complete,
                        "status": "EXACT_PRIVATE_PACKAGE_READY" if complete else "UNKNOWN_NOT_SUBMITTABLE",
                        "error": error, "cpu_seconds": time.process_time()-CPU,
                        "wall_seconds": time.monotonic()-START, "checks_prepublication": CHECKS,
                        "source_child_or_cloud_calls": 0, "cgroup_enforced": False,
                        "normal_terminal_required": True})
        save("PACK_RECEIPT.json", canonical(receipt), 65536)
        save("ARTIFACT_MANIFEST.json", canonical({"schema": SCHEMA+".manifest",
             "complete": complete, "files": [{"name": n, **v} for n, v in sorted(files.items())],
             "manifest_excludes_itself": True}), 32768)
        need({p.name for p in output.iterdir()} == set(files), "final_output_namespace")
        print(json.dumps({"complete": complete, "files": len(files), "namespace_verified": True}))
        return 0 if complete else 2
    except (Exception, MemoryError) as exc:
        print(json.dumps({"complete": False, "prefix_only": True, "publication_error": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
