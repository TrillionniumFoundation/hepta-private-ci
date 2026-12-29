"""Independent standard-library replay verifier for the 92-stream experiment."""
import argparse
from collections import defaultdict
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics
import struct

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_real_20261229'
CASE='cell_journal::tests::temporal::v2::real::actions_seven_head_prefix_and_successor'
MODELS='paired reverse wrong empty bias instant'.split()
Q=1<<24
PANEL_NAMES=['online_cell_20261228','frequency_transfer_20261228','brier_guard_20261228/reserve']


def check(condition,msg):
    if not condition:
        raise ValueError(msg)


def expected(obj,actual,tol=1e-14):
    if isinstance(obj,dict):
        check(obj.keys()==actual.keys(),'keys')
        for key,v in obj.items():
            expected(v,actual[key],tol)
    elif isinstance(obj,float):
        check(math.isclose(obj,actual,rel_tol=0,abs_tol=tol),'statistic')
    else:
        check(type(obj)==type(actual) and obj==actual,'discrete fact')


def sha(data):
    return sha256(data).hexdigest()


def mean(vals):
    return statistics.mean(vals)


def metrics(records):
    # Use exact fractions through all Brier averages and comparisons.
    table=defaultdict(lambda:defaultdict(list))
    risks=defaultdict(lambda:defaultdict(list))
    mistakes=defaultdict(lambda:[0,0,0])
    for record in records:
        for arm,preds in record['predictions'].items():
            loss=[]
            for p,y in zip(preds,record['y'][9:16],strict=True):
                q=max(Fraction(0),min(Fraction(1),p))
                val=(q-y)**2
                loss.append(val)
                mistakes[arm][0]+=int(p!=q)
                mistakes[arm][1]+=int(y==1 and p<Fraction(1,2))
                mistakes[arm][2]+=int(y==0 and p>=Fraction(1,2))
            table[arm][record['repo']].append(mean(loss))
            risks[arm][record['repo']].append(.5*math.log(mean(math.exp(2*x) for x in loss)))
    scores={}
    comparisons={}
    base={key:mean(v) for key,v in table['paired'].items()}
    for arm,by_repo in table.items():
        avg={key:mean(v) for key,v in by_repo.items()}
        clipped,fp,fn=mistakes[arm]
        scores[arm]=dict(brier=float(mean(avg.values())),risk=mean(mean(g) for g in risks[arm].values()),
                         clipped=clipped,success_as_failure=fp,failure_as_success=fn)
        if arm=='paired':
            continue
        gain={k:avg[k]-base[k] for k in avg}
        trim=min(mean(v for k,v in gain.items() if k!=hold) for hold in gain)
        wins=sum(v>Fraction(1,10**10) for v in gain.values())
        ties=sum(abs(v)<=Fraction(1,10**10) for v in gain.values())
        comparisons[arm]=dict(gain=float(mean(gain.values())),win=wins,tie=ties,loss=len(avg)-wins-ties,
             min_drop_one=float(trim),passes=bool(mean(gain.values())>1e-10 and wins*2>len(gain) and trim>1e-10))
    return dict(repos=len(base),streams=len(records),targets=len(records)*7,
        failures=sum(7-sum(r['y'][9:16]) for r in records),scores=scores,comparisons=comparisons)


def inspect_packet(repo,packet,results,job):
    raw=packet.read_bytes()
    check(sha(raw)==results['physical']['packet_sha256']==job['wire']['sha256'],'input packet')
    check(raw[:8]==b'Q61HCSN1' and raw[8:40].hex()==results['parent']['full_forward_sha256'],'header')
    unique=struct.unpack_from('<H',raw,40)[0]
    check(unique==349,'dictionary count')
    offset=42+28*1025*4+unique*4096
    check(sha(raw[42:42+28*1025*4])==results['physical']['head_rows_f32'],'identity')
    total=[0]*6
    values=[]
    report=bytearray()
    clips=defaultdict(int)
    squared=defaultdict(int)
    duplicate=defaultdict(int)
    for name in PANEL_NAMES:
        data=(repo/'research'/('hcsn_'+name)/'panel.json').read_bytes()
        check(sha(data)==results['panels'][name],'panel')
        for s in json.loads(data):
            y=s['y'][:16]
            start=datetime.fromisoformat(s['t'][0])
            for i in range(16):
                t,observed,k=struct.unpack_from('<QBH',raw,offset+123*i)
                diff=datetime.fromisoformat(s['t'][i])-start
                check(t==10+int(diff.total_seconds()*1e6) and observed==y[i] and k<unique,'input')
            keys=offset+16*123
            table={}
            for arm,name0 in enumerate(MODELS):
                a,b=struct.unpack_from('<ii',raw,keys+8*arm)
                q=[struct.unpack_from('<i',raw,keys+48+(j*6+arm)*4)[0] for j in range(8)]
                report.extend(struct.pack('<10q',a,b,*q))
                values0=[]
                for v,label in zip(q[:7],y[9:16],strict=True):
                    p=Fraction(v,Q)
                    values0.append(p)
                    total[arm]+=(max(0,min(Q,v))-label*Q)**2
                table[name0]=values0
            prior=Fraction(sum(y[:8])+1,10)
            table['last']=list(map(Fraction,y[8:15]))
            table['fixed']=[prior]*7
            table['running']=[Fraction(1+sum(y[:i]),2+i) for i in range(9,16)]
            table['half']=[(p+prior)/2 for p in table['empty']]
            for j,p in enumerate(table['paired']):
                q=max(0,min(1,p))
                label=y[j+9]
                kind=('low' if p<0 else 'high' if p>1 else 'in_range')+('_success' if label else '_failure')
                clips[kind]+=1
                squared[kind]+=(q-label)**2-(table['empty'][j]-label)**2
                for arm in MODELS[1:]:
                    duplicate[arm]+=int(q==max(0,min(1,table[arm][j])))
            values.append(dict(repo=s['repo'],y=y,predictions=table))
            offset+=13476
    check(len(values)==92 and len(raw)==offset,'packet length')
    check(total==job['wire']['squared'] and sha(report)==job['wire']['scores_sha256'],'wire ref')
    check(results['primary_pass'] is False and results['additional_value_pass'] is False,'claims')
    check(results['online'] is False and results['authority'] is False,'authority')
    all_metrics=metrics(values)
    expected(all_metrics,results['evaluation'])
    expected(metrics([v for v in values if len(set(v['y']))==2]),results['nonconstant_16'])
    check(any(not all_metrics['comparisons'][a]['passes'] for a in ('empty','reverse','wrong')),'primary')
    return dict(checked_all_repo_metrics=True,checked_nonconstant=True,
        event_mean={k:v/(644*Q**2) for k,v in zip(MODELS,total)},
        diagnostic_paired_counts=dict(clips),diagnostic_paired_minus_empty_summed_brier={
            k:float(v) for k,v in squared.items()},tied_events_after_clip=dict(duplicate),
        score_sha256=sha(report),event_sums_squared=total)


def verify_native(d,job):
    t=job['tree']
    wire=job['wire']
    check(d['listed']==352 and d['tree']==t['index_sha256'] and d['source']==t['before'],'native tree')
    check(d['revision']==t['main'] and d['patch']==t['patch_sha256'],'native patch')
    check(d['cleanup'] is True and type(d['all_library_tests']) is bool,'native flags')
    check(all(d[k] is False for k in ('production','authority','deployment')),'native authority')
    check(d['build_command']==['cargo','test','-p','codex-hepta-neuron','--lib','--offline','-j','1','--no-run'],
          'native build')
    expected({CASE:['REAL-COUNTS 92 1472 41216 552 94300 644 460',
                    'REAL-SQUARED '+' '.join(map(str,wire['squared']))]},d['exact_cases'])
    expected(dict(packet=wire['sha256'],xz=wire['xz_sha256'],features=wire['feature_sha256'],
               scores=wire['scores_sha256'],numerator=wire['squared'],denominator=644*(1<<48),
               online=False,full_trunk_in_rust=False),d['replay'])
    return dict(measured_rust_cases=1,all_library_tests=d['all_library_tests'],
                library_suite_passed=352 if d['all_library_tests'] else None,
                matched=True,tree=d['tree'],recovered_segments=184,native_warnings=d['warnings'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('packet',type=Path)
    p.add_argument('--native',type=Path)
    p.add_argument('--job',type=Path,default=OUT/'JOB.json')
    arg=p.parse_args()
    job=json.loads(arg.job.read_bytes())
    report=inspect_packet(arg.repo,arg.packet,json.loads((OUT/'RESULT.json').read_bytes()),job)
    if arg.native:
        report['native']=verify_native(json.loads(arg.native.read_bytes()),job)
    print(json.dumps(report,sort_keys=True,indent=2))
