"""Download only the selected official plain-text editions, preserve bytes, log identities."""
import hashlib,json,urllib.request,sys,time,re
from pathlib import Path
IDS=(12,1342,84,2009,1661,2701)
def sha(x):return hashlib.sha256(x).hexdigest()
def book(data):
    data.decode('utf-8-sig',errors='strict')
    start=list(re.finditer(rb'(?im)^\*\*\* START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK [^\n]*\*\*\* *\r?\n',data.removeprefix(b'\xef\xbb\xbf')))
    end=list(re.finditer(rb'(?im)^\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK [^\n]*\*\*\* *\r?$',data))
    if not len(start)==len(end)==1:raise ValueError((len(start),len(end)))
    off=start[0].end()+(3 if data.startswith(b'\xef\xbb\xbf') else 0)
    body=data[off:end[0].start()]
    if len(body)<65537:raise ValueError(len(body))
    return body

def acquire(folder,expected=None):
    folder.mkdir(exist_ok=True)
    records={}
    for i in IDS:
        path=folder/(str(i)+'.txt')
        url=f'https://www.gutenberg.org/cache/epub/{i}/pg{i}.txt'
        if path.exists():raw=path.read_bytes()
        else:
            time.sleep(2)
            with urllib.request.urlopen(url,timeout=50) as r:
                if r.status!=200 or r.geturl()!=url:raise ValueError(i)
                raw=r.read(4000001)
            if not 65537<len(raw)<=4000000:raise ValueError(i)
            with path.open('xb') as fp:fp.write(raw)
        body=book(raw)
        row=dict(source=url,size=len(raw),file=sha(raw),bytes=len(body),book=sha(body))
        if expected and row!=expected[str(i)]:raise ValueError(i)
        records[str(i)]=row
        print(i,len(raw),sha(raw),len(body),file=sys.stderr,flush=True)
    return records

if __name__=='__main__':
    print(json.dumps(acquire(Path(sys.argv[1]),json.loads((Path(__file__).parent/'BOOKS.json').read_bytes())),
                     sort_keys=True,indent=1))
