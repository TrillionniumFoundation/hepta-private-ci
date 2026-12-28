"""Recompute latency comparisons on any machine with Python 3.11+. No recordings required."""
from pathlib import Path
from statistics import median
import hashlib
import json
import math
import sys

from control import STAGES,calibrate,replay,aggregate,finishes
from bellman import Stopping
from publish import evaluate
from sensitivity import compare

BASE=Path(__file__).resolve().parent


def sha(b):
    return hashlib.sha256(b).hexdigest()


def measured_groups(data):
    return data['evaluation']+data['external']+data['replica']


def audit(data,receipt):
    assert sha(json.dumps(data,separators=(',',':'),allow_nan=False).encode())==receipt['source_sha256']
    assert [len(data[k]) for k in ('evaluation','external','replica','live')]==[4,8,16,8]
    assert data['power']['joules'] is None
    plan=calibrate(data['evaluation'])
    assert plan==data['plan']
    records=[]
    for batch in measured_groups(data)+data['live']:
        seen=0
        live='wall_ns' in batch
        if not live:
            assert len(batch['stages'])==3
        for k,stage in enumerate(batch['stages']):
            assert stage['calls']==16>>k
            assert all(x>=0 for x in stage['compute'].values())
            assert stage['compute_ns']==sum(stage['compute'].values())
            seen+=stage['compute_ns']
            assert stage['clock_ns']>=seen
            if live:
                last=k+1==len(batch['stages'])
                due=plan['deadlines_ns'][4]
                assert (k==2 or stage['clock_ns']+plan['worst'][k]>due)==last
                assert ('receipt' in stage)==last
                if not last:
                    continue
                assert batch['wall_ns']>=stage['clock_ns']+stage['exit_ns']
            assert stage['exit_ns']==sum(stage['exit'].values())
            assert all(x>=0 for x in stage['exit'].values())
            assert len(bytes.fromhex(stage['receipt']))==32
            assert 0<=stage['correct']<=16 and stage['moment']>=1 and stage['sampled_moment']>=1
            assert stage['retained_macs']<=(0,4096,397312)[k]
            assert stage['executed_macs']==stage['retained_macs']+2048*(k==2)
            records.append(stage['receipt'])
    assert len(records)==receipt['exits']==92 and len(set(records[:84]))==84
    for g,live in zip(data['external'],data['live'],strict=True):
        k=len(live['stages'])-1
        for field in ('receipt','moment','sampled_moment','correct'):
            assert live['stages'][k][field]==g['stages'][k][field]
    assert receipt['files']==64*len(records)
    assert sha(''.join(records).encode())==receipt['root']


def audit_publication(data):
    pub=json.loads((BASE/'published.json').read_text())
    sig=json.loads((BASE/'published_audit.json').read_text())
    assert sig['source_sha256']==sha(json.dumps(pub,separators=(',',':'),allow_nan=False).encode())
    records=[]
    for old,live in zip(data['external'],pub['published'],strict=True):
        before=0
        for k,h in enumerate(live['stages']):
            assert before<=h['clock_ns']-h['compute_ns']
            assert h['ready_ns']>=h['clock_ns']+h['exit_ns']
            assert h['exit_ns']==sum(h['exit'].values()) and h['compute_ns']==sum(h['compute'].values())
            before=h['ready_ns']
            for key in ('receipt','correct','moment','sampled_moment','calls'):
                assert h[key]==old['stages'][k][key]
            records.append(h['receipt'])
    assert sig['files']==64*len(records) and sig['exits']==len(records)
    assert sig['root']==sha(''.join(records).encode())
    extra=evaluate(data,pub)
    assert extra==json.loads((BASE/'publication.json').read_text())
    for x,y in zip(extra['simulated'],extra['no_reserve'],strict=True):
        assert x['misses']==y['misses']
    test=data['external']+data['replica']
    assert compare(test,data['plan'])==json.loads((BASE/'sensitivity.json').read_text())


def physical(groups,budget):
    rows=[]
    for g in groups:
        k=len(g['stages'])-1
        step=g['stages'][k]
        rows.append((k,g['wall_ns'],step['moment'],step['sampled_moment'],step['correct']))
    return aggregate(rows,budget)


def component(groups,j):
    mark=[]
    for g in groups:
        costs={}
        for step in g['stages'][:j+1]:
            for key,amount in step['compute'].items():
                costs[key]=costs.get(key,0)+amount
        for key,amount in g['stages'][j]['exit'].items():
            costs[key]=costs.get(key,0)+amount
        costs['total']=sum(costs.values())
        assert costs['total']==finishes(g)[j]
        mark.append(costs)
    avg={k:round(sum(m.get(k,0) for m in mark)/len(mark)/1e6,5) for k in sorted(mark[0])}
    times=sorted(m['total'] for m in mark)
    return dict(mean_ms=avg,median_ms=round(median(times)/1e6,5),
                p95_ms=round(times[math.ceil(.95*len(mark))-1]/1e6,5))


def results(data):
    plan=data['plan']
    test=data['external']+data['replica']
    rows=replay(test,plan)
    stop=Stopping(data['evaluation'])
    for budget,row in zip(plan['deadlines_ns'],rows,strict=True):
        row['bellman']=stop.replay(test,budget)
        assert all(v['expected']>=row['oracle']['expected'] for v in row.values())
    # Every clock decision must be reproducible after hiding the rows' future costs and scores.
    for b in plan['deadlines_ns']:
        for g in test:
            k=stop.action(g,b)
            masked=dict(stages=[{'compute_ns':s['compute_ns']} for s in g['stages'][:k+1]])
            assert stop.action(masked,b)==k
    return dict(test_groups=len(test),components={name:component(test,k) for k,name in enumerate(STAGES)},
                plan=plan,test=rows,live=physical(data['live'],plan['deadlines_ns'][4]),
                matched_trace=replay(data['external'],plan)[4]['worst'])


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    data=json.loads((BASE/'traces.json').read_text())
    receipt=json.loads((BASE/'audit.json').read_text())
    audit(data,receipt)
    audit_publication(data)
    report=results(data)
    if sys.argv[1:]==['--emit']:
        print(json.dumps(report,indent=1))
    else:
        assert report==json.loads((BASE/'report.json').read_text())
        print('latency / traces, receipts, measured gates, equal deadlines and Bellman replay passed')
