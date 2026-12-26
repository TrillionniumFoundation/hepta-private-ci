"""Readback of published measurements and hashes. Does not need the parameter archive."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def read(name):return json.loads((ROOT/(name+'.json')).read_text())
def main():
    manifest=ROOT/'SHA256SUMS'
    if manifest.exists():
        for entry in manifest.read_text().splitlines():
            h,k=entry.split('  ',1)
            assert Path(k).name==k and hashlib.sha256((ROOT/k).read_bytes()).hexdigest()==h
    base=read('reference')
    sparse=read('sparse')
    table=read('evaluation')['table']
    proj=read('projection')
    recipes=read('recipes')
    dist=read('distributed')
    exhaustive=read('finite')['records']
    assert len(sparse['grid'])==len(sparse['basic_grid'])==64
    assert sum(sparse['rows'])==96 and len(sparse['analogies'])==32
    for label,name in (('parent','parent'),('published','child')):
        for k in ('model','sha','new','old'):assert table[label][k]==base[name][k]
    for k,raw in recipes.items():
        b=bytes.fromhex(raw)
        assert b[8:40].hex()==base['parent']['model']
        if k in table:
            assert len(b)==78 and b[40:72].hex()==table[k]['model']
        else:
            row=proj['arms'][k]
            assert len(b)==78+5*len(row['channels']) and b[40:72].hex()==row['model']
    assert sparse['trace']==sparse['trace'][::-1] and len(sparse['trace'])==9
    last=base['parent']['model']
    for u,v in zip(sparse['trace'],dist['trace'],strict=True):
        assert v['before']==last and v['model']==u['states']['128']['model']
        assert v['word_payload_bytes']==12*v['transitions']
        last=v['model']
    assert dist['bytes']==sum(r['training_bytes'] for r in dist['trace'])==28672
    assert dist['trace'][4]['model']==base['parent']['model']
    for r in exhaustive.values():
        assert r['n']==r['new_n']+r['old_n']==20910
        assert r['correct']==r['old_correct']+r['new_correct']<=r['upper_exact_bias']<=r['n']-r['empty_intervals']
        assert r['upper_exact_locked_bias']<=r['upper_exact_bias']
        assert r['locked']==(r['old_changed_supervised']==0)
    for mode,info in read('projected_domain').items():
        assert mode in proj['arms']
        assert info['new']['rows']+info['old']['rows']==20910
        assert info['old']['changed_slots']<=info['old']['changed_all']
    print('verified model digests, compact records, nine revisions and all finite-domain summaries')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main()
