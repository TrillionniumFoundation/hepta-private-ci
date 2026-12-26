"""One fixed public PenDigits ZIP acquisition. No model, sample selection, retry or extraction."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import urllib.error
import urllib.request
import zipfile

ROOT=Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
SOURCE=ROOT/"download_source_v1/download_pendigits.py"
INPUT=ROOT/"inputs"; OUTPUT=ROOT/"download_run_v1"
URL="https://archive.ics.uci.edu/static/public/81/pen%2Bbased%2Brecognition%2Bof%2Bhandwritten%2Bdigits.zip"
SIZE=1668118
SHA="1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
TRAIN=dict(bytes=502098,sha256="e2b9eb9f0d0467e2b64a4816a3420edf2b8043447576f4b84337aba44a9f97d3")
START=time.monotonic(); DEADLINE=START+100; FINAL=START+115
WORK=dict(network_attempts=0,network_reads=0,network_bytes=0,local_reads=0,
          local_read_bytes=0,write_attempts=0,write_bytes=0,member_reads=0,expanded_bytes=0)
def need(ok,name):
    if not ok: raise ValueError(name)
def checkpoint(final=False):
    need(time.monotonic()<(FINAL if final else DEADLINE),"absolute_download_deadline")
def pin(raw): return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read(path,cap):
    checkpoint(True);s=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(s.st_mode) and
         s.st_nlink==1 and 0<=s.st_size<=cap,"bounded_single_link_local_file")
    need(WORK["local_reads"]<8 and WORK["local_read_bytes"]+s.st_size+1<=8*1024**2,"local_read_cap")
    WORK["local_reads"]+=1
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as f:
        need(stamp(os.fstat(f.fileno()))==stamp(s),"local_open_identity")
        raw=f.read(s.st_size+1);WORK["local_read_bytes"]+=len(raw)
        need(stamp(os.fstat(f.fileno()))==stamp(s)==stamp(path.lstat()) and
             len(raw)==s.st_size,"local_whole_identity")
    return raw,stamp(s)
def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
def write(path,raw):
    checkpoint(True)
    need(path in (INPUT/"pendigits.zip",OUTPUT/"RAW_PARTIAL.bin",OUTPUT/"RESULT.json") and
         path.parent.resolve(strict=True)==path.parent and
         WORK["write_attempts"]<3 and WORK["write_bytes"]+len(raw)<=4*1024**2,"fixed_write_cap")
    WORK["write_attempts"]+=1
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),"wb") as f:
        n=f.write(raw);WORK["write_bytes"]+=n;need(n==len(raw),"whole_create_only_write")
        f.flush();os.fsync(f.fileno())
    sync(path.parent)
    returned,_=read(path,len(raw));need(returned==raw,"whole_created_file_readback")
    return pin(raw)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): raise ValueError("no_redirect_no_second_request")
def main():
    record=dict(schema="hepta.pen-pair.fixed-download.v1",passed=False,url=URL,
        expected=dict(bytes=SIZE,sha256=SHA),first_error=None,cleanup_errors=[],work=WORK,
        members=[],opened_members={},outputs={},models_executed=0,archive_native_path_before=None)
    raw=bytearray();made=False;source_before=None;response=None
    try:
        need(len(sys.argv)==3 and sys.argv[1]=="--source-sha256" and len(sys.argv[2])==64 and
             set(sys.argv[2])<=set("0123456789abcdef"),"Root_source_digest_argument")
        need(sys.executable=="/usr/bin/python3.14" and
             sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1 and __debug__,
             "fixed_stdlib_startup")
        need(Path(__file__).resolve()==SOURCE and ROOT.resolve(strict=True)==ROOT and
             not os.path.lexists(INPUT) and not os.path.lexists(OUTPUT),"create_only_fixed_download_roots")
        original,source_before=read(SOURCE,65536)
        need(pin(original)["sha256"]==sys.argv[2],"whole_download_source")
        record["source_before"]=dict(pin=pin(original),metadata=source_before)
        OUTPUT.mkdir(mode=0o700);made=True;sync(ROOT)
        checkpoint()
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        WORK["network_attempts"]+=1
        response=opener.open(urllib.request.Request(URL,headers={"Accept-Encoding":"identity"}),timeout=30)
        need(response.status==200 and response.geturl()==URL,"one_exact_HTTPS_response")
        declared=response.headers.get("Content-Length")
        need(declared is None or declared==str(SIZE),"original_response_length_if_present")
        need(response.headers.get("Content-Encoding") in (None,"identity"),"no_transport_reencoding")
        while True:
            checkpoint();need(WORK["network_reads"]<64,"network_read_calls")
            amount=min(65536,SIZE+1-len(raw));need(amount>0,"network_before_read_byte_cap")
            WORK["network_reads"]+=1
            block=response.read(amount);WORK["network_bytes"]+=len(block);raw.extend(block)
            need(len(raw)<=SIZE,"bounded_original_response")
            if not block: break
        response.close();response=None
        need(pin(raw)==record["expected"],"entire_original_ZIP_before_member_reads")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members=archive.infolist()
            need(0<len(members)<=32 and len({m.filename for m in members})==len(members),"fixed_hash_unique_directory")
            record["members"]=[dict(name=m.filename,bytes=m.file_size,compressed_bytes=m.compress_size,
                crc32=m.CRC,method=m.compress_type,flags=m.flag_bits) for m in members]
            for name,cap in (("pendigits.tra",1048576),("pendigits.tes",524288)):
                checkpoint();m=archive.getinfo(name);mode=m.external_attr>>16
                need(not m.is_dir() and not m.flag_bits&1 and stat.S_IFMT(mode) in (0,stat.S_IFREG)
                     and 0<m.file_size<=cap,"two_original_regular_members_only")
                WORK["member_reads"]+=1
                with archive.open(m) as stream:
                    payload=stream.read(cap+1);WORK["expanded_bytes"]+=len(payload)
                    need(len(payload)==m.file_size and len(payload)<=cap and stream.read(1)==b"",
                         "complete_member_size_CRC_EOF")
                record["opened_members"][name]=pin(payload)
        need(record["opened_members"]["pendigits.tra"]==TRAIN,"independent_historical_training_member_pin")
        INPUT.mkdir(mode=0o700);sync(ROOT)
        record["outputs"]["pendigits.zip"]=write(INPUT/"pendigits.zip",bytes(raw))
        record["passed"]=True
    except BaseException as exc:
        record["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
    finally:
        if response is not None:
            try: response.close()
            except BaseException as exc:
                record["cleanup_errors"].append(dict(type=type(exc).__name__,message=str(exc)))
        if source_before is not None:
            try:
                again,meta=read(SOURCE,65536)
                need(meta==source_before and pin(again)["sha256"]==sys.argv[2],"source_full_after")
                record["source_after"]=dict(pin=pin(again),metadata=meta)
            except BaseException as exc:
                record["cleanup_errors"].append(dict(type=type(exc).__name__,message=str(exc)))
        record["passed"]=record["passed"] and not record["cleanup_errors"]
    if made:
        if not record["passed"] and raw:
            try: record["outputs"]["RAW_PARTIAL.bin"]=write(OUTPUT/"RAW_PARTIAL.bin",bytes(raw))
            except BaseException as exc:
                record["cleanup_errors"].append(dict(type=type(exc).__name__,message=str(exc)))
        record["wall_ns_before_RESULT"]=int((time.monotonic()-START)*1e9)
        snapshot=(json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(snapshot)<=65536,"bounded_download_result")
        result_pin=write(OUTPUT/"RESULT.json",snapshot)
    else: result_pin=None
    print(json.dumps(dict(passed=record["passed"],RESULT=result_pin,first_error=record["first_error"],
                          cleanup_errors=record["cleanup_errors"]),sort_keys=True),flush=True)
    return 0 if record["passed"] else 1
if __name__=="__main__":
    try: raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(passed=False,late_error=dict(type=type(exc).__name__,message=str(exc)),
                             work=WORK,automatic_retry=False),sort_keys=True),flush=True)
        raise SystemExit(1)
