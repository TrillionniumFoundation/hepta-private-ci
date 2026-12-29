"""Sealed primary test. Requires all sources in the registered order."""
import argparse
import hashlib
import json
import tempfile
import time
from editor import HERE,Path,Native,check,digest,save,Family,evaluate,summary

REG=HERE.parent/'causal_books_20261229'/'SOURCES.json'


def checked():
    for line in (HERE/'LOCK.sha256').read_text().splitlines():
        fingerprint,file=line.split()
        check(hashlib.sha256((HERE/file).read_bytes()).hexdigest()==fingerprint,'seal '+file)
    manifest=json.loads(REG.read_bytes())
    books=manifest['books']
    n=manifest['book_count']
    check(n>=12 and all(len({b[k] for b in books})==len(books)==n
                       for k in ('id','author','file','sha256')),'panel')
    return books


def run(root,out):
    books=checked()
    start=time.monotonic()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        f=Family(op)
        trials={}
        for r in books:
            name=r['id']
            check(r['file']==name+'.txt' and name.startswith('pg') and name[2:].isdigit() and
                  r['gutenberg_id']!=11 and r['language']=='en' and r['year']<1920,'source')
            raw=(root/r['file']).read_bytes()
            check(hashlib.sha256(raw).hexdigest()==r['sha256'] and len(raw)==r['bytes'],'book')
            trials[name]=evaluate(f,op,raw)
            save(out/(name+'.json'),trials[name])
            print(name,round(time.monotonic()-start,3),flush=True)
        stats=summary(list(trials.values()))
        receipt=dict(size='0.1B',keys=digest(f.h),books=list(trials),
                     parents={k:digest(w) for k,w in f.parents.items()},
                     manifest=hashlib.sha256(REG.read_bytes()).hexdigest(),
                     results={k:hashlib.sha256((out/(k+'.json')).read_bytes()).hexdigest() for k in trials},
                     stats=stats,hia=op.report,seconds=time.monotonic()-start)
        save(out/'report.json',receipt)
        print(json.dumps(stats,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    run(args.directory,args.out)
