"""Cross-check aggregate accounting without requiring a model, tokenizer or raw generations."""
from pathlib import Path
from analyse import CUTS,PAIRS,ARMS,PHASES,CAP,net
from counter import HERE,UPSTREAM,TASKS,WEIGHTS,sha,encode
from forward import KEYS
import argparse,itertools,json,math,zlib
N=40


def close(x,y):
    assert math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-10),(x,y)


def tables(t,n,a=None,b=None):
    assert set(t)=={'gain','loss','both','neither'} and sum(t.values())==n and min(t.values())>=0
    if a is not None:
        assert t['both']+t['loss']==a
    if b is not None:
        assert t['both']+t['gain']==b


def points(s,phase,t):
    n=N
    assert 0<=s['correct']<=s['format']<=s['eligible']<=s['exit_think']<=n
    assert 0<=s['format']<=s['stop']<=n
    if phase=='off':
        assert s['exit_think']==n
    assert s['correct']+s['early_rescue']-s['early_harm']==s['early']
    assert 0<=s['early']<=s['oracle']<=s['eligible']
    assert s['correct']<=s['oracle']
    assert s['format']+s['eligible_unfinished']+s['eligible_malformed']==s['eligible']
    assert n<=s['early_tokens']<=s['tokens']<=t*n


def paired(case,A,B):
    cells=case['cells']
    for k,c in cells.items():
        tables(c,N,A[k],B[k])
    c=case['common_answer']
    tables(c,cells['eligible']['both'])
    assert case['only_a_correct']<=cells['eligible']['loss'] and case['only_b_correct']<=cells['eligible']['gain']
    assert case['only_a_correct']+c['both']+c['loss']==A['early']
    assert case['only_b_correct']+c['both']+c['gain']==B['early']
    d=B['correct']-A['correct']
    policy=case['policy_difference']
    assert net(c)+case['only_b_correct']-case['only_a_correct']+policy==d
    same=case['matched_clock']
    tables(same,N)
    assert net(same)+case['later_continuation']==d
    for key in ('gain','loss'):
        counts=case['necessary']
        assert 0<=counts[key+'_not_any_gate']<=counts[key+'_not_earlier']<=cells['correct'][key]
    cross=case['cross']
    q,r=cross['q'],cross['r']
    u,v=cross['missing_q'],cross['missing_r']
    assert 0<=cross['witnessed_q']<=u and 0<=cross['witnessed_r']<=v and u+v<=cells['stop']['both']
    assert q<=same['both']+same['gain']<=q+u+cells['stop']['gain']
    assert r<=same['both']+same['loss']<=r+v+cells['stop']['loss']
    assert cross['twice_content']==[d+q-r-v,d+q-r+u]
    assert cross['twice_clock']==[d+r-q-u,d+r-q+v]


def divergence(split,case,A,B):
    assert sum(r['n'] for r in split.values())==N
    for k,r in split.items():
        assert 0<=r['at_first']<=r['first16']<=r['first64']<=r['n']
        assert r['area']==r['timing']+r['new_success']-r['lost_success']
        if k in ('identical','both_end'):
            assert r['area']==r['length_change']==r['gain']==r['loss']==0
        if k=='continue_to_end':
            assert r['length_change']<=0
        if k=='end_to_continue':
            assert r['length_change']>=0
    for key in ('gain','loss','both'):
        assert sum(r[key] for r in split.values())==case['cells']['correct'][key]
    assert sum(r['length_change'] for r in split.values())==B['tokens']-A['tokens']


def study(data):
    assert data['natural_audits']==960 and data['generated'] is False
    for phase in PHASES:
        section=data['analysis'][phase]
        previous=None
        for t in CUTS:
            arm=section['arms'][str(t)]
            for k in ARMS:
                points(arm[k],phase,t)
                if previous:
                    for key in ('tokens','early_tokens','stop','exit_think','format','correct','eligible','early','oracle'):
                        assert previous[k][key]<=arm[k][key]
            for a,b in PAIRS:
                pair=section['pairs'][a+'_'+b]
                case=pair[str(t)]
                paired(case,arm[a],arm[b])
                if t==CAP:
                    divergence(pair['split'],case,arm[a],arm[b])
            for key,row in section['interaction'][str(t)].items():
                assert row['net']==arm['both'][key]-arm['lower'][key]-arm['upper'][key]+arm['base'][key]
                assert row['positive']+row['negative']<=N
                assert abs(row['net'])<=row['absolute'] and (row['absolute']-row['net'])%2==0
            previous=arm


def factor(item):
    values=item['totals']
    assert len(values)==8
    # Independent multilinear interpolation weights for a Shapley allocation.
    for j,key in enumerate(KEYS):
        terms=[]
        for mask in range(8):
            if not mask&(1<<j):
                terms.append((values[mask|(1<<j)]-values[mask])*[2,1,2][mask.bit_count()])
        close(sum(terms),item['sixfold_margins'][key])
    close(sum(item['sixfold_margins'].values())/6,values[7]-values[0])


def forward(doc,counter,first):
    assert doc['checks']==dict(forwards=48,first_logits=16,forced_correct=16,forced_wrong=16,restored=True,generated=False)
    groups=doc['groups']
    assert set(groups)=={'all','copy','lookup','arithmetic','units'}
    total=groups['all']
    subs=[v for k,v in groups.items() if k!='all']
    for tag,record in groups.items():
        n=N if tag=='all' else 10
        assert record['n']==n
        for name in ('greedy','categorical'):
            factor(record[name])
            assert all(0<=v<=n for v in record[name]['totals'])
            if tag=='all':
                for i in range(8):
                    close(record[name]['totals'][i],sum(x[name]['totals'][i] for x in subs))
        g=record['greedy']
        tables(g['paired'],n,g['totals'][0],g['totals'][7])
        for name,kind in [('natural','wider_cache'),('canonical','exact_cache')]:
            tables(record[name],n,record['base'][kind],record['both'][kind])
        for j,key in enumerate(KEYS):
            a,b=record['base'],record['both']
            tables(record[key],n,a['gate_pass'][j],b['gate_pass'][j])
            close(b['log_mean'][key]-a['log_mean'][key],record['differences']['log_parts'][j]['mean'])
        tables(record['end_given_wrong'],n,record['base']['stop_wrong_argmax'],record['both']['stop_wrong_argmax'])
        for name,idx in [('base',0),('both',7)]:
            row=record[name]
            close(sum(row['log_mean'].values()),row['total_log_mean'])
            assert 0<=row['exact_cache']<=row['wider_cache']<=n
            assert abs(g['totals'][idx]-row['exact_cache'])<=row['cache_event_disagrees']
            if first:
                info=first['next'][name][tag]
                close(-info['nll'],row['log_mean']['answer_given_digit'])
                assert info['correct']==row['gate_pass'][1]
            if tag=='all':
                assert counter['first'][name]['cached_start_agrees']==n-row['first_disagrees']
        diff=record['differences']
        close(diff['log_total']['mean'],sum(x['mean'] for x in diff['log_parts']))
        close(diff['end_interaction']['mean'],diff['end_correct']['mean']-diff['end_wrong']['mean'])
    assert total['natural']==counter['analysis']['off']['pairs']['base_both']['128']['cells']['correct']


def audit(counter,controlled,anchor=None,report=None):
    first=None
    for r,names in [(counter,['counter.py','analyse.py','fast.py']),(controlled,['counter.py','analyse.py','forward.py'])]:
        assert r['scripts']=={k:sha((HERE/k).read_bytes()) for k in names}
    src=counter['source']
    assert src==controlled['source'] and src['upstream']==UPSTREAM and src['weights']==WEIGHTS
    assert src['tasks']==TASKS and src['batches']==96
    if anchor:
        first=json.loads(anchor.read_bytes())
        assert sha(encode(first['config']))==src['config']
        assert first['seal']==src['receipts']['tokens'] and first['weights']==WEIGHTS
        for k in ARMS:
            assert counter['first'][k]['top1']==first['next'][k]['all']['top1']
            assert counter['first'][k]['digit']==first['next'][k]['all']['correct']
    study(counter)
    forward(controlled,counter,first)
    if report:
        upstream=json.loads(report.read_bytes())
        assert all(src['receipts'][k]==r['file'] for k,r in upstream['jobs'].items())
        for phase in PHASES:
            for t in CUTS:
                for arm in ARMS:
                    want=upstream['generation'][arm+'_'+phase]['results'][str(t)]['all']
                    got=counter['analysis'][phase]['arms'][str(t)][arm]
                    assert all(got[k]==v for k,v in want.items())
    return dict(trajectories=sha(encode(counter)),control=sha(encode(controlled)),
                anchor=bool(first),generation_checked=bool(report))


def main():
    if not __debug__:
        raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--ingest',type=Path,nargs=2)
    p.add_argument('--folder',type=Path,default=HERE)
    p.add_argument('--anchor',type=Path)
    p.add_argument('--report',type=Path)
    ns=p.parse_args()
    paths=[ns.folder/name for name in ('counter.json','forward.json')]
    raw=[zlib.decompress(item.read_bytes()) for item in ns.ingest] if ns.ingest else [p.read_bytes() for p in paths]
    docs=[json.loads(b) for b in raw]
    assert all(encode(x)==b and len(b)<100000 for x,b in zip(docs,raw,strict=True))
    result=audit(*docs,ns.anchor,ns.report)
    if ns.ingest:
        for p,b in zip(paths,raw,strict=True):
            p.write_bytes(b)
    print(json.dumps(result))


if __name__=='__main__':
    main()
