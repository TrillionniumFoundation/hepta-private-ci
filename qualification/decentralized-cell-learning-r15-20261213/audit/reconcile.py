"""Check tips and archived summaries. With --digests, rebuild all roots from trusted local rows."""
import argparse,csv,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def load(name,cache):
    path=HERE/'updated'/(name+'_tips.csv')
    old=json.loads((HERE/'updated'/(name+'.json')).read_text())
    doc=json.loads((HERE/(name+'_all.json')).read_text())
    assert doc['manifest']==hashlib.sha256(path.read_bytes()).hexdigest()
    tips=list(csv.DictReader(path.open()))
    assert len(tips)==len({x['ref'] for x in tips})==doc['refs']
    assert len({x['tree'] for x in tips})==doc['roots']
    assert len({x['commit'] for x in tips})==doc['commits']
    assert sum(int(r['blobs']) for r in tips)==doc['file_occurrences']
    for k in ('head','main_files','commits','refs','trees','roots','blobs','file_occurrences'):
        assert doc[k]==old[k]
    assert doc['blobs']==doc['objects_read']==sum(doc['counts'].values())
    assert doc['main_files']==doc['main_paths_read']
    assert doc['unique_bytes']==sum(doc['sizes'].values())
    assert sorted(doc['per_prefix'])==['%02x'%j for j in range(256)]
    if cache is None:return
    with (cache/(name+'_digest.csv')).open() as f:
        rows={k:(int(n),h) for k,n,h in csv.reader(f)}
    assert len(rows)==doc['blobs'] and sum(v[0] for v in rows.values())==doc['unique_bytes']
    root=hashlib.sha256()
    prefix={k:hashlib.sha256() for k in doc['per_prefix']}
    for k,(n,h) in sorted(rows.items()):
        assert len(bytes.fromhex(k))==20 and len(bytes.fromhex(h))==32 and n>=0
        line=f'{k} {n} {h}\n'.encode()
        root.update(line)
        prefix[k[:2]].update(line)
    assert root.hexdigest()==doc['digest']
    assert {k:v.hexdigest() for k,v in prefix.items()}==doc['per_prefix']
    return rows

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    ap=argparse.ArgumentParser()
    ap.add_argument('--digests',type=Path)
    td=ap.parse_args().digests
    a,b=(load(k,td) for k in ['hepta','chain'])
    if td:
        same=set(a)&set(b)
        assert all(a[k]==b[k] for k in same)
        union=a|b
        h=hashlib.sha256()
        for k,(n,d) in sorted(union.items()):h.update(f'{k} {n} {d}\n'.encode())
        print(json.dumps(dict(shared=len(same),shared_bytes=sum(a[k][0] for k in same),
               union=len(union),bytes=sum(v[0] for v in union.values()),root=h.hexdigest()),sort_keys=True,indent=2))
