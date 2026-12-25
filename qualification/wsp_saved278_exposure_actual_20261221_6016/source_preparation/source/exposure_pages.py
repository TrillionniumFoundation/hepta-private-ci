"""Create-only bounded exact pages and durable phase events; no mathematics."""
import hashlib,json,os

MIB=1048576

def need(ok,message):
    if not ok:raise ValueError(message)
def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

class Store:
    def __init__(self,root):
        self.root=root;self.records={};self.total=0;self.poisoned=False;self.events=None
        self.open_pages=[];self.event_count=0
    def open_file(self,name):
        need(not self.poisoned and name not in self.records and len(self.records)<60,
             "unique bounded output namespace")
        need("/" not in name and name not in (".",".."),"one output component")
        fd=os.open(self.root/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        rec={"name":name,"bytes":0,"sha256":None,"complete":False,"fsync_completed":False}
        self.records[name]=rec
        return {"fd":fd,"record":rec,"hash":hashlib.sha256()}
    def write_piece(self,item,raw):
        need(not self.poisoned and type(raw) is bytes and
             item["record"]["bytes"]+len(raw)<=MIB and self.total+len(raw)<=15*MIB,
             "per-file and complete scientific raw caps")
        try:
            used=0;item["record"]["fsync_completed"]=False
            while used<len(raw):
                n=os.write(item["fd"],raw[used:]);need(n>0,"partial-write progress")
                item["hash"].update(raw[used:used+n])
                item["record"]["bytes"]+=n;self.total+=n;used+=n
        except BaseException:self.poisoned=True;raise
    def close_file(self,item):
        if item["fd"] is None:return
        try:
            os.fsync(item["fd"]);item["record"]["fsync_completed"]=True
        except BaseException:self.poisoned=True;raise
        finally:
            try:os.close(item["fd"])
            finally:
                item["fd"]=None;item["record"]["sha256"]=item["hash"].hexdigest()
        try:
            raw=(self.root/item["record"]["name"]).read_bytes()
            need(len(raw)==item["record"]["bytes"] and
                 hashlib.sha256(raw).hexdigest()==item["record"]["sha256"],
                 "whole completed-file readback")
            item["record"]["complete"]=True
        except BaseException:self.poisoned=True;raise
    def json(self,name,obj):
        raw=encoded(obj);need(len(raw)<=MIB,"complete JSON cap")
        item=self.open_file(name)
        try:self.write_piece(item,raw);self.close_file(item)
        except BaseException:
            if item["fd"] is not None:
                try:os.close(item["fd"])
                finally:item["fd"]=None
            self.poisoned=True;raise
        return dict(item["record"])
    def event(self,obj):
        need(self.event_count<24,"finite phase events")
        raw=encoded(obj);need(len(raw)<=32768,"complete bounded event")
        if self.events is None:self.events=self.open_file("PHASE_EVENTS.jsonl")
        self.write_piece(self.events,raw)
        try:os.fsync(self.events["fd"]);self.events["record"]["fsync_completed"]=True
        except BaseException:self.poisoned=True;raise
        self.event_count+=1
    def pages(self,stem,order,row_cap):
        p=Pages(self,stem,order,row_cap);self.open_pages.append(p);return p
    def close_all(self):
        errors=[]
        for page in self.open_pages:
            try:page.close()
            except BaseException as exc:errors.append({"name":page.stem,"type":type(exc).__name__,"message":str(exc)[:1000]})
        if self.events is not None:
            try:self.close_file(self.events)
            except BaseException as exc:errors.append({"name":"PHASE_EVENTS.jsonl","type":type(exc).__name__,"message":str(exc)[:1000]})
        return errors

class Pages:
    def __init__(self,store,stem,order,row_cap):
        need(order in ("ascending","descending") and row_cap in (24576,393216),
             "declared page format only")
        self.store=store;self.stem=stem;self.order=order;self.row_cap=row_cap
        self.next=0;self.item=None;self.rows_in_page=0;self.pages_list=[]
    def close(self):
        if self.item is not None:
            self.store.close_file(self.item)
            self.item=None;self.rows_in_page=0
    def append(self,row):
        want=self.next if self.order=="ascending" else 277-self.next
        need(self.next<278 and row["state"]==want,"complete unique ordered state row")
        raw=encoded(row);need(len(raw)<=self.row_cap,"whole JSONL row cap including newline")
        if self.item is not None and (self.rows_in_page==32 or
                                     self.item["record"]["bytes"]+len(raw)>MIB):
            self.close()
        if self.item is None:
            name=self.stem+"_%02d.jsonl"%len(self.pages_list)
            self.item=self.store.open_file(name)
            self.item["record"].update(first_state=want,completed_rows=0,state_order=self.order)
            self.pages_list.append(self.item["record"])
        self.store.write_piece(self.item,raw)
        self.rows_in_page+=1;self.next+=1;self.item["record"]["completed_rows"]+=1
        if self.next==278:self.close()
    def finish(self):
        need(self.next==278 and not self.store.poisoned,"complete fixed278 stream")
        self.close()
        return self.status()
    def status(self):
        return {"stem":self.stem,"state_order":self.order,"completed_row_writes":self.next,
                "page_rows_max":32,"row_cap":self.row_cap,"pages":self.pages_list,
                "fsync_scope":"completed pages; phase records individually fsynced",
                "poisoned":self.store.poisoned}

