"""Single full-hash input pass; original gzip rows use the unchanged bounded reader."""
import gzip
import io
from pathlib import Path
from baseline_io import trace_line,trace_eof,close_preserving
from saved_error_budget import need

RAW_CAP=96<<30
STREAM_CAP=1<<27
STREAM_COUNT=768


class Originals:
    def __init__(self,root,manifest,reads,parse,checkpoint):
        self.root=Path(root);self.manifest=manifest;self.reads=reads
        self.parse,self.checkpoint=parse,checkpoint
        self.seen={};self.streams=[];self.cleanup_failures=[]
        self.raw_data=self.raw_sentinel=0

    def read(self,name):
        need(type(name) is str and name in self.manifest and name not in self.seen
             and not Path(name).is_absolute() and ".." not in Path(name).parts
             and str(Path(name))==name,"one_fixed_original_business_file")
        pin=self.manifest[name]
        self.seen[name]={"expected":pin,"complete":False}
        raw,observed=self.reads.read(self.root/name,pin,1<<27)
        self.seen[name].update(observed=observed,complete=True)
        return raw

    def json(self,name):
        need(name.endswith(".json"),"original_JSON_name")
        return self.parse(self.read(name))

    def rows(self,name,consume):
        need(type(name) is str and name.endswith(".jsonl.gz") and callable(consume)
             and len(self.streams)<STREAM_COUNT,"bounded_original_row_stream")
        raw=self.read(name)
        cap=min(STREAM_CAP,RAW_CAP-self.raw_data)
        need(cap>0 and self.raw_sentinel==0,"remaining_global_raw_admission")
        evidence={"name":name,"data_bytes":0,"sentinel_bytes":0,"bytes_read":0,"lines":0,
                  "line_read_calls":0,"eof_read_calls":0,"eof_checked":False,
                  "consumed_rows":0,"complete":False,"raw_data_reservation":cap,
                  "EOF_or_overlimit_sentinel_reservation":1,"failure":None}
        self.streams.append(evidence)
        buffer=stream=primary=None
        try:
            self.checkpoint()
            buffer=io.BytesIO(raw);stream=gzip.GzipFile(fileobj=buffer,mode="rb")
            for i in range(32):
                self.checkpoint()
                line=trace_line(stream,evidence,1<<24,cap)
                value=self.parse(line)
                consume(i,value)
                evidence["consumed_rows"]+=1
            trace_eof(stream,evidence,cap)
            need(evidence["lines"]==evidence["consumed_rows"]==32,"full_original_volume")
            evidence["complete"]=True
        except BaseException as error:
            primary=error
            evidence["failure"]={"type":type(error).__name__,"message":str(error)}
            raise
        finally:
            first=None
            for label,item in (("gzip",stream),("buffer",buffer)):
                error=close_preserving(item,self.cleanup_failures,label+":"+name)
                if error is not None:
                    evidence["complete"]=False
                    evidence.setdefault("cleanup_failures",[]).append(self.cleanup_failures[-1])
                    if first is None:first=error
            self.raw_data+=evidence["data_bytes"];self.raw_sentinel+=evidence["sentinel_bytes"]
            if primary is not None and first is not None:primary.add_note(str(self.cleanup_failures))
            if primary is None and first is not None:raise first

    def report(self):
        return {"original_full_file_reads":self.seen,"gzip_streams":self.streams,
            "raw_data_bytes_returned":self.raw_data,"raw_sentinel_bytes_returned":self.raw_sentinel,
            "raw_data_cap":RAW_CAP,"raw_per_stream_cap":STREAM_CAP,"streams_cap":STREAM_COUNT,
            "cleanup_failures":self.cleanup_failures,"new_NPZ_decodes":0,
            "original_inputs_rehashed_more_than_once":False,
            "scope":"Full compressed-file SHA once; actual returned decompressed bytes plus one explicit sentinel per stream. Python JSON decoding/codec work is process cost."}
