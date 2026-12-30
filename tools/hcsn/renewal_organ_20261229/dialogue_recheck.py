"""Aggregate reanalysis after prediction seal. No imports from the head or primary scorer."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from hashlib import sha1,sha256
from math import comb, fsum, isclose
from pathlib import Path
import argparse
import json
import re
from scipy.stats import binomtest

PIN='62eaf94b1f58346038806dd2b77c1a5df7604c74a82bd778c243b20a56135d21'
SEAL='dc778158a8790e23509b6a3ad0f5accedbf7fc89'
SOURCE='e852981ae34990f4358979625854259302feaa78'
TREE='5b6b9d6b9ae38e169d4199dd5006e1c68e629b0daed6ac2fef67ceb884874391'
CONTRACT='c429166bb5a7ed6cc1575980fb0128429d1324974b0d32a127afa1feecc45385'
LABELS={
 'seven':{1:['Restaurants_2.ReserveRestaurant'],2:['Weather_1.GetWeather'],3:['Music_3.PlayMedia'],
          5:['Movies_3.FindMovies','Media_3.FindMovies','Music_3.LookupMusic'],6:['Movies_1.GetTimesForMovie']},
 'sixty_four':{0:['Alarm_1.GetAlarms'],2:['Alarm_1.AddAlarm'],44:['Music_3.PlayMedia'],
          52:['Events_3.FindEvents'],53:['Travel_1.FindAttractions'],54:['Movies_3.FindMovies','Media_3.FindMovies'],
          59:['Trains_1.FindTrains','Buses_3.FindBus'],60:['RideSharing_2.GetRide'],
          61:['Trains_1.GetTrainTickets','Buses_3.BuyBusTicket'],63:['Weather_1.GetWeather']}}
M={name:{k:v for v,keys in by_label.items() for k in keys} for name,by_label in LABELS.items()}
START={'seven':0,'sixty_four':4}
FIELDS={'Restaurants_2.ReserveRestaurant':'number_of_seats','Weather_1.GetWeather':'date'}
DAYS=('today','tomorrow','tonight','this weekend','next week')


def need(test,label):
    if not test:
        raise ValueError(label)


def sha(raw):
    return sha256(raw).hexdigest()


def norm(s):
    return ' '.join(re.split('[^a-z0-9]+',s.lower())).strip()


@dataclass(slots=True)
class Row:
    first:bool
    raw:bytes
    normalized:bytes
    key:str
    prev_key:str
    code:bytes
    prev_code:bytes
    declared:bool
    same:bool
    inherited:bool
    short_control:bool
    category:str
    slot:int|None


def slot_info(f,key,previous,text):
    if key not in FIELDS:
        return 'other',None
    field=FIELDS[key]
    values=f['state']['slot_values'].get(field,[])
    if not values:
        return 'absent',None
    old=previous.get(field,[])
    spans=[s for s in f.get('slots',[]) if s['slot']==field]
    informed=any(a['act']=='INFORM' and a.get('slot')==field for a in f['actions'])
    repeated=bool({norm(v) for v in values}&{norm(v) for v in old})
    tag='current_mark' if informed or spans else 'same_unmarked' if repeated else 'new_unmarked'
    if field=='number_of_seats':
        return tag,int(values[0]) if len(values)==1 and values[0] in list('123456') else None
    aliases=values+[text[sp['start']:sp['exclusive_end']] for sp in spans]
    day_ids={26+DAYS.index(t) for t in (' '.join(x.lower().split()) for x in aliases) if t in DAYS}
    return tag,next(iter(day_ids)) if len(day_ids)==1 else None


def decode(corpus,predfile,base):
    raw=predfile.read_bytes()
    need(sha(raw)==PIN,'sealed bytes')
    predictions=json.loads(raw)
    tree=(base/'sgd_tree.json').read_bytes()
    contract=(base/'sgd_protocol.json').read_bytes()
    need((sha(tree),sha(contract))==(TREE,CONTRACT),'source manifest')
    spec=json.loads(contract)
    need(spec['commit']==SOURCE,'schema revision')
    for name,col in [('seven','primary7'),('sixty_four','primary64')]:
        expected={k:v[col] for k,v in spec['mappings'].items() if v[col] is not None}
        need(expected==M[name],'mapping differs')
    entries={p:(oid,size) for p,_,_,oid,size in json.loads(tree)['entries']}
    need(set(predictions)=={f'{i:03}' for i in range(1,35)},'file coverage')
    result=[]; ids=set()
    for index in sorted(predictions):
        path=f'test/dialogues_{index}.json'
        b=(corpus/path).read_bytes()
        need(entries[path]==(sha1(b'blob %d\0'%len(b)+b).hexdigest(),len(b)),'source pin')
        rows=bytes.fromhex(predictions[index]['rows'])
        uid_hash=sha256()
        j=0
        for di,record in enumerate(json.loads(b)):
            need(record['dialogue_id'] not in ids,'duplicate dialogue identifier')
            ids.add(record['dialogue_id'])
            prior=None
            previous={}
            for ti,turn in enumerate(record['turns']):
                if turn['speaker']=='SYSTEM':
                    continue
                need(turn['speaker']=='USER','role')
                text=turn['utterance']
                code=rows[j:j+9]
                j+=9
                need(len(code)==9 and max(code[:3])<7 and max(code[4:7])<64 and code[8]<32,'domain')
                for h,start in START.items():
                    flag=code[start+3]
                    need(flag in (0,1) and (code[start+2] in LABELS[h] if flag else
                         code[start+2]==code[start]),'override')
                uid_hash.update(sha(f'{SOURCE}/{path}/{di}/{ti}'.encode()).encode())
                frames=[f for f in turn['frames'] if f['state']['active_intent']!='NONE']
                single=len(frames)==1
                key='MULTI' if frames else 'NONE'
                declared=same=inherited=short=False
                cat='other';val=None
                states={}
                if single:
                    f=frames[0]
                    intent=f['state']['active_intent']
                    key=f['service']+'.'+intent
                    need(key in spec['mappings'],'source intent')
                    claims=[a['values'] for a in f['actions'] if a['act']=='INFORM_INTENT']
                    need(all(v==[intent] for v in claims),'inconsistent user declaration')
                    declared=bool(claims)
                    acts={a['act'] for a in f['actions']}
                    short=bool(acts) and acts.issubset({'AFFIRM','NEGATE','SELECT','AFFIRM_INTENT',
                          'NEGATE_INTENT','REQUEST_ALTS','THANK_YOU','GOODBYE'})
                    states=f['state']['slot_values']
                    same=prior is not None and key==prior.key
                    prior_slots=previous if same else {}
                    shared={k for k in states if set(states[k])&set(prior_slots.get(k,[]))}
                    mentioned={a.get('slot') for a in f['actions'] if a['act']=='INFORM'}
                    mentioned.update(sp['slot'] for sp in f.get('slots',[]))
                    inherited=bool(shared-mentioned)
                    cat,val=slot_info(f,key,prior_slots,text)
                r=Row(prior is None,sha256(text.encode()).digest(),sha256(norm(text).encode()).digest(),
                      key,prior.key if prior else '',code,prior.code if prior else b'',
                      declared,same,inherited,short,cat,val)
                result.append(r)
                prior=r
                previous=states
            need(prior is not None,'no user')
        need(j==len(rows) and uid_hash.hexdigest()==predictions[index]['uids'],'row order')
    return result


def paired(rows,h):
    m=M[h];i=START[h]
    ok=[[int(r.code[i+j]==m[r.key]) for j in range(3)] for r in rows]
    counts=[sum(c[j] for c in ok) for j in range(3)]
    changes=Counter(c[2]-c[0] for c in ok)
    return dict(n=len(rows),original=counts[0],feedback=counts[1],new=counts[2],
                gain=changes[1],loss=changes[-1],net=changes[1]-changes[-1])


def groupby(rows,key):
    d=defaultdict(list)
    for r in rows:
        d[key(r)].append(r)
    return d


def gate(first,h):
    mapping=M[h]
    rows=[r for r in first if r.key in mapping]
    main=paired(rows,h)
    first_by_text=[v[0] for v in groupby(first,lambda r:r.normalized).values()]
    unique=paired([r for r in first_by_text if r.key in mapping],h)
    by_name={k:paired(v,h) for k,v in groupby(rows,lambda r:r.key).items()}
    by_target={k:paired(v,h) for k,v in groupby(rows,lambda r:mapping[r.key]).items()}
    g,l=main['gain'],main['loss']
    n=g+l
    p=float(binomtest(g,n,0.5,alternative='greater').pvalue) if n else 1.
    numerator=sum(comb(n,x) for x in range(g,n+1))
    need(isclose(p,numerator/(1<<n),rel_tol=1e-12,abs_tol=0.),'p disagreement')
    significant=40*numerator<=(1<<n)
    bad=sorted(k for k,v in by_name.items() if v['net']<0)
    loss_targets={k:dict(Counter(r.code[START[h]+2] for r in rows if r.key==k and
                      r.code[START[h]]==mapping[k]!=r.code[START[h]+2])) for k in bad}
    macro=lambda groups: {arm:fsum(r[arm]/r['n'] for r in groups.values())/len(groups)
                          for arm in ('original','feedback','new')}
    return dict(main=main,dedup=unique,service=by_name,targets=by_target,p=p,significant=significant,
           absent=sorted(set(mapping)-set(by_name)),decline=bad,loss_targets=loss_targets,macro_service=macro(by_name),
           macro_target=macro(by_target),minimum_net_omitting_one_group=min(main['net']-v['net'] for v in by_name.values()),
           passed=main['net']>0 and unique['net']>0 and not bad and significant)


def duplicate_stats(rows,h):
    mapping=M[h];i=START[h]
    buckets=groupby(rows,lambda r:r.normalized)
    mapped=[r for r in rows if r.key in mapping]
    scoped=groupby(mapped,lambda r:r.normalized)
    def conflicts(groups,proj):
        vs=[v for v in groups.values() if len({proj(r) for r in v})>1]
        return dict(groups=len(vs),rows=sum(map(len,vs)))
    def impact(r):
        return int(r.code[i+2]==mapping[r.key])-int(r.code[i]==mapping[r.key]) if r.key in mapping else 0
    def irreducible(groups):
        return sum(len(v)-max(Counter(mapping[r.key] for r in v).values()) for v in groups.values())
    raw=groupby(mapped,lambda r:r.raw)
    ceiling=len(mapped)-irreducible(scoped)
    no_context_raw=len(mapped)-irreducible(raw)
    return dict(n=len(mapped),distinct_mapped=len(scoped),
        conflicting_label=conflicts(scoped,lambda r:mapping[r.key]),
        mapped_status_conflict=conflicts(buckets,lambda r:r.key in mapping),
        new_prediction_conflict=conflicts(buckets,lambda r:r.code[i+2]),
        normalized_best=ceiling,normalized_unavoidable_errors=len(mapped)-ceiling,
        raw_best=no_context_raw,raw_unavoidable_errors=len(mapped)-no_context_raw,
        raw_conflicting_label=conflicts(raw,lambda r:mapping[r.key]),
        if_mapped_before_dedup=paired([v[0] for v in scoped.values()],h),
        unique_text_net_range=[sum(fn(impact(r) for r in v) for v in buckets.values()) for fn in (min,max)],
        singleton=paired([r for r in mapped if len(buckets[r.normalized])==1],h),
        repeated=paired([r for r in mapped if len(buckets[r.normalized])>1],h))


def duplicates(rows,field):
    groups=groupby(rows,lambda r:getattr(r,field))
    repeats=[v for v in groups.values() if len(v)>1]
    different=[v for v in repeats if len({r.key for r in v})>1]
    return dict(n=len(rows),keys=len(groups),duplicate_keys=len(repeats),duplicate_rows=sum(map(len,repeats)),
                different_service_intent_or_scope=len(different),rows_affected=sum(map(len,different)),
                diverging_nine_bytes=sum(len({r.code for r in v})>1 for v in repeats),
                diverging_by_column=[sum(len({r.code[i] for r in v})>1 for v in repeats) for i in range(9)])


def annotation_conflicts(rows):
    by_text=groupby(rows,lambda r:r.normalized)
    ret=Counter()
    for group in by_text.values():
        keys=set(r.key for r in group)
        if len(keys)>1:
            ret['+'.join(sorted(keys))]+=1
    return dict(ret)


def repeat_slices(rows,h):
    mapping=M[h];i=START[h]
    mapped=[r for r in rows if r.key in mapping]
    def group(keep):
        chosen=[r for r in mapped if keep(r)]
        stats=paired(chosen,h)
        stats.update(strong=sum(r.code[i+3] for r in chosen),
          previous_own=sum(r.prev_code[i+2]==mapping[r.key] for r in chosen),
          previous_reference_diagnostic=sum(mapping.get(r.prev_key)==mapping[r.key] for r in chosen),
          if_weak_use_previous_own=sum((r.code[i+2] if r.code[i+3] else r.prev_code[i+2])
                                      ==mapping[r.key] for r in chosen))
        return stats
    return dict(all=group(lambda r:True),declared=group(lambda r:r.declared),
           same_no_declaration=group(lambda r:r.same and not r.declared),
           different_or_after_non_single_no_declaration=group(lambda r:not r.same and not r.declared),
           shared_slot_unmarked=group(lambda r:r.inherited),control_only=group(lambda r:r.short_control))


def slot_report(rows):
    out={}
    for k in FIELDS:
        bag=groupby([r for r in rows if r.key==k],lambda r:r.category)
        out[k]={name:dict(n=len(v),expressible=sum(r.slot is not None for r in v),
                         accurate=sum(r.slot==r.code[8] for r in v)) for name,v in bag.items()}
    return out


def main(corpus,predfile,base):
    rows=decode(corpus,predfile,base)
    first=[r for r in rows if r.first]
    later=[r for r in rows if not r.first]
    decisions={h:gate(first,h) for h in M}
    phases={}
    for phase,records in [('first',first),('later',later)]:
        phases[phase]=dict(raw=duplicates(records,'raw'),normalized=duplicates(records,'normalized'),
            single_active=sum(r.key not in ('NONE','MULTI') for r in records),
            no_active=sum(r.key=='NONE' for r in records),multi_active=sum(r.key=='MULTI' for r in records),
            inform_intent_agrees_in_single=sum(r.declared for r in records),
            same_prior_service_intent=sum(r.same for r in records),same_key_slot_carried=sum(r.inherited for r in records),
            by_head={h:duplicate_stats(records,h) for h in M},slots=slot_report(records))
    return dict(first_normalized_label_conflict_groups=annotation_conflicts(first),
                pins=dict(source=SOURCE,prediction_commit=SEAL,prediction_sha256=PIN,tree_sha256=TREE,
                policy_sha256=CONTRACT,source_code=sha(Path(__file__).read_bytes())),
                first_gate=decisions,joint_gate=all(v['passed'] for v in decisions.values()),
                phases=phases,later_context={h:repeat_slices(later,h) for h in M})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('corpus',type=Path)
    parser.add_argument('predictions',type=Path)
    parser.add_argument('--metadata',type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args()
    print(json.dumps(main(args.corpus,args.predictions,args.metadata),sort_keys=True,indent=2))
