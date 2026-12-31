"""Bounded byte-only segmented ZIP. It imports no model or scientific producer."""
import hashlib, io, os, resource, signal, stat, time, zipfile, struct
from pathlib import Path, PurePosixPath
import nir_io as I
import cloud_contract as K

def name_ok(n):
    p=PurePosixPath(n)
    I.require(type(n) is str and n.isascii() and not p.is_absolute() and ".." not in p.parts
              and 1<=len(p.parts)<=5 and len(n.encode())<=160,"Finite ASCII logical member")
def write_all(fd,raw):
    v=memoryview(raw)
    while v:
        n=os.write(fd,v);I.require(n>0,"Complete output write");v=v[n:]
def create(path,raw,cap):
    path=Path(path);I.safe_parents(path);I.require(type(raw) is bytes and len(raw)<=cap,"Physical cap")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:write_all(fd,raw);os.fsync(fd)
    finally:os.close(fd)
    I.sync_dir(path.parent);body,p=I.read(path,cap,I.pin(raw));I.require(body==raw,"Physical full readback")
    return p

class Clock:
    def __init__(self,limits,kill=None):
        self.started=time.monotonic_ns();self.limits=limits;self.kill=kill
        self.absolute=self.started+limits["absolute_seconds"]*10**9;self.state=(False,self.absolute)
    def hard(self,*_):
        try:
            if self.kill is not None:self.kill()
        finally:os._exit(124)
    def close(self):
        ss={signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM,signal.SIGXFSZ}
        previous=signal.pthread_sigmask(signal.SIG_BLOCK,ss)
        try:
            self.state=(True,min(self.state[1],self.absolute,time.monotonic_ns()+self.limits["close_seconds"]*10**9))
            for s in ss:signal.signal(s,self.hard)
            rem=self.state[1]-time.monotonic_ns()
            if rem<=0:self.hard()
            signal.setitimer(signal.ITIMER_REAL,rem/10**9)
        finally:signal.pthread_sigmask(signal.SIG_SETMASK,previous)
    def alarm(self,*_):
        self.close()
        if self.kill is not None:self.kill()
        raise TimeoutError("Original work/CPU/size/termination bound")
    def setup(self):
        for s in (signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM,signal.SIGXFSZ):signal.signal(s,self.alarm)
        rem=self.started+self.limits["work_seconds"]*10**9-time.monotonic_ns()
        if rem<=0:self.alarm()
        signal.setitimer(signal.ITIMER_REAL,rem/10**9)
        resource.setrlimit(resource.RLIMIT_CPU,(self.limits["cpu_soft"],self.limits["cpu_hard"]))
        # The owner must not lower the inherited hard AS below its future producer.
        soft=self.limits["address_space_bytes"];hard=(16<<30) if self.kill is not None else soft
        resource.setrlimit(resource.RLIMIT_AS,(soft,hard))
        resource.setrlimit(resource.RLIMIT_FSIZE,(self.limits["file_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        cpus=os.sched_getaffinity(0);I.require(bool(cpus),"Affinity");os.sched_setaffinity(0,{min(cpus)})
        if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    def record(self):
        r=resource.getrusage(resource.RUSAGE_SELF)
        return dict(started_ns=self.started,observed_ns=time.monotonic_ns(),absolute_ns=self.absolute,
            close_state=list(self.state),limits=self.limits,user_seconds=r.ru_utime,system_seconds=r.ru_stime,maxrss_kib=r.ru_maxrss,
            actual_rlimits={n:list(resource.getrlimit(getattr(resource,"RLIMIT_"+n))) for n in ("CPU","AS","FSIZE","NOFILE","CORE")})

class SplitSink:
    def __init__(self,root,role):
        self.root=Path(root);self.role=role;self.cap=K.ROLE_CAPS[role]["archive"]
        self.fds=[];self.paths=[];self.pos=0;self.state=(0,0,0);self.closed=False
        for i in range(K.ROLE_CAPS[role]["parts"]):
            p=self.root/f"{role}.part{i:02d}";fd=os.open(p,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            os.fchmod(fd,0o600);self.fds.append(fd);self.paths.append(p)
        I.sync_dir(self.root)
    def tell(self):return self.pos
    def seekable(self):return True
    def seek(self,n,whence=0):
        p=n if whence==0 else (self.pos+n if whence==1 else self.state[0]+n)
        I.require(type(p) is int and 0<=p<=self.cap,"Logical seek");self.pos=p;return p
    def write(self,raw):
        n=len(raw);high,requested,calls=self.state
        I.require(self.pos+n<=self.cap and requested+n<=self.cap+(1<<20) and calls<8192,"Nonrefunded ZIP reservation")
        self.state=(max(high,self.pos+n),requested+n,calls+1);done=0
        while done<n:
            i,k=divmod(self.pos,K.PART_BYTES);m=min(n-done,K.PART_BYTES-k)
            os.lseek(self.fds[i],k,os.SEEK_SET);write_all(self.fds[i],memoryview(raw)[done:done+m])
            done+=m;self.pos+=m
        return n
    def read_range(self,start,n):
        I.require(0<=start<=start+n<=self.state[0],"Retained extent");out=[]
        while n:
            i,k=divmod(start,K.PART_BYTES);m=min(n,K.PART_BYTES-k);b=os.pread(self.fds[i],m,k)
            I.require(len(b)==m,"Full retained range");out.append(b);start+=m;n-=m
        return b"".join(out)
    def flush(self):
        for fd in self.fds:os.fsync(fd)
    def close(self):
        if self.closed:return
        self.flush()
        for fd in self.fds:os.close(fd)
        self.closed=True;I.sync_dir(self.root)

class Writer:
    def __init__(self,root,role,mf,plan_pin):
        self.root=Path(root);self.role=role;self.caps=K.ROLE_CAPS[role]
        self.mf=mf;self.plan_pin=plan_pin;self.files={};self.order=[];self.reserved=set();self.reservation=(0,0);self.journal_high=0
        self.sink=SplitSink(root,role);self.z=zipfile.ZipFile(self.sink,"w",compression=zipfile.ZIP_STORED,allowZip64=False)
        self.journal_path=self.root/f"{role}.journal.jsonl"
        self.jfd=os.open(self.journal_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);I.sync_dir(self.root)
    def put(self,name,raw):
        name_ok(name);I.require(type(raw) is bytes and name not in self.reserved,"Exclusive logical original")
        names,total=self.reservation
        I.require(len(raw)<=self.caps["one"] and names+1<=self.caps["names"] and total+len(raw)<=self.caps["raw"],"Logical nonrefunded cap")
        self.reservation=(names+1,total+len(raw));self.reserved.add(name)
        zi=zipfile.ZipInfo(name,(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_STORED;zi.create_system=3;zi.external_attr=(stat.S_IFREG|0o600)<<16
        self.z.writestr(zi,raw);self.sink.flush();info=self.z.getinfo(name);offset=info.header_offset+30+len(name.encode())
        I.require(self.sink.read_range(offset,len(raw))==raw,"Full durable body readback")
        p=I.pin(raw);row=dict(sequence=len(self.order),name=name,pin=p,header_offset=info.header_offset,data_offset=offset,end=offset+len(raw))
        line=I.jb(row).replace(b"\n",b"")+b"\n"
        I.require(self.journal_high+len(line)<=K.JOURNAL_BYTES,"Journal cap")
        self.journal_high+=len(line);write_all(self.jfd,line);os.fsync(self.jfd);I.sync_dir(self.root)
        self.files[name]=p;self.order.append(name);return p
    def json(self,name,obj):return self.put(name,I.jb(obj))
    def finish(self,passed):
        self.json("FILE_INDEX.json",dict(schema=K.PROFILE+".index",members=dict(self.files),order=list(self.order),
                    reservation=list(self.reservation),reservation_refunds=0))
        self.z.close();self.sink.close();os.fsync(self.jfd);os.close(self.jfd)
        hh=hashlib.sha256();parts=[];total=0
        for i,p in enumerate(self.sink.paths):
            raw,meta=I.read(p,K.PART_BYTES);expected=min(K.PART_BYTES,max(0,self.sink.state[0]-i*K.PART_BYTES))
            I.require(len(raw)==expected,"Canonical parts including empty tails")
            hh.update(raw);total+=len(raw);parts.append(dict(ordinal=i,name=p.name,offset=i*K.PART_BYTES,**meta))
        jr,jm=I.read(self.journal_path,K.JOURNAL_BYTES)
        m=dict(schema=K.PROFILE+".segmented-role",role=self.role,passed=passed,source_manifest_sha256=self.mf,root_plan=self.plan_pin,
            logical=dict(bytes=total,sha256=hh.hexdigest()),part_bytes=K.PART_BYTES,parts=parts,members=dict(self.files),order=list(self.order),
            journal=jm,reservation=list(self.reservation),write_budget=list(self.sink.state),reservation_refunds=0,
            result=self.files.get("RESULT.json"),failure=self.files.get("FAILURE.json"),single_disk_zip=True,third_full_archive_created=False)
        create(self.root/f"{self.role}.manifest.json",I.jb(m),256<<10);return m

class VirtualFile:
    def __init__(self,fds,total):self.fds=fds;self.total=total;self.pos=0
    def tell(self):return self.pos
    def seekable(self):return True
    def seek(self,n,whence=0):
        p=n if whence==0 else (self.pos+n if whence==1 else self.total+n)
        I.require(type(p) is int and 0<=p<=self.total,"Virtual seek");self.pos=p;return p
    def read(self,n=-1):
        n=self.total-self.pos if n<0 else min(n,self.total-self.pos);out=[]
        while n:
            i,k=divmod(self.pos,K.PART_BYTES);m=min(n,K.PART_BYTES-k);b=os.pread(self.fds[i],m,k)
            I.require(len(b)==m,"Full virtual range");out.append(b);self.pos+=m;n-=m
        return b"".join(out)

class Archive:
    def __init__(self,root,role,manifest_pin=None,require_passed=True,current_originals=False):
        self.root=Path(root);self.role=role;self.fds=[];self.tokens={};self.bodies={}
        raw,meta=I.read(self.root/f"{role}.manifest.json",256<<10,manifest_pin)
        self.manifest_raw=raw;self.manifest_meta=meta;self.m=m=I.parse(raw)
        fields={"schema","role","passed","source_manifest_sha256","root_plan","logical","part_bytes","parts","members","order","journal",
                "reservation","write_budget","reservation_refunds","result","failure","single_disk_zip","third_full_archive_created"}
        I.require(type(m) is dict and set(m)==fields and m["schema"]==K.PROFILE+".segmented-role" and m["role"]==role and type(m["passed"]) is bool,"Exact archive schema")
        if require_passed:I.require(m["passed"] is True and m["failure"] is None,"Successful role archive")
        I.require(type(m["logical"]) is dict and set(m["logical"])=={"bytes","sha256"} and type(m["logical"]["bytes"]) is int
                  and 0<m["logical"]["bytes"]<=K.ROLE_CAPS[role]["archive"],"Logical cap")
        I.require(type(m["part_bytes"]) is int and m["part_bytes"]==K.PART_BYTES and type(m["parts"]) is list
                  and len(m["parts"])==K.ROLE_CAPS[role]["parts"] and m["single_disk_zip"] is True and m["third_full_archive_created"] is False
                  and type(m["reservation_refunds"]) is int and m["reservation_refunds"]==0,"Format/parts/refund")
        h=hashlib.sha256();total=0
        for i,row in enumerate(m["parts"]):
            p=self.root/f"{role}.part{i:02d}"
            I.require(set(row)=={"ordinal","name","offset","path","bytes","sha256","token"}
                      and I.exact((row["ordinal"],row["name"],row["offset"]),(i,p.name,i*K.PART_BYTES)),"Exact segment map")
            b,token=I.read(p,K.PART_BYTES,{k:row[k] for k in ("bytes","sha256")})
            I.require(len(b)==min(K.PART_BYTES,max(0,m["logical"]["bytes"]-i*K.PART_BYTES)),"Canonical length")
            I.require(type(row["token"]) is list and len(row["token"])==8 and all(type(v) is int for v in row["token"]),"Original POSIX token")
            if current_originals:I.require(row["path"]==str(p) and I.exact(row["token"],token["token"]),"Same live original segment token")
            h.update(b);total+=len(b);self.tokens[p]=token["token"];self.fds.append(os.open(p,os.O_RDONLY|os.O_NOFOLLOW))
        I.require(total==m["logical"]["bytes"] and h.hexdigest()==m["logical"]["sha256"],"Full logical SHA")
        vf=VirtualFile(self.fds,total);vf.seek(total-22);tail=vf.read(22)
        I.require(tail[:4]==b"PK\x05\x06" and tail[4:8]==bytes(4) and tail[20:]==bytes(2),"Single disk/zero comment/EOCD")
        a,b,size,offset=struct.unpack("<HHII",tail[8:20])
        I.require(a==b==len(m["order"]) and offset+size==total-22,"Exact central directory and EOF")
        I.require(type(m["members"]) is dict and type(m["order"]) is list and len(m["order"])==len(set(m["order"]))
                  and set(m["order"])==set(m["members"]) and len(m["order"])<=K.ROLE_CAPS[role]["names"],"Whole namespace")
        expanded=0;locations={}
        with zipfile.ZipFile(vf) as z:
            I.require(z.namelist()==m["order"],"Full member order")
            for n in m["order"]:
                name_ok(n);info=z.getinfo(n);expanded+=info.file_size
                I.require(info.compress_type==zipfile.ZIP_STORED and not info.extra and info.flag_bits==0 and not info.is_dir()
                          and info.file_size<=K.ROLE_CAPS[role]["one"] and expanded<=K.ROLE_CAPS[role]["raw"]
                          and stat.S_IFMT(info.external_attr>>16)==stat.S_IFREG,"Stored member bounds")
                b=z.read(n);I.require(I.exact(I.pin(b),m["members"][n]),"Full member SHA/CRC/EOF");self.bodies[n]=b
                locations[n]=(info.header_offset,info.header_offset+30+len(n.encode()))
        jr,jp=I.read(self.root/f"{role}.journal.jsonl",K.JOURNAL_BYTES,{k:m["journal"][k] for k in ("bytes","sha256")})
        if current_originals:I.require(I.exact(jp,m["journal"]),"Same live journal generation")
        rows=jr.splitlines();I.require(jr.endswith(b"\n") and len(rows)==len(m["order"]),"Whole journal")
        for i,(n,line) in enumerate(zip(m["order"],rows)):
            h,d=locations[n];expected=dict(sequence=i,name=n,pin=m["members"][n],header_offset=h,data_offset=d,end=d+len(self.bodies[n]))
            I.require(I.exact(I.parse(line),expected),"Every journal entry joins complete body")
        index=I.parse(self.bodies["FILE_INDEX.json"])
        I.require(index["schema"]==K.PROFILE+".index" and I.exact(index["members"],{k:v for k,v in m["members"].items() if k!="FILE_INDEX.json"})
                  and I.exact(index["order"],m["order"][:-1]) and m["order"][-1]=="FILE_INDEX.json","Whole index")
        I.require(I.exact(m["reservation"],[len(m["members"]),expanded])
                  and I.exact(index["reservation"],[len(m["members"])-1,expanded-len(self.bodies["FILE_INDEX.json"])])
                  and type(index["reservation_refunds"]) is int and index["reservation_refunds"]==0,"Nonrefunded totals")
        budget=m["write_budget"]
        I.require(type(budget) is list and len(budget)==3 and all(type(x) is int and x>=0 for x in budget)
                  and budget[0]==total and total<=budget[1]<=K.ROLE_CAPS[role]["archive"]+(1<<20) and 0<budget[2]<=8192,"High water/write reservation")
        if "RESULT.json" in self.bodies:I.require(I.exact(m["result"],I.pin(self.bodies["RESULT.json"])),"Result manifest")
        self.tokens[self.root/f"{role}.manifest.json"]=meta["token"];self.tokens[self.root/f"{role}.journal.jsonl"]=jp["token"]
    def stable(self):
        for p,t in self.tokens.items():I.require(I.token(p.lstat())==t,"Retained generation stability")
    def close(self):
        self.stable()
        for fd in self.fds:os.close(fd)
        self.fds=[]

