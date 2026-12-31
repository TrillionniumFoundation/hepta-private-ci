"""Offline integrity and arithmetic checks. Does not need the books or the compiler."""
from pathlib import Path
from hashlib import sha256
import json,math,sys
D=Path(__file__).resolve().parent
ARMS='pool near growing share10 unbound_s bounded_s bg dual dual_free four_free any_free wild rank4_free'.split()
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
def summarize(parts,expected):
    for key in ARMS:
        selected=[x[key] for x in parts if x]
        n=sum(x[0] for x in selected)
        assert expected[key]['n']==n
        for j,field in enumerate(['sum_nll','sum_brier','hits'],1):
            s=sum(x[0]*x[j] for x in selected)
            close(expected[key][field],s)
            close(expected[key][['nll','brier','accuracy'][j-1]],s/n)
def paired(table,ref,base='share10'):
    for arm in ARMS:
        n,gain,cost,nll,brier=table[arm]
        assert n==ref[arm][0] and 0<=gain+cost<=n
        for k,t in enumerate([nll,brier,gain-cost],1):
            close(t,(ref[arm][k]-ref[base][k])*n)
def table(scores):
    return {key:[e['n'],e['nll'],e['brier'],e['accuracy']] for key,e in scores.items()}
def main():
    all_files=check_file('SHA256SUMS')
    assert all_files=={f.name for f in D.iterdir() if f.is_file() and f.name!='SHA256SUMS'}
    assert check_file('SOURCE.sha256')<=all_files
    diagnostic=load('DIAGNOSTIC.json')
    result=load('RESULTS.json')
    assert result['source']==sha('SOURCE.sha256')
    reg=load('REGISTER.json')
    assert len(reg['books'])==6
    assert len(reg['streams'])==2 and set(result['streams'])=={'A','B'}
    check_file('FOLLOWUP_SOURCE.sha256')
    follow=load('FOLLOWUP_RESULTS.json')
    assert follow['first']==result['source'] and follow['source']==sha('FOLLOWUP_SOURCE.sha256')
    assert follow['projection']==result['projection']
    assert follow['programs']['wide']!=follow['programs']['narrow']
    fresh=load('FOLLOWUP_REGISTER.json')
    assert fresh['books']==reg['books']
    assert len(fresh['streams'])==2 and set(follow['streams'])=={'C','D'}
    history={key:[] for key in reg['books']}
    for k,plan in zip('ABCD',reg['streams']+fresh['streams']):
        for part in plan['pieces']:
            b=str(part['title'])
            lo,hi=part['lo'],part['hi']
            assert 0<=lo<hi<=reg['books'][b]['payload']
            assert all(hi<=x or y<=lo for x,y in history[b])
            history[b].append((lo,hi))
        if k in 'AB':
            rows=diagnostic[k]
            assert sum(rows['counts'])==rows['novel']
        s=(result if k in 'AB' else follow)['streams'][k]
        if k in 'CD':
            orig=s['original_wide']
            for table_key in ['scores','novel']:
                assert s[table_key]['bg']==s[table_key]['bounded_s']
                for a in ARMS[:6]:assert orig[table_key][a]==s[table_key][a]
            for a in ARMS[6:]:
                for j,m in enumerate(['sum_nll','sum_brier','hits']):
                    close(orig['accounts'][a]['totals'][j],orig['scores'][a][m]-orig['scores']['share10'][m])

        parts='PARTS_'+k+'.json'
        assert s['parts']==sha(parts)
        p=load(parts)
        assert len(p['piece'])==len(plan['pieces'])==24
        for data,seg in zip(p['piece'],plan['pieces']):
            assert data['t']==seg['t'] and data['book']==seg['title']
            assert all(data['arms'][a][0]==seg['hi']-seg['lo'] for a in ARMS)
        assert set(p['book'])==set(reg['books'])
        for section in (p['category'].values(),p['book'].values(),[x['arms'] for x in p['piece']]):
            summarize(section,s['scores'])
        for section in ([p['category']['new_successor']],p['novel_book'].values()):
            summarize(section,s['novel'])
        for key,entry in p['vs_share10'].items():
            if entry:paired(entry,p['category'][key])
        for key,entry in p['novel_vs_share10'].items():
            if entry:paired(entry,p['novel_book'][key])
        paired(p['global_vs_share10'],table(s['scores']))
        n=s['scores']['share10']['n']
        new=s['novel']['share10']['n']
        assert n==196608 and new==sum(s['partition'].values())>0
        assert s['identical_live_control'] and s['tail_prefix']==16384
        snaps=s['verified']
        assert [e['t'] for e in snaps['tables']]==[32768,32768,131072,131072,n,n] and snaps['direct_match']
        for name,item in s['accounts'].items():
            if name!='wild':
                assert min(item['min_wallet'][:2])>=-1.e-7
                assert max(item['max_prefix_delta_loss'])<=1+n/65536+1.e-7
            if name=='dual':assert item['min_prefix_delta_hits']>=-16
            assert max(item['max_residual'])<1.e-7
            for j,m in enumerate(['sum_nll','sum_brier','hits']):
                close(item['totals'][j],s['scores'][name][m]-s['scores']['share10'][m])
        for name,detail in s['dual_minus'].items():
            gain=s['novel']['dual']['hits']-s['novel'][name]['hits']
            assert gain==detail['novel_gain']
            books=sum(v and v['dual'][3]>v[name][3] or False for v in p['novel_book'].values())
            assert books==detail['books_up']
            for j,m in enumerate(['sum_nll','sum_brier','hits']):
                close(detail['delta'][j],s['scores']['dual'][m]-s['scores'][name][m])
            l,b,h=detail['delta']
            assert detail['whole']==(h>0 and l<=0 and b<=0)
            assert detail['primary']==(books>=4 and gain*200>=new)
        for field in ('whole','primary'):
            assert s['passed'][field]==all(s['dual_minus'][base][field] for base in ['share10','bounded_s'])
        print(k,'novel',new,'pass',s['passed'],'dual - share10',s['dual_minus']['share10'])
    stress=load('STRESS.json')
    assert stress['accounts']['dual']['min_prefix_delta_hits']>=-16
    print('Integrity, contrasts, partitions, and recorded gates verified')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main()
