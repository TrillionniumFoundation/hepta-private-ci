"""Read retained records only, without importing or re-executing trial code."""
from pathlib import Path
import hashlib
import json
import lzma

q = Path(__file__).resolve().parent
review = Path(__file__).parent
digest = lambda b: hashlib.sha256(b).hexdigest()
sha = lambda f: digest((q / f).read_bytes())
report = {'schema': 'hepta.semantic_transfer.retained_review.v1',
          'scope': 'Static review plus retained aggregate arithmetic; no simulation reruns, re-grading, RNG, new controls, model or native calls.',
          'source_commit': '3b37680436ef89ff5440f00b2df539f1dca78f44',
          'integrated_commit': '76f866ad33dc88eec82092d34de06484d9b185c1',
          'readme_sha256': sha('README.zh-CN.md'), 'records': {}}
used = set()
def load(tag, n):
    names = [tag + '_' + name for name in ['PROTOCOL.json','EXECUTION.json','RESULT.jsonl.xz','STDERR.txt']]
    p,e = (json.loads((q / x).read_bytes()) for x in names[:2])
    zipped=(q/names[2]).read_bytes()
    raw = lzma.decompress(zipped)
    assert sha(names[0]) == e['protocol_sha256']
    assert p['source_sha256'] == sha(p['source']) and p['planned_calls']==1
    assert e['start_utc'] > p['frozen_utc'] and e['exit']==0
    assert e['stored_sha256'] == digest(zipped) and e['stored_bytes']==len(zipped)
    assert e['stdout_sha256'] == digest(raw) and e['stdout_bytes']==len(raw)
    assert sha(names[3]) == e['stderr_sha256'] and not (q/names[3]).stat().st_size
    if tag=='PORTFOLIO':assert p['dependency']=='audit_batch.py '+sha('audit_batch.py')
    header,*cells = map(json.loads,raw.splitlines())
    assert len(cells)==n
    assert all(len(c['rows'])==128 for c in cells)
    report['records'][tag] = {'sha256': {f:sha(f) for f in names+[p['source']]}, 'unpacked_sha256':digest(raw),
            'strata':n, 'worlds':128*n,'header':header}
    return cells
def seeds(c, expected, pilot=False):
    assert c['seed_start']==expected
    for b in [expected]+([expected+1000000] if pilot else []):
        s = set(range(b,b+128))
        assert not (s&used)
        used.update(s)

risk = load('RISK',10)
rr={}
for i,c in enumerate(risk):
    gi,mi=divmod(i,5)
    n,ds=[(6,[1,2,3,4,5]),(24,[4,8,12,16,20])][gi]
    mode=[0,1,2,3,'shift'][mi]
    assert (c['symbol_count'], c['observed_per_role'], c['mode'])==(n,ds,mode)
    seeds(c,437950000+10000*gi+1000*mi)
    rows=c['rows']
    totals,ever=c['totals_by_density'],c['worlds_with_any_false_across_snapshots']
    assert len(totals)==5 and len(ever)==4 and all(len(r)==5 for r in rows)
    for j,d in enumerate(ds):
        assert len(totals[j])==4 and all(len(r[j])==4 for r in rows)
        for arm in range(4):
            obs = [r[j][arm] for r in rows]
            assert totals[j][arm]==[sum(x) for x in zip(*obs,strict=True)]
            for co,wr,ab,net,tp,fp,flag,cf,ft,el in obs:
                assert co+wr+ab==6*(n-d) and net==co-wr
                assert 0<=cf<=ab and 0<=wr<=ft<=co+wr and 0<=tp+fp<=el<=15
                assert flag==int(fp>0) and tp<=(0 if mode=='shift' else mode)
                assert fp or ft==0
                if arm==3: assert wr==fp==0
                if arm==2 and n==6: assert el==0
    assert ever==[sum(any(r[j][arm][6] for j in range(5)) for r in rows) for arm in range(4)]
    rr[f'{n}:{mode}'] = {'worlds_ever_false':ever, 'net_by_arm':[sum(t[a][3] for t in totals) for a in range(4)]}
assert rr['24:0']['worlds_ever_false']==[119,7,1,0]
assert rr['24:3']['net_by_arm']==[15330,12383,10680,17996]
assert rr['24:shift']=={'worlds_ever_false':[128,128,128,0],'net_by_arm':[-1101,-1101,-1101,0]}
report['records']['RISK']['recounted']=rr

audit = load('AUDIT',16)
ar={}
for i,c in enumerate(audit):
    gi,mi=divmod(i,4)
    m=[8,32,128,256][gi]
    mode=['stable','independent','mixed','clustered'][mi]
    s=[0,0,20,18][gi]
    assert (c['queued_per_role'],c['mode'],c['s'])==(m,mode,s)
    seeds(c,438050000+gi*10000+mi*1000)
    assert c['totals']==[sum(x) for x in zip(*c['rows'],strict=True)]
    assert sum(r[6]>0 for r in c['rows'])==c['false_worlds']==0
    for nv,ov,p,a,rel,net,fail,pn,pfail,inf in c['rows']:
        assert p==6*s and 0<=fail<=a<=6 and rel==a*(m-s) and inf==6*int(s==0)
        assert max(nv,0)<=ov<=7*6*m and -9*rel<=net+2*p<=7*rel
        assert (7*rel-net-2*p)%16==0 and 0<=pfail<=6
    ar[f'{m}:{mode}']=c['totals']
assert ar['128:clustered'][5:9]==[-30720,0,-236544,768]
a=report['records']['AUDIT']
exact=a['header']['exact']
assert exact['population_sizes_and_bad_counts']==sum(m+1 for m in range(1,257))==33152
x,y=exact['max_bad_acceptance_fraction']
assert (x,y)==(736971701700,88749815264600) and 120*x<y
a['recounted']=ar

portfolio=load('PORTFOLIO',24)
acc=[[0]*6 for _ in range(4)]
for i,c in enumerate(portfolio):
    gi,mi=divmod(i,6)
    mode=['stable','independent','mixed','clustered','one_bad','noisy'][mi]
    n=[8,32,128,256][gi]
    assert c['size']==n and c['mode']==mode
    seeds(c,438150000+gi*10000+mi*1000,True)
    assert all(len(r)==4 for r in c['rows'])
    for arm in range(4):
        z=[sum(t) for t in zip(*(r[arm] for r in c['rows']),strict=True)]
        assert z==c['totals'][arm]
        acc[arm]=[x+y for x,y in zip(acc[arm],z,strict=True)]
    for r in c['rows']:
        x,y=r[:2]
        assert x[1]==y[1] and x[3:]==y[3:] and x[0]>=y[0] and y[2]-x[2]==2*(x[0]-y[0])
        for arm,(p,rel,net,accept,bad,neg) in enumerate(r):
            assert p+rel<=6*n and 0<=bad<=accept<=(6 if arm<2 else 1) and 0<=neg<=6
            assert -9*rel<=net+2*p<=7*rel and (7*rel-net-2*p)%16==0
            if arm==3:assert p>=12
            if arm>=2:assert bad==int(accept and net<=0)
assert acc==[[175104,813454,5033666,4678,2,2],[114126,813454,5155622,4678,2,2],
             [10801,666606,3942160,1067,10,363],[49211,848247,5564747,1571,3,32]]
assert portfolio[0]['totals'][2][1:3]==[5376,36096]
assert portfolio[4]['totals'][2][-2:]==[0,56] and portfolio[4]['totals'][3][-1]==1
assert portfolio[5]['totals'][3][2]==-1269
report['records']['PORTFOLIO']['recounted']=acc
report['checked_vectors']={'risk_world_snapshot_arm':1280*5*4, 'audit_world':2048, 'portfolio_world_arm':3072*4}
report['method_limits'] = [
    'Extrema for 33152 pairs (M,K) are retained aggregate outputs, not a per-case trace. Count and strict inequality were independently checked, not re-executed. Source proof and execution identities complement this limitation.',
    'Trials expose aggregate rows, not hidden tables, per-probe draws or individual query traces. This audit checks retained arithmetic, scheduling, source dataflow and stated boundaries; it does not regenerate random samples or independently attest chronology.',
    'A computationally fixed pseudo-random seed allows replay. It is not a deployment mechanism for uniformly sampling commitments unknown at commitment time.'
]
p=review/'CDE_RETAINED_METRICS_REVIEW_V1.json'
assert json.loads(p.read_bytes()) == report
print("Retained records and their reported aggregates agree.")
