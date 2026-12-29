"""Isolated private trial. No parameter or corpus exports."""
from pathlib import Path
from types import SimpleNamespace
import base64,contextlib,hashlib,io,json,os,runpy,sys,tempfile,time,zlib
HERE=Path(__file__).resolve()
def need(x):
    if not x:raise ValueError()
def sha(b):return hashlib.sha256(b).hexdigest()
def compact(s):return json.dumps(s,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
EXTRA={'PLAN501.md':'fac736d9b8d54b7c457f7056c05e303301ecf5ba60e40c843e320481d94ecd47',
    'vector501.py':'9123c604d60e467360a1e9ac7441fe5360ec9cd149e3122c7a5812e57cb0b82c',
    'run497.py':'76533f33d79ab0e71e8eb2b444ffe75220d4a8f1e32f3ed5bebd67f83a90d0a0'}
CHILD=r"""
from pathlib import Path
import hashlib,os,sqlite3,struct,sys,zlib
import numpy as np

def need(v):
    if not v:raise ValueError("transfer invariant")
def h(x):return hashlib.sha256(x).digest()
base=Path("parent").read_bytes()
parent,preview,target,cut,end=struct.unpack(">32s32s32sII",Path("pins").read_bytes())
need(h(base)==parent and 0<cut<end)
a=np.frombuffer(base,dtype="<u4")
def restore(wire,level):
    magic,n,source,full=struct.unpack_from(">4sI32s32s",wire)
    need(magic==b'FP01' and n==len(a) and source==parent and full==target)
    val=np.zeros_like(a)
    bit,pos=32,72
    for expected in (9,4,4,4,4,7):
        if pos==len(wire):break
        width,size,check=struct.unpack_from(">BI32s",wire,pos)
        pos+=37
        stop=pos+size
        need(width==expected and stop<=len(wire))
        for _ in range(width):
            tag,length=struct.unpack_from(">BH",wire,pos)
            pos+=3
            raw=wire[pos:pos+length]
            pos+=length
            need(tag in (0,1,2) and len(raw)==length)
            block=zlib.decompress(raw) if tag else raw
            need(len(block)*8==n)
            lane=np.unpackbits(np.frombuffer(block,dtype=np.uint8),bitorder="little").astype("<u4")
            bit-=1
            if tag==2:lane^=(a>>bit)&1
            val|=lane<<bit
        need(pos==stop and h(val.astype("<u4").tobytes())==check)
    out=val.astype("<u4").tobytes()
    need(bit==23-level and h(out)==(preview if level==8 else target))
    return out

db=sqlite3.connect("receiver.db")
need(db.execute("pragma journal_mode=WAL").fetchone()[0]=="wal")
db.execute("pragma synchronous=FULL")
db.executescript("CREATE TABLE IF NOT EXISTS segment(pos INTEGER PRIMARY KEY, body BLOB, checksum BLOB);"
                 "CREATE TABLE IF NOT EXISTS ready(bits INTEGER PRIMARY KEY, state BLOB);")
wire=bytearray()
for off,b,check in db.execute("SELECT pos,body,checksum FROM segment ORDER BY pos"):
    need(off==len(wire) and h(b)==check)
    wire.extend(b)
def audit():
    keys=set()
    for bits,b in db.execute("SELECT bits,state FROM ready"):
        limit=cut if bits==8 else end
        need(bits in (8,23) and len(wire)>=limit and restore(wire[:limit],bits)==b)
        keys.add(bits)
    need(keys==({8} if len(wire)>=cut else set())|({23} if len(wire)==end else set()))
    return sum(1 if k==8 else 2 for k in keys)
output=sys.stdout.buffer
output.write(struct.pack(">4s32sII",b"ACK1",target,len(wire),audit()))
output.flush()
stream=sys.stdin.buffer
while True:
    header=stream.read(40)
    if not header:break
    need(len(header)==40)
    off,count,check=struct.unpack(">II32s",header)
    need(off==len(wire) and 0<count<=4096 and off+count<=(cut if off<cut else end))
    b=stream.read(count)
    if len(b)!=count:
        # Controlled local child termination with an unfinished frame.
        os._exit(75)
    need(h(b)==check)
    wire.extend(b)
    with db:
        db.execute("INSERT INTO segment VALUES(?,?,?)",(off,b,check))
        if len(wire) in (cut,end):
            bits=8 if len(wire)==cut else 23
            db.execute("INSERT INTO ready VALUES(?,?)",(bits,restore(wire,bits)))
need(audit() in (1,3))
db.close()
"""


import subprocess,struct,sqlite3
NATIVE=Path("/store545c")


class Native:
    def __init__(self,folder,base,preview,full):
        self.root=folder
        self.log=[]
        self.files={}
        self.readbacks=[]
        rows=json.loads(zlib.decompress(base64.b64decode(HERE.with_name("layers535.b64").read_bytes())))["cases"]
        self.case,=[r for r in rows if r["base"]==sha(base)]
        need(self.case["target"]==full and self.case["stages"][2]["digest"]==preview)
        self.versions=[0]+[a["wire"] for a in self.case["stages"]]
        self.context=" ".join([sha(base),sha(base),sha(bytes(range(256))),
            sha(b"fp01-9-4-4-4-4-7-little-f32"+bytes.fromhex(full)),
            sha(b"offline-cpu-research-v1"+NATIVE.read_bytes())])
        self.owners={}
        self.release=[]
        self.config=b"fp01/v1 little-f32 9 4 4 4 4 7 16384\n"+(folder/"pins").read_bytes()
        (folder/"env.conf").write_bytes(self.config)
        self.context+=" "+sha(b"env.conf/v1")+" "+sha(b"fp01/base-prefix-f32/v1")
        self.add([0],[base])

    def invoke(self,mode,keys,folder):
        level=keys[-1]
        def pins(k):
            return (self.root/f"v{k}.owner").read_bytes()
        for k,(o,d,b) in self.owners.items():
            need(pins(k)==o and sha((self.root/f"v{k}.tcv2").read_bytes())==d)
        rows=[self.context]
        if mode=="add":
            for k in range(level+1):
                f=self.files[k]
                ref="-" if k in keys else f["id"]
                rows.append(f"{k} {f['size']} {f['sha']} {ref}")
        index=self.root/"requested.txt"
        index.write_bytes(("\n".join(rows)+"\n").encode())
        t=time.perf_counter_ns()
        captured=subprocess.run([str(NATIVE),mode,str(self.root/"cells.db"),str(index),str(folder),str(level)],
            check=True,capture_output=True,timeout=50)
        elapsed=time.perf_counter_ns()-t
        values=captured.stdout.decode().splitlines()
        need(len(values)==level+2)
        for k,line in zip(range(level+1),values[:-1],strict=True):
            order,mid,size,chunks,body=line.split()
            f=self.files[k]
            need(len(mid)==64 and mid!="-" and int(order)==k and f["size"]==int(size))
            need(int(chunks)==(int(size)+16383)//16384)
            if f["id"]=="-":
                need(mode=="add")
                f.update(id=mid,chunks=int(chunks),encoded=int(body))
            else:
                need(mid==f["id"] and f["chunks"]==int(chunks) and f["encoded"]==int(body))
            if k in keys:need(sha((folder/f"piece{k}").read_bytes())==f["sha"])
        count,m,c,b,scans,read,parts,v1,v2=map(int,values[-1].split()[1:])
        need(count==level+1 and m==len(self.files)+1)
        need(c==1+sum(f["chunks"] for f in self.files.values()))
        fs=[self.files[k] for k in range(level+1)]
        need(scans==1 and read==len(self.config)+sum(f['size'] for f in fs))
        need(parts==1+sum(f['chunks'] for f in fs))
        wire=(self.root/f"v{level}.tcv2").read_bytes()
        o=pins(level)
        need(len(wire)==v2 and v2>v1>0 and len(o)==224 and o[:64]!=o[64:128])
        tup=(o,sha(wire),v1)
        if level not in self.owners:
            need(mode=="add")
            self.owners[level]=tup
        else:need(tup==self.owners[level])
        self.release.append([level,scans,read,parts,v1,v2])
        self.log.append([mode,keys,m,c,b,elapsed])
        return m,c,b

    def add(self,keys,objects):
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            path=Path(folder)
            for k,b in zip(keys,objects,strict=True):
                need(k not in self.files)
                (path/f"piece{k}").write_bytes(b)
                self.files[k]=dict(size=len(b),sha=sha(b),id="-")
            before=self.invoke("add",keys,path)
            need(self.invoke("add",keys,path)==before)

    def take(self,first,last):
        # Only committed sender frames from the actual receive-side database.
        db=sqlite3.connect(self.root/"receiver.db")
        try:
            parts=[]
            pos=0
            for off,b,d in db.execute("SELECT pos,body,checksum FROM segment ORDER BY pos"):
                need(pos==off and bytes.fromhex(sha(b))==d)
                parts.append(b)
                pos+=len(b)
            data=b"".join(parts)
        finally:
            db.close()
        need(len(data)==self.versions[last])
        if last==6:
            need(sha(data)==self.case["wire_digest"])
        keys=list(range(first,last+1))
        self.add(keys,[data[self.versions[i-1]:self.versions[i]] for i in keys])

    def materialize(self,level,score):
        # Give the decoder only files exported by the freshly reopened Rust store.
        with tempfile.TemporaryDirectory(dir=self.root) as d:
            folder=Path(d)
            keys=list(range(level+1))
            self.invoke("read",keys,folder)
            base=(folder/"piece0").read_bytes()
            state=self.case["base"]
            if level:
                data=b"".join((folder/f"piece{i}").read_bytes() for i in keys[1:])
                need(len(data)==self.versions[level])
                if level==6:need(sha(data)==self.case["wire_digest"])
                helper=CHILD.split("db=sqlite3.connect(")[0]
                helper=helper.replace('Path("parent")','Path("piece0")')
                (folder/"pins").write_bytes((self.root/"pins").read_bytes())
                code=helper+"\nPath('out').write_bytes(restore(sys.stdin.buffer.read(),"+str(8 if level==3 else 23)+"))"
                subprocess.run([sys.executable,"-IB","-c",code],input=data,check=True,
                               capture_output=True,cwd=folder,timeout=45)
                base=(folder/"out").read_bytes()
                state=self.case["stages"][level-1]["digest"]
            need(sha(base)==state)
            loss=score(base)
            need(loss==(self.case["before"] if level==0 else self.case["stages"][level-1]["loss"]))
            self.readbacks.append([level,state,loss])

    def result(self):
        return dict(log=self.log,manifests=list(self.files.values()),readbacks=self.readbacks,
                    retained=True,local_index=False,release=self.release,environment_bytes=len(self.config),
                    owners=[[k,o.hex(),d,b] for k,(o,d,b) in self.owners.items()],
                    upstream_receipt=True,production_authority=False)

def transmit(base,packet,cut,preview,target,score):
    import sys,sqlite3,tempfile,subprocess,hashlib,struct,time
    from pathlib import Path
    def h(x):return hashlib.sha256(x).digest()
    def ok(x):
        if not x:raise ValueError('transport')
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        root.joinpath('parent').write_bytes(base)
        n=len(packet)
        root.joinpath('pins').write_bytes(struct.pack('>32s32s32sII',h(base),bytes.fromhex(preview),
                                                     h(target),cut,n))
        cache=Native(root,base,preview,h(target).hex())
        frames=[]
        for begin,stop in ((0,cut),(cut,n)):
            for offset in range(begin,stop,4096):
                b=packet[offset:min(stop,offset+4096)]
                frames.append((offset,struct.pack('>II32s',offset,len(b),h(b))+b))
        def read(bits):
            con=sqlite3.connect(root.joinpath('receiver.db'))
            try:
                val=con.execute('SELECT state FROM ready WHERE bits=?',(bits,)).fetchone()
                return val[0] if val else None
            finally:
                con.close()
        receipts=[]
        for start,limit,flags,interrupted in ((0,4096,0,True),(4096,cut,0,True),
                                              (cut,n,1,False),(n,n,3,False)):
            t=time.perf_counter_ns()
            p=subprocess.Popen([sys.executable,'-IB','-c',CHILD],cwd=d,stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            ack=p.stdout.read(44)
            if len(ack)!=44:
                p.communicate(timeout=15)
                raise ValueError('receiver initialization')
            magic,pin,have,stored=struct.unpack('>4s32sII',ack)
            ok(magic==b'ACK1' and pin==h(target) and have==start and flags==stored)
            data=b''.join(frame for pos,frame in frames if have<=pos<limit)
            if interrupted:
                torn=next(frame for pos,frame in frames if pos==limit)
                ok(len(torn)>177)
                data+=torn[:177]
            out,err=p.communicate(input=data,timeout=45)
            ok(not out and p.returncode==(75 if interrupted else 0))
            receipts.append([start,limit,flags,len(ack),len(data),p.returncode,time.perf_counter_ns()-t])
            if limit==4096:
                ok(read(8) is None and read(23) is None)
            if limit==cut:
                provisional=read(8)
                ok(h(provisional).hex()==preview and read(23) is None)
                approx=score(provisional)
                cache.take(1,3)
                cache.materialize(3,score)
            if start==cut:
                ok(read(8)==provisional and read(23)==target)
                exact=score(read(23))
                cache.take(4,6)
                cache.materialize(6,score)
            if start==n:
                ok(read(8)==provisional and read(23)==target)
                after=score(read(8))
                cache.materialize(3,score)
                cache.materialize(0,score)
        ok(approx==after)
        total=sum(r[3]+r[4] for r in receipts)
        ok(total==n+40*len(frames)+2*177+4*44)
        return dict(native=cache.result(),parts=len(frames),wire=n,cut=cut,transfer=total,
                    preview_loss=approx,complete_loss=exact,reopen_loss=after,records=receipts,
                    stream=h(packet).hex(),pins_bytes=104,progress_bytes=176)


def ladder(base,target,evaluate,np):
    import hashlib,zlib,struct
    def ok(x):
        if not x:raise ValueError('prefix')
    def digest(b):return hashlib.sha256(b).digest()
    a=np.frombuffer(base,dtype='<u4')
    b=np.frombuffer(target,dtype='<u4')
    ok(len(a)==len(b) and len(a)%8==0 and len(a)>0)
    widths=(9,4,4,4,4,7)
    head=struct.pack('>4sI32s32s',b'FP01',len(a),digest(base),digest(target))
    sent=head
    receiver=np.zeros_like(a)
    reports=[]
    shift=32
    for width in widths:
        prev=shift
        shift-=width
        bytemap=[]
        for i in range(prev-1,shift-1,-1):
            raw=np.packbits((b>>i)&1,bitorder='little').tobytes()
            xor=np.packbits(((a^b)>>i)&1,bitorder='little').tobytes()
            pool=[raw,zlib.compress(raw,6),zlib.compress(xor,6)]
            tag=min(range(3),key=lambda j:len(pool[j]))
            bytemap.append(struct.pack('>BH',tag,len(pool[tag]))+pool[tag])
        expected=(b>>shift<<shift).astype('<u4').tobytes()
        payload=b''.join(bytemap)
        segment=struct.pack('>BI32s',width,len(payload),digest(expected))+payload
        sent+=segment
        # Rebuild this prefix from the receiver's cache and network bytes only.
        magic,n,parent,final=struct.unpack('>4sI32s32s',sent[:72])
        ok(magic==b'FP01' and parent==digest(base) and n==len(a))
        receiver.fill(0)
        pos=72
        bit=32
        while pos<len(sent):
            w,size,h=struct.unpack_from('>BI32s',sent,pos)
            pos+=37
            end=pos+size
            for _ in range(w):
                tag,nbytes=struct.unpack_from('>BH',sent,pos)
                pos+=3
                data=sent[pos:pos+nbytes]
                pos+=nbytes
                bit-=1
                x=zlib.decompress(data) if tag else data
                ok(len(x)*8==n and tag in (0,1,2))
                flags=np.unpackbits(np.frombuffer(x,dtype=np.uint8),bitorder='little').astype('<u4')
                if tag==2:flags^=(a>>bit)&1
                receiver|=flags<<bit
            ok(pos==end and digest(receiver.astype('<u4').tobytes())==h)
        raw=receiver.astype('<u4').tobytes()
        ok(bit==shift and raw==expected and (shift or digest(raw)==final))
        reports.append(dict(mantissa=23-shift,wire=len(sent),digest=digest(raw).hex(),loss=evaluate(raw)))
    transfer=transmit(base,sent,reports[2]['wire'],reports[2]['digest'],target,evaluate)
    ok(transfer['preview_loss']==reports[2]['loss'] and transfer['complete_loss']==reports[-1]['loss'])
    return dict(transfer=transfer,base=digest(base).hex(),target=digest(target).hex(),before=evaluate(base),
                exact=evaluate(target),stages=reports,wire_digest=digest(sent).hex(),raw=len(base))


def load_weights(model,raw,torch,np):
    p=0
    state={}
    for key,v in model.state_dict().items():
        if v.dtype!=torch.float32:raise ValueError('type')
        a=np.frombuffer(raw,dtype='<f4',count=v.numel(),offset=p).copy().reshape(tuple(v.shape))
        if not np.isfinite(a).all():raise ValueError('finite')
        state[key]=torch.from_numpy(a)
        p+=4*v.numel()
    if p!=len(raw):raise ValueError('length')
    model.load_state_dict(state,strict=True)
    model.eval()
    if b''.join(v.detach().numpy().astype('<f4').tobytes() for v in model.state_dict().values())!=raw:
        raise ValueError('reload')

def operate(s,root,tmp,pg11):
    need(all(sha(HERE.with_name(k).read_bytes())==val for k,val in EXTRA.items()))
    methods=runpy.run_path(str(HERE.with_name('run497.py')))
    v=runpy.run_path(str(HERE.with_name('vector501.py')))['vector']
    hot=runpy.run_path(str(methods['base']))
    PINS=hot['PINS']
    deps={n:HERE.with_name(n).read_bytes() for n in PINS}
    need(all(sha(data)==PINS[k] for k,data in deps.items()))
    base=runpy.run_path(str(HERE.with_name('run442.py')))
    fit=runpy.run_path(str(HERE.with_name('same471.py')))
    pre={}
    base['main'](pre,[str(root),str(pg11)],True)
    s['pre']={k:pre[k] for k in ('pins','source_count','book','chapters','numpy','torch','threads','deterministic')}
    need(s['pre']['pins']=='67e787934726adf739c514074730deefaaa73a44ddb5061878f874acce39bcd3')
    import numpy as np,torch
    repo=tmp/'src'
    for name,blob in base['sources'](root).items():
        file=repo/name
        file.parent.mkdir(parents=True,exist_ok=True)
        with file.open('xb') as dst:
            dst.write(blob)
    src=repo/base['NATURAL']
    sys.path.insert(0,str(src))
    import train_text as tt,text_models as tm,memory_profiles as profiles,corpus
    sys.path.pop(0)
    for k in ('corpus','decode','memory_profiles','train_text','text_models'):
        f=Path(sys.modules[k].__file__)
        need(f==src/(k+'.py') and sha(f.read_bytes())==base['PINS'][f.name][1])
    chapters,meta=corpus.load_book(pg11,base['BOOK'])
    need(sha(b''.join(bytes.fromhex(x['sha256']) for x in meta['chapters']))==pre['chapters'])
    for x in chapters.values():
        x.setflags(write=False)
    classes=tm.hcsn_types(repo)

    allb={};short={}
    s.update(seeds=[],cases=[])
    seeds=[2963,2965,2967]
    for seed in seeds:
        s['phase']=str(seed)
        snapshots=[];observed=[];details=[]
        def capture(model,d,ids,*args):
            rec=tt.evaluate(model,d,ids,*args)
            if list(ids)==[9,10]:
                _,b=hot['snapshot'](model,torch,fit['identity'])
                snapshots.append(b)
                details.append((d,args))
                observed.append(rec['nll_nats_per_byte'])
            return rec
        seen=[0]
        def measured(m,*args):
            seen[0]+=1
            if seen[0]==400:short[seed]=hot['snapshot'](m,torch,fit['identity'])[1]
            return tt.token_losses(m,*args)
        proxy=SimpleNamespace(evaluate=capture,tensor_batch=tt.tensor_batch,token_losses=measured)
        model,row=fit['fit'](base,proxy,tm,profiles,classes,corpus,chapters,torch,np,'default',seed,'C')
        need(len(snapshots)==5 and observed==[a[1] for a in row['validation']])
        need(row['initial']==sha(snapshots[0]) and row['final']==sha(snapshots[-1]) and row['selected']==100)
        wall=row.pop('wall_ns')
        cpu=row.pop('cpu_ns')
        s['seeds'].append(dict(seed=seed,wall=wall,cpu=cpu,states=list(map(sha,snapshots)),row=sha(compact(row)),fields=len(row)))
        need(seen==[400] and seed in short)
        def measure(raw):
            load_weights(model,raw,torch,np)
            d,args=details[-1]
            return [tt.evaluate(model,d,ids,*args)['nll_nats_per_byte'] for ids in ([9,10],[11,12])]
        rec=ladder(snapshots[3],snapshots[4],measure,np)
        need(rec['exact']==rec['stages'][-1]['loss'] and rec['exact'][0]==observed[-1])
        s['cases'].append(rec)
        del model
def main():
    s=dict(schema='P546-v1',native_sha=sha(NATIVE.read_bytes()),program=sha(HERE.read_bytes()),zlib=zlib.ZLIB_RUNTIME_VERSION,phase='source',dependencies=EXTRA)
    try:
        need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==4)
        os.umask(0o077)
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            with tempfile.TemporaryDirectory(dir='/tmp',prefix='sparse539-') as d:
                root,pg11,_=map(lambda p:Path(p).resolve(),sys.argv[1:])
                tmp=Path(d)
                need((tmp.stat().st_mode&0o777)==0o700 and root not in tmp.parents)
                operate(s,root,tmp,pg11)
            need(not tmp.exists())
        s.update(complete=True,removed=True,phase='complete')
        raw=base64.b64encode(zlib.compress(compact(s),9))
        need(len(raw)<15996)
        print(raw.decode())
        return 0
    except Exception as e:
        x=e.__traceback__;lines=[]
        while x:
            if Path(x.tb_frame.f_code.co_filename)==HERE:lines.append(x.tb_lineno)
            x=x.tb_next
        print(base64.b64encode(zlib.compress(compact(dict(complete=False,phase=s['phase'],kind=type(e).__name__,lines=lines)))).decode())
        return 1
if __name__=='__main__':sys.exit(main())
