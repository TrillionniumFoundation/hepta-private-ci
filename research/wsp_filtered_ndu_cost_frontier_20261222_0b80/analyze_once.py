"""Post-hoc exact affine cost analysis of four sealed aggregate files only."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time

ROOT=Path(__file__).resolve().parent
EVENT='wsp0b80-filtered-seven-arm-cost-frontier-once-v1'
PAIR=('filtered_pgd20','filtered_direct_belief49')
WEIGHTS=(F(3,4),F(1,4))

def need(x,message):
    if not x: raise ValueError(message)

def pin(raw): return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def read(ref):
    path=Path(ref['path']);need(not path.is_symlink(),'no input symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
             before.st_size==ref['bytes']<=256<<10,'bounded original input')
        with os.fdopen(fd,'rb',closefd=False) as f: raw=f.read(before.st_size+1)
        after=os.fstat(fd)
        need(all(getattr(before,k)==getattr(after,k) for k in
                 ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')) and
             pin(raw)=={k:ref[k] for k in ('bytes','sha256')},'stable exact input')
        return raw
    finally: os.close(fd)

def interval(raw):
    need(type(raw) is list and len(raw)==2 and all(type(x) is str for x in raw),'saved rational interval')
    value=tuple(F(x) for x in raw);need(value[0]<=value[1],'ordered interval');return value

def plus(a,b): return a[0]+b[0],a[1]+b[1]
def minus(a,b): return a[0]-b[1],a[1]-b[0]
def scale(a,k):
    need(k>=0,'nonnegative coefficient');return a[0]*k,a[1]*k
def divide(a,b):
    need(b[0]>0,'positive denominator');v=[x/y for x in a for y in b];return min(v),max(v)
def repr_interval(a): return dict(exact=list(map(str,a)),display_midpoint=float(sum(a)/2),width=str(a[1]-a[0]))

def main(expected):
    start=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(3,4));resource.setrlimit(resource.RLIMIT_AS,(128<<20,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));signal.alarm(5)
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();need(len(raw)<16384 and hashlib.sha256(raw).hexdigest()==expected,'frozen protocol')
    p=json.loads(raw);need(p['event']==EVENT and p['status']=='FROZEN_REVIEWED_POSTHOC_ANALYSIS','one posthoc event')
    need(pin(Path(__file__).read_bytes())==p['source'],'exact source')
    out=ROOT/'completed';out.mkdir(mode=0o700,exist_ok=False);written=[]
    def save(name,value):
        b=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        need(len(b)<=1<<20 and sum(x['bytes'] for x in written)+len(b)<=1<<20,'precharged output budget')
        with (out/name).open('xb') as f: f.write(b);f.flush();os.fsync(f.fileno())
        row=dict(name=name,**pin(b));written.append(row);return row
    save('EVENT_LOCK.json',p)
    data={k:json.loads(read(ref)) for k,ref in p['inputs'].items()}
    manifest={x['name']:x for x in data['manifest']};need(len(manifest)==len(data['manifest'])==1427,'original complete output manifest')
    for role,name in [('result','RESULT.json'),('performance','POOLED_BOUNDS.json'),('cost','POOLED_EXPECTED_COST_BOUNDS.json')]:
        need(manifest[name]==dict(name=name,**{k:p['inputs'][role][k] for k in ('bytes','sha256')}),'original output binding')
    result=data['result'];need(result['complete'] and result['new_fixed_policy_root_distribution_expansions']==2655,
        'completed original experiment, no new distributions')
    perf,cost=data['performance'],data['cost'];names=['E6_BASELINE']+sorted(x for x in perf if x.startswith('filtered_'))
    need(len(names)==8 and set(perf)==set(cost) and len(perf)==15,'same original 15-policy axis')
    axis=perf['E6_BASELINE']['world_axis_sha256'];rows={}
    for name in names:
        need(perf[name]['worlds']==177 and perf[name]['world_axis_sha256']==axis and
             perf[name]['directed_bounds_for_original_rational_distribution'],'original uniform177 directed bounds')
        for field in ('expected_decisions','expected_fallback'):
            need(cost[name][field]['world_axis_sha256']==axis,'same cost world axis')
        d=interval(cost[name]['expected_decisions']['mean_interval'])
        f=interval(cost[name]['expected_fallback']['mean_interval'])
        need(d[0]>0 and f[0]>=0,'nonnegative saved counts')
        rows[name]=dict(mean=interval(perf[name]['reward_mean_interval']),
            risk=interval(perf[name]['cvar95_interval']),decisions=d,fallback=f,queries=plus(d,f))
    base=rows['E6_BASELINE'];coeff={}
    for name in names[1:]:
        row=rows[name];coeff[name]=dict(a=minus(row['mean'],base['mean']),
            b=minus(base['risk'],row['risk']),e=minus(row['queries'],base['queries']),d=row['decisions'])
    combination={k:plus(scale(rows[PAIR[0]][k],WEIGHTS[0]),scale(rows[PAIR[1]][k],WEIGHTS[1]))
                 for k in ('mean','risk','queries','decisions')}
    proofs=[]
    for name in names[1:]:
        if name in PAIR:continue
        target=rows[name]
        margins=dict(mean=combination['mean'][0]-target['mean'][1],
            risk=target['risk'][0]-combination['risk'][1],
            queries=target['queries'][0]-combination['queries'][1],
            gate_decisions=target['decisions'][0]-combination['decisions'][1])
        proofs.append(dict(policy=name,strict_margins={k:str(v) for k,v in margins.items()},
            display_margins={k:float(v) for k,v in margins.items()},all_strict=all(v>0 for v in margins.values())))
    p0,b0=[rows[n] for n in PAIR];de=minus(p0['queries'],b0['queries'])
    switch=dict(intercept=divide(minus(p0['mean'],b0['mean']),de),
        kappa_coefficient=divide(minus(b0['risk'],p0['risk']),de),
        gate_coefficient=divide(minus(p0['decisions'],b0['decisions']),de))
    controls={n:{k:repr_interval(v) for k,v in row.items()} for n,row in coeff.items()}
    outcome=dict(complete=True,event=EVENT,posthoc=True,input_pins=p['inputs'],world_axis_sha256=axis,
        all_five_other_filtered_policies_excluded=all(x['all_strict'] for x in proofs),proofs=proofs,
        comparison_pair=list(PAIR),affine_score_combination_weights=list(map(str,WEIGHTS)),
        not_an_executed_randomized_policy=True,no_CVaR_of_mixture_inferred=True,
        conditional_uniform_query_price=True,query_price_per_arm_equality_not_measured=True,
        positive_price_domain=['kappa>=0','query_price>=0','gate_price>=0'],
        relative_NDU_formula='a + kappa*b - query_price*e - gate_price*d',relative_coefficients=controls,
        query_price_switch_formula='intercept + kappa_coefficient*kappa - gate_coefficient*gate_price',
        query_price_switch={k:repr_interval(v) for k,v in switch.items()},
        gate_free_belief_beats_parent_for_all_nonnegative_kappa_and_query_price=(
            coeff[PAIR[1]]['a'][0]>0 and coeff[PAIR[1]]['b'][0]>0 and coeff[PAIR[1]]['e'][1]<0),
        gate_only_break_even={n:repr_interval(divide(coeff[n]['a'],coeff[n]['d'])) for n in PAIR},
        all_policy_global_optimality=False,completion_constraint_evaluated=False,
        new_model=0,new_Actor=0,new_DP=0,new_PMF=0,new_optimizer=0,new_worlds=0,production_admitted=False,
        CPU_before_result=time.process_time(),wall_before_result=time.monotonic()-start,
        max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result_pin=save('RESULT.json',outcome);save('OUTPUT_MANIFEST.json',written.copy())
    for path in (out,ROOT):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print(json.dumps(dict(complete=True,event=EVENT,result=result_pin,all_five_excluded=outcome['all_five_other_filtered_policies_excluded'],
        CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-start,output_bytes=sum(x['bytes'] for x in written))),flush=True)
    need(time.process_time()<3 and time.monotonic()-start<5,'post-fsync and stdout resource gate')

if __name__=='__main__':
    need(len(sys.argv)==2,'one frozen SHA');main(sys.argv[1])
