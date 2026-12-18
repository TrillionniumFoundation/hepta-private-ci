"""Exact coordinate redundancy check, local cross-product packing, and score replay."""
from sweeps import *
from solve import schur
from scipy.linalg import qr
import struct

def choose(h0,scaled):
    p=len(h0)
    assert np.all(h0==h0.astype(np.int64))
    scale=np.maximum(1,np.diag(h0))**2 if scaled else np.ones(p)
    _,r,j=qr(h0/scale,pivoting=True,check_finite=False)
    rank=int((abs(np.diag(r))>(1e-12 if scaled else 1e-7)).sum())
    assert 0<rank<=p
    while rank:
        i=j[:rank]
        try:
            mat=invmul(h0[np.ix_(i,i)],h0[i])
        except np.linalg.LinAlgError:
            rank-=1
            continue
        if np.isfinite(mat).all()and abs(mat).max()<10**6:break
        rank-=1
    assert rank>0
    m=np.rint(mat).astype(np.int64)
    h=h0.astype(np.int64)
    assert int(abs(h).max())*p*10**6<2**63
    m[:,i]=np.eye(rank,dtype=np.int64)
    bad=np.flatnonzero(np.any(h[:,i]@m!=h,axis=0))
    assert not np.intersect1d(i,bad).size
    m[:,bad]=0
    rec=np.vstack((m,np.eye(p,dtype=np.int64)[bad]))
    keep=np.r_[i,bad]
    assert np.array_equal(h[:,keep]@rec,h)
    return keep,rec

def row_pack(x):
    raw=bytearray()
    for row in x:
        nonzero=np.flatnonzero(row)
        if 10*len(nonzero)>=8*len(row):
            raw+=struct.pack('<H',65535)+row.astype('<f8',copy=False).tobytes()
        else:
            raw+=struct.pack('<H',len(nonzero))+nonzero.astype('<u2').tobytes()
            raw+=row[nonzero].astype('<f8',copy=False).tobytes()
    return bytes(raw)

def unpack(raw,n,q):
    x=np.zeros((n,q));pos=0
    for j in range(n):
        count=struct.unpack_from('<H',raw,pos)[0]
        pos+=2
        if count==65535:
            x[j]=np.frombuffer(raw,'<f8',q,pos)
            pos+=q*8
        else:
            assert count<=q
            cols=np.frombuffer(raw,'<u2',count,pos);pos+=count*2
            assert not len(cols)or (cols[-1]<q and np.all(cols[:-1]<cols[1:]))
            x[j,cols]=np.frombuffer(raw,'<f8',count,pos)
            pos+=count*8
    assert pos==len(raw)
    return x

def reduction(shards,h0,scaled):
    keep,m=choose(h0,scaled)
    order=np.r_[len(keep),keep].astype('<u2').tobytes()
    size=0;product=0
    for a,b in shards:
        # Sites receive only the indices. No model or raw feature rows are saved.
        ids=np.frombuffer(order,'<u2')
        assert ids[0]==len(ids)-1
        msg=a[:,ids[1:]].T@b
        packet=row_pack(msg)
        decoded=unpack(packet,len(keep),b.shape[1])
        assert np.array_equal(msg,decoded)
        size+=len(packet)
        product+=decoded
    control=len(order)*len(shards)
    return m.T@product,dict(kept=len(keep),coefficient_bound=int(abs(m).max()),
            index_bytes=control,index_dense_bytes=control+product.nbytes*len(shards),
            index_packed_bytes=control+size)

def check(f,tr,te,B):
    meta=[]
    pred=np.zeros(len(te),int)
    for k in (0,1):
        r=tr[d.X[tr,47]==k];i=np.flatnonzero(d.X[te,47]==k)
        groups=[r[d.source[r]==s]for s in range(4)if s!=f//5]
        ids=d.choose(sum(selector(u)for u in groups),256)
        shards=[(d.feat(d.X[u],ids),B[u])for u in groups]
        h0=sum(a.T@a for a,b in shards)
        a=d.feat(d.X[r],ids);b=B[r];y=d.Y[r]
        h=reg(h0);g=reg(b.T@b);c=a.T@y;e=b.T@y
        center=np.column_stack((a,b));w=invmul(reg(center.T@center),center.T@y)
        query=np.column_stack((d.feat(d.X[te[i]],ids),B[te[i]]))
        ref=query@w
        pred[i]=ref.argmax(1)
        full=[u.T@v for u,v in shards]
        packed=[row_pack(z)for z in full]
        assert all(np.array_equal(z,unpack(buf,*z.shape))for z,buf in zip(full,packed))
        for strategy in ('pivot','scaled'):
            t,record=reduction(shards,h0,strategy=='scaled')
            assert np.max(abs(sum(full)-t))<1e-8
            u,v=schur(h,g,t,c,e)
            weight=np.vstack((u,v))
            out=query@weight
            assert np.max(abs(weight-w))<1e-8 and np.max(abs(out-ref))<1e-8
            assert np.array_equal(out.argmax(1),ref.argmax(1))
            meta.append(dict(fold=f,branch=k,strategy=strategy,**record,
                             full_bytes=sum(z.nbytes for z in full),packed_bytes=sum(map(len,packed))))
    return meta,pred

def run_index(tau):
    names=('index.py','index.md','sweeps.json','sweeps.csv')
    pins={k:sha((HERE/k).read_bytes())for k in names}
    prior=json.loads((HERE/'sweeps.json').read_bytes())
    assert all(sha((HERE/k).read_bytes())==v for k,v in prior['pins'].items())
    with (HERE/'sweeps.csv').open()as f:
        ref={int(v['fold']):int(v['hit']) for v in csv.DictReader(f)if v['method']=='central'}
    starts=endpoints(tau);corpus=Corpus(tau)
    rows=[]
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        assert len(tr)==prior['train'][f]
        items,pred=check(f,tr,te,corpus.B)
        assert int((pred==d.y[te]).sum())==ref[f]
        rows.extend(items)
        print(f,[(x['strategy'],x['kept'])for x in items],flush=True)
    report={}
    for strategy in ('pivot','scaled'):
        data=[x for x in rows if x['strategy']==strategy]
        report[strategy]={k:sum(x[k]for x in data)for k in ('full_bytes','packed_bytes','index_bytes',
                                    'index_dense_bytes','index_packed_bytes','kept')}
        report[strategy].update(max_coefficient=max(x['coefficient_bound']for x in data),
                                min_columns=min(x['kept']for x in data),max_columns=max(x['kept']for x in data))
    result=dict(pins=pins,compared_rows=N,central_matches=N,score_error_below=1e-8,totals=report)
    assert pins=={k:sha((HERE/k).read_bytes())for k in names}
    return {'index.json':(json.dumps(result,sort_keys=True,indent=2)+'\n').encode(),
            'index.csv':encode(rows)}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    for name,b in run_index(Path(sys.argv[1])).items():
        if sys.argv[2:]==['--write']:(HERE/name).write_bytes(b)
        assert (HERE/name).read_bytes()==b,name
        print(name,sha(b))
