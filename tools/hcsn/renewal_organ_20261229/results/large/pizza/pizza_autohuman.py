"""Behavioral restoration of unlabelled dev text, not semantic accuracy on a new human set.
See the original grammar only through the blind projection of dev.SRC. Labels never enter fit.
"""
from collections import defaultdict,Counter
from pathlib import Path
import hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pizza_autolex as a
import pizza_machine as m
import pizza_scope as s
from pizza_autorun import read,verify,write,pack,sha
def key(word,salt):
    return hashlib.sha256((salt+'\0'+word).encode()).digest()
def pseudonym(word):
    return ''.join(chr(97+(v%26))for v in key(word,'alias')[:12])
def unit(word,salt):return int.from_bytes(key(word,salt)[:8],'big')%5

def masked(row,lexfold):
    changes={}
    stream=[]
    text=[]
    for k,sp in row:
        if k in a.ROLES and len(sp)==1 and unit(a.norm(sp[0]),'lexfold')==lexfold:
            z=pseudonym(a.norm(sp[0]))
            changes[len(text)]=(z,k)
            sp=(z,)
        text.extend(sp)
        stream.append((k,sp))
    return ' '.join(text),stream,changes
def compare(d):
    old=read(d/'blind/protected.json',verify(d)['protected'])
    records=defaultdict(Counter)
    lexical=s.lexicon();W=s.weights()
    source=[m.lex(t,lexical)for t in old]
    folds=[unit(t,'sentence')for t in old]
    n=Counter()
    for fold in range(5):
        for block in range(5):
            test=[];aliases=[];references=[];observe=[];protected=[]
            for t,h,rr in zip(old,folds,source):
                x,original,delta=masked(rr,block)
                if h==fold:
                    test.append(x);references.append(original);aliases.append(delta)
                elif h==(fold+1)%5:protected.append(t)
                else:observe.append(x)
            if set(observe)&set(test):raise ValueError('overlap')
            # No pairings, labels, unmodified aliases or reference events supplied to fit.
            models=a.fit(observe,protected)
            wanted=s.streams(references,lambda z:W[z])
            before=a.predict(models,test,'base')
            n['blocks']+=1
            n['held_sources']+=len(test)
            n['masked_sources']+=sum(bool(c)for c in aliases)
            n['cells']+=sum(map(len,aliases))
            visible=set(' '.join(observe).split())
            old_out=a.predict(models,protected,'base')
            for arm,p in models.items():
                prior=a.predict(models,protected,arm)
                rows=p.rows(test,arm in ('local','guard'))
                vals=s.streams(rows,lambda z:W[z])
                c=records[arm]
                c['protected_n']+=len(protected)
                c['protected_changed']+=sum(t!=u for t,u in zip(prior,old_out))
                for st,base,goal,text,delta,events in zip(vals,before,wanted,test,aliases,rows):
                    section='touched' if delta else 'untouched'
                    c[section+'_n']+=1
                    c[section+'_same_parent']+=int(st==goal)
                    c[section+'_repair']+=int(base!=goal and st==goal)
                    c[section+'_loss']+=int(base==goal and st!=goal)
                    u=[k for k,sp in events for _ in sp]
                    b=[k for k,sp in m.lex(text,lexical)for _ in sp]
                    for i,k in enumerate(u):
                        if i not in delta:c['other_activations']+=int(b[i]!=k);continue
                        word,original=delta[i]
                        c['visible']+=int(word in visible)
                        c['edited_types_at_query']+=int(word in p.edits)
                        c['correct']+=int(k==original)
                        c['wrong_activation']+=int(k!=b[i]and k!=original)
                        c['no_activation']+=int(k==b[i])
    return dict(experiment='dev.SRC substitution against existing parent behavior only',driver=sha(Path(__file__).read_bytes()),counts=n,arms=dict(records))
if __name__=='__main__':
    d=Path(sys.argv[1]);report=compare(d)
    f=d/'pizza_autohuman.json'
    if '--check'in sys.argv:
        if f.read_bytes()!=pack(report):raise ValueError('changed')
    else:print(write(f,report))
