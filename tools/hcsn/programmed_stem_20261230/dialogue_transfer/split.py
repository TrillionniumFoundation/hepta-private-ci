"""Whole-dialogue exclusion. A split/ID pair is not sufficient for the strict arm."""
from collections import Counter,defaultdict
from hashlib import sha256
import sys,json,zlib,threading
from pathlib import Path

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_cell import source as D
from dialogue_state import supplement as Review
from context_transfer.run import encoded
from context_transfer.model import need,key
from context_transfer import source as S
from context_veto import dev

LOCK='55e55601ea91585ff6294c9b5925201d2350c7beec236debc37b24aee247fb7b'
OLD='7b97dd2c816e4dcf0fa3449aa6f4248edcb2c774e776b1328f6303b4f1f0aadd'
FIRST='1a594a028db57ed19626de777e72a8d779cf6b430643c386fe3fd1fd83326192'
# Canonical order matches slot coordinates [date,time,title,location].
SPEC={
    'calendar':{'Calendar_1.AddEvent':('event_date','event_time','event_name','event_location')},
    'restaurant':{
        'Restaurants_1.ReserveRestaurant':(None,'time','restaurant_name','city'),
        'Restaurants_2.ReserveRestaurant':(None,'time','restaurant_name','location')}}
ORDER=('train','dev','test')


def digest(x):
    return sha256(encoded(x)).hexdigest()


def slim(d):
    # Only an in-memory copy. The prediction API receives just role/text pairs.
    out=[]
    for turn in d['turns']:
        user=turn['speaker']=='USER'
        frames=[]
        for f in turn['frames']:
            svc=f['service']
            if user:
                name=svc+'.'+f['state']['active_intent']
                wanted=(SPEC['calendar'].get(name) or SPEC['restaurant'].get(name))
                ref=[None if k is None else f['state']['slot_values'].get(k,[]) for k in wanted] if wanted else []
            else:
                name,ref='',[]
            frames.append((svc,name,ref))
        out.append((turn['speaker'],turn['utterance'],frames))
    return zlib.compress(encoded(out),1)


def signature(turns):
    return digest([(r,key(x)) for r,x,_ in turns])


def restore(folder):
    Review.check(LOCK)
    for path,pin in [('dialogue_ask/DECISIONS.json',OLD),('dialogue_cell/DECISIONS.json',FIRST)]:
        need(sha256((ROOT.parent/path).read_bytes()).hexdigest()==pin)
    inventory=json.loads((ROOT.parent/'dialogue_ask/DECISIONS.json').read_bytes())['panels']
    previous=json.loads((ROOT.parent/'dialogue_cell/DECISIONS.json').read_bytes())['panels']
    mapping={}
    bank={}
    guard=threading.Lock()
    def note(item,rows):
        path=item[0]
        if '/dialogues_' not in path:
            return
        part=path.split('/')[0]
        for index,d in enumerate(rows):
            dialog=(part,d['dialogue_id'])
            packed=slim(d)
            with guard:
                need(dialog not in bank)
                bank[dialog]=(path,index,packed)
                for t in d['turns']:
                    if t['speaker']=='USER':
                        for f in t['frames']:
                            mapping[id(f)]=dialog
    old_load,old_dev=S.load,dev.read
    def load(item):
        digest,rows=old_load(item)
        note(item,rows)
        return digest,rows
    def read(item):
        path,digest,rows=old_dev(item)
        note(item,rows)
        return path,digest,rows
    S.load,dev.read=load,read
    old={'opening':set(),'follow':set()}
    tokens=set()
    counts={}
    try:
        for name,inputs,refs in D.fetch(folder):
            arm='follow' if name in inventory else 'opening'
            part=name.split('_')[-1]
            counts[name]=len(inputs)
            need(len(inputs)==previous[name]['n'])
            if arm=='follow':
                need(len(inputs)==inventory[name]['n'])
            for (hist,s),(_,f,_,_) in zip(inputs,refs,strict=True):
                v=mapping[id(f)]
                need(v[0]==part)
                old[arm].add(v)
                tokens.add(tuple(key(s)))
    finally:
        S.load,dev.read=old_load,old_dev
    need(sum(counts[k] for k in inventory)==20018)
    need(sum(counts[k] for k in inventory if k.endswith('_train'))==14461)
    need(sum(counts.values())==38909)
    return bank,old,tokens


def candidates(bank,old):
    first,follow=old['opening'],old['follow']
    blocked=first|follow
    sig={i:signature(json.loads(zlib.decompress(row[2]))) for i,row in bank.items()}
    first_words={sig[k] for k in first}
    follow_words={sig[k] for k in follow}
    first_ids={k[1] for k in first}
    follow_ids={k[1] for k in follow}
    n=Counter()
    report=defaultdict(Counter)
    groups=defaultdict(list)
    kept_id=set()
    kept_text=set()
    ordered=sorted(bank,key=lambda x:(ORDER.index(x[0]),*bank[x][:2]))
    for k in ordered:
        part,number=k
        turns=json.loads(zlib.decompress(bank[k][2]))
        n['all']+=1
        n['previous_opening']+=int(k in first)
        n['previous_follow']+=int(k in follow)
        n['previous_both']+=int(k in first and k in follow)
        n['any_previous']+=int(k in blocked)
        n['namespace_fresh']+=int(k not in blocked)
        if k in follow:
            label='used_follow'
        elif number in follow_ids or sig[k] in follow_words:
            label='follow_collision'
        elif k in first:
            label='opening_only'
        elif number in first_ids or sig[k] in first_words:
            label='opening_collision'
        elif number in kept_id or sig[k] in kept_text:
            label='duplicate_fresh'
        else:
            label='strict'
            kept_id.add(number)
            kept_text.add(sig[k])
        for domain,wanted in SPEC.items():
            active=[(j,f) for j,(r,x,fs) in enumerate(turns) if r=='USER'
                    for f in fs if f[1] in wanted]
            single=[(j,f) for j,f in active if len(turns[j][2])==1]
            complete=[(j,f) for j,f in single if all(v for v in f[2] if v is not None)]
            p=report[part+'.'+label+'.'+domain]
            p['dialogs']+=1
            p['target_any']+=int(bool(active))
            p['target_single']+=int(bool(single))
            p['target_complete']+=int(bool(complete))
            p['target_turns']+=len(active)
            p['complete_turns']+=len(complete)
        n[label]+=1
        if label in ('strict','opening_only'):
            groups[label].append(k)
    need(kept_id.isdisjoint(first_ids|follow_ids) and kept_text.isdisjoint(first_words|follow_words))
    need(n['strict']==len(kept_id)==len(kept_text))
    n['different_id_strings']=len({k[1] for k in bank})
    n['strict_id_hash']=digest([list(v) for v in groups['strict']])
    n['strict_transcript_hash']=digest(sorted(kept_text))
    return n,report,groups


def cases(bank,keys,wanted,negative):
    out=defaultdict(list)
    skip=Counter()
    for k in keys:
        turns=json.loads(zlib.decompress(bank[k][2]))
        active=[]
        positive=[]
        positions=[]
        for j,(speaker,x,frames) in enumerate(turns):
            if speaker!='USER':
                continue
            goal=any(f[1] in wanted for f in frames)
            if goal:
                positions.append(j)
            if len(frames)!=1 or frames[0][1].endswith('.NONE'):
                continue
            if goal:
                positive.append(j)
            active.append(j)
        all_present=[j for j in positive if all(z for z in turns[j][2][0][2] if z is not None)]
        def emit(panel,j):
            hist=tuple((r,s) for r,s,_ in turns[:j])
            _,text,frames=turns[j]
            svc,task,gold=frames[0]
            # Frame services remain only with the answer key.
            scope=tuple(tuple(f[0] for f in fs) for r,s,fs in turns[:j+1])
            out[panel].append((hist,text,(k[0],svc,task,gold,scope)))
        if positive:
            emit('entry',positive[0])
            if all_present:
                emit('complete',all_present[0])
            else:
                skip['positive_without_complete']+=1
            if negative:
                switch=next((j for j in active if j>positive[0] and j not in positive),None)
                if switch is not None:
                    emit('away',switch)
        elif positions:
            skip['only_multiframe']+=1
        elif negative and active:
            emit('other',active[-1])
        elif not active:
            skip['no_active']+=1
        else:
            skip['negative_diagnostic_omitted']+=1
    return dict(out),skip
