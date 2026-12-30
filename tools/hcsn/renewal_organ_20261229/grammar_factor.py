from pathlib import Path
import io,json,zipfile,hashlib,math,os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
def require(cond,key):
    if not cond:raise ValueError(key)
def git(x):return hashlib.sha1(b'blob %d\0'%len(x)+x).hexdigest()
def readnp(path,h):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=512000,'size')
    data=path.read_bytes()
    require(git(data)==h,'bound')
    table={}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files=z.infolist()
        require(len(files)<=32 and sum(m.file_size for m in files)<1000000,'container')
        for m in files:
            n=m.filename
            require(n.endswith('.npy') and n[:-4] not in table and '/' not in n and m.compress_type in (0,8),'members')
            raw=z.read(m)
            with io.BytesIO(raw) as f:
                require(np.lib.format.read_magic(f)==(1,0),'npy')
                shape,fortran,dtype=np.lib.format.read_array_header_1_0(f,max_header_size=800)
                offset=f.tell()
            require(len(shape)<=4 and all(0<=p<=100000 for p in shape) and dtype.kind in 'buiUfS' and not dtype.hasobject,'numeric')
            count=math.prod(shape)
            require(dtype.itemsize*count+offset==len(raw),'layout')
            a=np.frombuffer(raw,dtype=dtype,offset=offset).reshape(shape,order='F' if fortran else 'C')
            if dtype.kind in 'f':require(np.isfinite(a).all(),'finite')
            table[n[:-4]]=a
    return table
import math,sys
from statistics import fmean
PINS={"2835":"bb851e2e0ade683be636c9d9e66d7c5197b8c070","2836":"7219cedc426487a1e050d58780cb435d4990f670","2837":"40acfd566dd9a5679774739e6f5a19907d0d497c","2838":"84d3bedc88238f5687948e5aa111ad08107f4153","2839":"79bca96ed2eda1cef82f9a35839b2ad91a477a50","2840":"1bc0fba13ee4ae1559de38b9665bdd691fe94a77","2841":"6f096a53a7b16c6dc4ef1792bf04fdc6fd54d891"}
RECORDS={"15000":"4bb77defab98f59d2efda85e95ec7209b3c21849","15002":"ba1b6d4b5d01336baff4a73814f3aeabedaa5e6c","15004":"01832b08f643ea702097eea2037283970d0f08df","15005":"9ff3201921074cacf9e9e84a5449a9a7770f2240","15007":"1b0f25ab40463280f23c765d0ab64fe155ace983","15008":"4481a8caef9eb4e704859569a355854074db4fc8","17554":"d18df7cabe285c03144504740a7e7ec7914271f0"}
def raw(cache,b):
    p=cache/b
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<500000,'source')
    x=p.read_bytes()
    require(git(x)==b,'Git identity')
    return x
def digest(x):return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()
def shard(data,d):
    require(len(data)==128+4*d*32,'shard')
    with io.BytesIO(data) as stream:
        require(np.lib.format.read_magic(stream)==(1,0),'NPY')
        dims,fort,dtype=np.lib.format.read_array_header_1_0(stream,max_header_size=128)
        require(dims==(d,32) and dtype.str=='<f4' and stream.tell()==128,'shape')
    a=np.frombuffer(data,dtype='<f4',offset=128).reshape(dims,order='F' if fort else 'C')
    require(np.isfinite(a).all(),'finite')
    return a
def encode(u):
    # Fixed shape 13 x 64 x 256, tag-major, key-major. Only bitwise +0 may be omitted.
    require(u.shape==(13,64,256) and u.dtype.str=='<f4','role shape')
    t=u.reshape(-1,256).view('<u4')
    r,k=np.nonzero(t)
    require(len(k)<65536,'pointer')
    ptr=np.r_[0,np.bincount(r,minlength=len(t)).cumsum()].astype('<u2')
    return ptr.tobytes()+k.astype('u1').tobytes()+t[r,k].astype('<u4').tobytes()
def decode(data):
    n=13*64
    require(len(data)>=2*(n+1),'short')
    ptr=np.frombuffer(data,dtype='<u2',count=n+1).astype(int)
    m=ptr[-1]
    require(ptr[0]==0 and (np.diff(ptr)>=0).all() and len(data)==2*(n+1)+5*m,'offset')
    key=np.frombuffer(data,dtype='u1',offset=2*(n+1),count=m)
    value=np.frombuffer(data,dtype='<u4',offset=2*(n+1)+m,count=m)
    out=np.zeros((n,256),dtype='<u4')
    for i in range(n):
        s=slice(ptr[i],ptr[i+1])
        idx=key[s].astype(int)
        require((np.diff(idx)>0).all() and (value[s]!=0).all(),'canonical')
        out[i,idx]=value[s]
    x=out.view('<f4').reshape(13,64,256)
    require(np.isfinite(x).all(),'numeric')
    return x
def verify_books(r):
    require(len(r['rows'])==21 and len({v['id'] for v in r['rows']})==21 and r['targets']==10752,'coverage')
    ds=[]; improvement=[]
    for k in ('base','edit'):
        total=sum(t[k]['hits'] for t in r['rows'])
        require(total==r['totals'][k]['hits'] and abs(fmean(t[k]['nll'] for t in r['rows'])-r['totals'][k]['nll'])<1e-12,'scores')
    for v in r['rows']:
        ds.append(v['edit']['nll']-v['base']['nll'])
        improvement.append(v['edit']['hits']-v['base']['hits'])
    require(abs(fmean(ds)-r['delta']['mean'])<1e-12,'mean')
    return {'nll_difference':fmean(ds),'nll_lower':sum(x<0 for x in ds),'more_hits':sum(x>0 for x in improvement),'same_hits':improvement.count(0),'fewer_hits':sum(x<0 for x in improvement),'net_hits':sum(improvement),'positive_book_sum':sum(max(x,0) for x in improvement),'negative_book_sum':sum(min(x,0) for x in improvement)}
def compare_logits(r):
    panels=r['panels']
    require(len(panels)==12,'SHD panels')
    out={}
    for group in (False,True,None):
        sub=[p['methods'] for p in panels if group is None or p['protected']==group]
        by={}
        for name in ('query','older'):
            tab={}
            for m in ('target_only','strict_output','proper_logit'):
                vals=[p[m]['evaluation'][name] for p in sub]
                size=sum(t['n'] for t in vals)
                stats=dict(exposures=size,hits=sum(t['hits'] for t in vals))
                for metric in ('mean_nll','mean_brier'):
                    stats[metric]=math.fsum(t['n']*t[metric] for t in vals)/size
                tab[m]=stats
                if group is None:
                    require(all(abs(v-r['methods'][m][name][key])<1e-11 for key,v in stats.items()),'exposure averages')
            by[name]=tab
        out[str(group)]=by
    return out
def run(cache):
    r={int(i):json.loads(raw(cache,b)) for i,b in RECORDS.items()}
    lang=readnp(cache/PINS['2841'],PINS['2841'])
    u=lang['delta']
    packed=encode(u)
    restored=decode(packed)
    require(restored.tobytes()==u.tobytes(),'dense recovery')
    require(not np.any(u[0]),'silent')
    ptr=np.frombuffer(packed,dtype='<u2',count=833)
    live_rows=np.flatnonzero(np.any(u!=0,axis=(0,2)))
    stats=dict(delta_sha256=digest(u),packed_sha256=hashlib.sha256(packed).hexdigest(),shape=u.shape,nonzero_bit_patterns=int(ptr[-1]),live_key_count=len(live_rows),dense_bytes=u.nbytes,packed_bytes=len(packed),packed_excludes_ids=True)
    reports={}
    for width,first,receipt,evaluation in ((1024,2835,15000,15008),(2048,2837,15002,15004),(2560,2839,15005,15007)):
        m=r[receipt]
        a=np.hstack([shard(raw(cache,PINS[str(first+k)]),width+1) for k in range(2)])
        require(digest(a)==m['factor'] and digest(u)==m['delta'] and lang['ids'].tolist()==m['ids'] and a.size+u.size==m['extra'],'factors')
        require({q['id'] for q in r[evaluation]['rows']}=={q['id'] for q in r[15008]['rows']},'same authors')
        # Upper local sensitivity estimate for any score difference at fixed tag.
        gram=a.astype(float).T@a.astype(float)
        lip=[]
        for h in u.astype(float):
            b=h.T@gram@h
            d=np.diag(b)
            lip.append(math.sqrt(max(float(np.max(d[:,None]+d[None,:]-2*b)),0.)))
        reports[m['size']]=dict(factor_sha256=digest(a),factor_shape=a.shape,factor_rank=int(np.linalg.matrix_rank(a.astype(float))),extra_bytes_with_dense=a.nbytes+u.nbytes,extra_bytes_with_pack=a.nbytes+len(packed),max_score_difference_lipschitz_fp64=max(lip),heldout=verify_books(r[evaluation]))
    return dict(delta=stats,three_sizes=reports,shd=compare_logits(r[17554])),packed
if __name__=='__main__':
    info,payload=run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(info,f,sort_keys=True,indent=2)
    if len(sys.argv)>3:
        with Path(sys.argv[3]).open('xb') as f:f.write(payload)
    print(json.dumps(info))
