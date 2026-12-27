"""Bounded continuation of retained exact byte prefixes; original file-like ABI."""
from hashlib import sha256
from http.client import IncompleteRead, RemoteDisconnected
import errno
import os
import ssl
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request
from fresh_io import stable, relative
from range_file import RangeCache as OriginalRangeCache, BLOCK, BODY_READ, PRESERVE_RESERVE, error, header_return

MAX_DISTINCT_BLOCKS=64
MAX_NEW_GETS=65
MAX_ATTEMPTS_PER_BLOCK=4
MAX_RECONNECTS=6
SOCKET_SECONDS=60
RETRY_DELAYS=(2,5,10)

class TruncatedRange(EOFError):
    pass

def transient(exc):
    """Only classified transport errors; never blanket OSError or SSL errors."""
    if isinstance(exc,HTTPError):return False
    if isinstance(exc,URLError):return transient(exc.reason)
    if isinstance(exc,socket.gaierror):return exc.errno==socket.EAI_AGAIN
    if isinstance(exc,(TimeoutError,ConnectionResetError,ConnectionAbortedError,
                       BrokenPipeError,IncompleteRead,RemoteDisconnected,ssl.SSLEOFError,TruncatedRange)):
        return True
    return (isinstance(exc,OSError) and getattr(exc,"errno",None) in
            {errno.ETIMEDOUT,errno.ECONNRESET,errno.ECONNABORTED,errno.EPIPE})

def pin(raw):return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}

class ResumableRangeCache(OriginalRangeCache):
    def __init__(self,source,output,*,seed=None,opener=None):
        super().__init__(source,output,opener=opener)
        self.seen=set();self.parts={};self.block_attempts={}
        self.reconnects=0;self.retry_decisions=0;self.attempt_failures=[]
        self.exception_bytes_observed=0;self.exception_bytes_written=0
        self.imported_complete_bytes=0;self.imported_partial_bytes=0
        self.seed_identity=None
        self.backoff_attempts=[];self.backoff_returns=[];self.backoff_returns_retained=0
        if seed is not None:self.import_seed(seed)

    def import_seed(self,seed):
        self.guard()
        if type(seed) is not dict or set(seed)!={"source","complete","partial","identity"}:
            raise ValueError("Explicit verified prior-prefix structure")
        if seed["source"]!=self.source or type(seed["complete"]) not in (list,tuple):
            raise ValueError("Same original URL/size/strong ETag/source identity")
        seen=set();prepared=[]
        values=[(True,v) for v in seed["complete"]]
        if seed["partial"] is not None:values.append((False,seed["partial"]))
        for complete,v in values:
            if type(v) is not dict or set(v)!={"index","raw","sha256"}:
                raise ValueError("Exact imported segment")
            index=v["index"];raw=v["raw"]
            if (type(index) is not int or index<0 or index*BLOCK>=self.source["bytes"]
                or index in seen or type(raw) is not bytes or sha256(raw).hexdigest()!=v["sha256"]):
                raise ValueError("Imported block identity")
            size=min(BLOCK,self.source["bytes"]-index*BLOCK)
            if not (len(raw)==size if complete else 0<len(raw)<size):
                raise ValueError("Complete block or strict contiguous leading prefix")
            seen.add(index);prepared.append((complete,index,raw))
        if len(seen)>MAX_DISTINCT_BLOCKS:raise ValueError("Imported distinct-block cap")
        self.output.record("recovery_seed_admission",{"identity":seed["identity"],
            "source":self.source,"segments":[{"complete":c,"index":i,**pin(r)} for c,i,r in prepared]})
        for complete,index,raw in prepared:
            name="ranges/imported_%08d.%s"%(index,"bin" if complete else "prefix")
            record=self.output.put(name,raw)
            part={**record,"start":index*BLOCK,"end_inclusive":index*BLOCK+len(raw)-1,
                  "imported":True,"request_call":None}
            self.parts[index]=[part];self.seen.add(index)
            if complete:
                self.blocks[index]={**record,"start":part["start"],"end_inclusive":part["end_inclusive"],
                    "etag":self.source["etag"],"source_total_bytes":self.source["bytes"],"url":self.source["url"]}
                self.committed_bytes+=len(raw);self.imported_complete_bytes+=len(raw)
            else:self.imported_partial_bytes+=len(raw)
        self.seed_identity=seed["identity"]

    def state(self):
        result=super().state()
        result.update({"transport_revision":"bounded_resume_v4_dns","retries":self.reconnects,
            "retry_decisions_retained":self.retry_decisions,"attempt_failures":list(self.attempt_failures),
            "imported_complete_bytes":self.imported_complete_bytes,
            "imported_partial_bytes":self.imported_partial_bytes,
            "exception_partial_bytes_observed":self.exception_bytes_observed,
            "exception_partial_bytes_written":self.exception_bytes_written,
            "new_network_bytes_retained":self.body_bytes_written+self.exception_bytes_written,
            "distinct_blocks":sorted(self.seen),"block_attempt_counts":{str(k):v for k,v in sorted(self.block_attempts.items())},
            "block_parts":{str(k):list(v) for k,v in sorted(self.parts.items())},
            "seed_identity":self.seed_identity,
            "backoff_attempts":list(self.backoff_attempts),"backoff_returns":list(self.backoff_returns),
            "backoff_returns_retained":self.backoff_returns_retained,
            "limits":{"distinct_blocks":MAX_DISTINCT_BLOCKS,"new_GETs":MAX_NEW_GETS,
                      "attempts_per_block":MAX_ATTEMPTS_PER_BLOCK,"reconnects":MAX_RECONNECTS,
                      "socket_seconds":SOCKET_SECONDS,"retry_delays_seconds":list(RETRY_DELAYS)}})
        return result

    def checked_part(self,item):
        raw=stable(relative(self.output.root,item["name"]),BLOCK+1)
        if pin(raw)!={k:item[k] for k in ("bytes","sha256")}:
            raise ValueError("Previously retained segment changed")
        return raw

    def block(self,index):
        try:return self._block(index)
        except BaseException as exc:
            if self.failed is None:self.failed=error(exc)
            raise

    def _block(self,index):
        self.guard()
        if type(index) is not int or index<0 or index*BLOCK>=self.source["bytes"]:
            raise ValueError("Range block index")
        if index in self.blocks:
            item=self.blocks[index];return self.checked_part(item),item
        if index not in self.seen:
            if len(self.seen)>=MAX_DISTINCT_BLOCKS:raise RuntimeError("Distinct block cap before next request")
            self.seen.add(index)
        begin=index*BLOCK;end=min(self.source["bytes"],begin+BLOCK)-1;size=end-begin+1
        parts=self.parts.setdefault(index,[])
        known=0
        for item in parts:
            raw=self.checked_part(item)
            if item["start"]!=begin+known or item["end_inclusive"]!=begin+known+len(raw)-1:
                raise ValueError("Imported/returned parts contain a gap or overlap")
            known+=len(raw)
        if not 0<=known<size:raise ValueError("Only an incomplete leading prefix can resume")
        retry=False
        while known<size:
            self.guard()
            count=self.block_attempts.get(index,0)
            if len(self.attempts)>=MAX_NEW_GETS or count>=MAX_ATTEMPTS_PER_BLOCK:
                raise RuntimeError("Before-next-GET finite attempt cap")
            if retry and self.reconnects>=MAX_RECONNECTS:
                raise RuntimeError("Before-next-GET global reconnect cap")
            if self.output.bytes+(size-known)+size+PRESERVE_RESERVE>self.output.cap:
                raise RuntimeError("Before-GET segment plus complete-block preservation space")
            if retry:
                wait={"after_call":len(self.attempts),"block":index,
                      "next_block_attempt":count+1,"requested_seconds":RETRY_DELAYS[count-1]}
                self.output.record("range_backoff_intent",wait)
                self.backoff_attempts.append(dict(wait))
                began=time.monotonic()
                time.sleep(wait["requested_seconds"])
                completed={**wait,"elapsed_seconds":time.monotonic()-began}
                self.backoff_returns.append(completed)
                # Already returned wait metadata precedes the next deadline gate.
                self.output.record("range_backoff_return",completed)
                self.backoff_returns_retained+=1
                self.guard()
            start=begin+known
            request={"call":len(self.attempts)+1,"block":index,"block_attempt":count+1,
                "url":self.source["url"],"method":"GET","start":start,"end_inclusive":end,
                "expected_bytes":end-start+1,"source_total_bytes":self.source["bytes"],
                "already_retained_leading_bytes":known,"is_reconnect":retry,
                "headers":{"Range":f"bytes={start}-{end}","If-Match":self.source["etag"],
                    "Accept-Encoding":"identity","User-Agent":"hepta-frozen-range-window/2"},
                "socket_timeout_seconds":SOCKET_SECONDS,"redirects_allowed":False}
            self.output.record("range_intent",request)
            self.attempts.append(dict(request));self.block_attempts[index]=count+1
            if retry:self.reconnects+=1
            part,failure,eligible=self.attempt(request)
            if part is not None:
                if part["start"]!=begin+known:raise ValueError("Actual retained continuation offset")
                parts.append(part);known+=part["bytes"]
            if failure is None:
                if known!=size:raise ValueError("Successful response did not complete its fixed suffix")
                break
            self.attempt_failures.append({"request_call":request["call"],"error":error(failure),
                "eligible_for_bounded_resume":eligible,"retained_leading_bytes":known})
            if not eligible or known>=size:raise failure
            if self.block_attempts[index]>=MAX_ATTEMPTS_PER_BLOCK or self.reconnects>=MAX_RECONNECTS:
                failure.add_note("Fixed per-block attempt or global reconnect bound reached; original prefix remains")
                raise failure
            decision={"block":index,"after_call":request["call"],"next_absolute_offset":begin+known,
                "remaining_bytes":size-known,"original_error":error(failure),
                "reconnects_already_attempted":self.reconnects}
            self.output.record("range_resume_decision",decision);self.retry_decisions+=1;retry=True
        raw=b"".join(self.checked_part(item) for item in parts)
        record=self.output.put("ranges/block_%08d.bin"%index,raw)
        if len(raw)!=size:raise ValueError("Complete assembled block size")
        item={**record,"start":begin,"end_inclusive":end,"etag":self.source["etag"],
              "source_total_bytes":self.source["bytes"],"url":self.source["url"]}
        self.blocks[index]=item;self.committed_bytes+=size
        return self.checked_part(item),item

    def attempt(self,request):
        """One HTTP response; always seal its actual prefix before a retry decision."""
        index=request["block"];number=request["block_attempt"]
        start=request["start"];end=request["end_inclusive"];n=request["expected_bytes"]
        name="ranges/block_%08d_attempt_%02d.partial"%(index,number)
        path=relative(self.output.root,name);path.parent.mkdir(parents=True,exist_ok=True)
        response=None;fd=None;failure=None;header=None;record=None
        written=0;observed=0;exception_observed=0;exception_written=0
        phase="before_open";origin=None;local_failure=False;last_want=0;eof=False
        started=time.monotonic()
        def write_chunk(raw,owned_exception=False):
            nonlocal written,exception_written
            view=memoryview(raw)
            while view:
                k=os.write(fd,view)
                if type(k) is not int or not 0<k<=len(view):raise OSError("Nonprogressing Range prefix write")
                written+=k;self.output.bytes+=k;view=view[k:]
                if owned_exception:
                    exception_written+=k;self.exception_bytes_written+=k
                else:self.body_bytes_written+=k
            os.fsync(fd)
        try:
            phase="open"
            try:response=self.opener.open(Request(request["url"],method="GET",headers=request["headers"]),timeout=SOCKET_SECONDS)
            except HTTPError as exc:response=exc
            phase="header_retention"
            header=header_return(response,request);self.output.record("range_headers_return",header)
            phase="identity";h=header["headers"]
            if (header["status"]!=206 or header["final_url"]!=self.source["url"]
                or h["Content-Range"]!=[f"bytes {start}-{end}/{self.source['bytes']}"]
                or h["Content-Length"]!=[str(n)] or h["ETag"]!=[self.source["etag"]]
                or h["Content-Type"]!=["video/mp4"]
                or h["Content-Encoding"] not in ([],["identity"]) or h["Transfer-Encoding"] or h["Location"]):
                raise ValueError("Exact 206/range/length/strong-ETag identity required before body read")
            phase="create_prefix";fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            while written<n:
                phase="admission";self.guard()
                last_want=min(BODY_READ,n-written);self.body_reads_attempted+=1
                phase="body";chunk=response.read(last_want);self.body_reads_returned+=1
                phase="body_type"
                if type(chunk) is not bytes:raise TypeError("Actual response read must return bytes")
                observed+=len(chunk);self.body_bytes_observed+=len(chunk)
                phase="body_retention";write_chunk(chunk)
                phase="body_bounds"
                if len(chunk)>last_want or written>n:raise ValueError("Unexpected response body overflow")
                if not chunk:
                    phase="short_eof";raise TruncatedRange("Early EOF after a durably retained contiguous prefix")
            phase="admission";self.guard()
            self.body_reads_attempted+=1
            phase="final_eof_read";extra=response.read(1);self.body_reads_returned+=1
            phase="final_eof_type"
            if type(extra) is not bytes:raise TypeError("Actual final read must return bytes")
            observed+=len(extra);self.body_bytes_observed+=len(extra)
            if extra:
                phase="excess_retention";write_chunk(extra)
                phase="excess_body";raise ValueError("Unexpected excess parsed response body")
            eof=True
        except BaseException as exc:
            failure=exc;origin=phase
            if origin in ("header_retention","create_prefix","body_retention","excess_retention"):
                local_failure=True
            supplied=getattr(exc,"partial",None)
            if origin=="body" and type(supplied) is bytes and supplied:
                exception_observed=len(supplied);self.exception_bytes_observed+=len(supplied)
                try:
                    # These are exception-owned bytes returned by the same in-order read.
                    # Retain first; a range/length mismatch below is fatal, never retried.
                    write_chunk(supplied,True)
                    if len(supplied)>last_want or written>n:
                        raise ValueError("Exception partial exceeds the admitted read range")
                except BaseException as capture_error:
                    local_failure=True;exc.add_note("Exception partial retention/identity failed: "+repr(capture_error))
        finally:
            if fd is not None:
                try:os.fsync(fd)
                except BaseException as exc:
                    local_failure=True
                    if failure is None:failure=exc;origin="final_fsync"
                    else:failure.add_note("Additional Range fsync failure: "+repr(exc))
                try:os.close(fd)
                except BaseException as exc:
                    local_failure=True
                    if failure is None:failure=exc;origin="final_close"
                    else:failure.add_note("Additional Range close failure: "+repr(exc))
            if response is not None:
                try:response.close()
                except BaseException as exc:
                    local_failure=True
                    if failure is None:failure=exc;origin="response_close"
                    else:failure.add_note("Additional HTTP close failure: "+repr(exc))
            if path.exists():
                try:
                    raw=stable(path,BLOCK+1)
                    if len(raw)!=written:raise ValueError("Actual retained prefix length")
                    record={"name":name,**pin(raw),"start":start,"end_inclusive":start+len(raw)-1,
                            "imported":False,"request_call":request["call"]}
                    self.output.files.append({k:record[k] for k in ("name","bytes","sha256")})
                except BaseException as exc:
                    local_failure=True
                    if failure is None:failure=exc;origin="prefix_readback"
                    else:failure.add_note("Additional Range prefix readback failure: "+repr(exc))
            eligible=(failure is not None and not local_failure
                and origin in ("open","body","short_eof") and transient(failure)
                and written<n)
            terminal={"request":request,"observed_body_bytes":observed,
                "normal_returned_body_bytes_written":written-exception_written,
                "exception_partial_bytes_observed":exception_observed,
                "exception_partial_bytes_written":exception_written,"retained_prefix":record,
                "headers_returned":header is not None,"original_headers_return":header,
                "wall_seconds":time.monotonic()-started,"complete_HTTP_EOF_observed":eof,
                "error_origin":origin,"local_retention_or_close_failure":local_failure,
                "eligible_for_bounded_resume":eligible,"retry_not_yet_issued":True,
                "error":None if failure is None else error(failure),"remote_effect_unknown":header is None}
            try:self.output.record("range_terminal",terminal)
            except BaseException as exc:
                eligible=False;local_failure=True
                if failure is None:failure=exc
                else:failure.add_note("Additional terminal retention failure: "+repr(exc))
        if failure is None and (not eof or record is None or written!=n):
            failure=ValueError("Incomplete response was not committed");eligible=False
        return record,failure,eligible
