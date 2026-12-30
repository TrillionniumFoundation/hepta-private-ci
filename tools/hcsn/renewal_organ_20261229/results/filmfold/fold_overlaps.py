"""Supplement to the frozen gates. Test group exclusion against explicit
expected retained supports. Diagnose overlap with the inherited manual keys.
Never print single-query results, examples or labels."""
from pathlib import Path
import hashlib,os,json,sys
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fold_support import read,tokens,PAIR_SHA,FOLDS,mask,bucket,sha
from film_compare import VAN,verified,evaluate,PULSE,labels,need

def normalize(raw):
    r=json.loads(raw)
    d={'train':r['training'],'test':r['queries']}
    return (json.dumps(d,sort_keys=True,indent=2)+'\n').encode()

def diagnostic(source,owner,proj,pairs,seal,initial,edited,score):
    locked=json.loads(score.read_bytes())
    need(locked['code']==sha((HERE/'fold_scores.py').read_bytes()))
    pins=locked['seals']['sha']
    need(locked['seal_sha256']==sha(seal.read_bytes()) and pins['pulse']==PULSE)
    source_bytes=verified(edited/'folds.json',locked['seals']['raw_folds'])
    needed=verified(HERE/'observed_splits.json',locked['seals']['splits_sha256'])
    need(normalize(source_bytes)==needed)
    old=set(verified(proj/'vanilla_train_templates.txt',VAN).decode('utf8').splitlines())
    fine={tokens(v)for v in old}
    ingested=[set()for f in FOLDS];all_keys=set()
    for i,_,(_,dst) in read(pairs,PAIR_SHA,329282):
        key=tokens(dst)
        digest=hashlib.sha256(b'hepta-movie-fold-v1\0'+json.dumps(
                    key,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        for f in FOLDS:
            if int(digest[:16],16)%5!=f:ingested[f].add(key)
        all_keys.add(key)
    need(sum(map(len,ingested))==4*len(all_keys))
    values={}
    for a in ('pulse','g4'):
        p=(initial if a=='pulse' else edited)/(a+'.jsonl')
        raw=verified(p,pins[a]);values[a]=raw.splitlines()
    totals=defaultdict(Counter);n=0
    for (h,s,q,g),old_pred,new_pred in zip(labels(source,owner,proj),values['pulse'],values['g4'],strict=True):
        t=mask(q);key=tokens(t);f=bucket(t)
        need(key not in ingested[f]);n+=1
        if s!='ntm':continue
        need(key in all_keys)
        cat='old_literal' if t in old else ('old_tokens_only' if key in fine else 'outside_old_tokens')
        m,p=evaluate(json.loads(old_pred),g)
        a,r=evaluate(json.loads(new_pred),g)
        for k in (cat,f'{h}-hop/{cat}','all'):
            x=totals[k];x['n']+=1;x['changed']+=p!=r
            x['pulse']+=m[-1];x['g4']+=a[-1]
            x['gain']+=a[-1] and not m[-1];x['loss']+=m[-1] and not a[-1]
    a=totals['all'];need(a['n']==39093 and n==78186)
    need(a['g4']==locked['summary']['g4']['ntm']['exact_set'])
    need(a['gain']==locked['changes']['pulse_to_g4']['ntm']['gains'])
    need(a['loss']==locked['changes']['pulse_to_g4']['ntm']['losses'])
    return dict(code=sha(Path(__file__).read_bytes()),overall_reconciled=True,
                held_key_absent_from_expected_adaptive_support=n,normalized_receipt_matched=True,
                full_expected_retained_unique_keys=[len(z)for z in ingested],
                inherited_keys=len(fine),counts={k:dict(c)for k,c in totals.items()})
if __name__=='__main__':
    os.umask(0o077)
    need(len(sys.argv)==9)
    print(json.dumps(diagnostic(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
