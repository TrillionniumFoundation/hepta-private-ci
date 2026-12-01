"""Read one authenticated public CI artifact; stdlib bytes only, never execute members."""
import time
C0, T0 = time.process_time(), time.monotonic()
import binascii
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import urllib.parse
import urllib.request
import zipfile

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
def encoded(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
def put(path, raw):
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
def bounded():
    if time.process_time()-C0 > 10 or time.monotonic()-T0 > 90:
        raise TimeoutError("artifact readback CPU/wall budget")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("unexpected redirect from exact official file URL")
def archive(raw, max_members):
    out = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        if not 0 < len(infos) <= max_members or len({x.filename for x in infos}) != len(infos):
            raise ValueError("bounded unique ZIP members")
        if sum(x.file_size for x in infos) > 32 << 20:
            raise ValueError("ZIP total uncompressed bound")
        for info in infos:
            bounded()
            name = info.filename
            if name.startswith("/") or "\\" in name or ".." in name.split("/") or info.is_dir():
                raise ValueError("noncanonical artifact member")
            if stat.S_ISLNK(info.external_attr >> 16) or info.flag_bits & 1 or info.file_size > 16 << 20:
                raise ValueError("unsupported artifact member")
            data = z.read(info)
            if len(data) != info.file_size or (binascii.crc32(data)&0xffffffff) != info.CRC:
                raise ValueError("complete member size/CRC")
            out[name] = (data, dict(**pin(data), crc32=info.CRC))
    return out

def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(10,12))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("90-second readback alarm")))
    signal.alarm(90)
    raw_request = sys.stdin.buffer.read((1<<20)+1)
    if len(raw_request) > 1<<20:
        raise ValueError("bounded request")
    request = json.loads(raw_request)
    root = Path(request["output"])
    if not root.is_absolute() or root.parent != Path("/var/tmp") or not root.name.startswith("hepta_first_hit_rust_readback_"):
        raise ValueError("isolated authorized staging root")
    root.mkdir(mode=0o700)
    put(root/"REQUEST.private.json",raw_request)
    put(root/"READER.original.py",request["source"].encode())
    if pin(request["source"].encode()) != request["source_pin"]:
        raise ValueError("readback source delivery")
    report=dict(schema="hepta-first-hit-rust-independent-artifact-readback-v1",status="FAILED",
        source=request["source_pin"],artifact_id=request["artifact_id"],source_run=request["source_run"],
        source_head=request["source_head"],network_attempts=0,downloaded_prefix_bytes=0,
        model_or_Rust_executions=0,policy_or_CTMC_recomputations=0)
    url=request["download_url"]
    try:
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme!="https" or not parsed.hostname or not parsed.hostname.startswith("sdmntpr") or not parsed.hostname.endswith(".oaiusercontent.com"):
            raise ValueError("official supplied file URL origin")
        report["network_attempts"]=1
        opener=urllib.request.build_opener(NoRedirect())
        req=urllib.request.Request(url,headers={"Accept":"application/zip","User-Agent":"Hepta-public-artifact-readback/1"})
        with opener.open(req,timeout=15) as response:
            if response.status!=200:
                raise ValueError("exact whole artifact HTTP200 required")
            length=response.headers.get("Content-Length")
            if length is not None and int(length)!=request["outer"]["bytes"]:
                raise ValueError("official artifact Content-Length")
            with (root/"artifact.partial").open("xb") as stream:
                while True:
                    bounded()
                    data=response.read(min(65536,request["outer"]["bytes"]+1-report["downloaded_prefix_bytes"]))
                    if not data:
                        break
                    stream.write(data);stream.flush();os.fsync(stream.fileno())
                    report["downloaded_prefix_bytes"]+=len(data)
                    if report["downloaded_prefix_bytes"]>request["outer"]["bytes"]:
                        raise ValueError("artifact maximum bytes")
        raw=(root/"artifact.partial").read_bytes()
        if pin(raw)!=request["outer"]:
            raise ValueError("complete official artifact SHA/size")
        os.link(root/"artifact.partial",root/"ORIGINAL_ARTIFACT.zip")
        outer=archive(raw,10)
        suffixes=["CI_OUTER/EXTERNAL_TERMINAL.json","CI_OUTER/PROCESS_RESULT.json","CI_OUTER/STDOUT.log",
                  "CI_OUTER/STDERR.log","OUTPUT/RESULTS.zip","OUTPUT/CI_FINAL.json"]
        mapping={}
        prefixes=set()
        for suffix in suffixes:
            found=[name for name in outer if name==suffix or name.endswith("/"+suffix)]
            if len(found)!=1:
                raise ValueError("unique original workflow artifact mapping")
            mapping[suffix]=found[0];prefixes.add(found[0][:-len(suffix)])
        if len(prefixes)!=1 or set(mapping.values())!=set(outer):
            raise ValueError("exact six-output artifact cover")
        inner_raw=outer[mapping["OUTPUT/RESULTS.zip"]][0]
        if pin(inner_raw)!=request["inner"]:
            raise ValueError("original inner archive bytes")
        inner=archive(inner_raw,330)
        manifest=json.loads(inner["ARTIFACT_MEMBERS.json"][0])
        if set(inner)!=set(manifest)|{"ARTIFACT_MEMBERS.json"}:
            raise ValueError("inner manifest coverage")
        for name,expected in manifest.items():
            if pin(inner[name][0])!=expected:
                raise ValueError("inner manifest whole member: "+name)
        for name,expected in request["source_files"].items():
            if pin(inner["SOURCE/"+name][0])!=expected:
                raise ValueError("original compiled source identity: "+name)
        if pin(inner["SOURCE/PROTOCOL.json"][0])!=request["protocol"]:
            raise ValueError("original compiled protocol")
        for name,expected in request["observed_inner_files"].items():
            if pin(inner[name][0])!=expected:
                raise ValueError("independent original log/object identity: "+name)
        for name,expected in request["observed_outer_files"].items():
            if pin(outer[mapping[name]][0])!=expected:
                raise ValueError("independent outer original identity: "+name)
        if json.loads(outer[mapping["CI_OUTER/EXTERNAL_TERMINAL.json"]][0])!=request["external_terminal"]:
            raise ValueError("original external terminal vs observed log")
        if json.loads(outer[mapping["CI_OUTER/PROCESS_RESULT.json"]][0])!=request["external_terminal"]["process"]:
            raise ValueError("original external process vs observed log")
        ci=json.loads(inner["RESULT.json"][0])
        final=json.loads(outer[mapping["OUTPUT/CI_FINAL.json"]][0])
        if not final["qualified"] or ci["status"]!="COMPLETE":
            raise ValueError("original qualified result")
        binary=inner["mechanism"][0]
        if not binary.startswith(b"\x7fELF") or pin(binary)!=ci["compiled_binary"]:
            raise ValueError("stored compiled ELF bytes only")
        report.update(status="COMPLETE",outer_archive=pin(raw),outer_members={n:v[1] for n,v in outer.items()},
            outer_to_logical_mapping=mapping,inner_archive=pin(inner_raw),inner_members={n:v[1] for n,v in inner.items()},
            all_CRC_size_SHA_verified=True,all_manifest_members_equal=True,all_compiled_source_pins_equal=True,
            all_log_reconstructed_bytes_equal=True,compiled_ELF=pin(binary),compiled_ELF_executed=False,
            private_source_inputs=0)
        bounded()
    except BaseException as error:
        report["error"]=dict(type=type(error).__name__,message=str(error).replace(url,"<official-file-url>"))
    finally:
        report["self_CPU_seconds_before_final_write"]=time.process_time()-C0
        report["wall_seconds_before_final_write"]=time.monotonic()-T0
        report["final_write_print_interpreter_tail_unmeasured"]=True
        data=encoded(report);put(root/"READBACK.json",data)
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        print(data.decode(),end="",flush=True)
    return 0 if report["status"]=="COMPLETE" else 1
if __name__=="__main__":
    raise SystemExit(main())
