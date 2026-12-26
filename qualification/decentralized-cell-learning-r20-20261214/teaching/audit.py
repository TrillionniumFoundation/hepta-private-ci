"""Rebuild all four hitting systems from archived minimal panel constraints."""
import argparse
import json
from pathlib import Path
from prove import solve,bits
D=Path(__file__).resolve().parent

def read(path):return json.loads((D/path).read_bytes())
def minimal(vs):
    return {x for x in vs if all((x&y)!=y or x==y for y in vs)}

def check(deep):
    data=read('minima.json')
    panels=data['targets']
    g=data['task_per_row']
    keys=data['tasks']
    idx=read('../telecom/evidence/intersect.json')
    assert sorted(set(g))==keys and len(keys)==47 and len(g)==205
    assert len(panels)==15 and {p['panel'] for p in panels}==set(range(1,16))
    for p in panels:
        assert p['codes']==idx['panels'][str(p['panel'])]['codes']
        assert sum(p['codes'])==p['tests']
        gs=set()
        for m in p['support']:
            v=0
            for bit in bits(m):
                task=g[bit.bit_length()-1]
                assert p['panel']>>(task%4)&1
                v|=1<<keys.index(task)
            gs.add(v)
        assert minimal(gs)==set(p['groups'])
    assigned=read('proof.json')
    counts={}
    for key,row in data['scenarios'].items():
        group=key.endswith('groups')
        collection=panels if key.startswith('withdrawal') else panels[:1]
        edges=set(e for panel in collection for e in panel['groups' if group else 'support'])
        keep=set(map(lambda s:int(s,16),row['constraints']))
        assert keep<=edges and all(any(x&y==y for y in keep) for x in edges)
        if group:
            assert row['rows']==[i for i,v in enumerate(g) if keys.index(v) in row['chosen']]
        else:assert row['rows']==row['chosen']
        mask=sum(1<<i for i in row['rows'])
        rec=sorted(p['panel'] for p in panels if all(e&mask for e in p['support']))
        assert rec==row['recovered']
        assert assigned[key]['minimum']==len(row['chosen'])==row['count']
        if deep or key!='withdrawal_support':assert solve(row)==assigned[key]
        counts[key]=row['count']
    extension=read('extension.json')
    assert set(extension)==set(map(str,range(4)))
    size=0
    for j,r in extension.items():
        local=[i for i,v in enumerate(g) if v%4==int(j)]
        assert [local[k] for k in r['selected']['chosen']]==r['rows']
        assert solve(r['selected'])==r['proof']
        size+=len(r['rows'])
    studies=read('witness.json')
    assert sum(r['differing_next_rows'] for r in studies.values())==107
    assert sum(r['novel'] for r in studies.values())==615
    counts.update(local_version_spaces=size)
    return counts

if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('--deep',action='store_true',help='also rerun 45,173 states of the largest exact search')
    a=p.parse_args()
    print(json.dumps(check(a.deep),sort_keys=True))
