"""Independent exact-match counts. No windows are exported. No change to scoring."""
import hashlib,json,sys
from pathlib import Path
def need(x,name):
    if not x:raise ValueError(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def observed(first,others,pins,limits):
    raw=first.read_bytes()
    need(len(raw)==174311 and sha(raw)=='01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e','edition')
    b=limits.read_bytes()
    need(sha(b)=='ce4f84aee0ac357cf7d5fc80ab296a40434966ba2af4d3c404336d02060cf9ed','ranges')
    chapters=json.loads(b)
    need(len(chapters)==12 and all(r-l==n for _,l,r,n in chapters),'offsets')
    train=[raw[l:r] for _,l,r,n in chapters[:8]]
    bb=pins.read_bytes()
    need(sha(bb)=='7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a','editions')
    out=[]
    for n,size,pin,l,r in json.loads(bb):
        book=(others/('pg%d.txt'%n)).read_bytes()
        need(len(book)==size and sha(book)==pin,'external')
        offset=l+(r-l-32769)//2
        segment=book[offset:offset+32769]
        ids=[]
        for k in range(512):
            w=segment[64*k:64*k+65]
            need(len(w)==65,'window')
            counts=[ch.count(w) for ch in train]
            if sum(counts):ids.append(dict(block=k,group=k//8,matching_chapters=[j+1 for j,m in enumerate(counts)if m]))
        out.append(dict(id=n,offset=offset,segment=sha(segment),matched=ids))
    return out
if __name__=='__main__':
    print(json.dumps(observed(*map(Path,sys.argv[1:])),separators=(',',':'),sort_keys=True))
