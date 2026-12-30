"""CF6334 owner projects universal order and fixed update banks. No reference answers."""
import sys,json,time
from pathlib import Path
from hashlib import sha256
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_views as src
from mq_runner import check,file
def order():
    return sorted(range(9171*3),key=lambda i:src.rank('public-order-seven','one-question',i))
def dump(p,s):
    with p.open('x') as f:json.dump(s,f,separators=(',',':'),sort_keys=True)
    return file(p)
def prepare(data,out):
    t=time.monotonic()
    out.mkdir(mode=0o700)
    check(file(src.__file__)=='aae367c5727d8440de9d4f8c686a6b2235f18300e1ba696c1bb68e40e930e197'
          and file(src.mq_pq.__file__)=='42f62f6e9c27df3f0ebee906b0db236cea1f521841f360f31116ba63bf066da4','reader')
    graph=src.old_graph(data)
    names,_=src.old_names(data)
    m={}
    m['base']=dump(out/'base.json',[graph,names])
    for k in src.K:
        bank=src.edits(data,k)
        profile={n:list(v) for n,v in src.edit_names(data,k).items()}
        m[str(k)]=dump(out/(str(k)+'.json'),[bank,profile])
    rows=src.project(data,['questions'])
    questions=[q for r in rows for q in r['questions']]
    check(len(questions)==27513,'extent')
    m['queries']=dump(out/'queries.json',[questions[j] for j in order()])
    seal=dict(blobs=m,program=file(__file__),source=src.mq_pq.PINS['CF6334'][1],
        time=time.monotonic()-t)
    return dict(pin=dump(out/'owner.json',seal),receipt=seal)
if __name__=='__main__':
    print(json.dumps(prepare(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
