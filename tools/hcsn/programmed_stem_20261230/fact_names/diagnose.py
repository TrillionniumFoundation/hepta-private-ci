"""Retrospective scoring with the previous single-row update ground truth."""
from pathlib import Path
import sys,json
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from assign import direct,sha,pack,Basis,key
from acquire import F,detached,validation
from judge import grade,compare,gold,normalize
def run(raw,src,old):
    rows=validation((raw/F).read_bytes())
    groups,q=detached(rows)
    base,manual,_,_=direct(q)
    lex=Basis(groups,prior=base+manual).lex
    overlay=lex.encode(manual)[0]
    original=lex.encode(base)[0]
    def get(folder,name,ref):
        b=(folder/name).read_bytes()
        assert sha(b)==ref
        return json.loads(b)
    for name in ['PROPOSALS','DECISIONS']:
        assert (D/(name+'.json')).read_bytes()==(src/(name+'.json')).read_bytes()
    receipt=json.loads((src/'PROPOSALS.json').read_bytes())
    heads=json.loads((src/'DECISIONS.json').read_bytes())
    assert sha((src/'PROPOSALS.json').read_bytes())==heads['upstream']
    assert lex.digest==receipt['lex'] and sha(pack(manual))==receipt['program']
    scores={};votes={};paths={}
    occupied={}
    for tag,m in receipt['parts'].items():
        answers=get(src,tag+'_answers.json',m['answers'])
        decisions=get(src,tag+'_action.json',heads['stream'][tag]['outputs'])
        assert len(answers)==len(q)
        # grade() expects two extra fields. Remove them from the result to avoid a spurious baseline.
        a=[dict(bound=p,path=t,flat=f,field=b,prior=None,merged=None) for p,t,f,b in answers]
        book,v=grade(rows,a,decisions,range(len(rows)))
        for k in ['prior','merged']:
            book['arms'].pop(k);book['pairs'].pop(k)
        scores[tag]=book
        votes[tag]=v['confirmed']
        paths[tag]=[x[1] for x in answers]
    ref=D.parent/'fact_time'
    r=json.loads((ref/'PROPOSALS.json').read_bytes())
    d=json.loads((ref/'DECISIONS.json').read_bytes())
    assert heads['heads']==d['heads']
    before=get(old,'wide_answers.json',r['parts']['wide']['answers'])
    flag=get(old,'wide_action.json',d['stream']['wide']['outputs'])
    pre,prev=grade(rows,before,flag,range(len(rows)))
    assert pre==json.loads((ref/'RESULTS.json').read_bytes())['all']['wide']
    votes['wide']=prev['confirmed']
    paired={k:compare(votes['direct'],s) for k,s in votes.items()}
    diag=Counter()
    classes=Counter()
    for i,item in enumerate(rows):
        edit=lex.encode(detached([item])[0][0])[0]
        tr=tuple((lex.ids.get(key(a),0),int(p[1:]),lex.ids.get(key(b),0))
               for (_,p,_),(a,_,b) in zip(item['orig']['new_triples'],item['orig']['new_triples_labeled'],strict=True))
        for j in range(i*3,i*3+3):
            response=votes['direct'][j]
            if not response:continue
            status='correct' if response==1 else 'wrong'
            path=tuple(map(tuple,paths['direct'][j]))
            covered=all(edit.get((a,r),overlay.get((a,r),original.get((a,r))))==(b,) for a,r,b in path)
            own=covered and any((a,r) in edit for a,r,b in path)
            diag[status]+=1
            diag[status+'_own']+=int(own)
            diag[status+'_full']+=int(path==tr)
            diag[status+'_nontrivial']+=int(path==tr and any((a,r) in overlay for a,r,b in path))
            diag[status+'_foreign']+=int(not own)
            diag[status+'_depends']+=int(any((a,r) not in edit and (a,r) in overlay for a,r,b in path))
            classes[str(path[0][1])+'_'+status]+=1
    print(json.dumps(dict(arms=scores,paired=paired,truth=diag,first=classes),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*map(Path,sys.argv[1:]))
