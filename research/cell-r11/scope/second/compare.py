"""Compare two inventories without modifying a working repository."""
import json,csv,hashlib,gzip,sys
from pathlib import Path
def snapshot(p):
    refs={r[1][11:]:r[0]for r in map(str.split,(p/'current.tsv').read_text().splitlines())}
    totals=json.loads((p/'totals.json').read_bytes())
    stats=json.loads((p/'data/summary.json').read_bytes())
    assert len(refs)==stats['heads_total']
    for file in ['current.tsv','data/heads.csv.gz']:
        assert totals['digests'][file]==hashlib.sha256((p/file).read_bytes()).hexdigest()
    with gzip.open(p/'data/heads.csv.gz','rt')as f: rows=list(csv.DictReader(f))
    assert {x['branch']:x['sha']for x in rows}=={k:h for k,h in refs.items()if 'hia' not in k.lower()}
    assert len(rows)==stats['heads'] and len({x['tree'] for x in rows})==stats['root_trees']
    assert len({x['sha'] for x in rows})==stats['commits']
    with gzip.open(p/'data/bindings.csv.gz','rt')as f:links=list(csv.DictReader(f))
    assert {r['branch']for r in links}=={x['branch']for x in rows}
    assert stats['coexist']==[[sum(bool(x[a] and x[b])for x in links)for a in stats['keys']]for b in stats['keys']]
    return refs
def sets(d,key,name):
    with gzip.open(d/name,'rt')as f:return {r[key]for r in csv.DictReader(f)}
root=Path(__file__).resolve().parent
a,b=snapshot(root.parent),snapshot(root)
new,removed=set(b)-set(a),set(a)-set(b)
changed={k for k in set(a)&set(b) if a[k]!=b[k]}
assert (len(new),len(removed),len(changed))==(8,147,5)
assert not any('hia' in k.lower() for k in new|removed|changed)
assert a['main']==b['main']
lines=[[k,a.get(k,''),b.get(k,'')]for k in sorted(new|removed|changed)]
if '--write' in sys.argv:
    with (root/'changed.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['head','first','second']);w.writerows(lines)
assert list(csv.reader((root/'changed.csv').open()))[1:]==lines
if len(sys.argv)==3:
    for key,name,expect in [('oid','sources.csv.gz',(472,592,92364)),('oid','data/objects.csv.gz',(561,1145,233025)),('path','data/paths.csv.gz',(50,1107,213015))]:
        x,y=[sets(Path(d),key,name)for d in sys.argv[1:]]
        values=(len(x-y),len(y-x),len(x|y))
        print(name,values)
        assert values==expect
print('Both snapshots and 160 reference differences verified.')
