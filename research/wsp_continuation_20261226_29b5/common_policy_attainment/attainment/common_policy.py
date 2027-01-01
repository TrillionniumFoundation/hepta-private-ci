"""Observable finite-context policy. No model/law/endpoint access or RNG."""
import hashlib,json,math,struct

def need(ok,msg):
    if not ok:raise ValueError(msg)
def typed(x):
    if type(x) is float:
        need(math.isfinite(x),'finite primitive');return ['f64',struct.pack('>d',x).hex()]
    if type(x) in (str,int,bool) or x is None:return [type(x).__name__,x]
    if type(x) in (list,tuple):return ['list',[typed(v) for v in x]]
    need(type(x) is dict,'primitive shape');return ['dict',[[k,typed(x[k])] for k in sorted(x)]]
def primitive_bytes(public,state,mask):
    need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask),'mask')
    p={k:public[k] for k in ('duration','drive','prior_distance','reliability','read_price','read_delay','latency_price','repair_price','failure_probability')}
    s={k:state[k] for k in ('tick','budget','elapsed','charges','broken','last_symbol','last_reliability')}
    pending=state['pending'];s['pending_present']=pending is not None;s['pending_due_tick']=pending['due_tick'] if pending is not None else None
    hs=state['history'];need(len({h['observation_tick'] for h in hs})==len(hs),'unique observations')
    s['observations']=[{k:h[k] for k in ('observation_tick','observation','reliability')} for h in sorted(hs,key=lambda h:h['observation_tick'])]
    return json.dumps(typed([p,s,mask]),separators=(',',':'),ensure_ascii=False).encode()
def select(public,state,mask,root_bindings,parent_action):
    need(type(parent_action) is int and 0<=parent_action<6 and mask[parent_action],'legal parent')
    key=primitive_bytes(public,state,mask)
    # Compare complete canonical bytes; a SHA index alone is not an equality proof.
    matches=[action for encoded,action in root_bindings if encoded==key]
    need(len(matches)<=1,'unambiguous context')
    if not matches:return parent_action
    need(state['tick']==0 and state['charges']==0 and matches[0] in (4,5) and mask[matches[0]],'legal zero-fee root')
    return matches[0]
