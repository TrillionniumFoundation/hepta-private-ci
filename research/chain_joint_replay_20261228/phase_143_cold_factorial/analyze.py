"""Descriptive paired contrasts on 16 archival calls. No statistical independence is assumed."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
from itertools import combinations
import json
from pathlib import Path
import runpy
from statistics import mean,median

HOME=Path(__file__).resolve().parent
PROJECTION='3978c3bc6b8bbbe071073d75072442a103ecfe35093b137fee194bd115ae5121'
CASES='ABCD'
ORDER=['ABDC','BCAD','CDBA','DACB']
PAIR=['BA','DC','CA','DB','DA','CB']
MS=10**6


def need(v,detail):
    if not v:
        raise ValueError(detail)


def fixed(x):
    # Difference is always changed minus control, expressed in nanoseconds.
    d={a+'-'+b:x[a]-x[b] for a,b in PAIR}
    d['source']=(d['B-A']+d['D-C'])/F(2)
    d['window']=(d['C-A']+d['D-B'])/F(2)
    d['cross']=d['D-C']-d['B-A']
    need(d['cross']==d['D-B']-d['C-A'] and d['source']+d['window']==d['D-A'],'factor algebra')
    return d


def rnd(ns):
    return round(float(F(ns)/MS),6)


def measure(values):
    return dict(mean_ms=rnd(mean(values)),median_ms=rnd(median(values)),
                min_ms=rnd(min(values)),max_ms=rnd(max(values)))


def paired(rows):
    d=[fixed(row) for row in rows]
    result={}
    for key in d[0]:
        series=[v[key] for v in d]
        leave=[mean(series[:i]+series[i+1:]) for i in range(len(rows))]
        result[key]=dict(**measure(series),paired_ms=list(map(rnd,series)),
                         leave_one_mean_ms=list(map(rnd,leave)),
                         negative=sum(x<0 for x in series),positive=sum(x>0 for x in series),
                         zero=series.count(0))
    return result


def orientation(rows):
    # Each pair occurs twice each way. Report both sets without adjusting the clock.
    out={}
    for a,b in PAIR:
        key=a+'-'+b
        out[key]={}
        for early in [True,False]:
            delta=[row[a]-row[b] for row in rows if (list(row).index(a)<list(row).index(b))==early]
            need(len(delta)==2,'pair ordering balance')
            out[key]['changed_first' if early else 'changed_last']=dict(ms=list(map(rnd,delta)),mean_ms=rnd(mean(delta)))
    return out


def solve(data,target):
    """Solve the tiny descriptive least-squares normal equations exactly, including a rank check."""
    cols=list(zip(*data))
    dot=lambda x,y:sum((F(a)*b for a,b in zip(x,y)),F(0))
    a=[[dot(x,y) for y in cols+[target]] for x in cols]
    for j in range(len(a)):
        pivot=next((i for i in range(j,len(a)) if a[i][j]),None)
        need(pivot is not None,'column rank')
        a[pivot],a[j]=a[j],a[pivot]
        den=a[j][j]
        a[j]=[x/den for x in a[j]]
        for k in range(len(a)):
            if j!=k:
                a[k]=[x-a[k][j]*p for x,p in zip(a[k],a[j])]
    coeff=[line[-1] for line in a]
    residual=[y-dot(row,coeff) for row,y in zip(data,target)]
    need(all(dot(col,residual)==0 for col in cols),'normal equation residual')
    return coeff


def order_check(rows,carry):
    # Sensitivity only. Missing predecessor is set to the mean (zero centered effect).
    # The only measured previous case considered here is the immediately preceding one.
    data=[]
    observed=[]
    previous=None
    for b,row in enumerate(rows):
        if carry=='reset':
            previous=None
        for p,(a,value) in enumerate(row.items()):
            design=[1]+[int(b==k) for k in (1,2,3)]+[int(p==k) for k in (1,2,3)]
            design.extend(int(a==k) for k in 'BCD')
            if carry!='none':
                design.extend(int(previous==k)-int(previous=='A') for k in 'BCD')
            data.append(design)
            observed.append(value)
            previous=a
    beta=solve(data,observed)
    effects=fixed(dict(zip(CASES,[F(0)]+beta[7:10])))
    if carry=='none':
        simple=fixed({a:mean(row[a] for row in rows) for a in CASES})
        need(effects==simple,'additive position and block adjustment')
    return dict(rank=len(beta),cells_minus_rank=len(data)-len(beta),
                adjusted_ms={k:rnd(x) for k,x in effects.items()})


def panel(calls,field):
    rows=[{x['writer']:F(x[field]) for x in calls[k:k+4]} for k in range(0,16,4)]
    need([''.join(x) for x in rows]==ORDER,'fixed order')
    columns=[{x['writer']:F(x[field]) for x in calls[k::4]} for k in range(4)]
    need(all(set(c)==set(CASES) for c in columns),'position balance')
    per_case={k:[row[k] for row in rows] for k in CASES}
    summaries={k:measure(v) for k,v in per_case.items()}
    rows_result=paired(rows)
    positions=paired(columns)
    need(all(rows_result[k]['mean_ms']==positions[k]['mean_ms'] for k in rows_result),'same marginals')
    savings={}
    for a,b in PAIR:
        savings[a+'-'+b]=round(float((1-mean(per_case[a])/mean(per_case[b]))*100),6)
    for label,new,prior in [('source','BD','AC'),('window','CD','AB')]:
        cost=lambda treatment:sum(sum(per_case[a]) for a in treatment)
        savings[label]=round(float((1-cost(new)/cost(prior))*100),6)
    gap=min(per_case['A']+per_case['B'])-max(per_case['C']+per_case['D'])
    return dict(case_ms=summaries,by_block=rows_result,by_position=positions,
                first_or_last=orientation(rows),savings_pct_of_pooled_means=savings,
                min_8_minus_max_32_ms=rnd(gap),
                mean_by_position_ms=[rnd(mean(col.values())) for col in columns],
                mean_by_block_ms=[rnd(mean(row.values())) for row in rows],
                order_sensitivity={kind:order_check(rows,kind) for kind in ('none','reset','continuous')})


def derive(obj):
    calls=obj['calls']
    need(obj['order']==ORDER and len(calls)==16 and obj['initial_cold_calls']==16,'denominator')
    need([c['index'] for c in calls]==list(range(16)) and
         obj['successful_readbacks']==16 and obj['valid_new_processes']==32 and
         len(set(obj['readback_pairs']))==16,'matched record')
    need(all(type(c['elapsed_ns']) is int and 0<c['elapsed_ns']<10**10 and
             c['elapsed_ns']<=c['runner_span_ns'] for c in calls),'two clocks')
    inside=Counter(row[k:k+2] for row in ORDER for k in range(3))
    need(inside==Counter(a+b for a in CASES for b in CASES if a!=b),'within-row carryover')
    bridges=[x[-1]+y[0] for x,y in zip(ORDER,ORDER[1:])]
    return dict(projection_sha256=PROJECTION,mount=obj['mount'],order=ORDER,
                within_block_ordered_pairs=dict(inside),extra_across_rows=bridges,
                case_meaning=dict(A=[8,False],B=[8,True],C=[32,False],D=[32,True]),
                scope='one fixture and host; 16 serial calls plus 16 readbacks; no independence or pressure attribution',
                creation=panel(calls,'elapsed_ns'),runner_span_for_context=panel(calls,'runner_span_ns'))


def run(source=None):
    data=(HOME/'measurements.json').read_bytes()
    need(hashlib.sha256(data).hexdigest()==PROJECTION,'four-way projection')
    obj=json.loads(data)
    if source:
        reader=runpy.run_path(str(HOME/'project.py'))
        need(reader['project'](reader['decode'](source))==obj,'archival events')
    return derive(obj)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--archive',type=Path,help='optional full factorial.zb64 evidence')
    cli.add_argument('--check',action='store_true')
    args=cli.parse_args()
    text=json.dumps(run(args.archive),sort_keys=True,indent=2,allow_nan=False)+'\n'
    if args.check:
        need((HOME/'analysis.json').read_text()==text,'recomputed result')
        print('OK: archival projection' if args.archive else 'OK: sealed measurements', 'and within-sample contrasts')
    else:
        print(text,end='')
