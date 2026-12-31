"""Open synthetic references after the prediction receipt. Aggregates only."""
from collections import defaultdict,Counter
from pathlib import Path
import hashlib,sys,json
INPUT='491e82a76998497fb3ea4d9109467af0ce1f494dc5a2d910151ae64f216d1950'
FIT='c7f3f29554e4b315ef4731594d41d1e9c14857de6507fd111b45797f665e4dfa'
SEAL='cac7180c0c7208e47cb4b1455b3bd9a9d7ea323e1cb0e4be83dcad0f1acd2dc5'
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def read(p,h):
    b=p.read_bytes()
    if sha(b)!=h:raise ValueError('wrong pin '+p.name)
    return json.loads(b)
def flatten(row):
    out={}
    for k,phrase in row:
        for t in phrase.split():out[len(out)]=(t,k)
    return list(out.values())
def lexical(table,roles):
    tally=Counter(total_writes=len(table),all_observed_word_types=len(roles),addressable=sum(len(v)==1 and v!=[0]for v in roles.values()))
    for w,ref in roles.items():
        if len(ref)>1:stem='mixed'
        elif ref==[0]:stem='neutral'
        else:stem='single'
        if w in table:
            k=table[w]
            if stem=='mixed':tally['mixed_write']+=1;tally['mixed_outside_roles']+=int(k not in ref)
            elif ref==[k]:tally[stem+'_ok']+=1
            else:tally[stem+'_wrong']+=1
        else:tally[stem+'_skipped']+=1
    tally['other_words_written']=len(set(table)-set(roles))
    return dict(tally)
def score(d):
    manifest=read(d/'pizza_auto_inputs.json',INPUT)
    fit=read(d/'pizza_autofit.json',FIT)
    receipt=read(d/'pizza_autoseal.json',SEAL)
    if receipt['fit']!=FIT or receipt['inputs']!=INPUT:raise ValueError('receipt')
    snapshots=read(d/'blindresult/patch.json',fit['private'])
    output={k:read(d/'blindresult'/(k+'.json'),h) for k,h in receipt['outputs'].items()}
    x=read(d/'blind/query.json',manifest['query'])
    old=read(d/'blind/protected.json',manifest['protected'])
    seen=set(read(d/'blind/observe.json',manifest['observe']))
    if any(len(z)!=len(x)+len(old)for arm in output.values()for z in arm):raise ValueError('shape')
    rows,forms,roles=read(d/'private/scoring.json',manifest['answer'])
    if x!=[v[1]for v in rows]:raise ValueError('association')
    skeleton=set(forms)
    base=output['base']
    seg=defaultdict(Counter);byarm={}
    for arm,(evt,y)in output.items():
        alias=snapshots['edits'][arm]
        record=defaultdict(Counter)
        oldshift=sum(a!=b for a,b in zip(y[len(x):],base[1][len(x):]))
        oldact=sum(sum(t!=u for t,u in zip(a,b))for a,b in zip(evt[len(x):],base[0][len(x):]))
        changes=Counter()
        for i,(group,text,oracle,occ,z)in enumerate(rows):
            tags=[group,'all']
            if group in ('invented','natural','multi','compound'):tags.append('generalization')
            if group in ('invented','natural','multi','compound','rare','poly','old'):tags.append('same_domain')
            if group in ('shift','twins'):tags.append('challenge')
            if z not in skeleton:
                tags.append('newtree')
                if 'generalization'in tags:tags.append('generalization_newtree')
            if text not in seen:tags.append('noveltext')
            ref={p:(w,k,source)for p,w,k,source in occ}
            target={p:k for p,w,k,source in occ}
            ba=flatten(base[0][i]);a=flatten(evt[i])
            if [v for v,k in a]!=text.split()or [v for v,k in ba]!=text.split():raise ValueError('payload')
            original=base[1][i]==oracle
            hit=y[i]==oracle
            t=Counter(n=1,exact=int(hit),repair=int(hit and not original),loss=int(original and not hit),
                      shift=int(y[i]!=base[1][i]),equal_training_text=int(text in seen),
                      unseen_tree=int(z not in skeleton),targets=len(occ),letters=len(a),
                      copy_error=int(not y[i]or [v for v in y[i].split() if v!=')'and not v.startswith('(')]!=text.split()))
            for p,(w,k)in enumerate(a):
                changed=k!=ba[p][1]
                if changed:
                    if w not in alias or k!=alias[w]:raise ValueError('forged activation')
                    t['activations']+=1;changes[w]+=1
                    if p not in target:t['other_activation']+=1
                    elif target[p]==k:t['correct_active']+=1
                    else:t['wrong_active']+=1
                if p in target:
                    if w!=ref[p][0]:raise ValueError('wrong surface')
                    t['target_event_match']+=int(k==target[p])
                    t['unbound']+=int(k==0 and target[p]!=0)
                    t['suppressed']+=int(not changed and w in alias)
            t['lines_activated']=int(t['activations']>0)
            t['wrong_lines']=int(t['wrong_active']>0)
            t['newly_wrong_no_bad_activation']=int(original and not hit and t['wrong_active']==0)
            t['base_still_wrong']=int(not original and not hit)
            for tag in tags:record[tag].update(t)
        byarm[arm]=dict(groups=dict(record),lexical=lexical(alias,roles),old_changed_lines=oldshift,
            old_activations=oldact,old_n=len(old),never_activated=len(set(alias)-set(changes)),max_activations_per_word=max(changes.values(),default=0))
    twins=defaultdict(Counter)
    for group,text,y,*_ in rows:
        if group=='twins':twins[text][y]+=1
    bound=sum(max(c.values())for c in twins.values())
    if any(a['groups']['twins']['exact']>bound for a in byarm.values()):raise ValueError('impossible result')
    counts={k:len({z for g,t,y,o,z in rows if g==k})for k in {g for g,*_ in rows}}
    return dict(inputs=INPUT,seal=SEAL,n=len(rows),forms=counts,observed_trees=len(forms),
                twins=dict(upper=bound,types=len(twins),all_conflicting=all(len(c)==2 for c in twins.values())),arms=byarm)
def main(d,check=False):
    obj=score(d)
    b=pack(obj)
    file=d/'pizza_autoscore.json'
    if check:
        if file.read_bytes()!=b:raise ValueError('different score')
    else:
        with file.open('xb')as f:f.write(b)
    print(sha(b))
if __name__=='__main__':main(Path(sys.argv[1]),'--check'in sys.argv)
