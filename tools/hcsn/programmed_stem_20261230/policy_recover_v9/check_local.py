"""No Rust needed for this independent offline subset. Native journal and CAS tests require verify.py."""
import argparse,struct,tempfile,json
from pathlib import Path
from build_local import D,sha,PINS
from weights import Native,seed,transition,target,create,current,commit,checked_snapshot,Edition
def unpacked_word(model,x):
    mark,version,inp,h,bits,unit,n=struct.unpack_from('<8s4H2I',model)
    assert (mark,version,inp,h,bits,unit,n)==(b'HMCELL3\0',1,7,128,16,4096,3088)
    w=struct.unpack('<3088h',model[24:])
    hidden=[]
    for j in range(h):
        a=w[inp*h+j]+sum((1 if x>>i&1 else -1)*w[i*h+j] for i in range(inp))
        hidden.append(max(-unit,min(unit,a)))
    assert hidden.count(unit)==1 and hidden[x]==unit and hidden.count(-unit)==127
    H=(inp+1)*h
    hidden.append(unit)
    scores=[sum(v*w[H+bits*j+i] for j,v in enumerate(hidden)) for i in range(bits)]
    assert all(abs(v)==1<<20 for v in scores)
    return sum((v>0)<<i for i,v in enumerate(scores))
def local(deps):
    for n,h in json.loads((D/'MANIFEST.json').read_bytes()).items():assert sha((D/n).read_bytes())==h,n
    results=json.loads((D/'RESULTS.json').read_bytes())
    idx=json.loads((D/'INDEX.json').read_bytes())
    assert len(idx['entries'])==97 and idx['dependencies']==PINS
    with tempfile.TemporaryDirectory(dir=D) as t:
        root=Path(t)
        k=Native(deps,root)
        a=seed(k)
        b=transition(k,a,target(k,'s5'))
        c=transition(k,b,a.words)
        for e,receipt in zip((a,b,c),(results['revert']['g1'],results['all_addresses']['one'],results['revert']['g3'])):
            table=struct.pack('<128H',*(unpacked_word(e.model,i) for i in range(128)))
            assert e.words==table
            assert (e.generation,sha(e.model),sha(e.words))==(receipt['generation'],receipt['weights'],receipt['table'])
        db=root/'local.sqlite'
        create(db,a)
        assert commit(db,a,b) and not commit(db,a,b) and commit(db,b,c)
        assert checked_snapshot(db,k,3)==c and a.raw==c.raw
        bad=Edition(a.generation,bytes([a.raw[0]^1])+a.raw[1:],a.model,a.words)
        for i,(edition,limit) in enumerate(((a,3),(bad,1),(Edition(1,a.raw,b.model,a.words),1))):
            path=root/f'negative-{i}.sqlite'
            create(path,edition)
            try:checked_snapshot(path,k,limit)
            except ValueError:pass
            else:raise AssertionError('stale or mismatched edition')
    print('Physical HIA replay, three model and output identities, 384 integer queries and host checks passed')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--deps',required=True,type=Path)
    local(p.parse_args().deps)
