"""Re-use both physical edit stages exactly. Change only the source list and positions."""
from pathlib import Path
import json
import argparse
import hashlib
import re
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'causal_adaptive_20261229'
sys.path.insert(0,str(OLD))
import adapt
from check import inspect
from adapt import check,save
FROZEN=adapt.checked
REGISTER=ROOT.parent/'causal_reserve_20261229'/'SOURCES.json'


def checked_reserve():
    old=FROZEN()
    books=json.loads(REGISTER.read_bytes())['books']
    check(len(books)>=18,'minimum authors')
    for k in ('id','author','sha256'):
        check(len({r[k] for r in books+old})==len(books)+len(old),'no author or work overlap')
    for r in books:
        check(r['id']=='pg'+str(r['gutenberg_id']) and r['file']==r['id']+'.txt' and
              r['gutenberg_id']!=11 and 'carroll' not in r['author'].lower() and
              r['year']<1920 and r['language']=='en','source')
    return books


def bounds(raw):
    def marker(tag):
        pos=[m.start() for m in re.finditer(rb'\*\*\* *'+tag+rb' OF (?:THIS |THE )?PROJECT GUTENBERG',raw.upper())]
        check(len(pos)==1,'marker '+str(tag))
        return pos[0]
    i=raw.index(b'\n',marker(b'START'))+1
    end=marker(b'END')
    check(end-i>=80000,'body')
    points=[i+(end-i)*p//100 for p in (25,45,65,85)]
    check(points[0]>=i and points[-1]+4610<=end and
          all(a+4610<=b for a,b in zip(points,points[1:])),'disjoint')
    return dict(body_start=i,body_end=end,starts=points)


def samples(data):
    def chunk(k):
        return [data[j:j+65] for j in range(k,k+2048,64)]
    for t in bounds(data)['starts']:
        yield chunk(t),chunk(t+2561)


def selection(folder):
    answer={}
    for r in checked_reserve():
        raw=(folder/r['file']).read_bytes()
        check(hashlib.sha256(raw).hexdigest()==r['sha256'] and len(raw)==r['bytes'],'hash')
        answer[r['id']]=bounds(raw)
    return answer


def seal():
    for line in (ROOT/'LOCK.sha256').read_text().splitlines():
        h,name=line.split()
        check(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,'seal '+name)


def describe(folder):
    panel,s=inspect(folder,[r['id'] for r in checked_reserve()])
    n=len(panel)
    rng=np.random.default_rng(29122026)
    draws=rng.integers(n,size=(20000,n))
    result={}
    for m in adapt.PRIORITIES:
        models=[r[-1][m]['methods'] for r in panel.values()]
        row={}
        for k in ('reset','coarse','last','bayes'):
            diffs=np.array([z['local']['nll']-z[k]['nll'] for z in models])
            means=np.mean(diffs[draws],axis=1)
            row[k]=dict(**s[m]['comparisons'][k],percentiles=np.quantile(means,[.025,.975]).tolist())
        result[m]=dict(means=s[m]['means'],paired=row,primary=s[m]['primary'],secondary=s[m]['secondary'])
    result.update(inner=s['inner'],outer=s['outer'],interaction=s['interaction'])
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=('register','execute','review'))
    p.add_argument('--books',type=Path)
    p.add_argument('--out',type=Path,default=ROOT/'results')
    args=p.parse_args()
    if args.mode=='register':
        print(json.dumps(selection(args.books),indent=2))
    else:
        seal()
        if args.mode=='execute':
            check(selection(args.books)==json.loads((ROOT/'bounds.json').read_bytes()),'ranges')
            adapt.windows=samples
            adapt.checked=checked_reserve
            adapt.run(args.books,args.out)
        else:
            print(json.dumps(describe(args.out),indent=2))
