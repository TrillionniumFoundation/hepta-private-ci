"""No training, history, action IDs or answer fields. All decisions are proposals."""
from collections import Counter
import json
from pathlib import Path
from data import tokens,check
from clock import bits,base_score,winner,QUOTE,W as STATIC
W=json.loads(Path(__file__).with_name('WEIGHTS.json').read_bytes())
FAMILY={w:k for k,v in W['roles'].items() for w in v}
NEG=set(W['negative'])|{'don'}
ARMS=('hia','same_rule','navigation','no_intent','no_object','no_layout','no_ready','no_role',
      'no_guard','topic_only','no_semantics','zero','literal','label_only','old_static','stop')
def match(t,k):
    return bool(k) and any(t[j:j+len(k)]==k for j in range(len(t)-len(k)+1))

def role_bits(kind,s,node,titles,n,goal,form):
    q=set(goal)
    context=set(titles)
    if kind=='clock':
        return s in q,bool(q&{'set','start','create','add','use','open','run'}),'clock' in context and 'stopwatch' in context,not q&{'delete','stop','cancel','reset'},node.role in ('text','tab','button')
    if kind=='reminder':
        return bool(q&{'edit','change','update','modify','reschedule'}),bool(q&{'reminder','reminders'}),'dismiss' in context and 'complete' in context,n<=6,node.role in ('text','button')
    if kind=='recorder':
        return 'record' in q,bool(q&{'voice','audio'}),n>=2,'stop' not in context,node.role=='button'
    if kind=='form':
        return 'create' in q,form,n<=W['form_limit'],n>=2,node.role in ('text','button')
    if kind=='confirm':
        return bool(q&{'delete','remove','erase','clear'}),'no' in context or 'cancel' in context,n<=W['compact_limit'],'allow' not in context,node.role=='button'
    if kind=='remove':
        return s in q,len(q-{s,'the','a','an','please','it','my','from','app'})>0,n<=W['small_limit'],n==1 or 'cancel' in context or 'no' in context,node.role in ('text','button')
    return (False,)*5

def only(ids):
    return ids[0] if len(ids)==1 else -1

def evaluate(x,native):
    goal=tokens(x.request)
    quoted={tokens(m) for m in QUOTE.findall(x.request)}
    nodes=[(i,k) for i,k in enumerate(x.nodes) if k.hit]
    titles=Counter(' '.join(tokens(v.titles[0])) for _,v in nodes)
    form=any(len(''.join(h))>=3 and match(goal,h) for _,v in nodes if v.role=='field' for h in map(tokens,v.titles))
    negative=bool(set(goal)&NEG)
    choices={name:[] for name in ARMS}
    scores=[-100000]*len(x.nodes)
    families={}
    masks=[]
    for i,node in nodes:
        s=' '.join(tokens(node.titles[0]))
        kind=FAMILY.get(s)
        families[i]=kind
        v=role_bits(kind,s,node,titles,len(nodes),goal,form)
        f=tuple(map(int,(kind is not None,*v,negative,titles[s]>1)))
        masks.append(sum(a<<k for k,a in enumerate(f)))
        val=native(masks[-1])
        ref=sum(w*b for w,b in zip(W['weights'],f))
        check(val==ref,"HIA and reference differ")
        direct=all(f[:6]) and not any(f[6:])
        check((val>=W['threshold'])==direct,'predicate equivalence')
        def offer(arm,ok):
            if ok:choices[arm].append(i)
        offer('hia',val>=W['threshold'])
        offer('same_rule',direct)
        offer('navigation',direct and kind in ('clock','reminder'))
        for j,name in enumerate(('no_intent','no_object','no_layout','no_ready','no_role'),1):
            offer(name,val+(1-f[j])*W['weights'][j]>=W['threshold'])
        offer('no_guard',all(f[:6]))
        offer('topic_only',bool(kind) and f[1] and f[2] and not negative)
        offer('no_semantics',bool(kind) and all(f[3:6]) and not any(f[6:]))
        offer('zero',0>=W['threshold'])
        offer('literal',any(match(goal,tokens(t)) for t in node.titles))
        offer('label_only',bool(kind))
        for title in node.titles:
            raw=bits(goal,quoted,title,node.role)
            if raw[0] or (raw[1] and raw[3] and raw[4] and (raw[2] or sum(map(len,tokens(title)))>=7)):
                scores[i]=max(scores[i],base_score((*raw[:5],0,0,0,0,0,*raw[5:])))
    result={arm:only(ids) for arm,ids in choices.items()}
    result['old_static']=winner(scores,STATIC['static'],STATIC['margin'])
    check(result['hia']==result['same_rule'],'action mismatch')
    return result,families.get(result['hia']),masks
