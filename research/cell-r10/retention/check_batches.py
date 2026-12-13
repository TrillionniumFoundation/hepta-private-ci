"""Independent disjointness and numerical checks for all three shift batches."""
from adapt import *
def run(cl,repo):
    first=prepare(cl,repo)[2]
    other=prepare(cl,repo,True,False)[2]
    second=batch(cl,repo)[2]
    _,_,third,aux,dev=prepare3(cl,repo)
    group=lambda rows:{s for s,y,g in rows}
    for x,y in [(first,second),(first,third),(second,third),(other,second),(other,third)]:
        assert not group(x)&group(y)
    assert len(group(aux+dev))==549 and group(aux+dev)<=group(first)
    coverage=lambda rows:uid(''.join(sorted(uid(x)for x in group(rows))))
    shifts=json.loads((HERE/'shifts.json').read_text())
    assert coverage(first)==shifts['external']['test_index']==shifts['no_proxy']['test_index']
    assert coverage(other)==shifts['internal']['test_index']
    for k,te in [('repeat',second),('adapt',third)]:
        data=json.loads((HERE/(k+'.json')).read_text())
        assert data['test']==coverage(te)
        rows=list(csv.DictReader((HERE/(k+'.csv')).read_text().splitlines()))
        assert len(rows)==151 and len({r['label']for r in rows})==151
        assert all(int(r['total'])==(30 if r['label']!='oos'else 1000)for r in rows)
        for mode,v in data['outcome'].items():
            bad={r['label']:int(r[mode])for r in rows if r['label']!='oos'and int(r[mode])>3}
            foreign=next(r for r in rows if r['label']=='oos')
            miss=1000-int(foreign[mode])
            assert miss==v['missed']==sum(v['unknown_missed_by_source'].values())
            assert bad==v['violations'] and v['goal']==(not bad and miss<=248)
            counts=[int(r[mode]) for r in rows if r['label']!='oos']
            assert sum(counts)==v['known_false'] and max(counts)==v['worst']
        print(k,'OK')
    print('All three cross-source test batches pairwise disjoint. Internal shares',len(group(first)&group(other)),'with first.')
if __name__=='__main__':
    run(*sys.argv[1:])
