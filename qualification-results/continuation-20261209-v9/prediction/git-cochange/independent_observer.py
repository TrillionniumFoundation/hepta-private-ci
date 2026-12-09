"""Independently execute each frozen decision to inspect a real Git change and score the untouched commits."""
import collections
import hashlib
import json
import math
import resource
import statistics
import subprocess
import time
from fractions import Fraction
from pathlib import Path
import sys

root = Path.cwd()
owner = json.loads((root/'owner/ALL-TARGETS.json').read_bytes())
ordered = sorted(owner)[294:]
assert len(ordered)==75

def digest(b):return hashlib.sha256(b).hexdigest()
def json_bytes(o): return (json.dumps(o,sort_keys=True,separators=(',',':'))+'\n').encode()

def actual_check(k):
    item=owner[k]
    args=['git','--git-dir',str(root.parent/'objects.git'),'diff','--no-ext-diff','--no-renames','--name-status','-z',item['parent'],item['commit'],'--','codex-rs']
    before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic_ns()
    process=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    data,err=process.communicate();elapsed=time.monotonic_ns()-start;after=resource.getrusage(resource.RUSAGE_CHILDREN)
    assert process.returncode==0 and not err,err[:150]
    fields=data.split(b'\0')[:-1];assert len(fields)%2==0
    crates=set();paths=[]
    for status,f in zip(fields[::2],fields[1::2]):
        name=f.decode();parts=name.split('/')
        if status in (b'A',b'M') and len(parts)>3 and parts[1].startswith('hepta-') and parts[2]=='src' and name.endswith('.rs') and 'test' not in name:
            crates.add(parts[1]);paths.append(name)
    assert item['anchor_path'] in paths and crates-{item['anchor_crate']}==set(item['co_changed'])
    return dict(pid=process.pid,rc=process.returncode,event=k,observed_extra=bool(crates-{item['anchor_crate']}),source_sha256=digest(data),
            joint_crates=len(crates),wall_ns=elapsed,cpu_ns=round(1e9*((after.ru_utime-before.ru_utime)+(after.ru_stime-before.ru_stime))))

def sign(xs):
    w=sum(x>0 for x in xs);loss=sum(x<0 for x in xs);n=w+loss
    p=Fraction(sum(math.comb(n,k) for k in range(w,n+1)),2**n)
    return dict(wins=w,losses=loss,ties=len(xs)-n,one_sided_p=str(p))

def main():
    cfg=json.loads((root/'RESEARCH-SEALS.json').read_bytes());probs={}
    for mode,expected in cfg['frozen'].items():
        b=(root/(mode+'-FROZEN.json')).read_bytes();assert digest(b)==expected
        arms=json.loads(b)
        for name,p in arms.items():probs[mode+'.'+name]=p['p']
    comparator='ordinary.'+cfg['strong_ordinary'];assert comparator in probs
    probs['always_check']=[1.0]*75;probs['never_check']=[0.0]*75
    assert all(len(x)==75 and all(0<=z<=1 for z in x) for x in probs.values())
    out=root/'external-actions';out.mkdir(mode=0o700)
    truth={};ledger=[];case_rows={}
    for k in ordered:
        row=actual_check(k);assert int(row['observed_extra'])==owner[k]['y']
        truth[k]=int(row['observed_extra']);ledger.append(dict(arm='independent_census',**row))
    scores={};briers={}
    for arm,forecast in probs.items():
        rows=[];losses=[];stdloss=[];nl=[];counts=collections.Counter();binned=collections.defaultdict(list)
        for i,(k,p) in enumerate(zip(ordered,forecast)):
            y=truth[k];check=p>=.25;calls=0;observed=None;cpu=wall=0
            if check:
                action=actual_check(k);calls=1;observed=int(action['observed_extra']);assert observed==y
                wall=action['wall_ns'];cpu=action['cpu_ns'];ledger.append(dict(arm=arm,**action))
            missed=int(not check and y);unit_cost=.25*calls+missed
            rows.append(dict(index=i,event=k,forecast=p,owner_target=y,check=check,observed=observed,missed=missed,unit_cost=unit_cost))
            counts.update(dict(checks=calls,missed=missed,positives=y,detected=int(check and y),cpu_ns=cpu,wall_ns=wall))
            counts['true_pos_at_half']+=int(y and p>=.5);counts['true_neg_at_half']+=int(not y and p<.5)
            losses.append((p-y)**2);stdloss.append(unit_cost);nl.append(-math.log(max(1e-15,p if y else 1-p)))
            binned[min(9,int(10*p))].append((p,y))
        case_rows[arm]=rows;briers[arm]=losses
        scores[arm]=dict(n=75,actual_checks=counts['checks'],misses=counts['missed'],detected=counts['detected'],positives=counts['positives'],
              brier=statistics.mean(losses),nll=statistics.mean(nl),cost_units=sum(stdloss),cpu_ns=counts['cpu_ns'],wall_ns=counts['wall_ns'],
              positive_recall_at_half=counts['true_pos_at_half']/max(1,counts['positives']),negative_recall_at_half=counts['true_neg_at_half']/max(1,75-counts['positives']),
              ece=sum(abs(sum(p-y for p,y in group)) for group in binned.values())/75)
    blocks=[]
    for i in range(0,75,8):
        difference=statistics.mean(a-b for a,b in zip(briers[comparator][i:i+8],briers['hcsn.full'][i:i+8]));blocks.append(difference)
    pair=sign(blocks);gate=scores['hcsn.full']['brier']<scores[comparator]['brier'] and Fraction(pair['one_sided_p'])<=Fraction(1,20)
    (out/'CALLS.jsonl').open('xb').write(b''.join(json_bytes(r) for r in ledger))
    (out/'CASES.json').open('xb').write(json_bytes(case_rows))
    summary=dict(comparator=comparator,arbitration='frozen threshold 0.25; read-only real Git',cases=75,positive=sum(truth.values()),
       arms=scores,census_calls=75,selected_real_checks=len(ledger)-75,operations=len(ledger),distinct_process_ids=len({r['pid'] for r in ledger}),paired_blocks=blocks,paired_test=pair,
       primary_passed=gate,source=digest((root/'owner/ALL-TARGETS.json').read_bytes()),model_seals=cfg['frozen'],disjoint_scientific_commits=75,formal_seven_role_adoption=False)
    (out/'RESULT.json').open('xb').write(json_bytes(summary));print(json.dumps(summary,sort_keys=True))
if __name__=='__main__':main()
