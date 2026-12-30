"""A finite prefix model independent of serialization and the Rust driver.
E is the copy extent, H the primary extent and W the committed witness.
Only canonical prefixes of one frozen task are admitted to this model.
"""
from itertools import product
import json

def decide(state):
    e,h,w=state
    if not (0<=e<=4 and 0<=h<=4 and 0<=w<=4):
        return 'reject'
    # Parser checks E and H under the same lock, with no H ahead, no holes
    # and at most one entirely untouched final H slot.
    if h>e or e-h>1:
        return 'reject'
    # A witnessed H is never restored from a later copy.
    if w>h or e>w+1 or e==0:
        return 'reject'
    if w==e:return 'verified'
    return 'copy_then_publish' if h<e else 'publish_only'

def prove():
    states=list(product(range(5),repeat=3))
    out={a:[] for a in ('verified','publish_only','copy_then_publish','reject')}
    # Explicit protocol transitions, independently of the parser test.
    legal={}
    for n in range(4):
        legal[(n+1,n,n)]='copy_then_publish'
        legal[(n+1,n+1,n)]='publish_only'
        legal[(n+1,n+1,n+1)]='verified'
    for s in states:
        actual=decide(s)
        assert actual==legal.get(s,'reject'),s
        out[actual].append(s)
        if actual=='reject':continue
        e,h,w=s
        if actual=='copy_then_publish':
            # A crash after only the H barrier reduces to the old case.
            h+=1
            assert decide((e,h,w))=='publish_only'
        if w!=e:
            w+=1
        assert e==h==w and decide((e,h,w))=='verified'
    # A deliberately incomplete causal observation: durable records plus
    # a just-retired controller. Both execution counts fit the same view.
    examples=[
        dict(case='grant_without_outcome',persisted=['E=G','H=G','W=G','retired'],
             hidden=['interrupt before dispatch','interrupt after computation before next write']),
        dict(case='outer_tick_without_checkpoint',persisted=['E=G,K','H=G,K','W=G,K','unchanged outer files','inner completed','policy retired'],
             hidden=['interrupt after inner settlement before outer work resumes','interrupt after volatile tick changes but before durable checkpoint'])]
    return {'bounds':'all exact common-prefix lengths 0..4 in a single task, controller and payload checks external',
            'total':len(states),'counts':{k:len(v) for k,v in out.items()},
            'accepted':{k:v for k,v in out.items() if k!='reject'},'indistinguishable_views':examples}

if __name__=='__main__':print(json.dumps(prove(),indent=2))
