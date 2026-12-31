"""Offline integrity and arithmetic checks. Does not need the books or the compiler."""
from pathlib import Path
from hashlib import sha256
import json,math,sys
D=Path(__file__).resolve().parent
ARMS='share10 copy field lexical no_scope no_cursor wide dictionary attention gated_attention'.split()
def sha(name):return sha256((D/name).read_bytes()).hexdigest()
def load(name):return json.loads((D/name).read_bytes())
def check_file(file):
    files=set()
    for line in (D/file).read_text().splitlines():
        h,name=line.split()
        assert name==Path(name).name and name not in files and not (D/name).is_symlink()
        assert sha(name)==h
        files.add(name)
    return files
def close(x,y):
    assert math.isclose(x,y,rel_tol=1.e-11,abs_tol=2.e-5),(x,y)
def add(parts,whole):
    assert sum(p['n']for p in parts)==whole['n']
    assert sum(p['spans']for p in parts)==whole['spans']
    for arm in ARMS:
        for key,v in whole['arms'][arm].items():
            close(sum(p['arms'][arm][key] for p in parts),v)

def check_group(g):
    n=g['n']
    assert n>0 and set(g['arms'])==set(ARMS)
    base=g['arms']['share10']
    for key,o in g['arms'].items():
        assert 0<=o['hits']<=n and o['hits']-base['hits']==o['gained']-o['lost']
        assert 0<=o['lost']<=o['wrong']<=o['offers']<=n and 0<=o['gained']<=o['offers']-o['wrong']
        assert 0<=o['nll']<=base['nll']+o['offers']*math.log(4)+1.e-5
        assert -.00001<=o['brier']<=2*n and o['wrong']<=n-o['hits']
        if 'spans' in g:
            m=g['spans']
            assert o['complete']-base['complete']==o['fixed']-o['broken']
            assert 0<=o['complete']<=m and o['complete']<=o['hits']
            assert 0<=o['broken']<=o['wrong_spans']<=o['used']<=m
            assert o['wrong_spans']<=m-o['complete'] and o['used']<=o['offers']
            assert 0<=o['fixed']<=o['complete'] and 0<=o['broken']<=base['complete']
        if 'stale' in o:
            assert 0<=o['stale_spans']<=o['wrong_spans']
            assert o['stale_spans']<=o['stale']<=o['wrong']
    for key in ('hits','lost','gained','nll','brier','offers','wrong'):
        close(g['arms']['copy'][key]+base[key],g['arms']['field'][key]+g['arms']['lexical'][key])

def main():
    files=check_file('SHA256SUMS')
    assert files=={p.name for p in D.iterdir()if p.is_file() and p.name!='SHA256SUMS'}
    assert check_file('SOURCE.sha256')<=files
    assert sha('PLAN_ZH.md')=='f348552a96af0784d4d89864838f3dd37f315842efe8200d234be06d56075c7a'
    assert sha('REGISTER.json')=='e5a062d05e743e1d0e2d9f89fe6c15179aaf827537d07ca7f43d356e3c698798'
    assert sha('windows.py')=='b343adf246ce67f9f1f498b68eaff51ed724b57400f77348516dba5046053293'
    reg=load('REGISTER.json')
    assert sha('RANDOM.txt')==reg['values']
    sys.path.insert(0,str(D))
    import windows
    raw,items=windows.construct((D/'RANDOM.txt').read_bytes())
    assert sha256(raw).hexdigest()==reg['mixed']['sha256']
    assert sha256(json.dumps(items,sort_keys=True,separators=(',',':')).encode()).hexdigest()==reg['mixed']['marks_sha256']
    timing=load('timing.json')
    all_groups={}
    for tag in ['legacy','mixed','code']:
        entry=load(tag+'.json')
        g=all_groups[tag]=entry['groups']
        n=entry['length']
        assert entry['control'] and entry['matched_share10'] and entry['tail']==16384
        assert entry['snapshots']['direct_match']
        assert [r['t']for r in entry['snapshots']['tables']]==[32768,32768,131072,131072,n,n]
        assert entry['independent']['dictionary_rows']==n and entry['independent']['softmax_rows']>=257
        assert max(entry['independent'][k] for k in ['softmax_max_abs','nll_max_abs'])<1.e-11
        assert g['stream']['n']==n
        if tag!='legacy':
            assert entry['sequence_sha256']==reg[tag]['sha256'] and reg[tag]['length']==n
            assert g['all']['spans']==reg[tag]['count']
        for v in g.values():check_group(v)
        add([v for k,v in g.items() if k.startswith('kind_')],g['all'])
        if tag=='mixed':
            for prefix,grid in [('gap_',reg['gaps'][:-1]),('width_',reg['lengths']),('within_',['exact','style','latest'])]:
                add([g[prefix+str(i)] for i in grid],g['in_range'])
            add([g['gap_1153']],g['out_of_range'])
        for value in timing[tag].values():
            assert value['wall_s']>0 and value['peak_assignments']<=64
            assert value['peak_tokens']<=128 and value['peak_keys']<=1024
    a,b=[all_groups['legacy'][k]['arms']['share10'] for k in ('first_value','all')]
    assert (a['hits'],a['complete'],b['hits'],b['complete'])==(2862,0,40331,2)
    controls=load('join.json')
    assert controls['implementation']==sha('resume.py')
    assert sha('legacy.json')=='9e064b6a0e7f8311b15e9d0d486ce5fe8f151250722503a4ced4629b8d343928'
    inspections=load('rules.json')
    assert inspections['mixed_earlier']==sum(raw.find(raw[r['source']:r['source']+r['width']])<r['source'] for r in items)
    assert inspections['mixed_seen_in_legacy']==0
    tables=iter(controls['tables'])
    for tag in ['legacy','mixed','code']:
        entry=load(tag+'.json')
        g=entry['groups']['stream']['arms']
        assert set(inspections['counts'][tag])==set(ARMS[1:8])
        for method,detail in inspections['counts'][tag].items():
            assert detail==[g[method]['offers'],g[method]['wrong']]
        for snapshot in entry['snapshots']['tables']:
            row=next(tables)
            assert row['length']==entry['length'] and row['base']==100352
            assert row['added']==(4096 if snapshot['recent'] else snapshot['t'])
            assert row['largest']<=row['base']+row['added']
            assert row['old_join_equal']==(row['largest']<=100352)
            assert row['digest']==snapshot['raw']
    assert next(tables,None) is None
    mixed=all_groups['mixed']
    assert mixed['in_range']['spans']==168
    p=mixed['in_range']['arms']
    recent=all_groups['code']['kind_recent']['arms']
    stream=all_groups['code']['stream']['arms']
    decisions=dict(
        mixed95=p['copy']['complete']*100>=95*168,
        mixed_strict=p['copy']['complete']>max(p[k]['complete']for k in ('share10','dictionary','attention')),
        no_transfer=mixed['kind_scope']['arms']['copy']['offers']+mixed['kind_near_key']['arms']['copy']['offers']==0,
        code_recent=recent['copy']['hits']>recent['share10']['hits'] and recent['copy']['complete']>recent['share10']['complete'],
        code_stream=stream['copy']['hits']>=stream['share10']['hits'] and stream['copy']['nll']<=stream['share10']['nll'] and stream['copy']['brier']<=stream['share10']['brier'])
    assert load('decision.json')=={'source':sha('SOURCE.sha256'),'passed':decisions}
    print('Checks passed, recorded gates',decisions)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    main()
