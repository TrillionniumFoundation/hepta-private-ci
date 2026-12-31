"""Bounded read-only numeric inventory of the pinned Pocket4 safetensors base."""
import argparse, hashlib, json, math, os, struct, time
from pathlib import Path
EXPECTED = '9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
SIZE = 643835514
CHUNK = 1048576
def ident(s):
    return {k:getattr(s,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')}
def main():
    p=argparse.ArgumentParser();p.add_argument('--base',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False);start=time.monotonic()
    import numpy as np
    base=Path(a.base);digest=hashlib.sha256();rows=[];counts={'F16':0,'F32':0}
    with base.open('rb') as f:
        before=ident(os.fstat(f.fileno()));assert before['st_size']==SIZE
        prefix=f.read(8);assert len(prefix)==8
        hlen=struct.unpack('<Q',prefix)[0];assert 2<=hlen<=CHUNK
        raw=f.read(hlen);assert len(raw)==hlen
        digest.update(prefix);digest.update(raw);header=json.loads(raw);specs=[]
        for name,d in header.items():
            if name=='__metadata__':continue
            assert d['dtype'] in counts and all(type(x) is int and x>=0 for x in d['shape'])
            lo,hi=d['data_offsets'];n=math.prod(d['shape']);item=2 if d['dtype']=='F16' else 4
            assert type(lo) is int and type(hi) is int and hi-lo==n*item
            specs.append((lo,hi,name,d['dtype'],d['shape'],n))
        offset=0
        for lo,hi,name,dtype,shape,n in sorted(specs):
            assert lo==offset
            half=dtype=='F16';item=2 if half else 4
            em,mm,am=(0x7c00,0x3ff,0x7fff) if half else (0x7f800000,0x7fffff,0x7fffffff)
            r=dict(name=name,dtype=dtype,shape=shape,values=n,finite=0,nan=0,infinite=0,zero=0,subnormal=0,minimum_finite=None,maximum_finite=None,sum_squares_f64=0.0)
            remaining=hi-lo;temperature=[]
            while remaining:
                if time.monotonic()-start>50:raise TimeoutError('INTERNAL_50S_DEADLINE')
                raw=f.read(min(CHUNK,remaining));assert raw and len(raw)%item==0;digest.update(raw)
                bits=np.frombuffer(raw,dtype='<u2' if half else '<u4');ex=bits&em;ma=bits&mm;finite=ex!=em
                r['nan']+=int(np.count_nonzero((ex==em)&(ma!=0)));r['infinite']+=int(np.count_nonzero((ex==em)&(ma==0)))
                r['zero']+=int(np.count_nonzero((bits&am)==0));r['subnormal']+=int(np.count_nonzero((ex==0)&(ma!=0)))
                values=np.frombuffer(raw,dtype='<f2' if half else '<f4').astype(np.float64)
                if name=='temperature':
                    assert n==3
                    temperature.extend(float(x) if np.isfinite(x) else None for x in values)
                v=values[finite];r['finite']+=int(v.size)
                if v.size:
                    x,y=float(v.min()),float(v.max())
                    r['minimum_finite']=x if r['minimum_finite'] is None else min(r['minimum_finite'],x)
                    r['maximum_finite']=y if r['maximum_finite'] is None else max(r['maximum_finite'],y)
                    r['sum_squares_f64']+=float(np.sum(v*v,dtype=np.float64))
                remaining-=len(raw)
            assert r['finite']+r['nan']+r['infinite']==n
            r['finite_rms_f64']=math.sqrt(r['sum_squares_f64']/r['finite']) if r['finite'] else None
            if name=='temperature':
                r['observed_values']=temperature;r['all_finite_strictly_positive']=all(x is not None and x>0 for x in temperature)
            rows.append(r);counts[dtype]+=n;offset=hi
        assert not f.read(1) and 8+hlen+offset==SIZE
        after=ident(os.fstat(f.fileno()))
    assert before==after==ident(base.stat()) and digest.hexdigest()==EXPECTED
    assert len(rows)==170 and counts=={'F16':321908995,'F32':3}
    temp=[r for r in rows if r['name']=='temperature']
    result=dict(schema='hepta.wsp.base-numeric-inventory.v1',status='COMPLETE',base_sha256=digest.hexdigest(),base_bytes=SIZE,identity=before,header_bytes=hlen,chunk_bytes=CHUNK,numpy_version=np.__version__,values_by_dtype=counts,tensor_count=len(rows),elapsed_seconds=time.monotonic()-start,all_serialized_values_finite=all(r['nan']==0 and r['infinite']==0 for r in rows),temperature_valid=len(temp)==1 and temp[0]['all_finite_strictly_positive'],rows=rows,sum_square_and_rms_status='floating_diagnostics_not_interval_bounds',model_imports=0,model_loads=0,forwards=0,model_writes=0,copied_model_bytes=0,label_reads=0)
    target=out/'RESULT.json'
    with target.open('x') as f:
        json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(dict(status='COMPLETE',result_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),result_bytes=target.stat().st_size,all_serialized_values_finite=result['all_serialized_values_finite'],temperature_valid=result['temperature_valid'],forwards=0)))
if __name__=='__main__':main()
