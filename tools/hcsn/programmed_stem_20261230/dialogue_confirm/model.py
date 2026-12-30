"""Relative user confirmation. A draft is never evidence of a transaction."""
from .state import A,B,N,W,Q,parse,observe
from context_transfer.model import need

MODES=('strict','direct','previous','assent','stale','repeated','keep_cancel','keep_shift')
EMPTY=(False,(None,None,None))
POINT=('affirm','choice')


def single(options):
    return options[0] if len(options)==1 else None


def strength(e):
    tag='clock' if e.field==0 else 'area' if e.field==2 else 'pointed' if e.witness=='capital' else 'venue'
    return W['cues'][tag]


def pointer(e,j,relation,penalty=0):
    v=(strength(e)+W['relations'][relation]+penalty)*Q
    need(-(1<<31)<=v<1<<31 and e.turn<=j)
    gate=W['threshold'] if e.turn==j else W['weak_threshold']
    if v<gate*Q:
        return None
    return (e.turn,e.a,e.b,j,relation,v,e.witness)


def same_value(e,z,y,f):
    a=N.norm(z.text[e.a:e.b])
    b=N.norm(y.text[f.a:f.b])
    return a==b or (e.field==0 and N.time(a) and N.time(a)==N.time(b))


def run(trace,mode):
    if mode=='direct':
        return B.direct([z.prior for z in trace])
    if mode=='previous':
        return B.event([z.prior for z in trace],'ground')
    if mode not in MODES:
        raise ValueError('mode')
    active=0
    owner=0
    fields=[None]*3
    updated=[-100]*3
    seen=-100
    user=0
    proposal=None
    weights=W['task']
    weak=mode in ('assent','stale','repeated')
    def reset():
        nonlocal active,owner,fields,proposal,seen
        active=owner=0
        fields=[None]*3
        proposal=None
        seen=-100
    for j,z in enumerate(trace):
        if not z.prior.user:
            # No output can be created or confirmed by a SYSTEM turn.
            if z.offered:
                proposal=j
            elif mode!='stale':
                proposal=None
            continue
        user+=1
        if user-seen>W['ttl_user_turns'] and (active or owner):
            if owner+active+weights['timeout']<0:
                reset()
        for i,origin in enumerate(updated):
            if fields[i] and user-origin>W['ttl_user_turns']:
                fields[i]=None
        tag=z.disposition
        if tag in ('negative','switch'):
            if mode==('keep_cancel' if tag=='negative' else 'keep_shift'):
                continue
            if owner+active+weights['reject' if tag=='negative' else 'switch']<0:
                reset()
            continue
        if z.repeated and mode!='repeated' and W['relations']['duplicate']+weights['explicit']<0:
            proposal=None
            if mode in ('strict','keep_cancel','keep_shift') and j==len(trace)-1:
                return EMPTY
            continue
        pending=trace[proposal] if proposal is not None else None
        adjacent=pending is not None and j==proposal+1
        gesture=pending is not None and tag in POINT
        if z.food:
            owner=weights['food']
            seen=user
        if not owner:
            proposal=None
            continue
        echo_goal=gesture and adjacent and pending.goal and bool(z.own[1]) and any(
            same_value(e,z,pending,f) for e in z.own[1] for f in pending.own[1])
        if z.goal or echo_goal:
            active=weights['explicit']
            seen=user
        elif gesture and pending.goal and weak:
            active=max(active,weights['assent']+weights['food'])
            seen=user
        for i,edges in enumerate(z.own):
            e=single(edges)
            options=pending.own[i] if pending else ()
            if len(edges)>1:
                fields[i]=None
                continue
            if e:
                echo=adjacent and any(same_value(e,z,pending,f) for f in options)
                old=fields[i]
                if i==1 and old and N.norm(trace[old[0]].text[old[1]:old[2]])!=N.norm(z.text[e.a:e.b]):
                    if not z.own[0]:
                        fields[0]=None
                    if not z.own[2]:
                        fields[2]=None
                fields[i]=pointer(e,j,'echo' if echo else 'own')
                updated[i]=user
                continue
            if not gesture or not weak:
                continue
            choice=z.prior.choice
            picked=single(options)
            kind='assent'
            if i==1 and choice:
                k=len(options)-1 if choice==-1 else choice-1
                picked=options[k] if 0<=k<len(options)<=W['max_candidates'] else None
                kind='sequence'
            if picked:
                penalty=0 if adjacent or mode=='stale' else W['relations']['stale']
                fields[i]=pointer(picked,j,kind,penalty)
                updated[i]=user
        if mode!='stale' or gesture:
            proposal=None
    score=owner+active
    need(0<=score*Q<1<<31)
    return (True,tuple(fields)) if score>=weights['cutoff'] else EMPTY


def decide(trace):
    result={m:run(trace,m) for m in MODES}
    for p in result['strict'][1]:
        if p:
            need(trace[p[0]].prior.user and p[0]==p[3] and p[4] in ('own','echo'))
    return result


def predict(history,text):
    if len(history)>W['max_history']:
        return None
    return decide(parse(history,text))


def inspect(history,text):
    if type(history) not in (tuple,list) or len(history)>W['max_history']:
        raise ValueError('history')
    for role,x in (*history,('USER',text)):
        if role not in ('USER','SYSTEM'):
            raise ValueError('speaker')
        A.validate(x)
    trace=parse(history,text)
    active,rows=run(trace,'strict')
    return dict(proposed=active,rows=rows,complete=bool(active and all(rows)),response=trace[-1].disposition,
                repeated=trace[-1].repeated,confirmed=False,authority='DENY_ALL',executed=False)
