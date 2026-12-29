import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'causal_adaptive_20261229'
sys.path.insert(0,str(BASE))
import adapt
from adapt import check,checked,save


def offsets(raw,marker):
    hits=[m.start() for m in re.finditer(rb'\*\*\* *'+marker+rb' OF (?:THIS |THE )?PROJECT GUTENBERG',raw.upper())]
    check(len(hits)==1,'book marker')
    return hits[0]


def ranges(raw):
    start=offsets(raw,b'START')
    end=offsets(raw,b'END')
    n=len(raw)
    regions=[n*i//100 for i in (25,45,65,85)]
    previous=[(n//10,n//10+513),(3*n//20,3*n//20+513)]
    previous+=[(n*i//10,n*i//10+4610) for i in range(2,10)]
    check(all(start+256<=k<k+4610<=end for k in regions),'boundary')
    check(all(b<=k or k+4610<=a for a,b in previous for k in regions),'overlap')
    check(all(b-a>=4610 for a,b in zip(regions,regions[1:])),'duplicate')
    old=9*n//10
    return dict(start=start,end=end,new_offsets=regions,original_fourth_start=old,
                old_support_clear=old+2049<=end,old_query_clear=old+4610<=end,
                old_query_after_end=old+2561>=end)


def windows(data):
    def chunk(k):
        return [data[j:j+65] for j in range(k,k+2048,64)]
    for k in ranges(data)['new_offsets']:
        yield chunk(k),chunk(k+2561)


def boundary(folder):
    rows={}
    for doc in checked():
        raw=(folder/doc['file']).read_bytes()
        check(hashlib.sha256(raw).hexdigest()==doc['sha256'],'book')
        rows[doc['id']]=ranges(raw)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('books',type=Path)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    info=boundary(args.books)
    if args.out:
        for row in (ROOT/'LOCK.sha256').read_text().splitlines():
            h,name=row.split()
            check(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,'seal')
        check(info==json.loads((ROOT/'bounds.json').read_bytes()),'inventory')
        adapt.windows=windows
        adapt.run(args.books,args.out)
    else:
        print(json.dumps(info,indent=2))
