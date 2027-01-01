"""Source-only deterministic filesystem regressions; no worker, model, HIA, or network."""
import argparse
import ast
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import tempfile
import time
import traceback
from types import SimpleNamespace

OLD_PIN=(50861,"483a655b3bedda9635584eb27b53121ad0d702ce438ae22dcdbc06cdf4d97056")
NEW_PIN=(55993,"3247daf8d71871dbc9ee936f0068c024301cb59af90317283b854a3cd752772d")
REPORT={"schema":"pft-indexed152-r2-filesystem-race-controls-v1","status":"entered",
        "old_bug_demonstrations":0,"new_groups":8,"helper_entries":0,"records":[],
        "new_model_calls":0,"new_HIA_calls":0,"new_child_processes":0,
        "new_network_calls":0,"scientific_data_reads":0,"failures":[]}
def check(ok,code):
    if not ok: raise AssertionError(code)
def source(path,pin):
    raw=Path(path).read_bytes()
    check((len(raw),hashlib.sha256(raw).hexdigest())==pin,"SOURCE_PIN")
    return raw
def load_functions(raw,new,root,cap,scan):
    parsed=ast.parse(raw.decode("utf-8"))
    names={"need","tick","encoded","disk_usage"}|({"disk_scan_error"} if new else set())
    nodes=[n for n in parsed.body if isinstance(n,ast.FunctionDef) and n.name in names]
    check({n.name for n in nodes}==names and len(nodes)==len(names),"FUNCTION_ROSTER")
    ns={"os":SimpleNamespace(lstat=os.lstat,scandir=scan),"Path":Path,"stat":stat,
        "time":time,"traceback":traceback,"errno":errno,"json":json,"hashlib":hashlib,
        "RESULT":{},"OUT":root,"TASK_DISK_CAP":cap}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(Path(__file__).name)+":frozen_functions","exec"),ns)
    return ns
class Scan:
    def __init__(self,path,before=None,on_entry=None,on_close=None):
        self.path=Path(path);self.before=before;self.on_entry=on_entry;self.on_close=on_close
        if self.before:self.before(self.path)
        self.iterator=os.scandir(self.path)
    def __enter__(self):
        return self
    def __iter__(self):return self
    def __next__(self):
        item=next(self.iterator)
        if self.on_entry:self.on_entry(self.path,item)
        return item
    def __exit__(self,*args):
        self.iterator.close()
        if self.on_close:self.on_close(self.path)
def invoke(name,raw,new,root,scan,cap=4096):
    ns=load_functions(raw,new,root,cap,scan)
    REPORT["helper_entries"]+=1
    rec={"name":name,"source":"R2" if new else "retained_R1","returned":False}
    try:
        rec["result"]=ns["disk_usage"](time.monotonic()+8.0) if new else ns["disk_usage"]()
        rec["returned"]=True
    except BaseException as e:
        rec["refusal"]={"type":type(e).__name__,"errno":getattr(e,"errno",None),
            "filename":getattr(e,"filename",None),"code":str(e) if isinstance(e,ValueError) else None}
    rec["accounting"]=ns["RESULT"].get("disk_scan_accounting")
    REPORT["records"].append(rec)
    return rec
def cases(old,new,parent):
    # A real DirEntry is yielded, then its real file is removed before stat().
    root=parent/"old";root.mkdir();(root/".pending-demo").write_bytes(b"x")
    def vanish(path,e):
        if e.name==".pending-demo":Path(e.path).unlink()
    oldr=invoke("retained_R1_file_race_demonstration",old,False,root,
                lambda p:Scan(p,on_entry=vanish))
    check(not oldr["returned"] and oldr["refusal"]["type"]=="FileNotFoundError"
          and oldr["refusal"]["errno"]==errno.ENOENT,"OLD_REAL_RACE")
    REPORT["old_bug_demonstrations"]=1
    root=parent/"stable";root.mkdir();(root/"keep").write_bytes(b"abc")
    (root/"sub").mkdir();(root/"sub"/"more").write_bytes(b"12345")
    r=invoke("stable_complete_tree",new,True,root,os.scandir)
    check(r["returned"] and r["result"]["logical_bytes"]==8 and r["result"]["entries"]==3
          and r["result"]["attempts_this_call"]==1,"STABLE")
    r["pass"]=True

    root=parent/"one_file";root.mkdir();(root/"keep").write_bytes(b"abc")
    (root/".pending-demo").write_bytes(b"x")
    r=invoke("enumerated_file_disappears_once",new,True,root,lambda p:Scan(p,on_entry=vanish))
    check(r["returned"] and r["result"]["logical_bytes"]==3
          and r["result"]["attempts_this_call"]==2
          and r["accounting"]["recoverable_enoent"]==1
          and r["accounting"]["restarts"]==1,"FILE_RESCAN")
    r["pass"]=True

    root=parent/"one_dir";root.mkdir();(root/"keep").write_bytes(b"abc")
    child=root/"sub";child.mkdir()
    def remove_child(path):
        if path==root and child.exists():child.rmdir()
    r=invoke("enumerated_directory_disappears_once",new,True,root,
             lambda p:Scan(p,on_close=remove_child))
    check(r["returned"] and r["result"]["logical_bytes"]==3
          and r["result"]["attempts_this_call"]==2
          and r["accounting"]["races"][0]["stage"]=="enumerated_child_scandir","DIR_RESCAN")
    r["pass"]=True

    root=parent/"four_races";root.mkdir()
    def renew(path):
        if path==root:(root/".pending-demo").write_bytes(b"x")
    r=invoke("four_races_exhaust_without_total",new,True,root,
             lambda p:Scan(p,before=renew,on_entry=vanish))
    check(not r["returned"] and "result" not in r
          and r["refusal"]["code"]=="DISK_SCAN_RESTART_EXHAUSTED"
          and r["accounting"]["attempts"]==4
          and r["accounting"]["recoverable_enoent"]==4
          and r["accounting"]["restarts"]==3
          and r["accounting"]["complete_traversals"]==0,"EXHAUSTION")
    r["pass"]=True

    root=parent/"missing_root"
    r=invoke("missing_root_is_fatal",new,True,root,os.scandir)
    check(not r["returned"] and r["refusal"]["type"]=="FileNotFoundError"
          and r["accounting"]["attempts"]==1
          and r["accounting"]["recoverable_enoent"]==0,"ROOT_FATAL")
    r["pass"]=True

    root=parent/"permission";root.mkdir();(root/"sub").mkdir()
    def denied(path):
        if Path(path)==root/"sub":
            raise PermissionError(errno.EACCES,"fixed injected permission error",str(path))
        return os.scandir(path)
    r=invoke("EACCES_is_not_retried",new,True,root,denied)
    check(not r["returned"] and r["refusal"]["type"]=="PermissionError"
          and r["accounting"]["attempts"]==1
          and r["accounting"]["recoverable_enoent"]==0,"PERMISSION_FATAL")
    r["injection_scope"]="Only EACCES is injected; ordinary tree and traversal use real filesystem."
    r["pass"]=True

    root=parent/"cap";root.mkdir();(root/".pending-demo").write_bytes(b"x")
    def add_large(path):
        if path==root and not (root/"large").exists():(root/"large").write_bytes(b"x"*17)
    r=invoke("rescan_recounts_and_keeps_byte_cap",new,True,root,
             lambda p:Scan(p,on_entry=vanish,on_close=add_large),cap=8)
    check(not r["returned"] and r["refusal"]["code"]=="TASK_DISK_CAP"
          and r["accounting"]["attempts"]==2
          and r["accounting"]["recoverable_enoent"]==1,"CAP_AFTER_RESCAN")
    r["pass"]=True

    root=parent/"symlink";root.mkdir();outside=parent/"outside";outside.write_bytes(b"x")
    (root/"escape").symlink_to(outside)
    r=invoke("outside_symlink_remains_rejected",new,True,root,os.scandir)
    check(not r["returned"] and r["refusal"]["code"]=="DISK_SYMLINK_SCOPE"
          and r["accounting"]["attempts"]==1,"SYMLINK_FATAL")
    r["pass"]=True
    check(REPORT["helper_entries"]==9 and len(REPORT["records"])==9
          and sum(r.get("pass") is True for r in REPORT["records"])==8,"FINITE_CALLS")
def main():
    a=argparse.ArgumentParser()
    a.add_argument("--old-source",required=True);a.add_argument("--new-source",required=True)
    a.add_argument("--output",required=True)
    args=a.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(10,15))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0)<15:os.nice(15-os.nice(0))
    def timeout(*unused):raise TimeoutError("CONTROL_WALL")
    signal.signal(signal.SIGALRM,timeout);signal.alarm(20)
    begun=time.monotonic()
    try:
        old,new=source(args.old_source,OLD_PIN),source(args.new_source,NEW_PIN)
        with tempfile.TemporaryDirectory(prefix="pft-indexed152-r2-filesystem-") as td:
            cases(old,new,Path(td))
        REPORT["status"]="passed"
    except BaseException as e:
        REPORT["status"]="failed"
        REPORT["failures"].append({"type":type(e).__name__,"code":str(e)[:512]})
    finally:
        signal.alarm(0)
        r=resource.getrusage(resource.RUSAGE_SELF)
        REPORT["cost_before_final_encoding"]={"wall_seconds":time.monotonic()-begun,
            "user_seconds":r.ru_utime,"system_seconds":r.ru_stime,"peak_rss_kib":r.ru_maxrss}
    raw=(json.dumps(REPORT,sort_keys=True,separators=(",",":"))+"\n").encode()
    check(len(raw)<=262144,"RESULT_CAP")
    with Path(args.output).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.write(1,raw)
    return 0 if REPORT["status"]=="passed" else 1
if __name__=="__main__":raise SystemExit(main())
