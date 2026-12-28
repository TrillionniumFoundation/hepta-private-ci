"""Create-only three-arm arithmetic source copy. Syntax only; no import or target load."""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time

START = time.monotonic()
ROOT = Path("/home/qian-qi/.cache/ndu-hia-actor-three-arm-240-282018-v2")
READ_CAP, WRITE_CAP = 64<<20, 2<<20
work = {"read_requested":0,"read_returned":0,"written":0,"opens":0,"closes":0,
        "reads":0,"writes":0,"fsyncs":0,"compiled":0}
result = {"schema":"hepta.hia.actor-three-arm.materialization-result.v1","complete":False,
          "first_error":None,"root":str(ROOT),"old_before":{},"old_after":{},
          "new_first":{},"new_second":{},"native_calls":0,"model_calls":0,
          "encoder_calls":0,"fit_calls":0,"imports_of_frozen_sources":0,"work":work}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def tick():
    need(time.monotonic()-START <= 50, "fixed materialization work clock")


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def meta(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,
            str(s.st_mtime_ns),str(s.st_ctime_ns)]


def opened(path, flags, mode=0o600):
    tick()
    need(work["opens"] < 256, "bounded materialization opens")
    fd = os.open(path,flags,mode)
    work["opens"] += 1
    return fd


def closed(fd):
    os.close(fd)
    work["closes"] += 1


def read(path, expected):
    tick()
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical explicit file")
    fd = opened(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and
             first.st_size == expected["bytes"] <= 16<<20, "exact bounded ordinary file")
        chunks, size = [], 0
        while True:
            tick()
            count = min(65536,expected["bytes"]-size+1)
            need(count > 0 and work["reads"] < 4096 and
                 work["read_requested"]+count <= READ_CAP, "full read budget")
            work["reads"] += 1
            work["read_requested"] += count
            raw = os.read(fd,count)
            work["read_returned"] += len(raw)
            size += len(raw)
            need(size <= expected["bytes"], "read exact extent")
            if not raw:
                break
            chunks.append(raw)
        raw = b"".join(chunks)
        need(pin(raw) == expected and meta(first) == meta(os.fstat(fd)) ==
             meta(os.stat(path,follow_symlinks=False)), "complete stable pin and descriptor/name")
        return raw,{"pin":expected,"metadata":meta(first)}
    finally:
        closed(fd)


def write(path, raw):
    tick()
    need(path.parent.resolve(strict=True) == path.parent and not path.exists() and
         not path.is_symlink(), "fresh explicit file")
    fd = opened(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW)
    try:
        pos = 0
        while pos < len(raw):
            tick()
            piece = raw[pos:pos+65536]
            need(work["writes"] < 128 and work["written"]+len(piece) <= WRITE_CAP,
                 "bounded source write")
            work["writes"] += 1
            n = os.write(fd,piece)
            need(0 < n <= len(piece), "positive bounded write")
            work["written"] += n
            pos += n
        os.fsync(fd)
        work["fsyncs"] += 1
    finally:
        closed(fd)
    got, observed = read(path,pin(raw))
    need(got == raw, "first complete written readback")
    return observed


def main():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.umask(0o077)
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1 and
         len(sys.argv) == 2, "fixed isolated source materialization")
    raw = sys.stdin.buffer.read((1<<20)+1)
    need(len(raw) <= 1<<20 and pin(raw)["sha256"] == sys.argv[1], "exact frozen stdin")
    config = json.loads(raw)
    result["stdin"] = pin(raw)
    need(config["schema"] == "hepta.hia.actor-three-arm.materialization-inputs.v1" and
         config["root"] == str(ROOT), "fixed source-only namespace")
    need(ROOT.parent.resolve(strict=True) == ROOT.parent and
         not ROOT.exists() and not ROOT.is_symlink(), "fresh private root")
    originals = config["originals"]
    need(len(originals) == 61 and len({x["path"] for x in originals}) == 61,
         "exact deduplicated original file closure")
    for item in originals:
        _,result["old_before"][item["name"]] = read(Path(item["path"]),item["pin"])
    sources = {}
    for item in config["files"]:
        name = item["name"]
        need(Path(name).name == name and name not in ("",".","..") and name not in sources,
             "unique flat source name")
        if item["encoding"] == "utf-8":
            body = item["content"].encode("utf-8")
        else:
            need(item["encoding"] == "base64" and name == "ACTOR.so", "one original binary member")
            body = base64.b64decode(item["content"],validate=True)
        need(pin(body) == {k:item[k] for k in ("bytes","sha256")}, "whole source member pin")
        sources[name] = body
    need(len(sources) == 12 and sum(map(len,sources.values())) <= 1<<20,
         "exact twelve materialized files")
    freeze = json.loads(sources["SOURCE_FREEZE.json"])
    need(freeze["schema"] == "hepta.hia.actor-three-arm-freeze.v1" and
         freeze["root"] == str(ROOT) and
         freeze["files"] == {n:pin(b) for n,b in sources.items() if n != "SOURCE_FREEZE.json"},
         "whole source freeze matches exact source namespace")
    binding = json.loads(sources["BENCHMARK_BINDING.json"])
    need(pin(sources["ACTOR.so"]) == binding["elf"], "unchanged original ELF copy")
    for name,body in sorted(sources.items()):
        if name.endswith(".py"):
            compile(body,str(ROOT/"source_v1"/name),"exec",dont_inherit=True,optimize=0)
            work["compiled"] += 1
    need(work["compiled"] == 9, "nine actual syntax compilations, no import")
    ROOT.mkdir(mode=0o700)
    source = ROOT/"source_v1"
    source.mkdir(mode=0o700)
    for name,body in sorted(sources.items()):
        result["new_first"][name] = write(source/name,body)
    need({p.name for p in source.iterdir()} == set(sources), "exact new source inventory")
    for name,body in sorted(sources.items()):
        got,result["new_second"][name] = read(source/name,pin(body))
        need(got == body and result["new_second"][name] == result["new_first"][name],
             "second complete source readback and metadata")
    for item in originals:
        _,result["old_after"][item["name"]] = read(Path(item["path"]),item["pin"])
    need(result["old_before"] == result["old_after"], "all original files unchanged")
    need(not (ROOT/"run_v1").exists() and not (ROOT/"run_v1").is_symlink(),
         "benchmark output namespace remains absent")
    for directory in (source,ROOT,ROOT.parent):
        fd = opened(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(fd)
            work["fsyncs"] += 1
        finally:
            closed(fd)
    need(work["opens"] == work["closes"], "all materialization descriptors closed")
    result.update(complete=True,source_count=12,python_sources=9,
                  source_bytes=sum(map(len,sources.values())),
                  elapsed_seconds=time.monotonic()-START)
    return 0


try:
    status = main()
except BaseException as exc:
    status = 1
    result["first_error"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
print(json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False),
      flush=True)
raise SystemExit(status)
