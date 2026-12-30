"""Separate trusted scorer. Open original targets only after matching
the complete predictions, question projection, source and protocol receipts.
This file never exports questions, answer text, predictions or row outcomes."""
import json,sys,hashlib,os,math
from pathlib import Path
from collections import defaultdict,Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import meta_project as proj
from meta_project import need,TEST,TOTAL
def rows(path):
    need(path.is_file()and not path.is_symlink())
    h=hashlib.sha256()
    values=[]
    with path.open('rb')as f:
        for line in f:
            h.update(line)
            z=json.loads(line.decode('utf8'))
            need(type(z)is list and all(type(x)is str and x for x in z)and len(z)==len(set(z)))
            values.append(tuple(z))
    need(len(values)==TOTAL)
    return values,h.hexdigest()
def add(stats,candidates,target):
    p=set(candidates)
    need(len(p)==len(candidates)and ''not in target and target)
    common=len(target&p)
    stats['n']+=1
    stats['predicted_items']+=len(p)
    stats['target_items']+=len(target)
    stats['intersection']+=common
    stats['empty']+=int(not candidates)
    stats['top1']+=int(bool(candidates)and candidates[0]in target)
    stats['exact_set']+=int(p==target)
    stats['macro_f1_sum']+=2*common/(len(p)+len(target))
def finish(s):
    need(s['n']>0)
    return dict(s,macro_f1=s['macro_f1_sum']/s['n'],
                micro_f1=2*s['intersection']/(s['predicted_items']+s['target_items']))
def validate(base,seal,questions,guesses,prediction_digest,implementation_digest):
    # The source hash identifies the sealed run. It is supplied independently
    # by the run owner and does not certify any sandbox or implementation.
    need(len(implementation_digest)==64 and all(x in '0123456789abcdef'for x in implementation_digest))
    predictions,observed=rows(guesses);need(observed==prediction_digest)
    seed=(seal/'ordering.bin').read_bytes()
    receipt=json.loads((seal/'receipt.json').read_bytes())
    need(proj.commit(seed)==receipt['order_commitment'])
    need(proj.identity(Path(proj.__file__).read_bytes())==receipt['protocol'])
    held=questions.read_bytes()
    need([len(held),proj.identity(held)]==receipt['files']['blind_questions.jsonl'])
    supplied=held.split(b'\n');need(supplied.pop()==b''and len(supplied)==TOTAL)
    pins=json.loads((seal/'projection_inputs.json').read_bytes())
    banks={}
    for h,n in enumerate(TEST,1):
        for variant in ('vanilla','ntm'):
            data=proj.verified(base,f'{h}-hop/{variant}/qa_test.txt',pins)
            banks[h,variant]=list(proj.lines(data,n))
    pairs=proj.order(seed);need(len(set(pairs))==TOTAL)
    for raw,(h,s,i) in zip(supplied,pairs,strict=True):
        need(json.loads(raw)==proj.qpart(banks[h,s][i]))
    stats=defaultdict(Counter);stash={}
    for (h,s,i),output in zip(pairs,predictions,strict=True):
        gold=set(banks[h,s][i].partition('\t')[2].split('|'))
        for key in ['all',s,f'{h}-hop',f'{h}-hop/{s}']:
            add(stats[key],output,gold)
        stash[h,s,i]=(frozenset(output),frozenset(gold))
    pair=Counter()
    for h,n in enumerate(TEST,1):
        for j in range(n):
            a,g=stash[h,'vanilla',j];b,k=stash[h,'ntm',j]
            pair['pairs']+=1
            pair['same_target']+=int(g==k)
            pair['same_estimate']+=int(a==b)
            pair['both_exact']+=int(a==g and b==k)
            pair['vanilla_only_exact']+=int(a==g and b!=k)
            pair['ntm_only_exact']+=int(a!=g and b==k)
            pair['neither_exact']+=int(a!=g and b!=k)
    need(pair['pairs']==sum(TEST))
    return dict(scoring_sha256=proj.identity(Path(__file__).read_bytes()),
        implementation_sha256_as_declared=implementation_digest,predictions_sha256=observed,
        projection_sha256=receipt['files']['blind_questions.jsonl'][1],
        order_commitment=receipt['order_commitment'],
        counts={k:finish(v)for k,v in sorted(stats.items())},pairs=dict(pair))
def controls():
    v=Counter()
    for x,z in [(['A','B'],{'B','A'}),([],{'C'}),(['X','A'],{'A'}),(['C'],{'C','D'})]:
        add(v,x,z)
    q=finish(v)
    need(q['n']==4 and q['empty']==1 and q['top1']==2 and q['exact_set']==1)
    need(math.isclose(q['macro_f1'],7/12)and math.isclose(q['micro_f1'],8/11))
    try:add(Counter(),['X','X'],{'X'})
    except ValueError:pass
    else:raise ValueError('duplicate test')
    print(json.dumps({'synthetic_metrics':True,'duplicate_denied':True}))
if __name__=='__main__':
    if sys.argv[1:]==['--synthetic-only']:controls()
    else:
        need(len(sys.argv)==8 and sys.argv[1]=='--score-sealed')
        result=validate(*map(Path,sys.argv[2:6]),sys.argv[6],sys.argv[7])
        print(json.dumps(result,sort_keys=True,indent=2))
