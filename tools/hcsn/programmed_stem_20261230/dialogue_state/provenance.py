"""Annotation audit, never imported by the predictor."""
from collections import Counter
from .source import target,gold,CODES,FIELDS,norm,values,occurs,need
from . import normalize as N


def classify(past,x,f):
    pred={}
    for i,(k,w) in enumerate(zip(CODES,gold(f),strict=True)):
        hits=set()
        aliases=values(w)
        last=None
        assistant_offer=False
        cross=False
        match=lambda v:bool(values(v)&aliases)
        for j,t in enumerate((*past,dict(speaker='USER',utterance=x,frames=[f]))):
            is_user=t['speaker']=='USER'
            current=j==len(past)
            previous=j==len(past)-1
            voice='current' if current else 'prior_user' if is_user else 'prior_system'
            if any(occurs(t['utterance'],v) for v in aliases):
                hits.add(voice+'_tokens')
            for frame in t['frames']:
                same=frame['service']=='Calendar_1'
                if same and not current and is_user and 'state' in frame:
                    st=frame['state'].get('slot_values',{})
                    last=(target(frame),match(st.get(k,())))
                    if last[1]:
                        hits.add('earlier_calendar_state')
                if not same and is_user:
                    z=frame.get('state',{}).get('slot_values',{})
                    if any(match(v) for v in z.values()):
                        hits.add('external_state')
                for span in frame.get('slots',()):
                    if same and span['slot']!=k:
                        continue
                    if 'start' not in span:
                        continue
                    raw=t['utterance'][span['start']:span['exclusive_end']]
                    if norm(raw) in aliases:
                        service='calendar' if same else 'external'
                        hits.add(voice+'_'+service+'_span')
                        if not same:
                            cross=True
                        if same and target(frame) and is_user:
                            hits.add('any_same_goal_span')
                for act in frame.get('actions',()):
                    actname=act.get('act')
                    if current and actname in ('AFFIRM','AFFIRM_INTENT','SELECT','ACCEPT_OFFER'):
                        hits.add('recorded_assent')
                    if same and act.get('slot')!=k:
                        continue
                    spoken=act.get('values',())
                    encoded=act.get('canonical_values',())
                    raw=match(spoken)
                    canonical=match(encoded)
                    if raw or canonical:
                        hits.add(voice+'_action_value')
                        if not same:
                            cross=True
                        if previous and not is_user and actname in (
                             'OFFER','INFORM','CONFIRM','OFFER_INTENT','INFORM_COUNT'):
                            hits.add('last_assistant_offer')
                            assistant_offer=True
                        if encoded and spoken and values(spoken)!=values(encoded):
                            hits.add('action_has_normalization')
                            if any(N.equiv(i,s,encoded) in ('clock','date_iso') for s in spoken):
                                hits.add('normalization_reproducible')
                            else:
                                hits.add('normalization_unresolved')
                        if canonical and not raw:
                            hits.add('canonical_only')
        if last and last[1]:
            hits.add('last_same_goal' if last[0] else 'last_other_calendar_goal')
        if cross:
            hits.add('cross_action_or_span')
        if assistant_offer and 'recorded_assent' in hits:
            hits.add('offer_plus_assent')
        if 'current_tokens' in hits or 'prior_user_tokens' in hits:
            hits.add('any_user_tokens')
        if 'prior_system_tokens' in hits or 'any_user_tokens' in hits:
            hits.add('any_tokens')
        if 'prior_system_tokens' in hits and 'any_user_tokens' not in hits:
            hits.add('system_only_tokens')
        hierarchy=('current_calendar_span','current_tokens','last_same_goal','offer_plus_assent',
                   'last_other_calendar_goal','cross_action_or_span','external_state',
                   'prior_user_tokens','prior_system_tokens','earlier_calendar_state',
                   'current_action_value','prior_user_action_value','prior_system_action_value')
        hits.add('evidence_'+next((h for h in hierarchy if h in hits),'unresolved'))
        pred[FIELDS[i]]=hits
    return pred


def trace(data):
    cells={k:Counter() for k in FIELDS}
    counts=Counter()
    for inputs,raw in data.values():
        for p,x,f in raw:
            if not all(gold(f)):
                continue
            one=classify(p,x,f)
            counts['n']+=1
            for k,v in one.items():
                cells[k].update(v)
            for flag in ('last_same_goal','last_other_calendar_goal','offer_plus_assent','last_assistant_offer',
                         'cross_action_or_span','external_state','system_only_tokens','canonical_only',
                         'action_has_normalization','normalization_reproducible','normalization_unresolved',
                         'recorded_assent','evidence_unresolved'):
                counts[flag]+=int(any(flag in p for p in one.values()))
            for flag in ('any_tokens','any_user_tokens','any_same_goal_span'):
                counts['all_'+flag]+=int(all(flag in p for p in one.values()))
    need(counts['n']==474)
    return dict(counts=counts,fields=cells)
