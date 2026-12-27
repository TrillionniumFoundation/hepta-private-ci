"""Validate a public layer and both isolated stores with hepta-runtime bf16_radius."""
from pathlib import Path
from hashlib import sha256
import json,sys,struct,os,time
HERE=Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'qwen_full'))
from acquire import ROOT,WEIGHT,FILES
FIRST='d235fba603fe5dc83285021f7a7d4f97c086efd9d54942988577724a1d3490e8'
SECOND='1f444e238f772b82b3f143c738ec7a905f8e7d5c062231aa16dd2a3c774a2cf2'
OLD=Path('rank1-v1')
NEW=Path('rank1-tight-v1')
NAMES=('toolkit','aligned','gradient','random')
def sha(b):
    return sha256(b).hexdigest()
def verified(path,pin):
    b=path.read_bytes()
    if sha(b)!=pin:raise ValueError('digest')
    return b
def parent(path,pin):
    if path.stat().st_size!=FILES[WEIGHT][0]:raise ValueError('source size')
    with path.open('rb') as f:
        m,=struct.unpack('<Q',f.read(8))
        if not 1<m<16*1024**2:raise ValueError('header length')
        h=json.loads(f.read(m))
        k,=[k for k in h if k.endswith('.layers.22.mlp.up_proj.weight')]
        desc=h[k]
        if desc['dtype']!='BF16' or desc['shape']!=[3584,1024]:raise ValueError('layer')
        lo,hi=desc['data_offsets']
        if not (0<=lo<hi and hi-lo==2*3584*1024):raise ValueError('offset')
        f.seek(lo,1)
        b=f.read(hi-lo)
        if sha(b)!=pin:raise ValueError('parent mismatch')
        return b
def inputs(a=FIRST,b=SECOND):
    x,y=[json.loads(verified(d/'sealed.json',p)) for d,p in ((OLD,a),(NEW,b))]
    assert x['config']==y['config'] and y['prior']==a
    assert all(not s['active'] and s['restored'] and sorted(s['readouts'])==sorted(NAMES) for s in (x,y))
    pin,={row['base'] for z in (x,y) for row in z['readouts'].values()}
    return parent(ROOT/WEIGHT,pin),x,y
def receipt(g):
    p,x,y=inputs()
    out={}
    for name in NAMES:
        r=x['readouts'][name];h=y['readouts'][name];cert=h['certificate']
        assert h['old']==r['after']
        rows=[]
        for j,(d,info) in enumerate(((OLD,r),(NEW,h))):
            b=verified(d/(name+'.u16'),info['after'])
            start=time.process_time_ns()
            t=g.check(p,b)
            cost=time.process_time_ns()-start
            assert t.pop('origin')==g.origin and t['base_sha256']==info['base']
            assert t['candidate_sha256']==info['after'] and t['changed']==info['changed']
            assert t['base_squared']==cert['base_squared'] and t['within']==bool(j)
            assert t['delta_squared']==(cert['delta_squared'] if j else h['old_delta_squared'])
            assert t['productive'] and not t['proven_maximal'] and t['words']==3584*1024
            rows.append(dict(cpu_ns=cost,changed=t['changed'],delta_squared=t['delta_squared'],
                             within=t['within'],relative_norm=t['relative_norm'],digest=t['candidate_sha256']))
        out[name]=rows
    assert parent(ROOT/WEIGHT,sha(p))==p
    return dict(origin=g.origin,first=FIRST,second=SECOND,source=sha(Path(__file__).read_bytes()),
                base=sha(p),words=len(p)//2,base_squared=cert['base_squared'],readbacks=out,activated=False)
def emit(out,name):
    raw=(json.dumps(out,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with Path(name).open('xb') as f:f.write(raw)
    print(json.dumps(dict(sha=sha(raw),bytes=len(raw))))
def native():
    sys.path.insert(0,str(Path(os.environ.get('BF16_RADIUS','bf16_radius')).resolve()))
    from radius import Radius
    return Radius()
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    emit(receipt(native()),'readback.json')
