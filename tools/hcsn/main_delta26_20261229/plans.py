"""Read only pinned public scientific inputs. Rebuild each count from the original ratios."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha1,sha256
import json,subprocess,sys
import numpy as np

HERE=Path(__file__).resolve().parent
DOC=HERE.parents[2]/'research/hcsn_main_delta26_20261229'
EXP=Path('experiments/multimodal_output_portfolio')
K=(1,2,3,12,24,255,65535,4294967295)
GUARD=EXP/'hia_budget_guard_20261229/budget_guard.hia'

def need(ok,detail):
    if not ok:raise ValueError(detail)

def digest(raw):return sha256(raw).hexdigest()

def read(f):return json.loads(f.read_bytes())

def verify(base):
    for file,sha in [('SOURCES.json','629a24d6bcdfabed80bbeb4739f648919f1934e53fabfd551bf43346ab527d2e'),
                     ('PLAN.md','cd4b48bc9041668675d8fbcd1f585ac0eeaf7726a4bcd7165734e518ff336ec4'),
                     ('DEPS.json','533b5ec94ee65d46501439a0d003fa1ef4f2d3a37ed3ebcaf717a125f2ab2b52')]:
        need(digest((DOC/file).read_bytes())==sha,'lock')
    q=read(DOC/'SOURCES.json')
    deps=read(DOC/'DEPS.json')
    total=0
    for a in q['changes']+q['prior']+deps:
        f=base/a.get('filename',a.get('path'))
        data=f.read_bytes()
        need(sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==a['sha'],f.name)
        if a in q['changes']:total+=len(data)
        if 'sha256' in a:need(digest(data)==a['sha256'] and q['commit']==a['ref'],'dependency')
    n=0
    for manifest in ('ndu_budget_rounding_20261229/ACTUAL_ARTIFACT_MANIFEST.json',
                     'conditional_ndu_control_20261229/COMPARISON_ARTIFACT_MANIFEST.json'):
        for a in read(base/EXP/manifest)['files']:
            data=(base/a['path']).read_bytes()
            need(len(data)==a['bytes'] and digest(data)==a['sha256'],'manifest entry')
            n+=1
    need(n==31 and len(q['changes'])==63,'delta drift')
    tests=subprocess.run([sys.executable,'-B','scripts/test_hepta_legacy_documents.py'],cwd=base,
                         stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
    need(tests.returncode==0 and b'Ran 12 tests' in tests.stdout and tests.stdout.endswith(b'OK\n'),'legacy suite')
    return dict(commit=q['commit'],prior=len(q['prior']),changes=len(q['changes']),commits=len(q['commits']),
                bytes=total,manifest_entries=n,dependencies=len(deps),legacy_tests=12)

def inputs(base):
    path=base/EXP/'conditional_ndu_control_20261229/results_qualification_v1/CONDITIONAL_POLICIES.npz'
    with np.load(path,allow_pickle=False) as z:all_rows=list(z['q'])
    need(len(all_rows)==60,'originals')
    rng=np.random.default_rng(2979)
    def row(k):
        return rng.multinomial(k,rng.dirichlet(np.ones(5)))[:4]
    for _ in range(32):
        first=row(1024)
        all_rows.append(np.vstack([first]+[row(1024-int(sum(first))) for _ in range(4)])/1024)
    return all_rows

def rational(a):
    need(a.shape==(5,4) and np.isfinite(a).all() and a.min()>=0,'profile')
    x=[[F(*float(y).as_integer_ratio()) for y in row] for row in a]
    avail=1-sum(x[0])
    need(avail>=0,'early')
    repaired=0
    for j in range(1,5):
        demand=sum(x[j])
        need(demand<=avail+F(2,10**13),'late')
        if demand>avail:
            x[j]=[v*avail/demand for v in x[j]]
            repaired+=1
    return x,repaired

def quantize(q,k):
    need(type(k) is int and 0<k<2**32,'units')
    x=[[int(k*v) for v in row] for row in q]
    for src,paid in zip(q,x,strict=True):
        need(all(0<=k*v-t<1 for v,t in zip(src,paid,strict=True)),'floor')
    need(max(map(sum,x[1:]))<=k-sum(x[0]),'overspend')
    return x

def generate(base):
    folder=base/EXP/'ndu_budget_rounding_20261229/results_rog_v1/results'
    map_=read(folder/'HIA_CASE_MAP.json')
    issued=read(folder/'HIA_WORKLOAD.json')['cases']
    with np.load(folder/'ROUNDING_POLICIES.npz',allow_pickle=False) as z:
        canonical=z['canonical']
        floors=z['floor']
    plans=[]
    selected=[]
    nfix=0
    mapping=[]
    for i,a in enumerate(inputs(base)):
        values,n=rational(a)
        nfix+=n
        need(np.array_equal(np.array(values,dtype=float),canonical[i]),'repaired policy')
        for k in K:
            x=quantize(values,k)
            need(np.array_equal(np.array(x,dtype=float)/k,floors[len(plans)]),'integer counts')
            plans.append((i,k,x))
            if i in (0,4,32,55,59) and k in (1,12,24,4294967295):
                rest=k-sum(x[0])
                mapping.append(dict(policy_index=i,units=k,case_start=len(selected),case_count=5,
                         early_returned_carry=rest,late_returned=[rest-sum(r) for r in x[1:]]))
                for j,row in enumerate(x):
                    budget=rest if j else k
                    selected.append(dict(function='remaining',arguments=[budget,*row],
                         expected=dict(status='returned',values=[budget-sum(row)])))
    need(mapping==map_ and selected==issued and len(issued)==100 and len(plans)==736,'published subset')
    return plans,issued,dict(repaired_late_rows=nfix,policies=92,grids=list(K),plans=len(plans),cases=len(issued),
           nonzero_early=sum(sum(x[0])>0 for _,k,x in plans),counts_compared=len(plans)*20)
