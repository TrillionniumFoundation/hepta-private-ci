"""Ten fixed continuation risks; no network, CSV, PyAV, NumPy or model imports."""
from email.message import Message
from hashlib import sha256
from http.client import IncompleteRead
from pathlib import Path
import os
from fresh_io import Output,stable,parse
import range_resumable as resume
from range_file import RangeFile,BLOCK

def need(test,label):
    if not test:raise AssertionError(label)
def data(start,size):return bytes([(start//BLOCK+37)%256])*size
def source(size=101):
    return {"url":"https://data.bris.ac.uk/no-network-resume-fixture.MP4",
            "bytes":size,"etag":'"resume-fixture-etag"',"full_media_MD5_verified":False}

class Response:
    def __init__(self,src,start,end,plan):
        self.source=src;self.start=start;self.end=end;self.plan=plan
        self.status=plan.get("status",206);self.cursor=0;self.reads=0;self.closed=False;self.fired=False
        self.headers=Message()
        self.headers["Content-Length"]=str(end-start+1)
        self.headers["Content-Range"]=f"bytes {start}-{end}/{src['bytes']}"
        self.headers["ETag"]='"changed"' if plan.get("bad_etag") else src["etag"]
        self.headers["Content-Type"]="video/mp4"
    def geturl(self):return self.source["url"]
    def read(self,n):
        self.reads+=1;size=self.end-self.start+1
        if self.cursor==size:
            if self.plan.get("eof_timeout"):raise TimeoutError("fixed all-bytes-before-EOF timeout")
            return b""
        threshold=self.plan.get("fail_after")
        if threshold is not None and self.cursor>=threshold and not self.fired:
            self.fired=True;kind=self.plan.get("failure","timeout")
            if kind=="timeout":raise TimeoutError("fixed resumable body timeout")
            if kind=="incomplete":
                raw=data(self.start+self.cursor,3);self.cursor+=len(raw);raise IncompleteRead(raw,7)
            if kind=="eof":return b""
            raise AssertionError("Declared fake failure")
        take=min(n,size-self.cursor)
        if threshold is not None and not self.fired:take=min(take,max(0,threshold-self.cursor))
        raw=data(self.start+self.cursor,take);self.cursor+=len(raw);return raw
    def close(self):self.closed=True

class Opener:
    def __init__(self,src,plans):
        self.source=src;self.plans=list(plans);self.calls=[];self.responses=[]
    def open(self,request,timeout):
        h={k.lower():v for k,v in request.header_items()}
        need(timeout==30 and request.get_method()=="GET" and request.full_url==self.source["url"]
             and h["if-match"]==self.source["etag"],"Exact fake HTTP contract")
        start,end=map(int,h["range"][6:].split("-"))
        need(h["range"].startswith("bytes=") and 0<=start<=end<self.source["bytes"],"Explicit bounded fake Range")
        number=len(self.calls)
        self.calls.append({"start":start,"end":end,"headers":h,"timeout":timeout})
        need(number<len(self.plans),"No undeclared extra network attempt")
        response=Response(self.source,start,end,self.plans[number]);self.responses.append(response)
        return response

def rejected(call):
    try:call()
    except BaseException as exc:return {"class":type(exc).__name__,"message":str(exc),"notes":getattr(exc,"__notes__",[])}
    raise AssertionError("Expected exact refusal")

def literal_seed(src,complete,partial=None):
    def item(index,size):
        raw=data(index*BLOCK,size);return {"index":index,"raw":raw,"sha256":sha256(raw).hexdigest()}
    return {"source":dict(src),"complete":[item(i,min(BLOCK,src["bytes"]-i*BLOCK)) for i in complete],
            "partial":None if partial is None else item(*partial),
            "identity":{"fixture":"pure-only; never a real prior archive"}}

class SyncFault:
    def __init__(self,real):
        self.real=real;self.fds=set();self.injected=False
    def __getattr__(self,k):return getattr(self.real,k)
    def open(self,path,*args,**kwargs):
        fd=self.real.open(path,*args,**kwargs)
        if str(path).endswith(".partial"):self.fds.add(fd)
        return fd
    def fsync(self,fd):
        if fd in self.fds and not self.injected:
            self.injected=True;raise OSError("fixed injected body fsync failure")
        return self.real.fsync(fd)

def snapshot(out,label,cache,opener,returned=None):
    # Called before each postcondition; bytes have already been retained by the cache.
    record={"label":label,"cache":cache.state() if cache is not None else None,
            "fake_calls":list(opener.calls) if opener else [],"returned":returned}
    out.record("case_original_return",record)
    return record

def retain_seed(out,seed):
    def one(v,k):
        if v is None:return None
        record=out.put("fixture_seed_%02d.bin"%k,v["raw"])
        return {**{n:x for n,x in v.items() if n!="raw"},"raw_file":record}
    out.record("seed_input",{"source":seed["source"],"identity":seed["identity"],
        "complete":[one(v,i) for i,v in enumerate(seed["complete"])],
        "partial":one(seed["partial"],99)})

def exercise(case,variant,out):
    cache=None;opener=None;returned=None;seed=None
    if case==1:
        src=source(3*BLOCK+33);seed=literal_seed(src,[0,1,2],(3,12));retain_seed(out,seed)
        opener=Opener(src,[{}]);cache=resume.ResumableRangeCache(src,out,seed=seed,opener=opener)
        a=RangeFile(cache,1);b=RangeFile(cache,2)
        first=a.read(1);a.seek(3*BLOCK);whole=a.read(33);b.seek(3*BLOCK);again=b.read(33)
        snapshot(out,"imported_complete_and_partial",cache,opener,
            {"first_sha256":sha256(first).hexdigest(),"whole_sha256":sha256(whole).hexdigest(),
             "again_sha256":sha256(again).hexdigest()})
        need(first==data(0,1) and whole==data(3*BLOCK,33) and again==whole,"Exact shared imported bytes")
        need(len(opener.calls)==1 and opener.calls[0]["start"]==3*BLOCK+12,"Only missing suffix requested")
        need(cache.imported_complete_bytes==3*BLOCK and cache.imported_partial_bytes==12
             and cache.committed_bytes==3*BLOCK+33 and cache.body_bytes_written==21,"Exact imported/new counts")
        a.close();b.close()
    elif case in (2,3,4):
        kind={2:"timeout",3:"incomplete",4:"eof"}[case]
        src=source();opener=Opener(src,[{"fail_after":8,"failure":kind},{}])
        cache=resume.ResumableRangeCache(src,out,opener=opener)
        raw,item=cache.block(0);snapshot(out,"actual_resume_return",cache,opener,{"item":item,"raw_sha256":sha256(raw).hexdigest()})
        offset=11 if case==3 else 8
        need(raw==data(0,101) and len(opener.calls)==2 and opener.calls[1]["start"]==offset,"Contiguous exact resume")
        need(cache.reconnects==1 and cache.committed_bytes==101,"One bounded retry and complete block")
        need(cache.body_bytes_written+cache.exception_bytes_written==101,"No duplicate durable body byte")
        need(cache.exception_bytes_written==(3 if case==3 else 0),"Exception-owned bytes kept separately")
    elif case==5:
        src=source();opener=Opener(src,[{"fail_after":0}]*3)
        cache=resume.ResumableRangeCache(src,out,opener=opener)
        returned=rejected(lambda:cache.block(0));snapshot(out,"per_block_cap_refusal",cache,opener,returned)
        need(returned["class"]=="TimeoutError" and len(opener.calls)==3 and cache.reconnects==2
             and cache.failed is not None and not cache.blocks,"Exact original error after fixed per-block limit")
    elif case==6:
        src=source(5*BLOCK+19)
        plans=sum(([{"fail_after":0},{}] for _ in range(4)),[])+[{"fail_after":0}]
        opener=Opener(src,plans);cache=resume.ResumableRangeCache(src,out,opener=opener)
        for index in range(4):
            raw,item=cache.block(index)
            snapshot(out,"global_prefix_%d"%index,cache,opener,{"item":item,"raw_sha256":sha256(raw).hexdigest()})
            need(raw==data(index*BLOCK,BLOCK),"Actual whole prefix block")
        returned=rejected(lambda:cache.block(4));snapshot(out,"global_reconnect_cap",cache,opener,returned)
        need(returned["class"]=="TimeoutError" and len(opener.calls)==9 and cache.reconnects==4
             and cache.committed_bytes==4*BLOCK,"Four actual reconnects, no fifth")
    elif case==7:
        src=source();bad={"bad_etag":True} if variant==1 else {"status":416}
        opener=Opener(src,[{"fail_after":0},bad]);cache=resume.ResumableRangeCache(src,out,opener=opener)
        returned=rejected(lambda:cache.block(0));snapshot(out,"identity_or_HTTP_fatal",cache,opener,returned)
        need(returned["class"]=="ValueError" and len(opener.calls)==2 and opener.responses[1].reads==0,
             "Identity and HTTP failures never retried or read")
        need(cache.reconnects==1 and cache.failed is not None,"Only original transient got a reconnect")
    elif case==8:
        src=source();opener=Opener(src,[{}]);original_record=out.record;injected=[False]
        if variant in (1,3):
            tag="range_headers_return" if variant==1 else "range_terminal"
            def refuse_once(name,value):
                if name==tag and not injected[0]:
                    injected[0]=True;raise OSError("fixed injected "+tag+" retention failure")
                return original_record(name,value)
            out.record=refuse_once
        real_os=resume.os
        try:
            if variant==2:resume.os=SyncFault(os)
            cache=resume.ResumableRangeCache(src,out,opener=opener)
            returned=rejected(lambda:cache.block(0))
        finally:resume.os=real_os;out.record=original_record
        snapshot(out,"local_retention_fatal",cache,opener,returned)
        need(returned["class"]=="OSError" and len(opener.calls)==1 and cache.reconnects==0
             and cache.failed is not None,"Local storage errors never trigger network retries")
        if variant==1:
            need(opener.responses[0].reads==0,"No body after header-retainer failure")
            terminals=[r for r in out.files if r["name"].endswith("_range_terminal.json")]
            need(len(terminals)==1 and parse(stable(out.root/terminals[0]["name"],65536))
                 ["original_headers_return"]["status"]==206,"Original headers retained by independent terminal")
        else:
            raw=stable(out.root/"ranges/block_00000000_attempt_01.partial",BLOCK)
            need(raw==data(0,101),"Original complete returned prefix remains after local failure")
    elif case==9:
        src=source();seed=literal_seed(src,[0])
        if variant==1:seed["source"]["etag"]='"other"'
        elif variant==2:seed["complete"][0]["sha256"]="0"*64
        else:
            seed=literal_seed(src,[],(0,12));seed["partial"]["start"]=1
        retain_seed(out,seed);opener=Opener(src,[])
        returned=rejected(lambda:resume.ResumableRangeCache(src,out,seed=seed,opener=opener))
        snapshot(out,"invalid_import_before_HTTP",None,opener,returned)
        need(returned["class"]=="ValueError" and not opener.calls,"Imported source/hash/leading-prefix contract is exact")
    else:
        src=source();opener=Opener(src,[{"eof_timeout":True}]);cache=resume.ResumableRangeCache(src,out,opener=opener)
        returned=rejected(lambda:cache.block(0));snapshot(out,"all_body_but_EOF_unknown",cache,opener,returned)
        need(returned["class"]=="TimeoutError" and len(opener.calls)==1 and cache.reconnects==0
             and cache.body_bytes_written==101 and not cache.blocks,"No empty-range retry or inferred EOF")
    return {"case":case,"variant":variant,"passed":True,"fake_GETs":len(opener.calls),
            "cache":None if cache is None else cache.state(),"network_calls":0,"codec_calls":0,"annotation_reads":0}

def run(root):
    import traceback
    root=Path(root);root.mkdir(mode=0o700)
    names=("import_three_blocks_and_partial_suffix","timeout_from_durable_offset",
           "exception_owned_partial_continuation","early_EOF_continuation",
           "per_block_attempt_cap","global_reconnect_cap","identity_and_HTTP_are_fatal",
           "local_retention_and_sync_are_fatal","invalid_import_is_fatal","EOF_unknown_is_not_complete")
    groups=[];subruns=[]
    for case,name in enumerate(names,1):
        group=[];variants={7:2,8:3,9:3}.get(case,1)
        for variant in range(1,variants+1):
            out=Output(root/("%02d_%02d"%(case,variant)),30,32*1024*1024)
            failure=None;report=None
            try:
                out.record("case_intent",{"case":case,"variant":variant,"name":name,
                    "network_calls_authorized":0,"codec_calls_authorized":0})
                report=exercise(case,variant,out)
                out.json("RESULT.json",report)
            except BaseException as exc:
                failure=exc
                try:out.json("FAILURE.json",{"class":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
                except BaseException as capture_error:exc.add_note("Additional pure failure capture: "+repr(capture_error))
            finally:
                try:out.finish("PASSED" if failure is None else "FAILED",
                    None if failure is None else {"class":type(failure).__name__,"message":str(failure)})
                except BaseException as exc:
                    if failure is None:failure=exc
                    else:failure.add_note("Additional pure finalization: "+repr(exc))
            if failure is not None:raise failure
            group.append(report);subruns.append(report)
        groups.append({"case":case,"name":name,"passed":True,"subruns":group,
                       "fake_GETs":sum(r["fake_GETs"] for r in group)})
    need(len(groups)==10 and len(subruns)==15 and sum(r["fake_GETs"] for r in subruns)==27,
         "Fixed ten groups/fifteen subruns/twenty-seven fake requests")
    return {"schema":"natural400.range-resume-pure-ten.v2","passed":True,"cases":groups,
            "subruns":15,"fake_GET_calls":27,"network_calls":0,"codec_calls":0,"annotation_reads":0,
            "old_pure8_reexecuted":False}
