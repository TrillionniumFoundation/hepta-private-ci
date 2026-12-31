"""Retrieve public non-English works for byte prediction."""
from pathlib import Path
from hashlib import sha256
import json,sys,time,urllib.request
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_books'))
from acquire import book
BOOKS=(11940,52484,55752)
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

