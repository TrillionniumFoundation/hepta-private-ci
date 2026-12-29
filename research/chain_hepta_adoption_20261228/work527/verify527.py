"""Recompute carry, budget cases and scalar video results from frozen numerical evidence."""
import json,math
from pathlib import Path
def need(x):
    if not x:raise ValueError('review')
def solve(row):
    original,a,expected,first,second=row
    need(len(a)==5 and all(type(x)is int and 0<=x<2**32 for x in a))
    result=a[0]-sum(a[1:])
    need(result>=0 and result==expected==first==second)
    return result
def check_hia(d):
    need(d['order']=='baseline'and d['training']==0)
    need(len(d['map'])==len(d['early'])==20 and len(d['rows'])==len(d['late'])==80)
    groups={}
    for i,(policy,n,start,count,carry,targets)in enumerate(d['map']):
        need([policy,n]==[[0,4,32,55,59][i//4],[1,12,24,4294967295][i%4]])
        a=d['early'][i];need(start==i*5==a[0] and count==5 and a[1][0]==n)
        need(solve(a)==carry and len(targets)==4)
        for j in range(4):
            b=d['late'][i*4+j]
            k=d['rows'][i*4+j]
            need(b[0]==start+j+1 and b[1][0]==a[3] and solve(b)==targets[j])
            need(k==[i,policy,n,j,start+j+1,i,carry,carry,b[1][1:],targets[j]])
            need(sum(a[1][1:])+sum(b[1][1:])+b[3]==n)
        groups.setdefault(str(policy),[]).append(carry)
    return dict(logical=100,native_observations=200,early_to_late=80,carry=groups)
def measure(x):
    mse,n,rows,horizons=x
    need(len(horizons)==4 and len(rows)==2 and n==sum(c for c,m in rows)==34)
    need(abs(math.fsum(c*m for c,m in rows)/n-mse)<1e-12 and abs(math.fsum(horizons)/4-mse)<1e-12)
    return mse
def check_quality(d):
    ref={k:measure(x)for k,x in d['ref'].items()}
    base=ref['last_observed_frame']
    out={}
    for x in d['rows']:
        vals=[(measure(row),step) for step,row in x['history']]
        need([v[1]for v in vals]==[0,50,100] and min(vals)[1]==x['step'])
        need(x['windows']==800 and x['trained']==x['gates']['selected_checkpoint_trained'])
        need(x['passed']==all(x['gates'].values()) and not x['passed'])
        test={k:measure(m)for k,m in x['effects'].items()}
        need(all(a>b for a,b in zip(x['effects']['normal'][3],d['ref']['last_observed_frame'][3])))
        need(all(a[1]>b[1]for a,b in zip(x['effects']['normal'][2],d['ref']['last_observed_frame'][2])))
        out[x['name']]=dict(validation=[m for m,s in vals],step=x['step'],test=test,
            ratio_to_last=test['normal']/base,failed=[k for k,v in x['gates'].items()if not v],
            gradient=x['gradient'],passed=x['passed'])
    return dict(references=ref,runs=out)
def local(r):
    need(r['exit']==0 and r['all_passed']and r['source_unchanged'] and len(r['sources'])==5)
    need(r['training_steps']==r['actual_model_calls']==0)
    rows=r['cases']
    need(len(set(x[0]for x in rows))==len(rows)==14 and all(x[1]for x in rows))
    need(rows[5][2]==23 and rows[5][4]==dict(dense_macs=93,events=9,neural_calls=9,output_bytes=100))
    need(all(x[3]==1 for x in rows[6:]))
    return dict(passed=14,concurrent_pairs=8,crash_exit=23)
def main():
    p=Path(__file__).resolve().parent
    d=json.loads((p/'projection527.json').read_text())
    return dict(hia=check_hia(d),video=check_quality(d['video']),
                shared=local(json.loads((p/'local527.json').read_text())))
if __name__=='__main__':print(json.dumps(main(),indent=2,sort_keys=True))
