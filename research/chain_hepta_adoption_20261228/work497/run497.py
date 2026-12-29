"""Use the unmodified hot488 state transitions, replacing the B transport only."""
import base64,contextlib,hashlib,io,json,os,runpy,sys,tempfile,time,zlib
from pathlib import Path
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def require(x):
    if not x:raise ValueError('P497')
def locate(k,pin):
    f=next(d/k for d in (P,P.parent/'work488')if (d/k).is_file())
    require(sha(f.read_bytes())==pin)
    return f
def compact(x):return json.dumps(x,allow_nan=False,sort_keys=True,separators=(',',':')).encode()
base=locate('hot488.py','3f08c678fb8f0ef7380418f8dd1359d5feea292bf750fcd44c3607c25a98ced2')
codec=locate('codec497.py','50ed701d87fced66b15afdf7ddd343bd7d174465d7a17fc9c4c82adfc7b4e9dc')
plan=locate('PLAN497.md','7224c6784002e5d196888e691c11920fc36292bfe4e98dbdeddb82536acf90b7')
c=runpy.run_path(str(codec))
clock=time.perf_counter_ns
def split(b):return [b[i:i+4096]for i in range(0,len(b),4096)]
def choose(groups,n):
    indices=[min(range(n),key=lambda k:len(g[k])) for g in groups]
    return [(k,g[k])for k,g in zip(indices,groups)]
def restore(parts,items):
    return b''.join(c['decode'](a,k,x) for a,(k,x) in zip(parts,items,strict=True))
def experiment(a,b,stats):
    parts=split(a)
    t=clock()
    groups=[c['variants'](u,v) for u,v in zip(parts,split(b),strict=True)]
    choices=[choose(groups,n)for n in (3,5)]
    stats['search_ns']=clock()-t
    stats['lengths']=[[len(x)for x in g]for g in groups]
    for i in range(5):require(restore(parts,[(i,g[i])for g in groups])==b)
    times=[[],[]]
    for rep in range(11):
        for j in (rep%2,1-rep%2):
            t=clock()
            state=restore(parts,choices[j])
            times[j].append(clock()-t)
            require(state==b)
    stats['reassemble_ns']=times
    side=c['describe'](a,b,choices[1])
    stats['side_hex']=side.hex()
    return choices[1],side

def install(hot,s):
    original_send,original_get=hot['publish'],hot['fetch']
    sender={};receiver={}
    def put(blobs,v,prev,spec,cfg,pins,servers):
        if v==1:
            sender['a']=blobs[1]
            return original_send(blobs,v,prev,spec,cfg,pins,servers)
        start=clock()
        body=blobs.pop(v)
        rows,side=experiment(sender.pop('a'),body,s)
        receiver['info']=side
        for i,(_,data) in enumerate(rows):
            for j in hot['ports'](i):servers[j].put(v,i,data,sha(data))
        man=dict(schema='H488-v1',version=v,previous=prev,configuration=cfg,sources=pins,
                 shape=sha(compact(spec)),representation='little-f32',size=len(body),unit=4096,
                 tensor_sha=sha(body),chunks=list(map(sha,split(body))))
        wire=compact(man)
        return dict(manifest=man,bytes=len(wire),pin=sha(wire),put_ns=clock()-start)
    def fetch(entry,servers):
        man=entry['manifest']
        if man['version']==1:
            data,route=original_get(entry,servers)
            if not servers[0].done:receiver['a']=bytes(data)
            return data,route
        require(sha(compact(man))==entry['pin'] and servers[0].done)
        a=receiver.pop('a')
        rows=c['parse'](receiver.pop('info'),a,man['tensor_sha'])
        buf=bytearray();route=[]
        for i,((k,n,claim),old) in enumerate(zip(rows,split(a),strict=True)):
            j=next(j for j in hot['ports'](i) if not servers[j].done)
            encoded=servers[j].get(2,i,n,claim.hex())
            part=c['decode'](old,k,encoded)
            require(sha(part)==man['chunks'][i])
            buf.extend(part);route.append(j)
        require(len(buf)==man['size'] and sha(buf)==man['tensor_sha'])
        return buf,route
    g=hot['operate'].__globals__
    g.update(publish=put,fetch=fetch)
    return sender,receiver

def main():
    hot=runpy.run_path(str(base))
    s=dict(schema='P497-v1',program=sha(Path(__file__).read_bytes()),plan=sha(plan.read_bytes()),
           codec=sha(codec.read_bytes()),base=sha(base.read_bytes()),zlib=zlib.ZLIB_RUNTIME_VERSION,trial={},phase=0)
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==4)
        os.umask(0o077)
        sender,receiver=install(hot,s['trial'])
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            with tempfile.TemporaryDirectory(dir='/tmp',prefix='observe497-')as d:
                root,pg11,books=map(lambda x:Path(x).resolve(),sys.argv[1:])
                tmp=Path(d)
                require((tmp.stat().st_mode&0o777)==0o700 and root not in tmp.parents)
                hot['operate'](s,root,tmp,pg11,books)
            require(not tmp.exists() and not sender and not receiver and s['same_trajectory'] and s['same_selected'])
        s.update(complete=True,removed=True)
        raw=base64.b64encode(zlib.compress(compact(s),9))
        require(len(raw)<15996)
        print(raw.decode())
        return 0
    except Exception as e:
        trace=e.__traceback__;lines=[]
        while trace:
            f=Path(trace.tb_frame.f_code.co_filename)
            if f in (Path(__file__),base,codec):lines.append([f.name,trace.tb_lineno])
            trace=trace.tb_next
        print(base64.b64encode(zlib.compress(compact(dict(complete=False,phase=s['phase'],reason=type(e).__name__,sites=lines)))).decode())
        return 1
if __name__=='__main__':sys.exit(main())
