"""Eight fixed no-network Range/retention cases; never import or call a codec."""
from email.message import Message
from hashlib import sha256
from http.client import IncompleteRead
from pathlib import Path
from fresh_io import Output,parse,stable
from range_file import RangeCache,RangeFile,BLOCK

class FakeResponse:
    def __init__(self,source,start,end,*,status=206,bad_range=False,bad_etag=False,short=False,partial_error=False):
        self.source=source;self.start=start;self.end=end;self.status=status
        self.headers=Message()
        self.headers["Content-Length"]=str(end-start+1)
        self.headers["Content-Range"]=f"bytes {start+(1 if bad_range else 0)}-{end}/{source['bytes']}"
        self.headers["ETag"]='"changed"' if bad_etag else source["etag"]
        self.headers["Content-Type"]="video/mp4"
        self.cursor=0;self.reads=0;self.closed=False;self.short=short;self.partial_error=partial_error
    def geturl(self):return self.source["url"]
    def read(self,n):
        self.reads+=1
        if self.reads==2 and self.partial_error:raise IncompleteRead(b"XYZ",123)
        if self.reads>1 and self.short:return b""
        take=min(n,max(0,self.end-self.start+1-self.cursor))
        value=bytes([(self.start//BLOCK+37)%256])*take
        self.cursor+=take;return value
    def close(self):self.closed=True

class FakeOpener:
    def __init__(self,source,**options):
        self.source=source;self.options=options;self.calls=[];self.responses=[]
    def open(self,request,timeout):
        headers={k.lower():v for k,v in request.header_items()}
        if request.get_method()!="GET" or timeout!=15 or headers["if-match"]!=self.source["etag"]:
            raise AssertionError("Exact fake call contract")
        word=headers["range"]
        if not word.startswith("bytes="):raise AssertionError("Range request")
        start,end=map(int,word[6:].split("-"))
        self.calls.append({"method":request.get_method(),"url":request.full_url,"headers":headers})
        response=FakeResponse(self.source,start,end,**self.options)
        self.responses.append(response);return response

def require(condition,label):
    if not condition:raise AssertionError(label)

def fixture(output,**options):
    source={"url":"https://data.bris.ac.uk/fixed-no-network-fixture.MP4",
            "bytes":3*BLOCK+19,"etag":'"fixed-pure-etag"',"full_media_MD5_verified":False}
    opener=FakeOpener(source,**options)
    return RangeCache(source,output,opener=opener),opener

def expected_failure(call):
    try:value=call()
    except BaseException as exc:return {"class":type(exc).__name__,"message":str(exc)}
    raise AssertionError("Expected failure was not raised")

def run(root):
    root=Path(root);root.mkdir(mode=0o700)
    reports=[]
    for index,name in enumerate(("two_views_cache_and_exact_slices","status_200_before_body",
          "wrong_content_range_before_body","changed_etag_before_body","truncated_prefix_no_retry",
          "exception_owned_partial_bytes","seek_eof_and_unbounded_read","retainer_failure_original_headers"),1):
        out=Output(root/("%02d"%index),30,32*1024*1024)
        failure=None;report=None;cache=None;opener=None
        try:
            if index==1:
                cache,opener=fixture(out);a=RangeFile(cache,1);b=RangeFile(cache,2)
                a.seek(BLOCK-5);first=a.read(10)
                b.seek(BLOCK-5);second=b.read(10)
                require(first==bytes([37])*5+bytes([38])*5 and second==first,"Independent expected cross-block bytes")
                require(len(opener.calls)==2 and cache.committed_bytes==2*BLOCK,"Shared cache, no repeat GET")
                a.close();b.close()
            elif index in (2,3,4):
                options={2:{"status":200},3:{"bad_range":True},4:{"bad_etag":True}}[index]
                cache,opener=fixture(out,**options);view=RangeFile(cache,index)
                rejected=expected_failure(lambda:view.read(1))
                require(len(opener.calls)==1 and opener.responses[0].reads==0 and cache.failed is not None,
                        "HTTP admission before any body read")
                require(rejected["class"]=="ValueError","Specific original admission error")
                view.close()
            elif index==5:
                cache,opener=fixture(out,short=True);view=RangeFile(cache,index)
                rejected=expected_failure(lambda:view.read(1))
                require(rejected["class"]=="EOFError" and cache.body_bytes_written==65536,"Actual retained short prefix")
                rejected_again=expected_failure(lambda:view.read(1))
                require(len(opener.calls)==1 and rejected_again["class"]=="RuntimeError","Terminal no-replay boundary")
                raw=stable(out.root/"ranges"/"block_00000000.partial",BLOCK)
                require(raw==bytes([37])*65536,"Full first returned bytes retained")
                view.close()
            elif index==6:
                cache,opener=fixture(out,partial_error=True);view=RangeFile(cache,index)
                rejected=expected_failure(lambda:view.read(1))
                require(rejected["class"]=="IncompleteRead","Original transport exception retained")
                require(stable(out.root/"ranges"/"block_00000000.exception_partial",8)==b"XYZ",
                        "Exception-owned complete returned prefix")
                require(cache.body_bytes_written==65536 and len(opener.calls)==1,"No implicit restart")
                view.close()
            elif index==7:
                cache,opener=fixture(out);view=RangeFile(cache,index)
                size=view.seek(0,0x10000);view.seek(0,2);end=view.read(1)
                require(size==3*BLOCK+19 and end==b"" and len(opener.calls)==0,"Virtual size/EOF without network")
                rejected=expected_failure(lambda:view.read())
                require(rejected["class"]=="ValueError" and len(opener.calls)==0,"No read-all fallback")
                view.close()
            else:
                original=out.record;injected=[False]
                def refuse_once(tag,value):
                    if tag=="range_headers_return" and not injected[0]:
                        injected[0]=True;raise OSError("fixed injected header-retainer failure")
                    return original(tag,value)
                out.record=refuse_once
                cache,opener=fixture(out);view=RangeFile(cache,index)
                rejected=expected_failure(lambda:view.read(1))
                require(rejected["class"]=="OSError" and opener.responses[0].reads==0,"Original retainer failure")
                terminals=[r for r in out.files if r["name"].endswith("_range_terminal.json")]
                require(len(terminals)==1,"Independent terminal retained")
                terminal=parse(stable(out.root/terminals[0]["name"],1024*1024))
                require(terminal["original_headers_return"]["status"]==206
                        and terminal["error"]["class"]=="OSError","Actual header return survives failed first record")
                view.close()
            report={"schema":"natural400.range-pure-case.v1","case":index,"name":name,"passed":True,
                    "network_calls":0,"fake_GET_calls":len(opener.calls),"cache":cache.state(),
                    "codec_calls":0,"annotation_reads":0}
            out.json("RESULT.json",report)
        except BaseException as exc:
            failure=exc
            out.json("FAILURE.json",{"class":type(exc).__name__,"message":str(exc),
                                   "cache":None if cache is None else cache.state()})
        finally:
            try:out.finish("PASSED" if failure is None else "FAILED",
                           None if failure is None else {"class":type(failure).__name__,"message":str(failure)})
            except BaseException as exc:
                if failure is None:failure=exc
                else:failure.add_note("Additional pure case finalization: "+repr(exc))
        if failure is not None:raise failure
        reports.append(report)
    require(len(reports)==8 and sum(r["fake_GET_calls"] for r in reports)==8,"Exact pure matrix")
    return {"schema":"natural400.range-pure-eight.v1","passed":True,"cases":reports,
            "network_calls":0,"fake_GET_calls":8,"codec_calls":0,"annotation_reads":0}
