"""An observer-confirmed loss controls restoration on the next request only."""
from horizon import HERE,once,canonical,sha
import model
from dual import subs

def option_set(ids):
    return ids+[[sha(canonical([a,b])) for a,b in zip(*ids)]]

def restore_required(utility,parent_utility):
    if not all(type(x) is int and 0<=x<=1<<32 for x in (utility,parent_utility)):
        raise ValueError('invalid score')
    return utility<parent_utility

def construct(repo,assets,size):
    import inspect
    raw,ids=model.construct(repo,assets,size)
    t=raw.decode()
    t=subs(t,
        ('def recover(p,reward):',inspect.getsource(restore_required)+'\ndef recover(p,reward):'),
        ('    for g in (1,2):','    for g in (1,2,3):'),
        ("        weights,heads=MATERIAL['ids'][g-1]",'''        ids=MATERIAL['ids']
        options=[sha(canonical([a,b])) for a,b in zip(*ids)]
        weights,heads=(ids+[options])[g-1]'''),
        ('        ready=time.perf_counter_ns()', '''        if g==3:
            require(len(facts['acknowledged'])==2 and 'trigger' in facts,'missing confirmation')
            trigger=facts['trigger']
            require(trigger['event']==facts['acknowledged'][1]['event'],'wrong trigger')
            restore=restore_required(facts['acknowledged'][1]['value_q32'],trigger['parent_utility_q32'])
            if restore:
                for key,v in [('weight',parent[:-1]),('bias',parent[-1])]:
                    name='heads.PRED.'+key
                    copied=model.tensors[name].copy()
                    copied[0]=v
                    model.tensors[name]=copied
            model.seal(1 if restore else 2)
            facts['restored']=restore
            trigger['sealed_weights']=model.weights
            trigger['sealed_heads']=model.heads
        ready=time.perf_counter_ns()'''),
        ("        alt=project(parent,quant(h[0,0]))","        alt=project(child if g==3 and restore else parent,quant(h[0,0]))"),
        ("        s=recover(scores[8],reward)","""        s=recover(scores[8],reward)
        if g==2:
            facts['trigger']=dict(event=event.decode(),parent_utility_q32=score(alt,s))"""))
    compile(t,'rollback-worker','exec')
    return t.encode(),option_set(ids)
