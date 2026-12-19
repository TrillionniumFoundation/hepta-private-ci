#!/usr/bin/env python3
"""Wrap the pinned failed59 STORED ZIP in XZ, verify a full streaming roundtrip; no content execution."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

SOURCE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-failed59-xz-wrap-20261218-v1.py")
RAW = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-failed59-preservation-20261218-v1/originals_59_failed_prefix.zip")
OUT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-failed59-xz-20261218-v1")
RAW_BYTES = 23360175
RAW_SHA = "ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67"
XZ_CAP, CHUNK = 64 << 20, 65536
FILTERS = [{"id": lzma.FILTER_LZMA2, "dict_size": 16 << 20, "lc": 3, "lp": 0, "pb": 2,
            "mode": lzma.MODE_NORMAL, "nice_len": 64, "mf": lzma.MF_BT4, "depth": 0}]
D = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
START, CPU_START = time.monotonic(), time.process_time()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink]


def directory(path):
    fd = os.open("/", D)
    try:
        for name in path.parts[1:]:
            nxt = os.open(name, D, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise


def regular(fd, name, size=None):
    handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    stream = os.fdopen(handle, "rb")
    s = os.fstat(stream.fileno())
    try:
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and
             (size is None or s.st_size == size), "fixed single-link regular file")
        return stream, s
    except BaseException:
        stream.close()
        raise


def timeout(_sig, _frame):
    raise TimeoutError("110-second XZ data-wrapper deadline")


def main():
    need(len(sys.argv) == 2 and Path(sys.argv[0]) == SOURCE and sys.flags.isolated
         and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize,
         "fixed -I -S -B source invocation")
    source = SOURCE.read_bytes()
    need(len(source) <= 65536 and hashlib.sha256(source).hexdigest() == sys.argv[1],
         "externally fixed source")
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, 110)
    previous = resource.getrlimit(resource.RLIMIT_FSIZE)
    limited = tuple(min(XZ_CAP, x) if x != resource.RLIM_INFINITY else XZ_CAP for x in previous)
    resource.setrlimit(resource.RLIMIT_FSIZE, limited)
    rawfd, parentfd, outfd = directory(RAW.parent), None, None
    try:
        with regular(rawfd, RAW.name, RAW_BYTES)[0] as original:
            first = os.fstat(original.fileno())
            h, n = hashlib.sha256(), 0
            for block in iter(lambda: original.read(CHUNK), b""):
                n += len(block)
                need(n <= RAW_BYTES, "bounded original ZIP")
                h.update(block)
            need(n == RAW_BYTES and h.hexdigest() == RAW_SHA and
                 stamp(first) == stamp(os.fstat(original.fileno())), "complete original ZIP identity")
            parentfd = directory(OUT.parent)
            os.mkdir(OUT.name, mode=0o700, dir_fd=parentfd)
            outfd = os.open(OUT.name, D, dir_fd=parentfd)
            original.seek(0)
            compressor = lzma.LZMACompressor(format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64,
                                           filters=FILTERS)
            fd = os.open("originals_59_failed_prefix.zip.xz", os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW, 0o600, dir_fd=outfd)
            encoded_size, n, h = 0, 0, hashlib.sha256()
            with os.fdopen(fd, "wb") as encoded:
                for block in iter(lambda: original.read(CHUNK), b""):
                    n += len(block)
                    need(n <= RAW_BYTES, "bounded compression read")
                    h.update(block)
                    packed = compressor.compress(block)
                    encoded_size += len(packed)
                    need(encoded_size <= XZ_CAP and encoded.write(packed) == len(packed),
                         "bounded complete XZ write")
                packed = compressor.flush()
                encoded_size += len(packed)
                need(encoded_size <= XZ_CAP and encoded.write(packed) == len(packed), "XZ final block")
                encoded.flush()
                os.fsync(encoded.fileno())
            del compressor
            need(n == RAW_BYTES and h.hexdigest() == RAW_SHA and
                 stamp(first) == stamp(os.fstat(original.fileno())) ==
                 stamp(os.stat(RAW.name, dir_fd=rawfd, follow_symlinks=False)),
                 "original ZIP unchanged through compression")
        decoded = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
        hraw, hxz, count = hashlib.sha256(), hashlib.sha256(), 0
        git = hashlib.sha1(b"blob "+str(encoded_size).encode()+b"\0")
        with regular(outfd, "originals_59_failed_prefix.zip.xz", encoded_size)[0] as encoded:
            before = os.fstat(encoded.fileno())
            for block in iter(lambda: encoded.read(CHUNK), b""):
                need(not decoded.eof, "no concatenated XZ or trailing bytes")
                hxz.update(block)
                git.update(block)
                value = decoded.decompress(block, max_length=CHUNK)
                while True:
                    count += len(value)
                    need(count <= RAW_BYTES, "bounded restored ZIP")
                    hraw.update(value)
                    if decoded.eof:
                        need(decoded.unused_data == b"", "no unused compressed suffix")
                        break
                    if decoded.needs_input:
                        break
                    value = decoded.decompress(b"", max_length=CHUNK)
            need(stamp(before) == stamp(os.fstat(encoded.fileno())) ==
                 stamp(os.stat("originals_59_failed_prefix.zip.xz", dir_fd=outfd, follow_symlinks=False)),
                 "XZ unchanged through complete roundtrip read")
        need(decoded.eof and decoded.check == lzma.CHECK_CRC64 and decoded.unused_data == b"" and
             count == RAW_BYTES and hraw.hexdigest() == RAW_SHA, "complete original ZIP roundtrip")
        receipt = {"schema": "hepta.audio-bias-inverse.failed59.stored-zip.xz-byte-wrapper.v1", "complete": True,
                   "source_sha256": sys.argv[1], "raw_zip": {"bytes": RAW_BYTES, "sha256": RAW_SHA},
                   "raw_archive_compression_declared": "ZIP_STORED",
                   "raw_zip_stat": stamp(first), "xz": {"name": "originals_59_failed_prefix.zip.xz",
                   "bytes": encoded_size, "sha256": hxz.hexdigest(), "git_blob": git.hexdigest()},
                   "filters": FILTERS, "format": "XZ", "check": "CRC64", "dict_bytes": 16 << 20,
                   "single_synchronous_compressor": True, "decoder_memlimit_bytes": 64 << 20,
                   "fsize_before": list(previous), "fsize_after": list(limited),
                   "roundtrip_original_bytes": count, "roundtrip_original_sha256": hraw.hexdigest(),
                   "original_zip_written": False, "archive_contents_executed": False,
                   "model_or_codec_or_science_executed": False, "python_version": sys.version,
                   "wall_before_receipt_seconds": time.monotonic()-START,
                   "cpu_before_receipt_seconds": time.process_time()-CPU_START,
                   "rss_before_receipt_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                   "resource_snapshot_before_publication": True,
                   "atomic_snapshot_or_directory_durability_claimed": False}
        data = (json.dumps(receipt, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        need(len(data) <= 131072, "separate receipt cap")
        fd = os.open("receipt.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=outfd)
        with os.fdopen(fd, "wb") as stream:
            need(stream.write(data) == len(data), "complete receipt write")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"complete": True, "xz": receipt["xz"],
                          "raw_zip": receipt["raw_zip"], "receipt_sha256": hashlib.sha256(data).hexdigest()}),
              flush=True)
    finally:
        if outfd is not None:
            os.close(outfd)
        if parentfd is not None:
            os.close(parentfd)
        os.close(rawfd)


if __name__ == "__main__":
    main()
