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
    return dict(base=digest(base).hex(),target=digest(target).hex(),before=evaluate(base),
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
    s=dict(schema='P535-v1',program=sha(HERE.read_bytes()),zlib=zlib.ZLIB_RUNTIME_VERSION,phase='source',dependencies=EXTRA)
    try:
        need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==4)
        os.umask(0o077)
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            with tempfile.TemporaryDirectory(dir='/tmp',prefix='sparse535-') as d:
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
