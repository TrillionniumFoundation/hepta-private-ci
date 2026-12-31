"""Lock a second pair of intervals outside all A/B positions, with the same piece schedule."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import volumes
def register(where):
    first=json.loads((D/'REGISTER.json').read_bytes())
    assert first==volumes.register(where)
    books=first['books']
    used={i:[] for i in books}
    body={i:volumes.book((where/(i+'.txt')).read_bytes()) for i in books}
    for plan in first['streams']:
        for p in plan['pieces']:
            used[str(p['title'])].append((p['lo'],p['hi']))
    streams=[]
    for i,plan in enumerate(first['streams']):
        segments=[]
        buf=bytearray()
        for p in plan['pieces']:
            item=str(p['title'])
            raw=body[item]
            lo=(4*i+1)*len(raw)//8+p['lo']-(2*i+1)*len(raw)//4
            hi=lo+p['hi']-p['lo']
            assert 0<=lo<hi<=len(raw)
            assert all(hi<=left or right<=lo for left,right in used[item])
            used[item].append((lo,hi))
            seq=raw[lo:hi]
            segments.append(dict(title=p['title'],lo=lo,hi=hi,t=len(buf),digest=volumes.sha(seq)))
            buf.extend(seq)
        assert len(buf)==196608
        streams.append(dict(pieces=segments,stream_sha256=volumes.sha(buf)))
    return dict(books=books,streams=streams)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(register(Path(sys.argv[1])),sort_keys=True,indent=1))
