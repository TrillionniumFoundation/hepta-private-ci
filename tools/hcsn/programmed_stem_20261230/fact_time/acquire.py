"""Prepare two detached channels; the reader never needs this file or the raw dataset."""
import sys,json,hashlib,urllib.request,random
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_path'))
from data import inputs,put,COMMIT
F='MQuAKE-T.json'
L=8889248
H='afd89d0c8fe5e304f771bad88cc0ced611278fe0'
def validation(b):
    assert len(b)==L and hashlib.sha1(b'blob '+str(L).encode()+b'\0'+b).hexdigest()==H
    x=json.loads(b)
    assert len(x)==1868
    return x
def detached(rows):
    edges,q=inputs(rows)
    g=sorted({tuple(inputs([x])[0]) for x in rows})
    random.Random(42773).shuffle(g)
    assert g and all(g) and q and all(len(x['questions'])==3 for x in rows)
    assert sorted({t for group in g for t in group})==edges
    return g,q
def save(folder,g,q):
    folder.mkdir(exist_ok=True)
    for k,v in [('batch',g),('questions',q)]:
        put(folder/(k+'.json'),json.dumps(v,separators=(',',':'),ensure_ascii=False).encode()+b'\n')
def run(data,folder):
    data.mkdir(exist_ok=True)
    f=data/F
    if f.exists():b=f.read_bytes()
    else:
        with urllib.request.urlopen('https://raw.githubusercontent.com/princeton-nlp/MQuAKE/'+COMMIT+'/datasets/'+F,timeout=90) as req:
            b=req.read(L+1)
    rows=validation(b)
    put(f,b)
    g,q=detached(rows)
    save(folder,g,q)
    print(hashlib.sha256(b).hexdigest(),len(q),len(g))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*map(Path,sys.argv[1:]))
