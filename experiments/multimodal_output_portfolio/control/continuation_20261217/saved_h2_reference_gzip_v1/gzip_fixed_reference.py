#!/usr/bin/env python3
"""Preserve a fixed reference JSONL as one deterministic gzip stream; no reference runs."""
import gzip
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import zlib

BASE = "/home/qian-qi/HeptaRuntimeTasks"
SOURCE = BASE+"/ndu-q1-h2-affine-reference-gzip-20261218-v1.py"
INPUT = "ndu-q1-saved-h2-affine-reference-20261218-v2.jsonl"
OUTPUT = "ndu-q1-h2-affine-reference-transport-20261218-v1.jsonl.gz"
RECEIPT = "ndu-q1-h2-affine-reference-transport-20261218-v1.receipt.json"
SIZE = 2120332
SHA = "ae213454191cee12d9c08eca8e479303328e03729c2318a947ac530e8cb2c225"
TOTAL_CAP, RECEIPT_CAP = 4 << 20, 1 << 16
PACKED_CAP = TOTAL_CAP-RECEIPT_CAP
D = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
T0, C0 = time.monotonic(), time.process_time()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def version(s):
    return [str(x) for x in (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)]

def tighten(kind, soft, hard):
    old = resource.getrlimit(kind)
    limits = tuple(min(x,y) if y != resource.RLIM_INFINITY else x for x,y in zip((soft,hard),old))
    resource.setrlimit(kind, limits)
    return list(limits)

def check():
    need(time.monotonic()-T0 < 50 and time.process_time()-C0 < 50, "shared 50 second work budget")

def alarm(_sig, _frame):
    raise TimeoutError("55 second data publication deadline")

def open_base():
    fd = os.open("/", D)
    try:
        for part in BASE.split("/")[1:]:
            child = os.open(part, D, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise

def read(fd, name, cap, expected_size=None, expected_sha=None):
    check()
    need(name and "/" not in name and name not in (".",".."), "fixed single filename")
    item = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(item, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             "bounded ordinary file")
        if expected_size is not None:
            need(before.st_size == expected_size, "exact original size")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
        current = os.stat(name, dir_fd=fd, follow_symlinks=False)
    need(version(before) == version(after) == version(current) and len(raw) == before.st_size,
         "stable complete file")
    if expected_sha is not None:
        need(sha(raw) == expected_sha, "complete expected SHA")
    return raw, version(before)

def main():
    need(sys.version_info[:3] == (3,12,3) and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode and not sys.flags.optimize, "fixed isolated stdlib CPython")
    need(len(sys.argv) == 2 and sys.argv[0] == SOURCE and len(sys.argv[1]) == 64
         and all(c in "0123456789abcdef" for c in sys.argv[1]), "fixed source argument")
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, 55)
    limits = {"cpu":tighten(resource.RLIMIT_CPU,50,51),
              "address_space":tighten(resource.RLIMIT_AS,128 << 20,128 << 20),
              "single_file":tighten(resource.RLIMIT_FSIZE,PACKED_CAP,PACKED_CAP),
              "core":tighten(resource.RLIMIT_CORE,0,0)}
    fd = open_base()
    try:
        original_source, source_version = read(fd,SOURCE.rsplit("/",1)[1],65536,expected_sha=sys.argv[1])
        original, original_version = read(fd,INPUT,TOTAL_CAP,SIZE,SHA)
        check()
        child = os.open(OUTPUT,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        with os.fdopen(child,"wb") as target:
            with gzip.GzipFile(filename="",mode="wb",compresslevel=9,fileobj=target,mtime=0) as stream:
                need(stream.write(original) == SIZE, "complete gzip input")
            target.flush()
            os.fsync(target.fileno())
        compressed, compressed_version = read(fd,OUTPUT,PACKED_CAP)
        need(len(compressed) >= 18 and compressed[:4] == b"\x1f\x8b\x08\x00"
             and compressed[4:8] == b"\x00"*4 and compressed[8] == 2,
             "single gzip header, mtime zero, level nine marker")
        check()
        dec = zlib.decompressobj(31)
        restored = dec.decompress(compressed,SIZE+1)
        need(dec.eof and not dec.unused_data and not dec.unconsumed_tail
             and len(restored) == SIZE and restored == original and sha(restored) == SHA,
             "bounded complete gzip CRC/ISIZE roundtrip, no extra member or tail")
        again, after_version = read(fd,INPUT,TOTAL_CAP,SIZE,SHA)
        need(again == original and after_version == original_version, "original unchanged after compression")
        source_after, source_after_version = read(fd,SOURCE.rsplit("/",1)[1],65536,expected_sha=sys.argv[1])
        need(source_after == original_source and source_after_version == source_version, "source unchanged")
        check()
        receipt = {"schema":"hepta.fixed-reference-gzip.v1","complete":True,
            "source_sha256":sys.argv[1],"input":{"path":BASE+"/"+INPUT,"bytes":SIZE,"sha256":SHA,
            "stat_before_and_after":original_version},"gzip":{"path":BASE+"/"+OUTPUT,
            "bytes":len(compressed),"sha256":sha(compressed),"stat":compressed_version,
            "compression_level":9,"mtime":0,"member_count":1,"roundtrip_equal":True},
            "limits":limits,"aggregate_output_cap_bytes":TOTAL_CAP,
            "wall_seconds":time.monotonic()-T0,"cpu_seconds":time.process_time()-C0,
            "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            "resource_snapshot_before_receipt":True,"reference_or_model_executed":False,
            "jsonl_parsed_or_recomputed":False,"atomic_snapshot_claimed":False}
        body = (json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n").encode()
        need(len(body) <= RECEIPT_CAP and len(compressed)+len(body) <= TOTAL_CAP, "combined output cap")
        child = os.open(RECEIPT,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        with os.fdopen(child,"wb") as stream:
            stream.write(body); stream.flush(); os.fsync(stream.fileno())
        need(read(fd,RECEIPT,RECEIPT_CAP)[0] == body, "complete receipt readback")
        print(json.dumps({"complete":True,"gzip":receipt["gzip"],
                          "receipt_bytes":len(body),"receipt_sha256":sha(body)}),flush=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        os.close(fd)

if __name__ == "__main__":
    main()
