"""One bounded anonymous official CIFAR transfer, separate from model arithmetic.
DRAFT cannot run. One URL and one request, no credentials, redirects, retry or
mirror. Only the fixed original test member is exposed to the scientific body.
"""
import time
_START=time.monotonic()
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import resource
import shutil
import ssl
import tarfile
import traceback
import urllib.request
import urllib.error

URL="https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz"
ARCHIVE_MD5="c58f30108f718f92721af3b95e74349a"
MEMBER="cifar-10-batches-py/test_batch"
TEST_MD5="40351d587109b95175f43aff81a1287e"
CAP=256*1024*1024
LIMITS={"self_cpu_seconds":60,"cooperative_wall_seconds":300,"socket_seconds":30,
        "archive_cap_bytes":CAP,"tar_payload_cap_bytes":CAP,"test_cap_bytes":67108864,
        "free_bytes":536870912,"read_chunk_bytes":1048576}

def pin(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def dump(o): return (json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def write(path,b):
    with path.open("xb") as out:
        out.write(b);out.flush();os.fsync(out.fileno())
    sync_dir(path.parent)
def budget():
    if time.process_time()>60 or time.monotonic()-_START>300:
        raise TimeoutError("fixed public data transfer ceiling")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--protocol",required=True)
    ap.add_argument("--protocol-sha256",required=True)
    ap.add_argument("--cache",required=True)
    a=ap.parse_args()
    raw=Path(a.protocol).read_bytes()
    if len(raw)>1048576 or hashlib.sha256(raw).hexdigest()!=a.protocol_sha256:
        raise ValueError("transfer protocol identity")
    p=json.loads(raw)
    if p["status"]!="FROZEN_FOR_ONE_PUBLIC_CIFAR_TRANSFER" or p["limits"]!=LIMITS:
        raise ValueError("DRAFT or transfer contract")
    if p["source"]!=pin(Path(__file__).read_bytes()):
        raise ValueError("whole downloader source")
    if (resource.getrlimit(resource.RLIMIT_CPU)!=(60,65)
            or resource.getrlimit(resource.RLIMIT_AS)!=(1073741824,1073741824)
            or resource.getrlimit(resource.RLIMIT_FSIZE)!=(CAP,CAP)):
        raise ValueError("ordinary transfer child limits")
    root=Path(a.cache)
    if root.exists(): raise FileExistsError("create-only data cache")
    if shutil.disk_usage(root.parent).free<536870912: raise RuntimeError("transfer disk gate")
    root.mkdir(mode=0o700);sync_dir(root.parent)
    receipt={"schema":"hepta.cifar10.public-test-transfer.v1","status":"FAILED","url":URL,
             "protocol":pin(raw),"source":p["source"],"http_requests_started":0,
             "http_responses_received":0,"bytes_received":0,"bytes_fsynced":0,
             "possible_unconfirmed_file_tail":False,"training_batch_decodes":0,
             "model_forwards":0,"dataset_array_decodes":0,"redirects_followed":0,"retries":0}
    sha=hashlib.sha256();md5=hashlib.md5(usedforsecurity=False)
    try:
        budget()
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),
             urllib.request.HTTPSHandler(context=ssl.create_default_context()),NoRedirect())
        request=urllib.request.Request(URL,headers={"User-Agent":"HeptaPublicCIFARReplay/1","Accept-Encoding":"identity"},method="GET")
        receipt["http_requests_started"]=1
        with opener.open(request,timeout=30) as response:
            receipt["http_responses_received"]=1
            receipt["http_status"]=response.status
            receipt["final_url"]=response.geturl()
            headers=list(response.headers.raw_items())
            if len(dump(headers))>32768: raise ValueError("bounded response headers")
            receipt["response_headers"]=headers
            if response.status!=200 or response.geturl()!=URL: raise ValueError("exact URL HTTP200")
            enc=response.headers.get_all("Content-Encoding",[])
            if enc and any(x.strip().lower()!="identity" for x in enc): raise ValueError("no content re-encoding")
            cls=response.headers.get_all("Content-Length",[])
            tes=response.headers.get_all("Transfer-Encoding",[])
            if cls and tes: raise ValueError("ambiguous HTTP framing")
            length=None
            if cls:
                if any(not x.strip().isascii() or not x.strip().isdigit() for x in cls):
                    raise ValueError("strict Content-Length")
                lengths=[int(x.strip()) for x in cls]
                if len(set(lengths))!=1 or not 0<lengths[0]<=CAP: raise ValueError("consistent bounded Content-Length")
                length=lengths[0]
            if tes and [x.strip().lower() for x in tes]!=["chunked"]:
                raise ValueError("unsupported transfer encoding")
            receipt["declared_content_length"]=length
            part=root/"cifar-10-python.tar.gz.partial"
            with part.open("xb") as out:
                while True:
                    budget()
                    read_error=None
                    try:
                        block=response.read(1048576)
                    except http.client.IncompleteRead as exc:
                        block=exc.partial
                        read_error=exc
                    if not block:
                        if read_error is not None: raise read_error
                        break
                    receipt["bytes_received"]+=len(block)
                    if receipt["bytes_received"]>CAP: raise ValueError("archive byte ceiling")
                    receipt["possible_unconfirmed_file_tail"]=True
                    out.write(block);out.flush();os.fsync(out.fileno())
                    sha.update(block);md5.update(block)
                    receipt["bytes_fsynced"]+=len(block)
                    receipt["possible_unconfirmed_file_tail"]=False
                    if read_error is not None: raise read_error
            receipt["decoded_http_eof_observed"]=True
            if length is not None and receipt["bytes_received"]!=length:
                raise ValueError("complete declared response length")
        receipt["archive"]={"bytes":receipt["bytes_fsynced"],"sha256":sha.hexdigest()}
        receipt["archive_md5"]=md5.hexdigest()
        if receipt["archive_md5"]!=ARCHIVE_MD5: raise ValueError("published whole archive MD5")
        budget()
        total=0;seen=set();test=None
        with tarfile.open(part,mode="r:gz") as archive:
            for member in archive:
                budget()
                name=PurePosixPath(member.name)
                if (member.name in seen or name.is_absolute() or ".." in name.parts
                        or not (member.isfile() or member.isdir())):
                    raise ValueError("bounded regular original tar members")
                seen.add(member.name)
                if member.size<0: raise ValueError("tar extent")
                total+=member.size
                if total>CAP: raise ValueError("tar total extent")
                if member.name==MEMBER:
                    if not member.isfile() or member.size>67108864: raise ValueError("test member extent")
                    with archive.extractfile(member) as stream:
                        test=stream.read(67108865)
                    if len(test)!=member.size or hashlib.md5(test,usedforsecurity=False).hexdigest()!=TEST_MD5:
                        raise ValueError("complete original test member MD5")
        if test is None: raise ValueError("one original test member")
        receipt["tar_members_checked"]=len(seen)
        receipt["tar_total_payload_bytes"]=total
        write(root/"test_batch",test)
        receipt["test_batch"]={**pin(test),"md5":TEST_MD5}
        # Keep the single original file in place, even if a later budget fails.
        # COMPLETE authenticates all of it; on failure it remains a real prefix.
        receipt["archive_retained_file"]="cifar-10-python.tar.gz.partial"
        sync_dir(root)
        budget()
        receipt["status"]="COMPLETE"
    except BaseException as exc:
        receipt["status"]="FAILED"
        if isinstance(exc,urllib.error.HTTPError):
            receipt["http_responses_received"]=1
            receipt["http_status"]=exc.code
            receipt["http_error_body_read"]=False
        receipt["error"]={"type":type(exc).__name__,"message":str(exc),
                          "traceback":traceback.format_exc(limit=8)}
    finally:
        receipt["retained_fsynced_sha256"]=sha.hexdigest()
        receipt["retained_fsynced_md5"]=md5.hexdigest()
        receipt["self_cpu_before_receipt_write"]=time.process_time()
        receipt["self_wall_before_receipt_write"]=time.monotonic()-_START
        receipt["final_write_exit_cost_measured"]=False
        receipt["whole_transfer_requires_external_wait4"]=True
        write(root/"DATA_RECEIPT.json",dump(receipt))
    print(json.dumps({"status":receipt["status"],"receipt":pin(dump(receipt))},sort_keys=True),flush=True)
    return 0 if receipt["status"]=="COMPLETE" else 1
if __name__=="__main__": raise SystemExit(main())
