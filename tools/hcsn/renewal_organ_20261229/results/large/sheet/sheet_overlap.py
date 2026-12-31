"""Post-hoc patch overlap. No source catalogue, labels, score file, model or workbook required."""
import sys,json,hashlib
from pathlib import Path
from collections import Counter
def digest(b):return hashlib.sha256(b).hexdigest()
def overlap(outdir,freeze):
    data=(outdir/'seal.json').read_bytes()
    if digest(data)!=freeze:raise ValueError('stamp')
    seal=json.loads(data)
    data=(outdir/'private_results.json').read_bytes()
    if digest(data)!=seal['prediction_sha']:raise ValueError('rows')
    rows=json.loads(data)
    if len(rows)!=seal['n']:raise ValueError('count')
    other=[arm for arm in seal['attempts']if arm!='main']
    by={a:Counter()for a in other}
    n=Counter()
    for r in rows:
        if r['status']!='ok':
            n['parse_missing']+=1;continue
        n['ok']+=1
        full=r['arms']['main']['edits']
        actual={i:val for i,val in full}
        shared=[]
        n['main_nonempty']+=bool(full)
        for a in other:
            op=r['arms'][a]['edits']
            side={i:val for i,val in op}
            same=full==op
            if same:shared.append(a)
            different=sum(actual.get(k)!=side.get(k)for k in actual.keys()|side.keys())
            by[a].update(dict(equal=int(same),equal_saved=int(same and bool(full)),different_cells=different,
                              agree_no_edit=int(same and not full),different=int(not same),different_saved=int(not same and bool(full))))
        if full:
            n['same_somewhere']+=bool(shared)
            n['same_reset_or_reverse']+=bool(set(shared)&{'reset','reverse'})
            n['same_wide']+=bool(set(shared)&{'eager','unguarded','language'})
            n['same_nontext']+=bool(set(shared)&{'near','mute'})
            n['unique_excluding_limit']+=not bool(set(shared)-{'limit'})
    return dict(n=seal['n'],seal=freeze,nonempty_comparison=n,pairs=by)
if __name__=='__main__':
    print(json.dumps(overlap(Path(sys.argv[1]),sys.argv[2]),sort_keys=True))