"""Sixth-panel changed-output analysis. The response fields do not
identify every internal lookup. Never release examples or row memberships.
"""
from pathlib import Path
import os,sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import sixth_verify as check
from observer_audit import pin,need,sha,compare_sets
def reduce_pair(data,baseline,rows):
    out={'n':len(rows)}
    if not rows:return out
    for metric in ('topic','route','joint','triple','exact','first'):
        old=baseline[0][metric]&rows;new=data[0][metric]&rows
        out[metric]=[len(old),len(new),len(new-old),len(old-new)]
    diffs=[data[1][i]-baseline[1][i]for i in rows]
    out['f1']=[sum(v>0 for v in diffs),sum(v<0 for v in diffs),float(sum(diffs)/len(rows))]
    return out
def run(source,pins,meta,prev,third,four,five,train,owner,public,manual,folder,primary,verification,manifest):
    cert=json.loads(verification.read_bytes());record=json.loads(manifest.read_bytes())
    need(record['seal']==cert['seal'] and record['program']==cert['program'])
    score=json.loads(pin(primary,cert['evaluation']))
    receipt=json.loads(pin(owner/'receipt_sixth.json',check.RECEIPT))
    arms=check.independent.inputs(folder,cert['seal'],cert['program'],receipt['projection'])
    names,db,truth,groups,blocks=check.inputs(source,pins,meta,prev,third,four,five,train,owner,public,manual,receipt)
    stats={a:compare_sets(x,names,db,truth)for a,x in arms.items()}
    out={}
    for label,official in score['comparisons'].items():
        name,prev=label.split('_vs_')
        a=arms[name];b=arms[prev]
        changes={}
        for k in ('subjects','relations','answers'):
            changes[k]={i for i in groups['all']if a[k][i]!=b[k][i]}
        fields=changes['subjects']|changes['relations']
        sets={i for i in groups['all'] if set(a['answers'][i])!=set(b['answers'][i])}
        changes['field_union']=fields
        changes['answer_set']=sets
        changes['order_change_only']=changes['answers']-sets
        changes['fields_no_set_change']=fields-sets
        changes['set_change_only']=sets-fields
        report={k:reduce_pair(stats[name],stats[prev],v)for k,v in changes.items()}
        report['block_support']=dict(field_union=len({blocks[i]for i in fields}),answer_set=len({blocks[i]for i in sets}))
        for field,metric in (('field_union','joint'),('answer_set','exact')):
            z=report[field].get(metric,[0,0,0,0])
            need(z[2:]==official['all'][metric][2:])
        out[label]=report
    return dict(code=sha(Path(__file__).read_bytes()),source=cert['evaluation'],
        estimand='Observed change in submitted outputs, not an internal activation mask',
        columns=['before','after','gains','losses'],f1=['improved','declined','mean_delta'],pairs=out)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==16)
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
