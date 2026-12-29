"""Read public assembly as inert text, retaining only masked-comparison events."""
from pathlib import Path
from difflib import SequenceMatcher
import hashlib
import json
import sys

HERE=Path(__file__).resolve().parent
LANG=HERE.parent/'causal_language_20261229'
CTX=HERE.parent/'causal_context_20261229'
sys.path.insert(0,str(CTX))
from hierarchy import events,check

META=json.loads((HERE/'sources.json').read_bytes())
COHORTS=('train','select','test')


def save(path,data):
    with path.open('x') as f:
        json.dump(data,f,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        f.write('\n')


def old():
    return {name:rows for p in (LANG/'development.json',LANG/'evaluation.json',CTX/'panel.json')
            for name,rows in json.loads(p.read_bytes()).items()}


def masked(rows):
    return tuple(j for _,j,_ in rows)


def similarity(a,b):
    # Compare only context sequences. A target value never influences selection.
    if min(len(a),len(b))<1:
        return 0.
    f=SequenceMatcher(None,a,b,autojunk=False)
    span=max(block.size for block in f.get_matching_blocks())
    return max(f.ratio(),SequenceMatcher(None,b,a,autojunk=False).ratio(),
               span/min(len(a),len(b)))


def clean(input_rows,known):
    kept,audit={},{}
    for key,rows in input_rows.items():
        if rows is None or len(rows)<8:
            audit[key]=dict(status='unsupported' if rows is None else 'short',
                            comparisons=None if rows is None else len(rows))
            continue
        pattern=masked(rows)
        best,ref=max((similarity(pattern,other),name) for name,other in known.items()
                     if len(other)>=8)
        keep=best<.80
        if keep:
            kept[key]=rows
            known[key]=pattern
        audit[key]=dict(status='kept' if keep else 'near',comparisons=len(rows),
                        closest=ref,score=best)
    return kept,audit


def read(group,folder):
    panel={}
    for key,blob,n in META['cohorts'][group]['files']:
        raw=(folder/(blob+'.hepta')).read_bytes()
        check(len(raw)==n and hashlib.sha1(b'blob '+str(n).encode()+b'\0'+raw).hexdigest()==blob,
              'source '+key)
        try:
            panel[key]=events(raw.decode('utf-8'))
        except ValueError:
            panel[key]=None
    return panel


def extract(groups,folder,dest):
    legacy=old()
    check(len(legacy)==83,'previous files')
    known={'previous/'+k:masked(rows) for k,rows in legacy.items()}
    for group in groups:
        data=read(group,folder)
        keep,why=clean(data,known)
        for label,value in [('events',keep),('audit',why)]:
            path=dest/(group+'-'+label+'.json')
            if path.is_file():
                check(json.loads(path.read_bytes())==value,'collision')
            else:
                save(path,value)
        print(group,len(data),len(keep),sum(map(len,keep.values())))
    return known


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--test',action='store_true')
    args=ap.parse_args()
    args.out.mkdir(exist_ok=True)
    extract(COHORTS if args.test else COHORTS[:2],args.folder,args.out)
