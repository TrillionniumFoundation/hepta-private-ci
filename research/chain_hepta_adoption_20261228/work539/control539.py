"""Standalone public-domain byte prediction reference. Never write text or model weights."""
import base64, hashlib, io, json, math, platform, re, time, urllib.request, zlib
from pathlib import Path

SOURCE = 'https://www.gutenberg.org/cache/epub/11/pg11.txt'
PIN = '01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e'
SIZES = [12001,11546,9876,14643,12885,14754,13865,14499,13728,12423,11170,12470]
import struct
SCHEDULE=[(seed,32,'C')for seed in (2963,2965,2967)]
def sha(x):return hashlib.sha256(x).hexdigest()
def require(value,name):
    if not value:raise ValueError(name)
def book(record):
    record['phase']='source'
    if Path('pg11.txt').is_file():
        b=Path('pg11.txt').read_bytes()
        record['retrieval']='provided'
    else:
        with urllib.request.urlopen(SOURCE,timeout=28) as f:
            b=f.read(1000001)
        record['retrieval']='official'
    record['source_bytes'],record['source']=len(b),sha(b)
    require(sha(b)==PIN and len(b)==174311,'edition')
    indices=[m.start() for m in re.finditer(rb"^CHAPTER [IVXLCDM]+\.[ \t]*\r?$",b,re.M)]
    indices.append(re.search(rb"^\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK",b,re.M).start())
    chunks=[b[l:r] for l,r in zip(indices,indices[1:])]
    require(list(map(len,chunks))==SIZES,'chapters')
    record['chapters']=[sha(x) for x in chunks]
    return chunks

def trial(data,seed,width,mode):
    import numpy as np, torch
    from torch import nn
    torch.manual_seed(seed)
    model=nn.ModuleList([nn.Embedding(256,width),nn.GRU(width,width,2,batch_first=True),nn.Linear(width,256)])
    opt=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.001)
    def identity():
        return sha(b''.join(w.detach().numpy().astype('<f4').tobytes() for w in model.parameters()))
    def loss(x,y):
        logits=model[2](model[1](model[0](x))[0])
        return nn.functional.cross_entropy(logits.flatten(0,1),y.flatten(),reduction='none').view(y.shape)
    @torch.no_grad()
    def score(ch):
        model.eval()
        full,short=[],[]
        for i in ch:
            a=data[i]
            for k in range(0,len(a)-1,256):
                w=a[k:k+257]
                (full if len(w)==257 else short).append(w)
        batches=[np.stack(full[q:q+8])for q in range(0,len(full),8)]+[v.reshape(1,-1)for v in short]
        count=0
        cost=0.
        for b in batches:
            x=torch.from_numpy(b[:,:-1].astype(np.int64))
            y=torch.from_numpy(b[:,1:].astype(np.int64))
            z=loss(x,y)
            cost+=float(z.sum())
            count+=z.numel()
        require(count==sum(len(data[i])-1 for i in ch) and math.isfinite(cost),'scoring')
        return cost/count
    rng=np.random.default_rng(seed+100000)
    end=np.cumsum([len(c)-256 for c in data[:8]])
    require(int(end[-1])==102021,'positions')
    starts=hashlib.sha256()
    locations=hashlib.sha256(b'PG11-position-v1\0'+bytes.fromhex(PIN))
    canonical=hashlib.sha256()
    raw=hashlib.sha256()
    row=dict(seed=seed,mode=mode,name='gru'+str(width),parameters=sum(p.numel() for p in model.parameters()),
        initial=identity(),starts_prefixes=[],validation=[],train_log=[])
    calls=0
    count=0
    best=None
    wall=time.perf_counter_ns()
    cpu=time.process_time_ns()
    for step in range(101):
        if step:
            model.train()
            batch=[]
            for lane,p in enumerate(rng.integers(int(end[-1]),size=8).tolist()):
                starts.update(struct.pack('>I',p))
                j=int(np.searchsorted(end,p,side='right'))
                off=p-(int(end[j-1]) if j else 0)
                locations.update(struct.pack('>IBBII',step,lane,j+1,off,256))
                batch.append(data[j][off:off+257])
            a=np.stack(batch).astype(np.int64)
            length=256 if mode=='A' else 64
            group=8 if mode!='B' else 32
            xx=a[:,:-1].reshape(-1,length)
            yy=a[:,1:].reshape(-1,length)
            xs,ys=[],[]
            for j in range(0,len(xx),group):
                x=torch.from_numpy(xx[j:j+group].copy())
                y=torch.from_numpy(yy[j:j+group].copy())
                for col,b in ((xs,x),(ys,y)):
                    v=b.numpy().astype('<i8').tobytes()
                    raw.update(v)
                    col.append(v)
                z=loss(x,y).mean()
                require(bool(torch.isfinite(z)),'loss')
                opt.zero_grad(set_to_none=True)
                z.backward()
                norm=nn.utils.clip_grad_norm_(model.parameters(),5.,error_if_nonfinite=True)
                if calls==399:
                    short[seed]=b''.join(w.detach().numpy().astype('<f4').tobytes()for w in model.parameters())
                opt.step()
                calls+=1
                count+=y.numel()
            for col,ref in ((xs,a[:,:-1]),(ys,a[:,1:])):
                buf=b''.join(col)
                require(buf==ref.astype('<i8').tobytes(),'reassemble')
                canonical.update(buf)
        if step%25==0:
            bank.setdefault(seed,[]).append(b''.join(w.detach().numpy().astype('<f4').tobytes() for w in model.parameters()))
            validation=score([8,9])
            row['validation'].append([step,validation])
            if step:
                row['starts_prefixes'].append(starts.hexdigest())
                row['train_log'].append([step,float(z.detach()),float(norm)])
            if best is None or validation<best[0]:
                best=(validation,step,identity(),{k:v.detach().clone()for k,v in model.state_dict().items()})
    model.load_state_dict(best[3])
    require(identity()==best[2] and count==204800,'reload')
    row.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu,selected=best[1],
        final=best[2],calls=calls,updates=calls,targets=count,canonical_xy=canonical.hexdigest(),
        raw_xy=raw.hexdigest(),starts=starts.hexdigest(),locations=locations.hexdigest())
    row['test']=score([10,11])
    def measure(raw):
        load_weights(model,raw,torch,np)
        return [score([8,9]),score([10,11])]
    row['ladder']=ladder(bank[seed][3],bank[seed][4],measure,np)
    require(row['ladder']['exact']==row['ladder']['stages'][-1]['loss'],'consistency')
    return row


bank={};short={}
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
            if start==cut:
                ok(read(8)==provisional and read(23)==target)
                exact=score(read(23))
            if start==n:
                ok(read(8)==provisional and read(23)==target)
                after=score(read(8))
        ok(approx==after)
        total=sum(r[3]+r[4] for r in receipts)
        ok(total==n+40*len(frames)+2*177+4*44)
        return dict(parts=len(frames),wire=n,cut=cut,transfer=total,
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

def run(r):
    chunks=book(r)
    r['phase']='runtime'
    import torch, numpy as np
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    r.update(numpy=np.__version__,torch=torch.__version__,threads=torch.get_num_threads())
    data=[np.frombuffer(c,dtype=np.uint8) for c in chunks]
    counts=np.full((256,256),.1)
    for a in data[:8]:np.add.at(counts,(a[:-1],a[1:]),1)
    loss=-np.log(counts/counts.sum(1,keepdims=True))
    r['bigram']=sum(float(loss[a[:-1],a[1:]].sum())for a in data[10:])/23638
    r['runs']=[]
    for cfg in SCHEDULE:
        r['phase']='fit-'+str(len(r['runs']))
        r['runs'].append(trial(data,*cfg))
    r['phase']='coding'
    r['phase']='complete'
if __name__=='__main__':
    result={'python':platform.python_version(),'schema':'P539-control-v1'}
    try:run(result)
    except Exception as exc:
        result.update(error=type(exc).__name__,reason=str(exc) if isinstance(exc,ValueError) and exc.args[0] in ('edition','chapters','reload','evaluation') else None)
    with open('control539.b64','xb')as f:
        f.write(base64.b64encode(zlib.compress(json.dumps(result,allow_nan=False,separators=(',',':')).encode(),9)))
