"""Read-only replay checks outside the premeasurement lock."""
from pathlib import Path
import hashlib,json,sys
from run import ROOT,LOCK,manifest

assert __debug__
r=json.loads((ROOT/'RESULT.json' if len(sys.argv)==1 else Path(sys.argv[1])).read_bytes())
assert manifest()==json.loads(LOCK.read_bytes())
digest=hashlib.sha256(LOCK.read_bytes()).digest()
assert digest.hex()==r['lock_sha256'] and int.from_bytes(digest[:7],'big')==r['seed']
assert r['unmodified_controls']==[True,True]
assert r['lifecycle']=={'WEIGHT':8,'DICT':8}
pairs=r['matched']
assert pairs['hidden']==pairs['hidden_same_visible']==32
assert pairs['same']==pairs['weight_dict']
groups=r['groups']
for arm in ('WEIGHT','DICT'):
    actual=0
    for k,count in [('probe_new',10),('probe_old',13),('entry_new',3),('entry_old',3),('pre',4),('post',4)]:
        g=groups['one_'+k][arm]
        n=g['n']
        d=g['counts']
        assert n==8*9*count==d['good']==d['undo']==d['empty']==d['stores']==d['glyph_changes']
        assert d['wrong']==d['reported_done_bad']==d['dirty']==0
        assert d['edits']==d['readbacks']==10*n
        assert d['corrections']==n*int(k=='probe_new')
        assert d['refreshes']==n*int(k in ('pre','post'))
        assert d['probes']==n*10+d['corrections']
        assert d['weightActions']==(4*n+d['refreshes'] if arm=='WEIGHT' else 0)
        assert d['dictActions']==(4*n+d['refreshes'] if arm=='DICT' else 0)
        assert g['taps']=={str(19+int(k in ('probe_new','pre','post'))):n}
        actual+=n
    assert actual==2664
    for noise in (0,1):
        for mode in (0,1):
            g=groups['raw_'+str(mode)+'_'+str(noise)][arm]
            assert g['counts']['good']==8 and g['taps']=={str(6 if mode==0 else 19):8}
        for mode in (2,4):
            g=groups['raw_'+str(mode)+'_'+str(noise)][arm]
            assert g['counts']['stores']==0 and g['taps']=={'0':8}
        for mode in (3,5):
            g=groups['raw_'+str(mode)+'_'+str(noise)][arm]
            assert g['counts']['wrong']==g['counts']['reported_done_bad']==8
        assert groups['raw_1_'+str(noise)]['NO_EDIT']['counts']['stores']==0
        assert groups['raw_1_'+str(noise)]['NO_EDIT']['counts']['edits']==0
    assert groups['permanent'][arm]['counts']['wrong']==groups['permanent'][arm]['counts']['reported_done_bad']
    assert groups['permanent'][arm]['counts']['wrong']>0
w=r['witness']['first4']
assert w['EARLY']['actions']=='adbbj' and w['EARLY']['counts']['first']==1111
assert w['EARLY']['counts']['wrong']==1
assert w['WEIGHT']['counts']['first']==0 and w['WEIGHT']['counts']['good']==1
assert r['witness']['permanent']['WEIGHT']['counts']['first']==1111
assert r['witness']['raw_5_0']['WEIGHT']['counts']['first']==1000
assert r['witness']['raw_5_0']['WEIGHT']['visible']==r['witness']['raw_1_0']['WEIGHT']['visible']
print('verified',r['trials'],'Swing trials,',pairs['same'],'paired traces')
