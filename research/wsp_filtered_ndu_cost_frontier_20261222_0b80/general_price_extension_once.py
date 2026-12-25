"""Independent componentwise extension to distinct edited and parent query prices."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time

ROOT=Path(__file__).resolve().parent
EVENT='wsp0b80-filtered-price-components-extension-once-v1'

def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def need(x,m):
    if not x:raise ValueError(m)
def interval(v):
    x=tuple(F(y) for y in v);need(len(x)==2 and x[0]<=x[1],'ordered pair');return x
def delta(a,b):return a[0]-b[1],a[1]-b[0]
def shown(x):return dict(exact=list(map(str,x)),display_midpoint=float(sum(x)/2))

def main(expected):
    start=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(2,3));resource.setrlimit(resource.RLIMIT_AS,(128<<20,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,)*2);resource.setrlimit(resource.RLIMIT_CORE,(0,0));signal.alarm(5)
    raw=(ROOT/'GENERAL_PRICE_EXTENSION_PROTOCOL.json').read_bytes()
    need(hashlib.sha256(raw).hexdigest()==expected and len(raw)<16384,'frozen exact extension')
    p=json.loads(raw);need(p['event']==EVENT and p['status']=='FROZEN_REVIEWED_POSTHOC_EXTENSION','one event')
    need(pin(Path(__file__).read_bytes())==p['source'],'own exact source')
    data={}
    for key,ref in p['inputs'].items():
        path=Path(ref['path']);need(not path.is_symlink() and path.stat().st_size==ref['bytes']<256<<10,'bounded original')
        b=path.read_bytes();need(pin(b)=={k:ref[k] for k in ('bytes','sha256')},'original exact bytes');data[key]=json.loads(b)
    original=data['original'];perf=data['performance'];cost=data['cost']
    need(original['complete'] and original['all_five_other_filtered_policies_excluded'],'completed previous separate result')
    for key in ('performance','cost'):
        need(original['input_pins'][key]==p['inputs'][key],'same previous sealed aggregate')
    pa,pb=original['comparison_pair'];need((pa,pb)==('filtered_pgd20','filtered_direct_belief49'),'fixed pair')
    names=[x['policy'] for x in original['proofs']];need(len(names)==5,'all five prior comparisons')
    axis=original['world_axis_sha256'];fields={}
    for name in [pa,pb,*names]:
        need(perf[name]['world_axis_sha256']==axis and perf[name]['worlds']==177,'fixed exposed world axis')
        for field in ('expected_decisions','expected_fallback'):
            need(cost[name][field]['world_axis_sha256']==axis,'same cost axis')
        fields[name]=dict(mean=interval(perf[name]['reward_mean_interval']),risk=interval(perf[name]['cvar95_interval']),
            decisions=interval(cost[name]['expected_decisions']['mean_interval']),
            fallback=interval(cost[name]['expected_fallback']['mean_interval']))
    proofs=[]
    for name in names:
        margins={}
        for key in fields[name]:
            a,b,t=fields[pa][key],fields[pb][key],fields[name][key]
            combined=(3*a[0]+b[0])/4,(3*a[1]+b[1])/4
            margins[key]=combined[0]-t[1] if key=='mean' else t[0]-combined[1]
        proofs.append(dict(policy=name,strict_lower_margins={k:str(v) for k,v in margins.items()},
            display_margins={k:float(v) for k,v in margins.items()},all_strict=all(v>0 for v in margins.values())))
    a,b=fields[pa],fields[pb]
    pair=dict(mean_gain=delta(a['mean'],b['mean']),risk_reduction=delta(b['risk'],a['risk']),
        additional_edited_queries=delta(a['decisions'],b['decisions']),additional_parent_queries=delta(a['fallback'],b['fallback']))
    result=dict(complete=True,event=EVENT,posthoc=True,source=p['source'],input_pins=p['inputs'],proofs=proofs,
        all_five_excluded_for_general_nonnegative_shared_prices=all(x['all_strict'] for x in proofs),
        model='mu - kappa*risk - (edited_query_price + gate_price)*D - parent_query_price*F',
        assumptions=['all prices and kappa nonnegative','edited-query unit price shared across seven arms',
            'parent-query price may differ from edited-query price','gate unit price shared across arms',
            'gate construction/storage and encoder sharing not measured','177 exposed own-law worlds only'],
        executed_mixture=False,mixture_CVaR_computed=False,all_policy_optimum=False,
        pair_difference={k:shown(v) for k,v in pair.items()},new_model=0,new_DP=0,new_PMF=0,new_optimizer=0,
        CPU_before_result=time.process_time(),wall_before_result=time.monotonic()-start)
    out=ROOT/'general_price_completed';out.mkdir(mode=0o700,exist_ok=False)
    body=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode();need(len(body)<1<<20,'result write budget')
    with (out/'RESULT.json').open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
    for path in (out,ROOT):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print(json.dumps(dict(complete=True,event=EVENT,result=pin(body),all_five_excluded=all(x['all_strict'] for x in proofs),
        CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-start)),flush=True)
    need(time.process_time()<2 and time.monotonic()-start<5,'terminal resource budget')

if __name__=='__main__':
    need(len(sys.argv)==2,'one protocol SHA');main(sys.argv[1])
