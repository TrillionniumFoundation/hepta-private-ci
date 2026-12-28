from write import *

INDEX_BITS=(math.comb(512,39)-1).bit_length()

def save(idx,v,widths):
    assert sorted(set(idx))==idx and len(idx)==39 and min(idx)>=0 and max(idx)<512
    r=sum(math.comb(z,i+1) for i,z in enumerate(idx))
    for row in v:
        for j,bits in zip(row,widths,strict=True):
            assert -(1<<(bits-1))<=j<1<<(bits-1)
            r=r<<bits|int(j)%(1<<bits)
    return (r<<16)|5

def recover(value,widths):
    assert value&65535==5
    value>>=16
    groups=[]
    for _ in range(40):
        row=[]
        for bits in widths[::-1]:
            v=value%(1<<bits)
            value>>=bits
            row.append(v-(1<<bits) if v>=1<<(bits-1) else v)
        groups.append(row[::-1])
    assert value<math.comb(512,39)
    idx=[]
    i=511
    for j in range(39,0,-1):
        while math.comb(i,j)>value:i-=1
        value-=math.comb(i,j)
        idx.append(i)
        i-=1
    assert not value
    return [512]+idx[::-1],np.array(groups[::-1],dtype=np.int64)

def result(root,tau):
    x,y,q,t,ids,idx=training(tau)
    sel=[512]+sorted(map(int,idx[1:]))
    a=x[:,sel]
    w=solve(a,y)
    full=np.rint(w*UNIT).astype(int)
    report={}
    for bits,widths,scale in [(14,[13]*3,2**12),(16,[16,16,17],UNIT)]:
        used=16+INDEX_BITS+40*sum(widths)
        assert used<=bits*140
        coeff=np.rint(scale*w).astype(int)
        stream=save(sel[1:],coeff,widths)
        off=1<<(bits-1)
        code=np.array([((stream>>(j*bits))%(2**bits))-off for j in range(140)]).reshape(10,14)/off
        info=dict(bits=used,available=bits*140,address=INDEX_BITS,models={})
        for arm in ('parent','candidate'):
            parent=Tiny(root,arm)
            g,n,truth,base,kept,ref=prep(parent)
            block=np.vstack([ref+GAIN*(base+n@code).T,ref]).astype('<f4').tobytes()
            with TemporaryDirectory() as folder:
                file=Path(folder)/'updated.safetensors'
                file.write_bytes(patch(parent,block))
                z=Tiny(root,arm,file.read_bytes())
            data=z.embedding[ALL]
            shared=np.linalg.qr(axes(z.encode(np.vstack([np.zeros(21,int),np.eye(21,dtype=int)]))).T,mode='complete')[0]
            means=shared.T@(data[:-1]-data[-1]).T/GAIN
            op=np.rint(2*means[:22]).astype(np.int64)
            assert build(op)[1]==(R/'telecom/evidence/merged.hia').read_bytes()
            assert np.array_equal(np.delete(z.embedding,ALL,0),kept)
            p=positive_check(kept,data)
            decoded=means[22:]*off
            actual=np.rint(decoded).astype(np.int64)
            error=float(abs(decoded-code*off).max())
            stats=dict(maximum=error,accepted=error<.5,sha256=sha(z.raw),proof=p)
            if error<.5:
                value=sum(int(v+off)<<(j*bits) for j,v in enumerate(actual.ravel()))
                assert value==stream
                order,ll=recover(value,widths)
                assert order==sel and np.array_equal(ll,coeff)
                legacy=old_tests(parent,z)
                assert not legacy['changed']
                pred=decide(q[:,order]@ll)
                stats.update(changed=int(sum(pred!=decide(q[:,sel]@full))),legacy=legacy,
                             train=int(sum(decide(a@ll)==decide(y))),
                             block=base64.b64encode(block).decode(),**rate(pred,t,ids))
            info['models'][arm]=stats
            print(arm,bits,error,stats.get('changed'),file=sys.stderr,flush=True)
        report[bits]=info
    return report
if __name__=='__main__':
    print(json.dumps(result(*sys.argv[1:]),sort_keys=True,indent=2))
