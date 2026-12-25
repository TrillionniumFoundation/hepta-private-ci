"""Bounded read accounting and separate child/parent admission observations."""
import hashlib
import json
from pathlib import Path
import stat
import time
from margin_certificate import identical
from strict_contract import need,ADMISSION_PLAN

def parse(raw):
    def pairs(items):
        result={}
        for key,value in items:
            need(type(key) is str and key not in result,"unique_admission_JSON_key")
            result[key]=value
        return result
    def bad(value):
        raise ValueError("nonfinite_admission_JSON:"+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

class Reader:
    def __init__(self,checkpoint,observation):
        self.checkpoint,self.observation=checkpoint,observation
        self.records=[];self.reserved=0
        observation.update(records=self.records,read_attempts=0,read_returns=0,
                           reserved_upper_bytes=0,actual_read_bytes=0,complete=False)

    def read(self,path,pin=None,limit=1048576):
        path=Path(path);self.checkpoint()
        upper=limit if pin is None else pin["bytes"]
        need(type(limit) is int and 0<limit<=ADMISSION_PLAN["maximum_document_bytes"]
             and type(upper) is int and 0<=upper<=limit
             and len(self.records)<ADMISSION_PLAN["maximum_read_attempts"]
             and self.reserved+upper+1<=ADMISSION_PLAN["maximum_read_reserved_bytes"],
             "direction_read_reserved_before_open")
        row=dict(index=len(self.records),path=str(path),reserved_bytes=upper+1,pin=pin,
                 complete=False,opened=False,read_bytes=0)
        self.records.append(row);self.reserved+=upper+1
        self.observation.update(read_attempts=len(self.records),reserved_upper_bytes=self.reserved)
        wall,cpu=time.perf_counter_ns(),time.process_time_ns()
        try:
            need(path.is_absolute() and path.resolve(strict=True)==path,"canonical_direction_document")
            before=path.lstat()
            need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=upper,
                 "bounded_single_link_direction_file")
            with path.open("rb") as stream:
                row["opened"]=True
                raw=stream.read(upper+1);row["read_bytes"]=len(raw)
            self.observation["actual_read_bytes"]+=len(raw)
            after=path.lstat()
            need(len(raw)<=upper and len(raw)==before.st_size and
                 all(getattr(before,k)==getattr(after,k) for k in
                     ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_nlink","st_mode")),
                 "stable_complete_bounded_direction_file")
            observed=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            need(pin is None or observed==pin,"whole_frozen_direction_identity")
            value=parse(raw);row.update(identity=observed,complete=True)
            self.observation["read_returns"]+=1
            self.checkpoint()
            return value,observed
        except BaseException as error:
            row["failure"]=dict(type=type(error).__name__,message=str(error))
            raise
        finally:
            row.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)

    def finish(self):
        need(len(self.records)==66 and self.observation["read_returns"]==66
             and len({r["path"] for r in self.records})==33
             and all(row["complete"] is True and row["opened"] is True for row in self.records),
             "all_33_documents_read_twice")
        self.observation["complete"]=True

def deterministic(record):
    if type(record) is dict:
        result={}
        for key,value in record.items():
            if key in {"wall_ns","cpu_ns"}:
                need(type(value) is int and value>=0,"actual_admission_cost_fields")
            else:
                result[key]=deterministic(value)
        return result
    if type(record) is list:
        return [deterministic(value) for value in record]
    return record

def compare_observations(saved,independent):
    need(saved["complete"] is independent["complete"] is True
         and identical(deterministic(saved),deterministic(independent)),
         "independent_admission_full_IO_and_checked_Fraction_counts")
    return dict(equal_nontiming_fields=True,child=saved,parent=independent,
        costs_are_separate_observations=True,
        timing_scope="Input parse subwindow and admit window overlap; do not sum nested timings.",
        new_model_LP_gradient_calls=0)
