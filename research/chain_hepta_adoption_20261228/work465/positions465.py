"""Locate already observed exact matches, including overlapping start positions."""
from pathlib import Path
import hashlib,json,sys
def digest(b):return hashlib.sha256(b).hexdigest()
def get(path,key):
    b=Path(path).read_bytes()
    if digest(b)!=key:raise ValueError('input')
    return b
def scan(raw,chapter_ranges,x,offset):
    blocks={}
    loc={}
    for i in range(512):
        k=x[offset+64*i:offset+64*i+65]
        if len(k)!=65:raise ValueError('size')
        blocks.setdefault(k,[]).append(i)
    running=0
    for c,l,r,n in chapter_ranges[:8]:
        for j in range(n-64):
            k=raw[l+j:l+j+65]
            for i in blocks.get(k,[]):loc.setdefault(i,[]).append([c,j,running+j])
        running+=n-64
    return dict(domain=running,matches=loc)
def main(root,books):
    raw=get(root,'01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e')
    ranges=json.loads(get('ranges461.json','ce4f84aee0ac357cf7d5fc80ab296a40434966ba2af4d3c404336d02060cf9ed'))
    cases=json.loads(get('editions458.json','7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a'))
    rows=[]
    for k,n,h,l,r in cases:
        x=get(Path(books)/('pg%d.txt'%k),h)
        rows.append(dict(id=k,**scan(raw,ranges,x,(l+r-32769)//2)))
    return rows
if __name__=='__main__':print(json.dumps(main(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
