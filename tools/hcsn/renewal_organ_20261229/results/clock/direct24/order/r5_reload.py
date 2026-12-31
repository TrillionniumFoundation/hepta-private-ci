"""Exercise all physically possible 64-tick terminal slots, transaction and rollback."""
from pathlib import Path
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_live as z
from r5_check import mid,direct
DIGEST='b137b6a39c18fd8edb593817e287b3508264dbb8ed02ae5608fa9d879ce71cf7'
def load(name):
    if name not in ('hcsn','hcsn_abs','ewma'):raise ValueError('field')
    blob=(HERE/'r5_opt.json').read_bytes()
    if hashlib.sha256(blob).hexdigest()!=DIGEST:raise ValueError('record identity')
    x=json.loads(blob)[name]
    b=bytes.fromhex(x['u8_hex'])
    if len(b)!=6664 or x['receipt']['sha']!=hashlib.sha256(b).hexdigest():
        raise ValueError('field identity')
    return b
def replay():
    if not __debug__:raise RuntimeError('assertions required')
    fields={k:load(k)for k in ('hcsn','hcsn_abs','ewma')}
    def crawl():
        states={0}
        for t in range(64):states={z.feed(s,x)for s in states for x in(-1,1)}
        return sorted(states)
    states=crawl()
    assert len(states)==36608
    ans={}
    for key,b in fields.items():
        changed=0;tr=hashlib.sha256()
        base=z.load() if key!='ewma' else bytes.fromhex(json.loads((HERE/'r5_ewma_weights.json').read_bytes())['u8_hex'])
        assert key!='ewma' or hashlib.sha256(base).hexdigest()=='01f4ac5a64993df00023eeb99b487240cd6025d8bb2e994d621cd559b428c7e0'
        for s in states:
            c=(s>>5)&63;k=(s>>11)&3;q=(s>>13)&31;a=(s>>18)&15
            assert s==mid(16,c,k,q,a)
            for v in (-1,1):
                active=base
                x=z.act(s,v,active)
                active=b
                y=z.act(s,v,active)
                direct(s,64,c,k,q,a,v,active)
                active=base
                assert x==z.act(s,v,active)
                tr.update(bytes((x+1,y+1)))
                changed+=int(x!=y)
        ans[key]=dict(changed=changed,action_pairs=tr.hexdigest(),rollbacks=2*len(states))
    return ans
if __name__=='__main__':print(json.dumps(replay(),sort_keys=True,indent=1))
