"""One pinned MP4, bounded immutable Range blocks, and no implicit URL decoder."""
from hashlib import sha256
from pathlib import Path
import io
import os
import threading
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener
from fresh_io import stable, relative

BLOCK=1024*1024
MAX_GETS=64
MAX_READS=8192
MAX_SEEKS=8192
BODY_READ=65536
PRESERVE_RESERVE=16*1024*1024
HEAD_KEYS=("Content-Length","Content-Type","Content-Encoding","Transfer-Encoding",
           "Content-Range","ETag","Last-Modified","Location","Accept-Ranges")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def error(exc):
    out={"class":type(exc).__name__,"module":type(exc).__module__,"message":str(exc),"repr":repr(exc)}
    reason=getattr(exc,"reason",None)
    if reason is not None:out["reason"]={"class":type(reason).__name__,"repr":repr(reason)}
    return out

def header_return(response,request):
    return {"request":request,"status":response.status if hasattr(response,"status") else response.code,
            "final_url":response.geturl(),"header_pairs":[list(x) for x in response.headers.raw_items()],
            "headers":{k:response.headers.get_all(k,[]) for k in HEAD_KEYS}}

class RangeCache:
    def __init__(self,source,output,*,opener=None):
        # source admission is performed by the caller before this constructor.
        self.source=dict(source);self.output=output
        self.opener=build_opener(ProxyHandler({}),HTTPSHandler(),NoRedirect()) if opener is None else opener
        self.owner_thread=threading.get_ident();self.blocks={};self.attempts=[]
        self.body_reads_attempted=0;self.body_reads_returned=0;self.body_bytes_observed=0
        self.body_bytes_written=0;self.committed_bytes=0;self.failed=None
        self.io_reads_attempted=0;self.io_reads_computed=0;self.io_reads_retained=0
        self.io_seeks_attempted=0;self.io_seeks_retained=0

    def guard(self):
        if threading.get_ident()!=self.owner_thread:raise RuntimeError("Single calling thread only")
        if self.failed is not None:raise RuntimeError("Original Range failure is terminal; no replay")
        self.output.check()

    def state(self):
        return {"source":self.source,"GET_attempts":list(self.attempts),
                "complete_blocks":[self.blocks[k] for k in sorted(self.blocks)],
                "body_reads_attempted":self.body_reads_attempted,"body_reads_returned":self.body_reads_returned,
                "body_bytes_observed":self.body_bytes_observed,"body_bytes_written":self.body_bytes_written,
                "committed_bytes":self.committed_bytes,"failed":self.failed,
                "io_reads_attempted":self.io_reads_attempted,"io_reads_computed":self.io_reads_computed,
                "io_reads_retained":self.io_reads_retained,"io_seeks_attempted":self.io_seeks_attempted,
                "io_seeks_retained":self.io_seeks_retained,"full_media_MD5_verified":False,
                "complete_media_SHA256_known":False,"retries":0,"redirects":0}

    def block(self,index):
        self.guard()
        if type(index) is not int or index<0 or index*BLOCK>=self.source["bytes"]:
            raise ValueError("Range block index")
        if index in self.blocks:
            item=self.blocks[index]
            raw=stable(relative(self.output.root,item["name"]),BLOCK)
            if len(raw)!=item["bytes"] or sha256(raw).hexdigest()!=item["sha256"]:
                raise ValueError("Previously retained Range bytes changed")
            return raw,item
        if any(x["block"]==index for x in self.attempts):raise RuntimeError("No block retry")
        if len(self.attempts)>=MAX_GETS:raise RuntimeError("Before-next-GET fixed count cap")
        start=index*BLOCK;end=min(self.source["bytes"],start+BLOCK)-1;n=end-start+1
        if self.output.bytes+n+PRESERVE_RESERVE>self.output.cap:
            raise RuntimeError("Before-GET complete-response preservation space")
        request={"call":len(self.attempts)+1,"block":index,"url":self.source["url"],"method":"GET",
                 "start":start,"end_inclusive":end,"expected_bytes":n,"source_total_bytes":self.source["bytes"],
                 "headers":{"Range":f"bytes={start}-{end}","If-Match":self.source["etag"],
                            "Accept-Encoding":"identity","User-Agent":"hepta-frozen-range-window/1"},
                 "socket_timeout_seconds":15,"redirects_allowed":False}
        self.output.record("range_intent",request)
        self.attempts.append(dict(request))
        response=None;fd=None;failure=None;observed=0;written=0;header=None;record=None
        name=f"ranges/block_{index:08d}.partial"
        partial=relative(self.output.root,name);partial.parent.mkdir(parents=True,exist_ok=True)
        started=time.monotonic()
        try:
            try:response=self.opener.open(Request(request["url"],method="GET",headers=request["headers"]),timeout=15)
            except HTTPError as exc:response=exc
            header=header_return(response,request)
            # The actual status/headers are durable BEFORE any semantic access below.
            self.output.record("range_headers_return",header)
            h=header["headers"]
            if (header["status"]!=206 or header["final_url"]!=self.source["url"]
                or h["Content-Range"]!=[f"bytes {start}-{end}/{self.source['bytes']}"]
                or h["Content-Length"]!=[str(n)] or h["ETag"]!=[self.source["etag"]]
                or h["Content-Type"]!=["video/mp4"]
                or h["Content-Encoding"] not in ([],["identity"]) or h["Transfer-Encoding"]
                or h["Location"]):
                raise ValueError("Exact 206/range/length/strong-ETag identity required before body read")
            fd=os.open(partial,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            while written<n:
                self.guard()
                want=min(BODY_READ,n-written);self.body_reads_attempted+=1
                chunk=response.read(want)
                self.body_reads_returned+=1
                if type(chunk) is not bytes:raise TypeError("Actual response read must return bytes")
                observed+=len(chunk);self.body_bytes_observed+=len(chunk)
                # A complete returned byte string is written before subsequent assertions.
                view=memoryview(chunk)
                while view:
                    k=os.write(fd,view)
                    if type(k) is not int or not 0<k<=len(view):raise OSError("Nonprogressing Range write")
                    written+=k;self.body_bytes_written+=k;self.output.bytes+=k;view=view[k:]
                os.fsync(fd)
                if not chunk:raise EOFError("Truncated ranged response; retained prefix remains")
                if len(chunk)>want or written>n:raise ValueError("Unexpected response body overflow")
            self.guard();self.body_reads_attempted+=1
            extra=response.read(1);self.body_reads_returned+=1
            if type(extra) is not bytes:raise TypeError("Actual final read must return bytes")
            observed+=len(extra);self.body_bytes_observed+=len(extra)
            if extra:
                view=memoryview(extra)
                while view:
                    k=os.write(fd,view)
                    if not 0<k<=len(view):raise OSError("Nonprogressing excess byte write")
                    written+=k;self.body_bytes_written+=k;self.output.bytes+=k;view=view[k:]
                os.fsync(fd)
                raise ValueError("Unexpected excess parsed response body")
        except BaseException as exc:
            failure=exc
            # Preserve an exception-owned byte prefix, if this HTTP implementation supplies one.
            partial_return=getattr(exc,"partial",None)
            if type(partial_return) is bytes and partial_return:
                try:
                    self.output.put(f"ranges/block_{index:08d}.exception_partial",partial_return)
                except BaseException as capture_error:exc.add_note("Exception partial retention failed: "+repr(capture_error))
        finally:
            if fd is not None:
                try:os.fsync(fd)
                except BaseException as exc:
                    if failure is None:failure=exc
                    else:failure.add_note("Additional Range fsync failure: "+repr(exc))
                try:os.close(fd)
                except BaseException as exc:
                    if failure is None:failure=exc
                    else:failure.add_note("Additional Range close failure: "+repr(exc))
            if response is not None:
                try:response.close()
                except BaseException as exc:
                    if failure is None:failure=exc
                    else:failure.add_note("Additional HTTP close failure: "+repr(exc))
            if partial.exists():
                try:
                    raw=stable(partial,BLOCK+1)
                    if len(raw)!=written:raise ValueError("Retained Range prefix length")
                    if failure is None:
                        name=f"ranges/block_{index:08d}.bin";target=relative(self.output.root,name)
                        if target.exists():raise ValueError("Create-only complete block")
                        os.rename(partial,target)
                    record={"name":name,"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
                    self.output.files.append(record)
                except BaseException as exc:
                    if failure is None:failure=exc
                    else:failure.add_note("Additional Range prefix readback failure: "+repr(exc))
            terminal={"request":request,"observed_body_bytes":observed,"written_body_bytes":written,
                      "retained_prefix":record,"headers_returned":header is not None,"original_headers_return":header,
                      "wall_seconds":time.monotonic()-started,
                      "error":None if failure is None else error(failure),
                      "remote_effect_unknown":header is None}
            try:self.output.record("range_terminal",terminal)
            except BaseException as exc:
                if failure is None:failure=exc
                else:failure.add_note("Additional terminal retention failure: "+repr(exc))
        if failure is not None:
            self.failed=error(failure);raise failure
        item={**record,"start":start,"end_inclusive":end,"etag":self.source["etag"],
              "source_total_bytes":self.source["bytes"],"url":self.source["url"]}
        self.blocks[index]=item;self.committed_bytes+=n
        raw=stable(relative(self.output.root,item["name"]),BLOCK)
        if len(raw)!=item["bytes"] or sha256(raw).hexdigest()!=item["sha256"]:
            raise ValueError("New complete Range bytes changed before use")
        return raw,item

    def read_at(self,position,length):
        self.guard()
        if (type(position) is not int or type(length) is not int or not 0<=position<=self.source["bytes"]
            or not 0<=length<=BLOCK):
            raise ValueError("Bounded explicit virtual read")
        end=min(self.source["bytes"],position+length);parts=[];spans=[];cursor=position
        while cursor<end:
            raw,item=self.block(cursor//BLOCK)
            offset=cursor-item["start"];take=min(end-cursor,len(raw)-offset)
            if take<=0:raise ValueError("Bound Range span progress")
            parts.append(raw[offset:offset+take])
            spans.append({"block_name":item["name"],"block_sha256":item["sha256"],"offset":offset,"bytes":take})
            cursor+=take
        return b"".join(parts),spans

class RangeFile(io.RawIOBase):
    def __init__(self,cache,ordinal):
        super().__init__();self.cache=cache;self.position=0;self.ordinal=ordinal
        self.name="pinned-"+self.cache.source["episode_id"]+".MP4";self.mode="rb"
    def readable(self):return True
    def writable(self):return False
    def seekable(self):return True
    def tell(self):return self.position
    def read(self,size=-1):
        self.cache.io_reads_attempted+=1
        try:return self._read(size)
        except BaseException as exc:
            if self.cache.failed is None:self.cache.failed=error(exc)
            raise
    def _read(self,size):
        if self.closed:raise ValueError("Closed Range file")
        self.cache.guard()
        if self.cache.io_reads_attempted>MAX_READS:raise RuntimeError("Virtual read call cap")
        if type(size) is not int or not 0<=size<=BLOCK:raise ValueError("No unbounded read/all-file fallback")
        start=self.position
        raw,spans=self.cache.read_at(start,size);self.cache.io_reads_computed+=1
        self.cache.output.record("virtual_read_return",{"file_ordinal":self.ordinal,"start":start,
            "requested":size,"bytes":len(raw),"sha256":sha256(raw).hexdigest(),"spans":spans,
            "EOF":start+len(raw)==self.cache.source["bytes"]})
        self.cache.io_reads_retained+=1;self.position+=len(raw)
        return raw
    def readinto(self,buffer):
        raw=self.read(len(buffer));buffer[:len(raw)]=raw;return len(raw)
    def seek(self,offset,whence=0):
        self.cache.io_seeks_attempted+=1
        try:return self._seek(offset,whence)
        except BaseException as exc:
            if self.cache.failed is None:self.cache.failed=error(exc)
            raise
    def _seek(self,offset,whence):
        if self.closed:raise ValueError("Closed Range file")
        self.cache.guard()
        if self.cache.io_seeks_attempted>MAX_SEEKS:raise RuntimeError("Virtual seek call cap")
        if type(offset) is not int or type(whence) is not int:raise ValueError("Integer seek")
        if whence==0:position=offset
        elif whence==1:position=self.position+offset
        elif whence==2:position=self.cache.source["bytes"]+offset
        elif whence==0x10000 and offset==0:
            self.cache.output.record("virtual_size_return",{"file_ordinal":self.ordinal,"bytes":self.cache.source["bytes"]})
            self.cache.io_seeks_retained+=1;return self.cache.source["bytes"]
        else:raise ValueError("Supported explicit seek modes only")
        if not 0<=position<=self.cache.source["bytes"]:raise ValueError("Seek outside fixed source")
        self.cache.output.record("virtual_seek_return",{"file_ordinal":self.ordinal,"old":self.position,
            "offset":offset,"whence":whence,"position":position})
        self.cache.io_seeks_retained+=1;self.position=position;return position
    def close(self):
        try:
            if not self.closed:
                self.cache.output.record("virtual_close",{"file_ordinal":self.ordinal,"position":self.position})
        finally:super().close()

class AvRangeProxy:
    """Explicit local custom-IO route; never hand an HTTP URL to libavformat."""
    def __init__(self,av,cache):
        self.av=av;self.cache=cache;self.open_attempts=0;self.open_returns=0;self.files=[]
    def deny_external(self,url,flags,options):
        self.cache.output.record("decoder_external_open_refused",{"url":str(url),"flags":int(flags),"options":repr(options)})
        exc=PermissionError("No external dref, protocol, credential or secondary file")
        self.cache.failed=error(exc);raise exc
    def open(self,path,mode="r"):
        if path!="range-pinned:"+self.cache.source["episode_id"] or mode!="r":raise ValueError("Only explicitly bound virtual MP4")
        self.cache.guard();self.open_attempts+=1
        if self.open_attempts>2:raise RuntimeError("Exactly video and audio container opens")
        file=RangeFile(self.cache,self.open_attempts);self.files.append(file)
        self.cache.output.record("av_open_intent",{"ordinal":self.open_attempts,"virtual_file":file.name,
            "format":"mp4","buffer_size":32768,"external_open":"deny"})
        container=self.av.open(file,mode="r",format="mp4",buffer_size=32768,
            io_open=self.deny_external,container_options={"protocol_whitelist":"","enable_drefs":"0","use_absolute_path":"0"})
        self.open_returns+=1
        try:self.cache.output.record("av_open_return",{"ordinal":self.open_attempts,"returned_type":type(container).__name__})
        except BaseException as exc:
            self.cache.failed=error(exc)
            try:container.close()
            except BaseException as close_error:exc.add_note("Returned container close failed: "+repr(close_error))
            raise
        return container
    def close_all(self):
        failure=None
        for file in self.files:
            try:file.close()
            except BaseException as exc:
                if failure is None:failure=exc
                else:failure.add_note("Additional virtual close failure: "+repr(exc))
        if failure is not None:raise failure
