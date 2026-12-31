"""Retrieve six immutable UTF-8 editions and register two disjoint, long byte streams."""
from pathlib import Path
from hashlib import sha256
import json,sys,time,urllib.request
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_books'))
from acquire import book
BOOKS=(1404,3207,3300,6342,52487,24226)
sha=lambda b:sha256(b).hexdigest()

def acquire(where):
    where.mkdir(exist_ok=True)
    records={}
    for item in BOOKS:
        url=f'https://www.gutenberg.org/cache/epub/{item}/pg{item}.txt'
        p=where/(str(item)+'.txt')
        if p.exists():raw=p.read_bytes()
        else:
            time.sleep(2)
            with urllib.request.urlopen(url,timeout=65) as f:
                assert f.status==200 and f.geturl()==url
                raw=f.read(7000001)
            assert len(raw)<7000001
            book(raw)
            with p.open('xb') as f:f.write(raw)
        body=book(raw)
        assert len(body)>131072
        records[str(item)]=dict(url=url,bytes=len(raw),payload=len(body),sha256=sha(raw),body_sha256=sha(body))
    return records

def register(where):
    locked=acquire(where)
    flows=[]
    lengths=[8192,4096,12288,8192]
    orders=[[0,4,1,5,3,2],[5,4,2,3,0,1],[2,4,5,0,1,3],[4,3,2,1,5,0]]
    for i in range(2):
        stream=[]
        rolling=bytearray()
        for j,group in enumerate(orders if not i else [list(reversed(g)) for g in reversed(orders)]):
            for index in group:
                ident=BOOKS[index]
                content=book((where/(str(ident)+'.txt')).read_bytes())
                start=len(content)*(2*i+1)//4+sum(lengths[:j])
                hi=start+lengths[j]
                assert hi<=len(content) and len(content)//4>sum(lengths)
                assert not stream or ident!=stream[-1]['title']
                piece=content[start:hi]
                stream.append(dict(title=ident,lo=start,hi=hi,t=len(rolling),digest=sha(piece)))
                rolling.extend(piece)
        assert len(rolling)==196608
        flows.append(dict(pieces=stream,stream_sha256=sha(rolling)))
    return dict(books=locked,streams=flows)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(register(Path(sys.argv[1])),sort_keys=True,indent=1))
