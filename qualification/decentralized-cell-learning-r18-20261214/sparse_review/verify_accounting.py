"""Independent ledger read-back from complete support histograms; no kernel runs."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys

if not __debug__:
    raise RuntimeError('accounting verification must not run under Python -O')
base=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_bytes())
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
frozen=read(base/'SOURCE_MANIFEST.json')
for name,expected in frozen['files'].items():
    assert digest(base/name)==expected
r=read(base/'statistics.json')
assert r['source_sha256']==digest(base/'describe.py')
assert r['source_freeze_sha256']==digest(base/'SOURCE_MANIFEST.json')
assert r['input_manifest_sha256']==digest(base/'INPUTS.json')
assert r['state_kernels_executed']==r['solvers_executed']==r['witnesses_executed']==0
assert (base/'SOURCE_MANIFEST.enospc-empty.json').read_bytes()==b''
assert frozen['prior_write_failure']['descriptive_experiments_executed']==0
checked=0

def summary(v):
    global checked
    h={int(s):n for s,n in v['histogram'].items()}
    assert set(h)==set(range(63)) and all(type(n) is int and n>=0 for n in h.values())
    n=sum(h.values());first=sum(s*c for s,c in h.items());second=sum(s*s*c for s,c in h.items())
    assert (n,first,second)==(v['rows'],v['sum_support'],v['sum_squared_support'])
    assert v['dense_gram_terms']==n*62*62 and v['dense_rhs_terms']==n*62*27
    if n:
        expected={'mean':Fraction(first,n),'second_moment':Fraction(second,n),
            'variance':Fraction(n*second-first*first,n*n),'mean_density':Fraction(first,n*62),
            'gram_nonzero_fraction':Fraction(second,n*62*62),'rhs_nonzero_fraction':Fraction(first,n*62*27),
            'combined_nonzero_fraction':Fraction(second+first,n*62*89)}
        for key,q in expected.items():
            assert q==Fraction(v[key]['numerator'],v[key]['denominator']) and float(q)==v[key]['decimal']
        support=[s for s,c in h.items() if c]
        assert min(support)==v['min_support'] and max(support)==v['max_support']
        for qtext,actual in v['quantiles_inverted_cdf'].items():
            q=Fraction(qtext);rank=(q.numerator*n+q.denominator-1)//q.denominator
            assert sum(c for s,c in h.items() if s<actual)<rank<=sum(c for s,c in h.items() if s<=actual)
    checked+=1
    return h

total=summary(r['global_support'])
band_sum={s:0 for s in range(63)}
for band in r['density_bands']:
    h=summary(band['summary'])
    assert all(not c or band['support_min']<=s<=band['support_max'] for s,c in h.items())
    for s,c in h.items():band_sum[s]+=c
assert band_sum==total
groups={}
for group in r['original_source_groups']:
    assert group['original_source_group'] not in groups
    groups[group['original_source_group']]=summary(group['summary'])
assert len(groups)==87 and {s:sum(h[s] for h in groups.values()) for s in total}==total
active=total.copy();removed=set()
for i,frontier in enumerate(r['full_source_boundaries']):
    if i:
        group=frontier['removed_original_source_group'];assert group not in removed
        removed.add(group);active={s:active[s]-groups[group][s] for s in active}
    else:
        assert frontier['sign']==1 and frontier['removed_original_source_group'] is None
    assert summary(frontier['active'])==active and min(active.values())>=0
assert len(r['full_source_boundaries'])==88 and len(removed)==87 and not any(active.values())
for stream in r['streams']:
    width=stream['batch_rows']
    for sign,phase in stream['phases'].items():
        c,f=phase['events'],phase['flushes'];a=62*89
        assert phase['rows']==15607 and phase['pairs']==1218599 and phase['rhs']==133043
        expected_events=(15607+width-1)//width if sign=='1' else sum((sum(h.values())+width-1)//width for h in groups.values())
        assert c==expected_events
        assert f==c if width<65536 or sign=='-1' else f==5
        ledger=phase['explicit_dense_array_entries']
        assert ledger['local_delta_initialization']==ledger['state_commit']==c*a
        assert ledger['histogram_length']==ledger['local_histogram_accumulation']==f*a
        assert ledger['total']==2*(c+f)*a
        assert 0<phase['max_pairs_per_block']<=262144 and phase['max_rhs_per_block']<=phase['max_pairs_per_block']
b=r['profile_numeric_bounds'];n,d,k,w=65536,128,64,r['environment']['intp_bytes']
assert b['visible_numeric_add_bound_bytes']==16*n*d+3*n*d*w+24*n+8*d*(d+k)+8*d*d+3*262144*w+2*d*w
before=digest(base/'statistics.json');checks=[]
for argv,error in [([sys.executable,'-O',str(base/'describe.py'),'--help'],'must not run under Python -O'),
                   ([sys.executable,str(base/'describe.py')],'create-only statistics output')]:
    p=subprocess.run(argv,capture_output=True,text=True,check=False)
    assert p.returncode!=0 and error in p.stderr
    checks.append(dict(argv=argv,exit_code=p.returncode,expected_error=error))
assert digest(base/'statistics.json')==before
receipt=dict(passed=True,summary_histograms_checked=checked,source_groups=87,source_frontiers=88,
    stream_widths=5,statistics_sha256=before,verifier_sha256=digest(Path(__file__)),
    boundary_checks=checks,statistics_unchanged=True,new_statistics_runs=0,state_kernels_executed=0)
with (base/'VERIFICATION.json').open('x') as stream:
    json.dump(receipt,stream,sort_keys=True,indent=2);stream.write('\n')
print(json.dumps(receipt,sort_keys=True))
