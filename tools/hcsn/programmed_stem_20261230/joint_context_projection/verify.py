"""Offline integrity and arithmetic checks. Does not need the books or the compiler."""
from pathlib import Path
from hashlib import sha256
import json,math,sys
D=Path(__file__).resolve().parent
ARMS='pool near growing share10 unbound_s bounded_s dual group arithmetic geometric half four none ceiling'.split()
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
    proof=load('ALGEBRA.json')
    for item in proof['results'].values():
        assert item['n']==2048 and item['max_error']<2e-12 and item['max_mass_error']<2e-12
    pilot=load('PILOT.json')
    for name in 'ABCDEF':
        sample=pilot[name]
        assert len(sample['grid'])==96
        comparison=sample['grid']['both_1.0_0.5']
        assert comparison[1]-comparison[2]>=60 and all(x<0 for x in comparison[3:])
    result=load('RESULTS.json')
    assert result['source']==sha('SOURCE.sha256')
    reg=load('REGISTER.json')
    assert len(reg['books'])==6 and len(reg['streams'])==2
    history={key:[] for key in reg['books']}
    for k,plan in zip('GH',reg['streams']):
        for part in plan['pieces']:
            b=str(part['title'])
            lo,hi=part['lo'],part['hi']
            assert 0<=lo<hi<=reg['books'][b]['payload']
            assert all(hi<=x or y<=lo for x,y in history[b])
            history[b].append((lo,hi))
        s=result['streams'][k]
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
        for arm in ('share10','bounded_s','dual'):
            for key,entry in p['vs_'+arm].items():
                if entry:paired(entry,p['category'][key],arm)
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
            if name in ARMS[6:]:
                assert min(item['min_wallet'][:2])>=-1.e-7
                assert max(item['max_prefix_delta_loss'])<=1+n/65536+1.e-7
            assert item['min_prefix_delta_hits']>=-16
            assert item['max_residual']<1.e-7
            for j,m in enumerate(['sum_nll','sum_brier','hits']):
                close(item['totals'][j],s['scores'][name][m]-s['scores']['share10'][m])
        for name,detail in s['group_minus'].items():
            gain=s['novel']['group']['hits']-s['novel'][name]['hits']
            assert gain==detail['novel_gain']
            books=sum(v and v['group'][3]>v[name][3] or False for v in p['novel_book'].values())
            assert books==detail['books_up']
            for j,m in enumerate(['sum_nll','sum_brier','hits']):
                close(detail['delta'][j],s['scores']['group'][m]-s['scores'][name][m])
            l,b,h=detail['delta']
            assert detail['whole']==(h>0 and l<0 and b<0)
            assert detail['primary']==(books>=4 and gain*200>=new)
        for field in ('whole','primary'):
            assert s['passed'][field]==all(s['group_minus'][base][field] for base in ['share10','bounded_s'])
        x,y,t=s['group_minus']['dual']['delta']
        assert s['passed']['versus_dual']==(x<0 and y<0 and t>=0)
        print(k,'novel',new,'pass',s['passed'],'group - share10',s['group_minus']['share10'])
    print('Integrity, contrasts, partitions, and recorded gates verified')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main()
