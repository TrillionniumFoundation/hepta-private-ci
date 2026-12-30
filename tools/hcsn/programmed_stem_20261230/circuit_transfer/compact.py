"""Lossless role-weight bundle. Five ternary channels per registered policy and key."""
from wires import *
from base64 import b64encode,b64decode
import zlib
W=HERE/'WEIGHTS.json'
C=HERE/'WEIGHTS.z.base64'
META=HERE/'WEIGHT_INDEX.json'
GAINS=(0,51646,65536)
def encode(full):
    meta=dict(sha256=sha(pack(full)),summary={},order=list(MODES))
    buf=bytearray()
    assert 3**(len(MODES)*len(ROLES))<=2**104
    for lang in sorted(full):
        arms=full[lang]['weights']
        keys=sorted(set().union(*(set(x) for x in arms.values())))
        meta['summary'][lang]=dict(source=full[lang]['source'],report=full[lang]['report'],size=len(keys))
        for k in keys:
            idx=0
            for a in MODES:
                for r in ROLES:
                    idx=idx*3+GAINS.index(arms[a].get(k,{}).get(r,0))
            buf+=bytes.fromhex(k)+idx.to_bytes(13,'big')
    return meta,b64encode(zlib.compress(bytes(buf),9))+b'\n'
def decode(meta,blob):
    assert tuple(meta['order'])==MODES
    raw=zlib.decompress(b64decode(blob.strip(),validate=True))
    p=0
    out={}
    for lang in sorted(meta['summary']):
        report=meta['summary'][lang]
        arms={k:{} for k in MODES}
        for _ in range(report['size']):
            h=raw[p:p+32].hex()
            v=int.from_bytes(raw[p+32:p+45],'big')
            for a in reversed(MODES):
                for r in reversed(ROLES):
                    v,x=divmod(v,3)
                    if x:arms[a].setdefault(h,{})[r]=GAINS[x]
            assert not v
            p+=45
        out[lang]=dict(weights=arms,report=report['report'],source=report['source'])
    assert p==len(raw) and sha(pack(out))==meta['sha256']
    return out
def load():return decode(json.loads(META.read_bytes()),C.read_bytes())
def save(p,value):
    if p.exists():assert p.read_bytes()==value
    else:
        with p.open('xb') as f:f.write(value)
if __name__=='__main__':
    if sys.argv[1]=='restore':
        save(W,pack(load()))
    elif sys.argv[1]=='pack':
        m,c=encode(json.loads(W.read_bytes()))
        assert pack(decode(m,c))==W.read_bytes()
        save(META,json.dumps(m,indent=1,sort_keys=True).encode()+b'\n')
        save(C,c)
        assert pack(load())==W.read_bytes()
    else:raise ValueError('choose restore or pack')
