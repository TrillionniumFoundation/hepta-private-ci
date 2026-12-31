"""Offline integrity and arithmetic checks. Does not need the books or the compiler."""
from pathlib import Path
from hashlib import sha256
import json,math,sys
D=Path(__file__).resolve().parent
ARMS='pool near growing share10 unbound_s bounded_s group union majority unanimous uncapped geometric two online'.split()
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

def decisions(entry,n):
    assert sum(x[0]for x in entry['cells'])<=n and len(entry['cells'])==32
    for name,e in entry['ledger'].items():
        assert e['taken']==e['ratio_moves']+e['projected']<=e['eligible']
        assert e['min_prefix_delta_hits']>=-16
        assert max(e['max_prefix_delta_loss'])<=1+n/65536+1.e-7
        assert e['max_residual']<1.e-7 and min(e['min_wallet'])>=-1.e-7
        if name not in ('group','uncapped'):assert e['lost']<=16+n//256
def audit_cost(c,n):
    assert c['output_bytes']==117*n*8 and c['seconds']>0 and c['cpu_s']>0
    records=c['observations']
    assert records[0]['t']==0 and records[-1]['t']==n
    assert all(a['t']<b['t'] and a['after_sample_us']<=b['elapsed_us'] for a,b in zip(records,records[1:]))
    for row in records:
        assert row['rows']<=row['pairs']<=row['capacity']
        assert row['serial_bytes']==48+14*row['pairs']
        assert row['inline_bytes']>0 and row['logical_bytes']>0
def main():
    all_files=check_file('SHA256SUMS')
    assert all_files=={p.name for p in D.iterdir() if p.is_file() and p.name!='SHA256SUMS'}
    assert check_file('SOURCE.sha256')<=all_files
    profile=load('PROFILE.json')
    for key,expected in [('majority-0.500-1.000',(4339,51)),('all3-0.250-1.000',(3199,55)),('two-0.333-1.000',(6013,-38))]:
        rows=[profile[k]['grid'][key] for k in 'ABCDEFGH']
        assert (sum(t[1]for t in rows),min(t[1]-t[2]for t in rows))==expected
    reg=load('REGISTER.json')
    values=(D/'VALUES.txt').read_bytes().splitlines()
    assert len(values)==len(set(values))==3072 and all(len(v)==16 and all(65<=a<=80 for a in v) for v in values)
    assert sha('VALUES.txt')==reg['synthetic']
    raw=b''.join(b'token = '+v+b'        token = '+v+b'       \n'for v in values)
    assert len(raw)==196608 and sha256(raw).hexdigest()==reg['streams']['fresh']['stream_sha256']
    results=load('COLD.json')
    assert results['source']==sha('SOURCE.sha256')
    cold=results['streams']
    assert set(cold)==set(reg['streams'])=={'code','books','fresh'}
    costs=load('COST_COLD.json')
    for key,entry in cold.items():
        n=196608
        assert entry['whole']['union']['n']==n and entry['layer']['union']['n']>0
        plan=reg['streams'][key]
        name='PARTS_'+key+'.json'
        assert entry['parts']==sha(name)
        p=load(name)
        assert len(p['piece'])==len(plan['pieces'])==24
        used={i:[]for i in plan['sources']}
        for idx,(piece,s) in enumerate(zip(p['piece'],plan['pieces'])):
            assert piece['t']==s['t']==8192*idx and s['hi']-s['lo']==8192
            u=used[s['title']]
            assert all(s['lo']>=hi or s['hi']<=lo for lo,hi in u)
            u.append((s['lo'],s['hi']))
        for group in [p['category'].values(),p['book'].values(),[q['arms'] for q in p['piece']]]:
            summarize(group,entry['whole'])
        for group in [p['novel_book'].values(),[p['category']['new_successor']]]:
            summarize(group,entry['layer'])
        for base in ('pool','group','share10','bounded_s'):
            for tag,row in p['vs_'+base].items():
                if row:paired(row,p['category'][tag],base)
        for src,row in p['novel_vs_group'].items():
            if row:paired(row,p['novel_book'][src],'group')
        decisions(entry,n)
        assert entry['identical_control'] and entry['tail_prefix']==16384
        assert entry['snapshots']['direct_match']
        assert [r['t']for r in entry['snapshots']['tables']]==[32768,32768,131072,131072,n,n]
        for arm,stats in entry['differences'].items():
            for a,b in [('nll','sum_nll'),('brier','sum_brier'),('hits','hits')]:
                close(stats[a],entry['whole']['union'][b]-entry['whole'][arm][b])
            assert stats['won']-stats['lost']==stats['hits']
            assert stats['all_three']==(stats['nll']<0 and stats['brier']<0 and stats['hits']>0)
        for arm,ledger in entry['ledger'].items():
            for j,f in enumerate(['sum_nll','sum_brier','hits']):
                close(ledger['totals'][j],entry['whole'][arm][f]-entry['whole']['share10'][f])
            assert ledger['lost']==sum(t[arm][2]for t in p['vs_share10'].values() if t)
        audit_cost(costs[key]['control'],n)
        audit_cost(costs[key]['intervention'],n)
        if key=='fresh':
            assert entry['checks']=={'illustrative_only':True}
            for part in entry['values'].values():
                for tag,stat in part['metrics'].items():
                    assert stat['n']==49152 and part['whole_ids'][tag]*16<=stat['hits']
        else:
            layer=entry['layer']
            lo,group,pool=[layer[a] for a in ('union','group','pool')]
            checks=entry['checks']
            gain=lo['hits']-group['hits']
            gap=max(0,pool['hits']-group['hits'])
            assert checks['pool_gap_before']==gap and checks['gain']==gain
            assert checks['pool_gap_after']==max(0,pool['hits']-lo['hits'])
            assert checks['novelty']==(gain>0 and 2*gain>=gap and lo['sum_nll']<group['sum_nll'])
            assert checks['preservation']==all(entry['differences'][z]['all_three']for z in ('share10','bounded_s'))
            assert checks['both']==(checks['novelty'] and checks['preservation'])
            print(key,checks)
    transfer=load('TRANSFER.json')
    timing=load('COST_TRANSFER.json')
    for target in ['code','books']:
        entry=transfer[target]
        origin=entry['source']
        assert target==entry['target']!=origin and entry['source_ref']==results['source']
        assert entry['prefix']==cold[origin]['trace']
        decisions(entry,n*2)
        audit_cost(timing[target],n*2)
        assert sum(entry['counts'].values())==n
        for a in ARMS:
            row=entry['contrasts'][str(n)][a]
            assert row['gain']-row['loss']==row['delta'][2]
            for j,f in enumerate(['sum_nll','sum_brier','hits']):
                close(row['delta'][j],entry['warm'][a][f]-cold[target]['whole'][a][f])
    print('Recorded arithmetic, controls, budgets and transfer comparisons verified')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main()
