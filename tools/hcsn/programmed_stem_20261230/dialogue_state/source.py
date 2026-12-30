"""Recover the original SGD prefixes and keep annotations on the scoring side."""
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import json,re,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_ask import run as R
from dialogue_cell import source as D
from dialogue_ask import replay
from context_transfer.run import encoded
from context_transfer.model import need

LOCK='d26e22d25fb3aaa8a7b531b3dd3095752161ab2f251d363085ed45d8e286e864'
OLD='7b97dd2c816e4dcf0fa3449aa6f4248edcb2c774e776b1328f6303b4f1f0aadd'
CODES=('event_date','event_time','event_name','event_location')
FIELDS=('date','time','title','location')
SPLIT={'switch_train':(13874,227,41),'response_train':(451,451,304),'later_train':(136,136,129)}


def target(f):
    return f.get('service')=='Calendar_1' and f.get('state',{}).get('active_intent')=='AddEvent'


def gold(f):
    if not target(f):
        return ((),)*4
    d=f['state']['slot_values']
    return tuple(tuple(d.get(k,[])) for k in CODES)


def get(folder):
    R.check(LOCK)
    prior=(ROOT.parent/'dialogue_ask/DECISIONS.json').read_bytes()
    need(sha256(prior).hexdigest()==OLD)
    want=json.loads(prior)['panels']
    table={}
    keep=D.L.collect
    def tap(rows):
        for d in rows:
            for j,t in enumerate(d['turns']):
                if t['speaker']!='USER' or len(t['frames'])!=1:
                    continue
                f=t['frames'][0]
                if target(f):
                    # The final annotation is separate. Nothing after this turn is retained.
                    table[id(f)]=tuple(d['turns'][:j])
        return keep(rows)
    out={}
    D.L.collect=tap
    try:
        for key,inputs,truth in D.fetch(folder):
            if key not in SPLIT:
                continue
            labels=[]
            for (history,text),(_,f,_,_) in zip(inputs,truth,strict=True):
                past=table[id(f)] if target(f) else ()
                if target(f):
                    need(tuple((t['speaker'],t['utterance']) for t in past)==history)
                labels.append((past,text,f))
            groups=(len(inputs),sum(target(f) for _,_,f in labels),sum(all(gold(f)) for _,_,f in labels))
            need(groups==SPLIT[key])
            out[key]=(inputs,labels)
            print('prefixes',key,*groups,flush=True)
    finally:
        D.L.collect=keep
    need(set(out)==set(SPLIT))
    return out,want


def old(panels,want):
    by={}
    for key,(inputs,_) in panels.items():
        h=sha256()
        values=[]
        for hist,x in inputs:
            result=replay.run(hist,x)
            h.update(encoded(result))
            values.append(result)
        need(h.hexdigest()==want[key]['digest'])
        by[key]=values
        print('old decisions verified',key,len(values),flush=True)
    return by


def save(k,record,collect):
    raw=encoded(dict(record,authority='DENY_ALL',executed=False))
    p=ROOT/(k+'.json')
    if collect and not p.exists():
        with p.open('xb') as f:
            f.write(raw)
    need(p.read_bytes()==raw)
    print(k,len(raw),sha256(raw).hexdigest(),flush=True)
    return sha256(raw).hexdigest()


def norm(x):
    return ' '.join(x.casefold().split())


def tokens(x):
    return ' '.join(re.findall(r'[a-z0-9]+',x.casefold()))


def occurs(text,v):
    return bool(tokens(v)) and (' '+tokens(v)+' ') in (' '+tokens(text)+' ')


def values(v):
    return {norm(x) for x in v if type(x) is str and x}


def type_of(s,i):
    x=norm(s)
    if re.fullmatch(r"(?:dontcare|don't care|dont care|any|none|anywhere|not sure|no preference|whatever|\?)",x):
        return 'wildcard'
    if i==0:
        if re.search(r'\d{4}[-/]',x):
            return 'iso'
        if re.search(r'(?:today|tomorrow|tonight|next|after|from now)',x):
            return 'relative'
        if re.search(r'(?:mon|tues|wednes|thurs|fri|satur|sun)day',x):
            return 'weekday'
        return 'named' if any(c.isalpha() for c in x) else 'numeric'
    if i==1:
        if re.fullmatch(r'\d{1,2}:\d{2}(?::\d{2})?',x):
            return 'clock'
        if re.search(r'[ap]\.?m',x):
            return 'ampm'
        if re.search(r'(?:evening|afternoon|noon|morning|night)',x):
            return 'daypart'
    if re.search(r'\d',x):
        return 'with_digits'
    return 'phrase' if ' ' in x else 'single'


def audit_one(history,text,f):
    need(target(f) and all(gold(f)))
    flags={}
    for i,(k,vs) in enumerate(zip(CODES,gold(f),strict=True)):
        wanted=values(vs)
        yes=set()
        yes.add('variants_'+str(min(3,len(wanted))))
        for s in vs:
            yes.add('type_'+type_of(s,i))
        last=()
        earlier={}
        allturns=[*history,{'speaker':'USER','utterance':text,'frames':[f]}]
        for j,t in enumerate(allturns):
            current=j==len(history)
            prev=j==len(history)-1
            role='current' if current else 'user' if t['speaker']=='USER' else 'system'
            said=t['utterance']
            if any(occurs(said,v) for v in wanted):
                yes.add(role+'_text')
                if role=='system' and prev:
                    yes.add('previous_system_text')
            for fr in t['frames']:
                same=fr['service']=='Calendar_1'
                service='same' if same else 'cross'
                known=fr.get('state',{}).get('slot_values',{})
                if not current:
                    if same:
                        last=(target(fr),bool(values(known.get(k,[]))&wanted))
                    if any(values(w)&wanted for w in known.values()):
                        yes.add(service+'_state')
                    if same and values(known.get(k,[]))&wanted:
                        yes.add('earlier_same_field')
                for a in fr.get('actions',[]):
                    if current and a.get('act') in ('AFFIRM','AFFIRM_INTENT','SELECT','ACCEPT_OFFER'):
                        yes.add('current_affirm')
                    exact=bool(values(a.get('values',()))&wanted)
                    canonical=bool(values(a.get('canonical_values',()))&wanted)
                    if canonical:
                        yes.add(role+'_canonical')
                    if (exact or canonical) and (not same or a.get('slot')==k):
                        yes.add(role+'_'+service+'_action')
                        if prev and role=='system':
                            yes.add('previous_system_action')
                        if current and canonical and not exact:
                            yes.add('canonical_only')
                for slot in fr.get('slots',()):
                    name=slot.get('slot','')
                    if same and name!=k:
                        continue
                    if current:
                        yes.add('current_span')
                    if 'start' not in slot or 'exclusive_end' not in slot:
                        if current:
                            yes.add('span_reference')
                        continue
                    a,b=slot['start'],slot['exclusive_end']
                    if norm(said[a:b]) in wanted:
                        yes.add(role+'_'+service+'_span')
                        if not current and role=='user' and target(fr):
                            yes.add('prior_goal_span')
        if last and last[1]:
            yes.add('previous_goal_state' if last[0] else 'previous_other_goal')
        if 'current_affirm' in yes and ('previous_system_action' in yes or 'previous_system_text' in yes):
            yes.add('same_turn_acceptance')
        if 'current_text' in yes or 'user_text' in yes:
            yes.add('user_visible')
        if 'user_visible' in yes or 'system_text' in yes:
            yes.add('visible')
        if 'current_same_span' in yes or 'prior_goal_span' in yes:
            yes.add('explicit')
        order=('current_same_span','current_text','previous_goal_state','same_turn_acceptance',
               'previous_other_goal','prior_goal_span','user_cross_action','system_cross_action',
               'cross_state','user_text','system_text','current_same_action','earlier_same_field')
        yes.add('primary_'+next((name for name in order if name in yes),'unresolved'))
        flags[FIELDS[i]]=yes
    return flags


def profile(panels,collect):
    out={}
    for tag in (*panels,'all'):
        counts=Counter()
        kinds={k:Counter() for k in FIELDS}
        for key,(_,labels) in panels.items():
            if tag not in (key,'all'):
                continue
            for hist,x,f in labels:
                if not all(gold(f)):
                    continue
                z=audit_one(hist,x,f)
                counts['n']+=1
                for k,features in z.items():
                    kinds[k].update(features)
                for p in ('explicit','user_visible','visible','previous_goal_state','current_same_span'):
                    counts[p+'_all']+=int(all(p in s for s in z.values()))
                for p in ('same_turn_acceptance','previous_goal_state','cross_state','canonical_only','type_wildcard'):
                    counts[p+'_any']+=int(any(p in s for s in z.values()))
                counts['visible_count_'+str(sum('visible' in s for s in z.values()))]+=1
        out[tag]=dict(counts=counts,fields=kinds)
    need(out['all']['counts']['n']==474)
    return save('PROFILE',dict(previous=OLD,panels=out),collect)
