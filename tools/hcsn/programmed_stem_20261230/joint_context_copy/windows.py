"""Build mixed records with random data, and tokenize a public source as plain text."""
from pathlib import Path
from hashlib import sha256
import sys,io,json,os,tokenize,re,keyword
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import release
sha=lambda b:sha256(b).hexdigest()
MODES=['exact','style','space','near_key','scope','replace','late','latest']
GAPS=[48,64,97,191,383,767,1024,1153]
LENGTHS=[8,16,24,32]
def schedule():
    rows=[(mode,gap,width) for _ in range(2) for mode in MODES for gap in GAPS for width in LENGTHS]
    rows.extend(('evict',383,width) for _ in range(8) for width in LENGTHS)
    # Fixed permutation. gcd(197,544)=1.
    assert len(rows)==544
    return [rows[(197*j+97)%len(rows)] for j in range(len(rows))]
def create():
    def draw(n,lo):return bytes(lo+(k&15) for k in os.urandom(n))
    rows=[]
    for _,_,n in schedule():rows.append(b' '.join([b'k'+draw(6,97),draw(n,65),draw(n,65)]))
    return b''.join(x+b'\n' for x in rows)
def pad(text,n):return (text*((n+len(text)-1)//len(text)))[:n]

def construct(random):
    rows=random.splitlines()
    assert len(rows)==544
    stream=bytearray()
    cases=[]
    keys=set()
    words=set()
    for row,(mode,gap,n) in zip(rows,schedule(),strict=True):
        key,first,second=row.split()
        assert re.fullmatch(rb'k[a-p]{6}',key) and key not in keys
        keys.add(key)
        for value in (first,second):
            assert re.fullmatch(rb'[A-P]+',value) and len(value)==n and value not in words
            words.add(value)
        prefix=key+b' = '
        if mode=='latest':
            stream.extend(prefix+second+b' | ')
        stream.extend(prefix)
        pos=len(stream)
        stream.extend(first)
        query=prefix
        wanted=first
        if mode=='style':query=key+b'\t: '
        if mode=='space':query=key+b' =   '
        if mode=='near_key':query=key[:-1]+b'z = '
        if mode in ('near_key','scope','replace'):wanted=second
        if mode=='late':wanted=first[:-1]+bytes([65+((first[-1]-65+1)%16)])
        extras=b' '
        if mode=='evict':
            extras+=b''.join(('e%02d=x '%j).encode() for j in range(17))
        sep=b'\n' if mode=='scope' else b' '
        remain=gap-n-len(query)-len(extras)-len(sep)
        assert remain>=0 and wanted!=b''
        stream.extend(extras+pad(b' . + - ',remain)+sep+query)
        assert len(stream)-pos==gap
        cases.append(dict(mode=mode,width=n,gap=gap,source=pos,target=len(stream)))
        stream.extend(wanted+b'\n')
    return bytes(stream),cases

def names(content):
    # Map Python token offsets (in Unicode characters) to absolute UTF-8 offsets.
    lines=content.splitlines(keepends=True)
    cumulative=[0]
    for line in lines:cumulative.append(cumulative[-1]+len(line))
    candidates=[]
    for item in tokenize.tokenize(io.BytesIO(content).readline):
        if item.type!=tokenize.NAME or keyword.iskeyword(item.string):continue
        token=item.string.encode()
        if not re.fullmatch(rb'[a-zA-Z_][a-zA-Z_0-9]{3,31}',token):continue
        line,col=item.start
        position=cumulative[line-1]+len(item.line[:col].encode())
        assert content[position:position+len(token)]==token
        candidates.append((position,token))
    last={}
    spans=[]
    for loc,tok in candidates:
        gap=loc-last[tok] if tok in last else None
        last[tok]=loc
        spans.append(dict(target=loc,width=len(tok),gap=gap,
                mode='first' if gap is None else 'recent' if gap<=1024 else 'distant'))
    return spans

def lock(work):
    values=(D/'RANDOM.txt').read_bytes()
    mixed,synthetic=construct(values)
    assert not len(mixed)%64
    releaseinfo=release.gather(work/'release')
    data=(work/'release/0.bytes').read_bytes()
    whole=names(data)
    code=data[:len(data)//64*64]
    marks=[z for z in whole if z['target']+z['width']<=len(code)]
    def describe(seq,items):
        desc=json.dumps(items,sort_keys=True,separators=(',',':')).encode()
        return dict(length=len(seq),sha256=sha(seq),count=len(items),marks_sha256=sha(desc))
    info=dict(values=sha(values),modes=MODES+['evict'],gaps=GAPS,lengths=LENGTHS,
              publication=releaseinfo,mixed=describe(mixed,synthetic),code=describe(code,marks))
    return info,{'mixed':(mixed,synthetic),'code':(code,marks)}
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    reg,_=lock(Path(sys.argv[1]))
    print(json.dumps(reg,sort_keys=True,indent=1))
