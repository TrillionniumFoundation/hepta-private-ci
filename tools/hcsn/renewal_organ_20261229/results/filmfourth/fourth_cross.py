"""Supplemental aggregates for intersections of hop and template cohort.
Do not change the score or the predeclared acceptance rules.
"""
from pathlib import Path
from fractions import Fraction
import sys,os,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import fourth_verify as audit
from fourth_verify import sha,pin,need
METRICS=('topic','top10','route','joint','triple','exact','first')
def review(source,pins,meta,previous,third,train,owner,public,manual,folder,scores,lockpath,verified):
    lock=json.loads(lockpath.read_bytes());cert=json.loads(verified.read_bytes())
    need(lock['seal']==cert['seal'] and lock['program']==cert['program'])
    prior=json.loads(pin(scores,cert['evaluation']))
    projection=json.loads(pin(owner/'receipt_fourth.json',audit.RECEIPT))
    arms=audit.inputs(folder,lock['seal'],lock['program'],projection['projection'])
    db,cat,truth,groups,blocks=audit.evidence(source,pins,meta,previous,third,train,owner,public,manual,projection)
    perf={name:audit.compare_sets(records,cat,db,truth)for name,records in arms.items()}
    out={}
    for h in (1,2,3):
        hop=f'{h}-hop'
        for family in ('old','additional','unseen'):
            items=groups[hop]&groups[family]
            if not items:continue
            entry=dict(n=len(items),arms={},paired={})
            for name,(correct,f1,*_)in perf.items():
                row={k:len(ix&items)for k,ix in correct.items()if k in METRICS}
                row.update({k:0 for k in METRICS if k not in row})
                row['macro_f1']=float(sum(f1[i]for i in items)/len(items))
                entry['arms'][name]=row
            for key in prior['comparisons']:
                a,b=key.split('_vs_')
                if a!='spanlocal'and key not in ('span1_vs_spanroot','span2_vs_span1','span3_vs_span2'):continue
                result={}
                for k in ('joint','exact','triple'):
                    base=perf[b][0][k]&items;cur=perf[a][0][k]&items
                    result[k]=[len(base),len(cur),len(cur-base),len(base-cur)]
                result['macro_f1_delta']=float(sum(perf[a][1][i]-perf[b][1][i]for i in items)/len(items))
                entry['paired'][key]=result
            out[hop+'/'+family]=entry
    for key in ('1-hop','2-hop','3-hop','old','additional','unseen'):
        bucket=[v for k,v in out.items()if key in k.split('/')]
        if not bucket:continue
        for a,expected in prior['arms'].items():
            for metric in METRICS:need(sum(v['arms'][a][metric]for v in bucket)==expected[key][metric])
        for pair in bucket[0]['paired']:
            for metric in ('joint','exact','triple'):
                combined=[sum(v['paired'][pair][metric][i]for v in bucket)for i in range(4)]
                need(combined==prior['comparisons'][pair][key][metric])
    return dict(supplementary=True,score=cert['evaluation'],source=sha(Path(__file__).read_bytes()),groups=out)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==14)
    print(json.dumps(review(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
