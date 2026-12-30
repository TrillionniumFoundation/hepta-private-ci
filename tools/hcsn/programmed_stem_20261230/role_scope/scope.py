"""Hardwired one-hot state transitions over a fixed, visible candidate stream."""
from pathlib import Path
from itertools import product
from collections import Counter
import sys,json,math
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'role_margin'))
from model import Frame,g,FIELD,BE,side_weight,np
from editor import Q
from scope_table import build

WEIGHTS=json.loads((HERE/'FIELD.json').read_bytes())
assert WEIGHTS==build()
GROUPS=WEIGHTS['groups']
MACHINES=('context','subject','complement','suffix')
VARIANTS=('scope','old_edges','no_neg','single_neg','no_question','no_modal','nearest','no_participant','constant','strict')
BASE=('parent','global','flat','four_static','four_fitted','rule','rule_strict')
FIT=(31943,25908,16867,12842)
STATIC=(Q,0,0,0)
ALL=BASE+VARIANTS


def verify():
    counts={}
    for name in MACHINES:
        spec=WEIGHTS[name]
        n=spec['states']
        I=np.eye(n,dtype='i2')
        accepted=np.array(spec['readout'])
        count=0
        for col,dest in spec['columns'].items():
            M=I[:,dest]
            assert (M.sum(0)==1).all()
            for src in range(n):
                u=M@I[:,src]
                assert np.array_equal(u,I[:,dest[src]])
                assert int(accepted@u)==spec['readout'][dest[src]]
                count+=1
        counts[name]=count
    for bits in product((0,1),repeat=4):
        spec=WEIGHTS['conjunction']
        assert (sum(k*b for k,b in zip(spec['weights'],bits))+spec['bias']>0)==all(bits)
    return counts


def run(name,xs):
    table=WEIGHTS[name]['columns']
    state=0
    for x in xs:state=table[x][state]
    return state


def op(word):
    if word in GROUPS['negative'] or word.endswith("n't"):return 'neg'
    if word in GROUPS['question']:return 'question'
    if word in GROUPS['modal']:return 'modal'
    if word in GROUPS['connect']:return 'conjunction'
    return 'word'


def suffix(word):
    if word=='?':return 'question'
    if word in GROUPS['postmodal']:return 'modal'
    return 'word'


def independent(prefix,tail,left,right):
    # Independent declarative check of all four state readers on the same token features.
    cut=max([i+1 for i,x in enumerate(prefix) if x=='conjunction']+[0])
    veto=prefix[cut:].count('neg')%2 or 'question' in prefix+tail or 'modal' in prefix+tail
    names=[]
    pending=False
    for x in left:
        if x=='with' and names:pending=True
        if x in ('reset','conjunction'):pending=False
        if x in ('match','other'):
            if not pending:names.append(x)
            pending=False
    first=next((x for x in right if x!='word'),None)
    return bool(not veto and names and names[-1]=='match' and not pending and first=='match')


def proper(word):return word[:1].isupper() and word.isalpha()


def route(frame,view,trace=False):
    """Return legal candidate bonuses from explicit state transitions."""
    obj=frame.obj
    bonuses={k:np.zeros(len(frame.profile.base)) for k in VARIANTS}
    entries=[]
    if not frame.query:return bonuses,entries
    _,column,role,anchors=frame.query
    legal={(j,i) for j,i,d,c in frame.channel_events}
    size=len(obj.w)
    for i,w in enumerate(obj.l):
        if view.active(w)!=column:continue
        s=obj.s[i]
        lo=next((k+1 for k in range(i-1,-1,-1) if obj.s[k]!=s),0)
        hi=next((k for k in range(i+1,size) if obj.s[k]!=s),size)
        by=next((k for k in range(i+1,min(i+5,hi)) if obj.l[k]=='by'),None)
        passive=by is not None and any(x in BE for x in obj.l[max(lo,i-4):i])
        pivot=by if passive else i
        side=FIELD['role_to_side'][int(passive)][role]
        prefix=[op(x) for x in obj.l[lo:i]]
        tail=[suffix(x) for x in obj.l[i+1:hi]]
        pre=run('context',prefix)
        post=run('suffix',tail)
        cut=max([j+1 for j,t in enumerate(prefix) if t=='conjunction']+[0])
        any_neg='neg' in prefix[cut:]
        # Same opposite-side anchor, sentence and gap bounds as original relation scorer.
        known={k for k in range(max(lo,i-12),min(hi,i+13)) if obj.r[k] in anchors and
               (k<i if side else k>pivot)}
        if not known:continue
        for j,((a,b),_) in enumerate(obj.parts):
            if obj.s[a]!=s or not (b<=i or a>pivot) or int(a>pivot)!=side:continue
            if any(obj.r[k] in anchors or view.active(obj.l[k])==column for k in range(a,b)):continue
            d=a-1-pivot if side else i-b
            if d>=8:continue
            def role_symbol(k,is_left):
                token=obj.l[k]
                if token in GROUPS['connect']:return 'conjunction'
                if is_left and token in GROUPS['companion']:return 'with'
                if is_left and token=='that':return 'reset'
                if proper(obj.w[k]):
                    good=(k in known) if is_left==bool(side) else a<=k<b
                    return 'match' if good else 'other'
                if not is_left and (token in (',',':') or view.active(token)==column):return 'stop'
                return 'word'
            # Sparse execution: read one destination of each transition matrix.
            left=[role_symbol(k,True) for k in range(lo,i)]
            right=[role_symbol(k,False) for k in range(pivot+1,hi)]
            astate=run('subject',left)
            bstate=run('complement',right)
            states=[pre,astate,bstate,post]
            bits=[WEIGHTS[m]['readout'][t] for m,t in zip(MACHINES,states)]
            and_gate=WEIGHTS['conjunction']
            ok=and_gate['bias']+sum(x*y for x,y in zip(and_gate['weights'],bits))>0
            assert independent(prefix,tail,left,right)==ok
            if trace:entries.append(dict(candidate=j,event=i,states=states,accepted=ok))
            unblocked=(pre|post)==0
            bound=bool(bits[1] and bits[2])
            v=FIELD['gain'][0]*side_weight(d,'flow')+FIELD['gain'][1]
            flags=dict(scope=ok,old_edges=ok and (j,i) in legal,
                no_neg=bound and ((pre|post)&6)==0,single_neg=bound and unblocked and not any_neg,
                no_question=bound and ((pre|post)&5)==0,no_modal=bound and ((pre|post)&3)==0,
                nearest=unblocked and run('subject',[x for x in left if x!='with'])==1 and bits[2],
                no_participant=unblocked,constant=ok,strict=ok)
            for arm,enabled in flags.items():
                if enabled:bonuses[arm][j]=max(bonuses[arm][j],4. if arm=='constant' else v)
    return bonuses,entries


def evaluate(text,q,view,trace=False):
    f=Frame(text,q,view)
    if f.empty:return {arm:(-1,-1) for arm in ALL},[],f
    k=view.weights.get(f.index,0)
    scores={key:f.answer(weights) for key,weights in [
        ('parent',(0,)*4),('global',(k,)*4),('flat',(Q,)*4),('four_static',STATIC),('four_fitted',FIT)]}
    scores['rule']=f.rule()
    scores['rule_strict']=f.rule(True)
    bonus,entries=route(f,view,trace)
    for key,z in bonus.items():
        if key!='strict':
            scores[key]=f.select(np.array(f.profile.base)+z)
        else:
            js=list(map(int,np.flatnonzero(z)))
            names={f.title(f.obj.span[i]) for i in js}
            scores[key]=(-1,-1) if len(names)!=1 else f.obj.span[max(js,key=lambda j:(f.profile.base[j]+z[j],-j))]
    assert set(scores)==set(ALL)
    assert scores['global']==g.read(f.obj,q,view)[0]
    return scores,entries,f
