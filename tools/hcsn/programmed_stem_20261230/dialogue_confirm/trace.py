"""Streaming visible histories. De-duplication and cohort selection do not change a prediction."""
from collections import Counter,defaultdict
from hashlib import sha256
import json,re,zlib
from context_transfer.model import need,key
from context_transfer.run import encoded
from . import state as S,model as M,overlap as H,probes as P
from dialogue_ground import transfer as U,old as O

# Evaluation grouping is separate from the transition-rule vocabulary.
RESTAURANT=re.compile(r'\b(?:restaurants?|eater(?:y|ies)|dining|dinner|eat|reservation|meal|table|dine|lunch|cuisine|food)\b',re.I)
OFFER=re.compile(r"\b(?:i suggest|recommend|try|offer|would you like|you want me to|found|i have|how about|what about|"
                 r"book (?:it|this|that|a)|available|does that|sound good|do you like)\b",re.I)
NEG=re.compile(r"^(?:no\b|nope\b|not\b|never mind)|\b(?:don't|do not|cancel|different|something else|no thanks|neither)\b",re.I)
SWITCH=re.compile(r"\b(?:taxi|hotel|train|bus|flight|cab|museum|attraction|movie|room|theatre)\b",re.I)
ACK=re.compile(r"^(?:yes|yeah|yep|sure|ok(?:ay)?|please do|absolutely|go ahead|right|correct|that sounds|that would be|"
               r"sounds? (?:good|great|fine)|perfect|i agree|certainly)\b",re.I)
SELECT=re.compile(r"\b(?:first|second|third|last one|book (?:it|that|this)|(?:i.ll|i will) take|go with)\b",re.I)
REPLIES=('affirm','negative','switch','select','other')
PANELS=('entry','complete','novel','away','other','multi')+tuple('reply_'+k for k in REPLIES)


def response(turns):
    if len(turns)<3 or turns[-2][0]!='SYSTEM':
        return None
    if not OFFER.search(turns[-2][1]) or not any(RESTAURANT.search(x) for _,x in turns[-7:-1]):
        return None
    text=turns[-1][1].strip()
    for label,rule in [('negative',NEG),('switch',SWITCH),('affirm',ACK),('select',SELECT)]:
        if rule.search(text):
            return label
    return 'other'


def visible(turns):
    trace=[]
    ask=0
    prior=''
    emitted={}
    for j,(role,x) in enumerate(turns):
        if j>63:
            if role=='USER':
                emitted[j]=dict.fromkeys(M.MODES,M.EMPTY)
            continue
        item=S.observe(j,role,x,ask,prior)
        trace.append(item)
        ask=item.prior.asked if role=='SYSTEM' else 0
        if role=='USER':
            prior=S.N.norm(x)
            emitted[j]=M.decide(trace)
    return emitted


def support(frame):
    if frame['booking']:
        return 'full' if all(frame['values'][1:]) else 'partial'
    return 'outside' if frame['active'] else 'inactive'


def cases(state,part):
    if part in ('test','dev'):
        yield from state['controls'][part]
        return
    need(part=='train')
    index=0
    files=json.loads((H.ROOT/'OVERLAP.json').read_bytes())['files']
    for item,body in zip(H.manifest(),state['checkpoints'],strict=True):
        raw=zlib.decompress(body)
        need(sha256(raw).hexdigest()==files[item[0]])
        for d in json.loads(raw):
            if index in state['accepted']:
                yield U.annotate(d)
            index+=1


def panel(state,part,exclude):
    outputs={panel:[] for panel in PANELS}
    filters={panel:Counter() for panel in PANELS}
    unique=defaultdict(set)
    marker=sha256()
    trials=[]
    observed=[]
    totals=Counter()
    phrases=set()
    for records in cases(state,part):
        turns=tuple((r,x) for r,x,_ in records)
        text_hash=[O.S.digest(key(x)) for r,x in turns]
        phrases.update(text_hash)
        preds=visible(turns)
        marker.update(encoded([(j,preds[j]) for j in preds]))
        totals['dialogues']+=1
        totals['user_prefixes']+=len(preds)
        totals['over_length']+=sum(j>63 for j in preds)
        bids=[]
        active=[]
        complete=[]
        other=[]
        def entry(j):
            f=records[j][2]
            return (turns[:j+1],preds[j],support(f),f['values'])
        def emit(name,j):
            c=filters[name]
            c['candidate']+=1
            if text_hash[j] in exclude:
                c['prior_text']+=1
                return False
            earlier=any(t in exclude for t in text_hash[:j])
            if name=='novel' and earlier:
                c['history_text']+=1
                return False
            if text_hash[j] in unique[name]:
                c['same_panel']+=1
                return False
            unique[name].add(text_hash[j])
            c['history_overlap']+=int(earlier)
            c['kept']+=1
            outputs[name].append(entry(j))
            return True
        for j in preds:
            f=records[j][2]
            group=response(turns[:j+1])
            if group:
                emit('reply_'+group,j)
            if f['booking']:
                bids.append(j)
                if len(f['active'])==1:
                    active.append(j)
                    if all(f['values'][1:]):
                        complete.append(j)
                else:
                    emit('multi',j)
            elif len(f['active'])==1:
                other.append(j)
        if active:
            emit('entry',active[0])
            away=next((j for j in other if j>active[0]),None)
            if away is not None:
                emit('away',away)
        elif not bids and other:
            emit('other',other[-1])
        if complete:
            j=complete[0]
            kept=emit('complete',j)
            emit('novel',j)
            if kept:
                path=[entry(j)]
                used={text_hash[j]}
                for k in preds:
                    if k<=j:
                        continue
                    if k not in complete or text_hash[k] in exclude or text_hash[k] in used or len(path)==6:
                        break
                    used.add(text_hash[k])
                    path.append(entry(k))
                observed.append(path)
                trials.append(P.attack(turns[:j],turns[j][1]))
                marker.update(encoded(trials[-1]))
    seals={}
    for name,items in outputs.items():
        c=filters[name]
        need(c['candidate']==sum(c[v] for v in ('prior_text','history_text','same_panel','kept')))
        need(len(items)==c['kept'])
        seals[name]=dict(n=len(items),digest=O.S.digest([r[1] for r in items]))
    proof=dict(whole=marker.hexdigest(),panels=seals,timing=O.S.digest([[r[1] for r in s] for s in observed]))
    return dict(totals=totals,filters=filters),proof,(outputs,observed,trials),phrases


def old_panel(data):
    outputs={}
    trials=[]
    seals={}
    for name in ('strict.complete','strict.other','strict.away','opening_only.complete'):
        items=[]
        for history,x,(_,_,task,gold,_) in data[name]:
            full=task in O.F.SPEC and all(gold[1:])
            pred=M.predict(history,x) or dict.fromkeys(M.MODES,M.EMPTY)
            items.append(((*history,('USER',x)),pred,'full' if full else 'outside',gold))
            if name=='strict.complete':
                trials.append(P.attack(history,x))
        outputs[name]=items
        seals[name]=dict(n=len(items),digest=O.S.digest([r[1] for r in items]))
    return dict(panels=seals,stress=O.S.digest(trials)),(outputs,[],trials)
