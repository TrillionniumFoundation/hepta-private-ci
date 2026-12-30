"""Temporal transfer with the frozen English parser and two read-only knowledge bases."""
from pathlib import Path
import json,sys,time
from hashlib import sha1
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_runner as r
import mq_expand as wide
from mq_runner import mem,facts,hia,check,file
LOCK={"hia_q38.py":"98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268","mq_english.py":"16deb7d43a6957e3b1cd1060d98ac07d1e3ae7b560d8a7e9ae2027ab5bfc0f36","mq_facts.py":"9e91d29f9031279612de7d31a493c3e5fccf8142ac4f027fdd1206a63055e7cf","mq_memory.py":"f436969cd66bb93a26b0c1208985ef33e13fca5462db2258cd39f868f0855dc3","mq_runner.py":"33328bfc1c8f16aa31ab0fcb937edc0753be52bb07a5b9e9b6f1dcb93c681922"}
PIN='afd89d0c8fe5e304f771bad88cc0ced611278fe0'
def load(path):
    b=path.read_bytes()
    check(len(b)==8889248 and sha1(b'blob %d\0'%len(b)+b).hexdigest()==PIN,'blob')
    items=json.loads(b)
    check(len(items)==len({i['case_id'] for i in items})==1868,'extent')
    check(all(len(i['questions'])==3 and len(i['requested_rewrite'])==1 for i in items),'shape')
    check(len({tuple(i['questions']) for i in items})==1868,'distinct questions')
    check(len({tuple(map(tuple,i['orig']['triples'])) for i in items})==1868,'distinct chains')
    return items

class Same:
    """Only the parser called on the questions. No access to a graph with the new target."""
    def __init__(self,cache):
        self.saved=iter(cache)
    def parse(self,q):
        return next(self.saved)
def augment(origin,names,cf):
    new=origin.copy();aliases=names.copy()
    extra,vocab,_=wide.supplement(cf)
    for k,v in extra.items():
        if k not in new and len(v)==1:new[k]=v
    for k,v in vocab.items():
        if k not in aliases and len(v)==1:aliases[k]=v
    return new,aliases

def capture(src,cf,out):
    check(r.sources()==LOCK,'frozen')
    out.mkdir(mode=0o700)
    t=time.monotonic()
    items=load(src)
    table,names,rels=facts.graph(items)
    union,meta=augment(table,names,cf)
    engine=hia.CarryNative()
    base=mem.Parent(table,engine)
    extended=mem.Parent(union,engine)
    for p,g in ((base,table),(extended,union)):
        check(all(p.get(k)==mem.single(v) for k,v in g.items()),'prior graph')
    parser=r.english.Parser(names,table,base)
    stats=[Counter(),Counter()]
    with (out/'outputs.jsonl').open('x') as f:
        for c in items:
            tasks=[parser.parse(q) for q in c['questions']]
            pair=[r.run_world(c,Same(tasks),p,v,stats[i]) for i,(p,v) in enumerate(((base,names),(extended,meta)))]
            check([s['parse'] for s in pair[0]['english']]==[s['parse'] for s in pair[1]['english']],'query identity')
            f.write(json.dumps(pair,sort_keys=True)+'\n')
    check(base.start==base.fingerprint() and extended.start==extended.fingerprint(),'restored')
    m=dict(file=file(src),extra=file(cf),program=file(Path(__file__)),extra_script=file(Path(wide.__file__)),
        freeze=r.sources(),native=hia.ELF,english_unseen_relations=sorted(set(rels)-set(parser.lex)),
        cases=len(items),questions=sum(len(c['questions']) for c in items),old_keys=len(table),
        augmented_keys=len(union),ambiguous=sum(len(v)!=1 for v in table.values()),
        parent=[base.start,extended.start],stats=stats,native_calls=engine.calls,
        predictions=file(out/'outputs.jsonl'),gpu=False,seconds=time.monotonic()-t)
    with (out/'seal.json').open('x') as f:json.dump(m,f,sort_keys=True)
    return dict(pin=file(out/'seal.json'),capture=m)
def evaluate(src,out,pin):
    check(file(out/'seal.json')==pin,'seal')
    m=json.loads((out/'seal.json').read_bytes())
    check(m['file']==file(src) and m['program']==file(Path(__file__)) and
          m['freeze']==r.sources()==LOCK and m['predictions']==file(out/'outputs.jsonl'),'receipt')
    items=load(src)
    results=[]
    for j in range(2):
        with (out/'outputs.jsonl').open() as f:
            results.append(r.grade(items,(json.loads(v)[j] for v in f)))
    y=results[0]['outputs']
    success=all(y['full'][k]>y[old][k] for k in ('exact','all') for old in ('parent','terminal'))
    return dict(pin=pin,primary=results[0],supplement=results[1],
        passes=success and all(not a['conflict'] and a['revoked']==len(items) for a in m['stats']))
if __name__=='__main__':
    if sys.argv[1]=='capture':q=capture(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=='grade':q=evaluate(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    else:raise ValueError('mode')
    print(json.dumps(q,sort_keys=True,indent=1))
