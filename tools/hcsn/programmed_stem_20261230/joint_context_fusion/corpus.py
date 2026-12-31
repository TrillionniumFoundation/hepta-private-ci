"""Public sources used only as inert UTF-8 byte arrays. Never execute or import corpus content."""
from pathlib import Path
from hashlib import sha256
import json,sys,urllib.request,re,time

D=Path(__file__).resolve().parent
URLS={
 'c':['https://raw.githubusercontent.com/git/git/v2.47.1/diff.c',
      'https://raw.githubusercontent.com/sqlite/sqlite/version-3.47.0/src/select.c'],
 'xml':['https://raw.githubusercontent.com/unicode-org/cldr/release-46/common/main/zh.xml',
        'https://raw.githubusercontent.com/unicode-org/cldr/release-45/common/main/zh.xml'],
 'standard':['https://www.rfc-editor.org/rfc/rfc9110.txt',
             'https://www.rfc-editor.org/rfc/rfc9000.txt'],
 'prose':['https://www.gutenberg.org/cache/epub/17489/pg17489.txt',
          'https://www.gutenberg.org/cache/epub/17493/pg17493.txt']}
STEP=4096
N=36*STEP
FIRST=2*STEP
LIMIT=4_000_000
ORDER=list(URLS)
word=re.compile(r'\b[^\W\d]\w{3,31}\b')
def sha(raw):
    return sha256(raw).hexdigest()
def compact(x):
    return json.dumps(x,separators=(',',':'),sort_keys=True).encode()
def tokens(data):
    txt=data.decode('utf-8','surrogateescape')
    length=[0]
    for u in txt:length.append(length[-1]+len(u.encode('utf-8','surrogateescape')))
    assert length[-1]==len(data)
    return [(length[t.start()],length[t.end()])for t in word.finditer(txt)]
def valid(data):
    return FIRST+N+9*STEP<=len(data)<LIMIT
def get(work,pinned=None):
    work.mkdir(exist_ok=True)
    specs={}
    corpora={}
    for k,urls in URLS.items():
        p=work/(k+'.bytes')
        if pinned:
            urls=[pinned[k]['url']]
            assert urls[0]in URLS[k]
        if p.exists():
            data=p.read_bytes()
            if pinned:url=pinned[k]['url']
            else:url=(work/(k+'.url')).read_text()
            assert url in urls
        else:
            data=None
            for url in urls:
                for _ in range(3):
                    try:
                        with urllib.request.urlopen(url,timeout=45)as f:
                            assert f.geturl()==url and f.status==200
                            b=f.read(LIMIT)
                        if valid(b):data=b
                        break
                    except (OSError,AssertionError):time.sleep(1.)
                if data is not None:break
            if data is None:raise RuntimeError(k+' unavailable or too small')
            if pinned:assert sha(data)==pinned[k]['sha256']
            (work/(k+'.url')).open('x').write(url)
            p.open('xb').write(data)
        assert valid(data)
        specs[k]=dict(url=url,length=len(data),sha256=sha(data))
        if pinned:assert specs[k]==pinned[k]
        corpora[k]=(data,tokens(data))
    return specs,corpora

def slices():
    layout={name:[(name,FIRST,N)]for name in ORDER}
    # Nine non-overlapping four-source rounds. Never expose the cuts to a predictor.
    layout['switch']=[(name,FIRST+N+j*STEP,STEP) for j in range(9)for name in ORDER]
    return layout

def prepare(work,prior=None):
    specs,sources=get(work,None if prior is None else prior['sources'])
    used={name:[] for name in ORDER}
    plan=dict(sources=specs,streams={})
    streams={}
    for tag,recipe in slices().items():
        data=bytearray()
        marks=[]
        segments=[]
        last={}
        for name,lo,size in recipe:
            hi=lo+size
            raw,words=sources[name]
            assert 0<=lo<hi<=len(raw)
            assert all(hi<=a or lo>=b for a,b in used[name])
            used[name].append((lo,hi))
            begin=len(data)
            part=raw[lo:hi]
            data.extend(part)
            segments.append(dict(start=begin,source=name,lo=lo,hi=hi,sha256=sha(part)))
            for a,b in words:
                if not lo<=a<b<=hi:continue
                key=raw[a:b]
                t=begin+a-lo
                assert data[t:t+b-a]==key
                gap=t-last[key]if key in last else None
                marks.append(dict(target=t,width=len(key),gap=gap,mode='first'if gap is None else 'recent'if gap<=1024 else 'distant'))
                last[key]=t
        assert len(data)==N
        plan['streams'][tag]=dict(segments=segments,length=N,sha256=sha(data),spans=len(marks),
           counts={kind:sum(row['mode']==kind for row in marks)for kind in ('first','recent','distant')},
           marks_sha256=sha(compact(marks)))
        streams[tag]=bytes(data),marks
    if prior:assert plan==prior
    return plan,streams
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    file=D/'REGISTER.json'
    reg,_=prepare(Path(sys.argv[1]),json.loads(file.read_bytes()) if file.exists()else None)
    print(json.dumps(reg,indent=1,sort_keys=True))
