"""Independent count verification, input and frozen training predictions only."""
import argparse,json,hashlib
from pathlib import Path
def need(x):
    if not x:raise ValueError('independent recount')
def count(input_path,arm,expected):
    b=Path(input_path).read_bytes()
    need(hashlib.sha256(b).hexdigest()=='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2')
    data=[json.loads(z) for z in b.split(b'\n')[:-1]]
    pred=Path(arm)
    need(pred.name!='key.jsonl'and expected!='ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28')
    raw=pred.read_bytes()
    need(raw.endswith(b'\n')and hashlib.sha256(raw).hexdigest()==expected)
    y=[json.loads(z)for z in raw.split(b'\n')[:-1]]
    need(len(y)==len(data)==4257)
    k=max(len(a)for a in y)
    def newrow():
        return dict(actions=0,selected=0,removed=0,added=0,active_to_blank=0,blank_displays=0,formulas=0,selected_rows=0)
    stages=[newrow()for _ in range(k+2)]
    blanks=total=selected=duplicates=empty_text=repeat_text=cont=shared=changed_col=unchanged=0
    for (table,q),a in zip(data,y):
        need(len(q)==len(a))
        sets=[]
        for d in a:
            for x in d:need(len(x)==2 and all(type(l)is int for l in x) and 0<=x[0]<len(table)-1 and 0<=x[1]<len(table[0]))
            z=set(map(tuple,d));sets.append(z)
            total+=1;selected+=len(z);duplicates+=len(d)-len(z)
            blanks+=not z
            texts=[table[r+1][c]for r,c in z]
            empty_text+=texts.count('')
            repeat_text+=len(texts)-len(set(texts))
        b=set()
        for i,s in enumerate(stages):
            active=i<len(a)or i>=k
            v=sets[i]if i<len(a)else set()if i==k else sets[-1]
            if b and i<len(a):
                cont+=1;unchanged+=v==b
                intersect=bool({r for r,c in v}&{r for r,c in b})
                shared+=intersect
                changed_col+=intersect and {c for r,c in v}!={c for r,c in b}
            s['actions']+=active
            s['selected']+=len(v)if active else 0
            s['removed']+=len(b-v)
            s['added']+=len(v-b)
            s['active_to_blank']+=bool(b)and not v
            s['blank_displays']+=not v and i!=k+1
            s['formulas']+=2*len(v)
            s['selected_rows']+=max(1,len(v))
            b=v
    return dict(arm_sha256=expected,training_actions=total,selected=selected,empty_predictions=blanks,
          duplicate_coordinates=duplicates,empty_selected_text=empty_text,duplicate_text_within_set=repeat_text,
          nonempty_prior=cont,shared_previous_rows=shared,same_prior_set=unchanged,
          shared_rows_and_different_column_sets=changed_col,stages=stages)
def verify(receipt,r):
    actual=json.loads(Path(receipt).read_bytes())
    for a,b in [('prediction_turns','training_actions'),('predicted_unique_cells','selected'),
                ('predicted_blank_turns','empty_predictions'),('arm_sha256','arm_sha256'),
                ('duplicates_ignored','duplicate_coordinates'),('previous_nonempty','nonempty_prior'),
                ('shared_previous_rows','shared_previous_rows')]:
        need(actual[a]==r[b])
    need(actual['private_workspace_removed']and actual['public_dialogs']==actual['undo_restored']==4257)
    need(len(r['stages'])==len(actual['phase_receipts']))
    for i,j in zip(actual['phase_receipts'],r['stages']):
        need(all(i[k]==v for k,v in j.items()))
        need(all(i[k]for k in ('read_only_db_match','stale_and_double_ack_refused','ods_unchanged','no_external_links')))
    r.update(verified=True,materialized_formulas=sum(x['formulas']for x in r['stages']),
            checked_actions=sum(x['actions']for x in r['stages']))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('input_path');p.add_argument('arm');p.add_argument('sha256')
    p.add_argument('--receipt')
    a=p.parse_args();r=count(a.input_path,a.arm,a.sha256)
    if a.receipt:verify(a.receipt,r)
    print(json.dumps(r,sort_keys=True,separators=(',',':')))
