"""Small Range-stage contracts. No target access or model imports here."""
from hashlib import sha256
from pathlib import Path
import re
from fresh_io import canonical, parse, stable, relative

SHA = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
TASKS = "/home/qian-qi/HeptaRuntimeTasks/"
SELECTED_SHA = "7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b"
OWNER = "d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3"
PYTHON = TASKS+"ndu-embeddinggemma2-recovery-20261226-v4/environment_v4/venv/bin/python"
PYTHON_SHA = "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
ORDER = ("P25_05","P30_113","P18_08","P31_06","P29_02","P05_08","P35_103","P27_101",
         "P10_03","P19_06","P21_01","P01_103","P20_04","P23_02","P13_05","P24_01")
SAVED_ROOT = TASKS+"ndu-saved-range-window-admission-29c21622-20261226-v2/first_readback_v2"
SAVED_MF = "ad479f93d1821ea40e3b88ffdfb532f54f675bd14e35370816c1bb213c69434b"
SAVED_COMMIT = "9466edd8c13636842806cc3efaabc985d031e930"

def need(value, why):
    if not value:
        raise ValueError(why)

def identity(raw):
    return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}

def pin(value):
    need(type(value) is dict and set(value)=={"bytes","sha256"}
         and type(value["bytes"]) is int and value["bytes"]>=0
         and type(value["sha256"]) is str and SHA.fullmatch(value["sha256"]),
         "Exact nonnegative byte identity")
    return value

def path_root(value):
    need(type(value) is str and value.startswith(TASKS)
         and Path(value).is_absolute() and str(Path(value).resolve())==value,
         "Explicit canonical owned project root")
    return Path(value)

def member_map(value):
    rows=value.get("members")
    if type(rows) is dict:
        result={k:pin({f:v[f] for f in ("bytes","sha256")}) for k,v in rows.items()}
    else:
        need(type(rows) is list,"Complete original member map")
        result={}
        for row in rows:
            name=row.get("name",row.get("path"))
            need(type(name) is str and name not in result,"Unique original member")
            result[name]=pin({f:row[f] for f in ("bytes","sha256")})
    for name in result:
        need(type(name) is str and not name.startswith("/")
             and all(p not in ("",".","..") for p in name.split("/")),"Canonical original member")
    return result

def tool_value(raw):
    value=parse(raw)
    if type(value) is dict and "content" in value:
        need(value.get("isError") is not True,"Successful original normal tool response")
        if value.get("structuredContent") is not None:
            value=value["structuredContent"]
        else:
            texts=[r["text"] for r in value["content"] if r.get("type")=="text"]
            need(len(texts)==1,"One complete normal payload")
            value=parse(texts[0])
    need(type(value) is dict,"Normal JSON object")
    return value

def normal(status_raw, logs_raw, job):
    status,logs=tool_value(status_raw),tool_value(logs_raw)
    need(type(job) is str and job and status.get("job_id")==logs.get("job_id")==job,
         "Actual original normal identity")
    need(status.get("state")=="succeeded" and type(status.get("exit_code")) is int
         and status["exit_code"]==0 and status.get("timed_out") is False
         and status.get("cancelled") is False and status.get("automatic_retry") is False
         and status.get("output_complete") is True and status.get("output_durable") is True
         and status.get("terminal_publication_confirmed") is True,
         "Original complete durable successful normal terminal")
    streams={}
    for name in ("stdout","stderr"):
        row=logs[name]
        need(row.get("offset")==0 and row.get("eof") is True
             and type(row.get("bytes_hex")) is str
             and re.fullmatch(r"(?:[0-9a-f]{2})*",row["bytes_hex"]) is not None,
             "Whole original normal byte stream")
        raw=bytes.fromhex(row["bytes_hex"])
        need(len(raw)==row["next_offset"]==row["size"]<=1048576
             and raw.decode("utf8")==row["text"]
             and status["log_bytes"][name]=={"seen":len(raw),"stored":len(raw)}
             and status["log_synced"][name] is True
             and status["log_truncated"][name] is False and status["log_errors"][name] is None,
             "No truncated or missing normal bytes")
        streams[name]=identity(raw)
    return {"job_id":job,"status":identity(status_raw),"logs":identity(logs_raw),
            "streams":streams,"exit_code":0,"complete":True,"durable":True}

class Reader:
    """Full public bytes are retained before identity or semantic validation."""
    def __init__(self,output):
        self.output=output
        self.sequence=0
        self.bytes=0
    def read(self,root,name,record,label,cap=16*1024**2):
        pin(record)
        need("private" not in name.split("/"),"No private target path in public admission")
        self.output.check()
        raw=stable(relative(root,name),cap)
        self.sequence+=1
        self.output.put("admitted/%04d_%s"%(self.sequence,label),raw)
        self.bytes+=len(raw)
        need(self.bytes<=64*1024**2,"Bounded public controls and copied inputs")
        need(identity(raw)==record,"Original public bytes differ: "+name)
        return raw
    def absolute(self,record,label,cap=4*1024**2):
        need(type(record) is dict and set(record)=={"path","bytes","sha256"},"Exact absolute public input")
        p=Path(record["path"])
        need(p.is_absolute() and "private" not in p.parts,"Public absolute input only")
        return self.read(p.parent,p.name,{k:record[k] for k in ("bytes","sha256")},label,cap)
    def normal(self,entry,label):
        need(type(entry) is dict and set(entry)=={"job_id","status","logs"},"Actual normal binding")
        return normal(self.absolute(entry["status"],label+"_status.json"),
                      self.absolute(entry["logs"],label+"_logs.json"),entry["job_id"])

def portable(value):
    """Lossless report projection; the complete original value is already retained."""
    from fractions import Fraction
    if value is None or type(value) in (str,int,bool):
        return value
    if type(value) is Fraction:
        return {"numerator_decimal":str(value.numerator),"denominator_decimal":str(value.denominator)}
    if type(value) is float:
        import math
        need(math.isfinite(value),"Finite report scalar")
        return {"float_hex":value.hex(),"display":value}
    if type(value) in (tuple,list):
        return [portable(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k:portable(v) for k,v in value.items()}
    raise TypeError("Report projection is not a substitute for a typed complete return")
