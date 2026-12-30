"""Compile a canonical numeric model once. Runtime never opens the source data."""
from pathlib import Path
import sys,base64,zlib,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from kernel import seal,read,sha,parse,pack,need
def compile_image(source):
    h=parse((D.parent/'fact_feedback'/'all_confirmed.json').read_bytes())
    raw=zlib.decompress(base64.b64decode(h['zlib_f32'],validate=True))
    assert sha(raw)==h['sha256']=='cd693e446d78061787761cfe8467e4a26f972a34342a68abec94c9161fa2bfbc'
    if source.is_dir():
        sys.path.insert(0,str(D.parent/'fact_names'))
        from assign import direct
        q=parse((source/'questions.json').read_bytes())
        g=parse((source/'batch.json').read_bytes())
        ref=parse((D.parent/'fact_names'/'PROPOSALS.json').read_bytes())
        a,b,_,_=direct(q)
        need(sha(pack(q))==ref['questions'] and sha(pack(g))==ref['requests'] and sha(pack(b))==ref['program'])
        return seal(a+b,g,raw)
    data=parse(source.read_bytes())
    need(set(data)=={'prior','groups'})
    return seal(data['prior'],data['groups'],raw)
if __name__=='__main__':
    inp,out=map(Path,sys.argv[1:])
    blob=compile_image(inp)
    p,g,head,b=read(blob)
    if out.exists():need(out.read_bytes()==blob)
    else:
        with out.open('xb') as f:f.write(blob)
    print(pack(dict(id=sha(blob),bytes=len(blob),entities=len(b.lex.labels),rows=len(b.parent),
                   groups=len(g),head=sha(head),lex=b.lex.digest)).decode())
