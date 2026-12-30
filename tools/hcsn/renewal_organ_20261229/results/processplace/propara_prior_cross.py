"""Extra post-seal attribution for a reference-only cross-slot subset.
Uses scores from the two authorized routes. Never loaded by the predictor.
"""
from pathlib import Path
from collections import Counter,defaultdict
import argparse,os,json
from propara_grid import check,sha,write,jsonb
from propara_score import norm,validate,references

def count(order,pred,truth,pairs):
    def slot():
        return dict(paragraphs=0,n=0,hits=Counter(),pairs={k:Counter()for k in pairs})
    out=defaultdict(slot);seen=defaultdict(set)
    for i,(_,row) in enumerate(order):
        names=[set(norm(v)for v in x.split(';') if norm(v))for x in row['participants']]
        labels=[[norm(v)for v in u]for u in truth[i]]
        text=list(map(norm,row['sentence_texts']))
        for j,z in enumerate(labels):
            for t,y in enumerate(z[1:],1):
                if y in ('?','-')or y in text[t-1] or not any(y in v for v in text[:t-1]):continue
                donors=[k for k,x in enumerate(labels)if k!=j and x[t-1]==y]
                keys=['prior']
                if donors:keys.append('prior_any_cross')
                if y==z[t-1]:keys.append('prior_same')
                elif not donors:keys.append('prior_other')
                else:
                    keys.append('prior_cross')
                    if any(names[k]&names[j]for k in donors):keys.append('alias_overlap')
                    else:keys.append('aliases_disjoint')
                    keys.append('one_donor'if len(donors)==1 else 'multiple_donors')
                    keys.append('was_absent' if z[t-1]=='-'else 'was_unknown' if z[t-1]=='?'else 'was_named')
                    keys.append('in_previous_sentence'if y in text[t-2]else 'older_than_previous')
                a={m:norm(x[i][j][t])for m,x in pred.items()}
                for key in keys:
                    s=out[key];seen[key].add(i);s['n']+=1
                    for m,v in a.items():s['hits'][m]+=int(v==y)
                    for p in pairs:
                        u,v=p.split('/');q=s['pairs'][p]
                        q['gain']+=a[u]==y and a[v]!=y
                        q['loss']+=a[v]==y and a[u]!=y
                        q['changed']+=a[u]!=a[v]
                        q['both_wrong_changed']+=a[u]!=a[v] and y not in (a[u],a[v])
    for key,s in out.items():
        s['paragraphs']=len(seen[key])
        for p,q in s['pairs'].items():
            u,v=p.split('/')
            check(s['hits'][u]-s['hits'][v]==q['gain']-q['loss'] and q['changed']==q['gain']+q['loss']+q['both_wrong_changed'],'pair counts')
    for key,labels in [('prior',['prior_same','prior_cross','prior_other']),
                       ('prior_cross',['aliases_disjoint','alias_overlap']),
                       ('prior_cross',['one_donor','multiple_donors']),
                       ('prior_cross',['was_absent','was_unknown','was_named']),
                       ('prior_cross',['in_previous_sentence','older_than_previous'])]:
        check(sum(out[k]['n']for k in labels if k in out)==out.get(key,{'n':0})['n'],'groups')
    return dict(out)

def run(root,split,private,predictions,seal,program,input_hash,primary,secondary,attribution):
    ref=json.loads(primary.read_bytes());rev=json.loads(secondary.read_bytes())
    z=json.loads(attribution.read_bytes())
    check(z['main_totals_checked'] and z['primary_sha256']==sha(primary.read_bytes()) and
          z['secondary_sha256']==sha(secondary.read_bytes()) and rev['verified'] and rev['paired_numerators'],'reports')
    check(z['seal']==ref['seal']==seal and z['split']==ref['split']==rev['split']==split and
          z['input']==ref['input']==input_hash and z['program']==ref['program']==program,'identity')
    pairs=list(ref['comparisons'])
    order,pred,m,seed=validate(root,split,private,predictions,seal,program,input_hash,pairs)
    check(m['outputs']==ref['outputs'] and seed.hex()==ref['order_key_after_seal'],'source')
    data=count(order,pred,references(root,split,order),pairs)
    if 'prior'in data:
        earlier=z['groups']['location/earlier']
        check(data['prior']['n']==earlier['support'][2] and
              all(data['prior']['hits'][k]==earlier['arms'][k][0]for k in pred),'reconciliation')
    else:check('location/earlier' not in z['groups'],'empty earlier')
    return dict(split=split,seal=seal,reconciled=True,groups=data,attribution=sha(attribution.read_bytes()))

if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ('root','split','private','predictions','seal','program','input_hash','primary','secondary','attribution','out'):
        p.add_argument(k,type=str if k in ('split','seal','program','input_hash')else Path)
    args=vars(p.parse_args());out=args.pop('out')
    print(write(out,jsonb(run(**args))))