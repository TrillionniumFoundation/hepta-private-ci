"""Create-only exact residual pages; source only until the frozen run."""
import hashlib
import json
import os

def need(ok,message):
    if not ok: raise ValueError(message)

class RowPages:
    def __init__(self,root,law):
        need(law in ("learned","independent"),"fixed law")
        self.root,self.law=root,law
        self.next=0;self.fd=None;self.record=None;self.records=[];self.h=None
        self.total=0;self.poisoned=False
    def close_page(self):
        if self.fd is None:return
        try:
            os.fsync(self.fd);self.record["fsync_completed"]=True
        except BaseException:
            self.poisoned=True;raise
        finally:
            try:os.close(self.fd)
            finally:
                self.record["sha256"]=self.h.hexdigest()
                self.record["closed"]=True
                self.fd=None
    def append(self,row):
        need(not self.poisoned and row["state"]==self.next and self.next<278,
             "contiguous unique row")
        raw=(json.dumps(row,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(raw)<=16384,"complete JSON row cap including newline")
        if self.fd is None:
            name="ADV_"+self.law.upper()+"_ROWS_%02d.jsonl"%(self.next//32)
            try:self.fd=os.open(self.root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            except BaseException:self.poisoned=True;raise
            self.h=hashlib.sha256()
            self.record={"name":name,"first_state":self.next,"completed_rows":0,"bytes":0,
                         "sha256":None,"closed":False,"fsync_completed":False}
            self.records.append(self.record)
        need(self.record["bytes"]+len(raw)<=1048576 and self.total+len(raw)<=8388608,
             "per-file and per-law cap")
        try:
            used=0
            while used<len(raw):
                n=os.write(self.fd,raw[used:]);need(n>0,"positive partial write")
                self.h.update(raw[used:used+n]);used+=n
                self.record["bytes"]+=n;self.total+=n
            self.record["completed_rows"]+=1;self.next+=1
            if self.next%32==0 or self.next==278:self.close_page()
        except BaseException:self.poisoned=True;raise
    def finish(self):
        need(self.next==278 and not self.poisoned,"complete278 residual rows")
        self.close_page()
        return {"law":self.law,"rows":self.next,"pages":self.records,"bytes":self.total,
                "page_rows_max":32,"row_cap":16384,
                "fsync_scope":"completed pages, not per-row power-loss durability"}
    def abort_close(self):
        error=None
        try:self.close_page()
        except BaseException as e:error={"type":type(e).__name__,"message":str(e)[:2000]}
        return {"law":self.law,"completed_row_writes":self.next,"bytes":self.total,
                "poisoned":self.poisoned,"pages":self.records,"close_error":error}
