"""Run a 2-bit message link in local processes and compile the receiver to HIA."""
from intent import (np, argparse, GOALS, Suite, HERE, T, Path, json, hashlib, device, inject,
                    SETS, panel, encode, run, compiler, tempfile)
from controls import linear
from repair import features
from world import observe
from multiprocessing import get_context
import struct

E=HERE/'evidence'
BOOK=[0,1,0,2,3,3]
N=64

def load(name):
    return json.loads((E/(name+'.json')).read_bytes())

def compile_source(v):
    lines=['hia-asm.v1 hepta.hia.program.v6 decoder','exports(propose)',
           'fn propose(x:u32) -> (u32) effects() entry(entry)','block entry(x:u32)']
    def emit(s,ty='u32'):
        var='v'+str(len(lines)-4)
        lines.append('  '+var+':'+ty+' = '+s)
        return var
    def val(n):
        assert 0<=n<2**32
        return emit('const() '+json.dumps({'value':int(n)},separators=(',',':')))
    def pred(op,x,y):
        return emit('compare.'+op+'('+x+','+y+')','bool')
    def select(b,x,y):
        return emit('select('+b+','+x+','+y+')')
    def masked(n):
        return emit('bit.and(x,'+val(n)+')')
    zero=val(0)
    # Translate a signed sum by the sum of the negative coefficients.
    def win(col,yes,no):
        offset=sum(max(0,-int(d)) for d in col[:-1])
        # Include the constant bias by moving it to the comparison threshold.
        assert sum(abs(int(q)) for q in col)<2**32-1
        threshold=offset-int(col[-1])+1
        assert 0<=threshold<2**32
        score=zero
        for j,d in enumerate(col[:-1]):
            mask=1<<(j+2)
            keep=pred('eq',masked(mask),val(mask if d>0 else 0))
            term=select(keep,val(abs(d)),zero)
            score=emit('int.add.wrap('+score+','+term+')')
        return select(pred('le',val(threshold),score),val(yes),val(no))
    tag=masked(3)
    a=win(v[:,1]-v[:,0],2,0)
    b=win(v[:,4]-v[:,3],5,4)
    result=select(pred('eq',tag,val(0)),a,select(pred('eq',tag,val(1)),val(1),
           select(pred('eq',tag,val(2)),val(3),b)))
    result=select(pred('le','x',val((1<<19)-1)),result,val(7))
    lines.extend(['  ret('+result+')','end'])
    return ('\n'.join(lines)+'\n').encode()

def exhaustive(fn,w):
    x=np.arange(2**17)
    mat=np.column_stack([((x>>j)&1) for j in range(17)]+[np.ones(len(x),np.int64)])
    logits=mat@w
    full=logits[:,:3].repeat(2,axis=1)+np.tile(logits[:,3:],(1,3))
    ref=np.column_stack([np.where(np.array(BOOK)==i,full,-2**50).argmax(1) for i in range(4)]).ravel()
    out=np.fromiter((fn(j) for j in range(2**19)),np.int64)
    assert np.array_equal(ref,out)
    for j in (1<<19,1<<31,2**32-1):assert fn(j)==7
    return hashlib.sha256(out.astype('u1').tobytes()).hexdigest()

def unpack(buf,version,base):
    if len(buf)!=36+N//4 or buf[:32]!=version or struct.unpack_from('<I',buf,32)[0]!=base:
        raise ValueError('frame version, size or sequence')
    return [(byte>>(j*2))&3 for byte in buf[36:] for j in range(4)]

def sender(pipe,inputs,weights,version):
    try:
        for first in range(0,len(inputs),N):
            block=inputs[first:first+N]
            assert len(block)==N
            values=[]
            for row in block:
                assert len(row)==513 and all(v in (0,1) for v in row)
                z=[sum(a*b for a,b in zip(row,col)) for col in zip(*weights)]
                j=max(range(3),key=lambda i:z[i])
                v=2*j+int(z[4]>z[3])
                values.append(BOOK[v])
            payload=bytes(sum(values[p+j]<<(2*j) for j in range(4)) for p in range(0,N,4))
            pipe.send_bytes(version+struct.pack('<I',first)+payload)
    finally:
        pipe.close()

def exchange(x,w,version):
    ctx=get_context('spawn')
    rx,tx=ctx.Pipe(duplex=False)
    proc=ctx.Process(target=sender,args=(tx,x.tolist(),w.tolist(),version))
    proc.start()
    tx.close()
    data=[]
    negative=0
    frames=0
    try:
        while len(data)<len(x):
            if not rx.poll(90):raise RuntimeError('sender timeout')
            raw=rx.recv_bytes()
            frames+=len(raw)
            off=len(data)
            data+=unpack(raw,version,off)
            for wrong in (raw[:-1],bytes([version[0]^1])+raw[1:],raw[:32]+struct.pack('<I',off+1)+raw[36:]):
                try:unpack(wrong,version,off)
                except ValueError:negative+=1
                else:raise AssertionError('frame should be rejected')
    finally:
        rx.close()
        proc.join(15)
        if proc.is_alive():proc.terminate();proc.join()
    assert proc.exitcode==0 and len(data)==len(x)
    return data,frames,negative

def simulate(s,fn,decoder,signals,task,truth):
    raw=load('table')
    result={}
    for shift,mode in enumerate(('original','joint')):
        counts=np.zeros((40,5),dtype=np.int64)
        right=0
        bycode=[0]*4
        for bit,i,y in zip(signals,task,truth,strict=True):
            k=s.groups['test'][i]
            env=inject(s,k,SETS[GOALS[y][0]] if shift else ())
            z=features(GOALS[0],observe(env))
            x=[int(v) for j,v in enumerate(z.values()) if j not in (14,15,16,17)]
            symbol=decoder(bit+4*sum(v<<j for j,v in enumerate(x)))
            assert symbol<6 and BOOK[symbol]==bit
            right+=int(symbol==y)
            bycode[bit]+=1
            seq,reads=device(env,GOALS[symbol],fn)
            ok=int(s.score(env,k))
            extra=len(set(seq)-set(run.reference(s,k)))
            row=[ok,int(ok and not extra),len(seq),extra,reads]
            assert row==raw[i][shift][symbol]
            counts[i]+=row
        b=dict(zip(('success','clean','writes','extra','device_reads'),map(int,counts.sum(0))))
        b.update(both=right,by_task=counts[:,1].tolist())
        assert b==load('calibrated')['purged']['wire']['test'][mode]
        b.update(additional_reads=13*len(signals),code_counts=bycode)
        result[mode]=b
    return result

def experiment(s,hepta):
    text,i,j,y=panel(s)
    x=np.stack([encode(v) for v in text])
    _,ids=np.unique(x,axis=0,return_inverse=True)
    keep=(i<74)&~np.isin(ids,ids[i>=74])
    w=linear(x[keep],y[keep])
    saved=load('bottleneck')['purged']
    assert hashlib.sha256(w.tobytes()).hexdigest()==saved['sender']
    code=load('calibrated')['purged']['wire']['settings']
    assert code==dict(model=[1,32],partition=BOOK)
    v=np.array(saved['device_q24'])
    src=compile_source(v)
    policy=(T/'evidence/merged.hia').read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        build=compiler(hepta,tmp)
        dec,decsha=build(tmp/'decoder.so',src)
        fn,sha=build(tmp/'merged.so',policy)
        assert sha==load('results')['machine']
        exact=exhaustive(dec,v)
        descriptor=b'intent-wire-v1\0'+bytes(BOOK)+bytes.fromhex(decsha+sha+saved['sender'])
        version=hashlib.sha256(descriptor).digest()
        msgs,n,bad=exchange(x[i>=74],w,version)
        trial=simulate(s,fn,dec,msgs,i[i>=74]-74,y[i>=74])
    out=dict(compiler='HIA program v6',decision_sha256=exact,decoder_sha256=decsha,
        device_sha256=sha,version=version.hex(),sender_sha256=saved['sender'],rows=640,
        frames=n//52,payload_bytes=len(msgs)//4,application_bytes=n,malformed_rejected=bad,
        state_message_pairs=2**19,invalid_inputs=3,receiver_forward=trial)
    return out,src,w

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tau')
    p.add_argument('hepta')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    out,src,w=experiment(Suite(a.tau),a.hepta)
    a.out.mkdir(exist_ok=False)
    (a.out/'decoder.hia').write_bytes(src)
    (a.out/'native.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    (a.out/'sender.json').write_text(json.dumps(w.tolist())+'\n')
