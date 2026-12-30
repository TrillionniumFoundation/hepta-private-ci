"""Aggregate SGD test-only field ceilings. Python 3.10+, no model or network."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
from pathlib import Path
import argparse
import json
import re

COMMIT='e852981ae34990f4358979625854259302feaa78'
CORPUS='43cda476ae065c0b894bfb7ed2dba2025e17c6cc1d3822d978032c5824ff0eff'
SCHEMA='0b4af32e01695aec4788681fe6b22fb7ee908907269f5ac7167d01f4c4132bcb'
PRED='62eaf94b1f58346038806dd2b77c1a5df7604c74a82bd778c243b20a56135d21'
SEAL='dc778158a8790e23509b6a3ad0f5accedbf7fc89'
# Primary seven mapping only. Output=zero-based class + 1 in the one-based card.
ROUTES={'Restaurants_2.ReserveRestaurant':1,'Weather_1.GetWeather':2,
        'Music_3.PlayMedia':3,'Music_3.LookupMusic':5,'Media_3.FindMovies':5,
        'Movies_3.FindMovies':5,'Movies_1.GetTimesForMovie':6}
PROBE={'Restaurants_2.ReserveRestaurant':'address','Weather_1.GetWeather':'temperature',
       'Music_3.PlayMedia':'genre','Music_3.LookupMusic':'track','Media_3.FindMovies':'title',
       'Movies_3.FindMovies':'movie_title','Movies_1.GetTimesForMovie':'show_time'}
PAYLOAD=re.compile(r'[一-鿿A-Za-z0-9 ]+')
PIN_RULE='sha256 over sorted ASCII lines of relative_path SPACE bytes SPACE git_blob_oid LF'


def need(ok,where):
    if not ok:
        raise ValueError(where)


def sha(buf):
    return sha256(buf).hexdigest()


def fits(x):
    return 1<=len(x.encode('utf-8'))<=14 and x==x.strip() and PAYLOAD.fullmatch(x) is not None


def in_text(x,text):
    """Exact case-preserving match, excluding splits inside a word."""
    start=text.find(x)
    while start!=-1:
        end=start+len(x)
        if (not start or not text[start-1].isalnum()) and (end==len(text) or not text[end].isalnum()):
            return True
        start=text.find(x,start+1)
    return False


def aliases(values):
    return {x for x in values if isinstance(x,str) and x.strip() and x!='dontcare'}


def schema(spec):
    body=spec.read_bytes()
    need(sha(body)==SCHEMA,'test schema hash')
    res={}
    for service in json.loads(body):
        for intent in service['intents']:
            k=service['service_name']+'.'+intent['name']
            if k not in ROUTES:
                continue
            req=set(intent['required_slots'])
            opt=set(intent['optional_slots'])
            results=set(intent['result_slots'])
            need(not req&opt and PROBE[k] in results-req-opt,'input/output disjoint probe')
            res[k]=dict(zero_based=ROUTES[k],one_based_card=ROUTES[k]+1,
                      transactional=intent['is_transactional'],required=sorted(req),optional=sorted(opt),
                      response_only=sorted(results-req-opt),response_probe=PROBE[k])
    need(set(res)==set(ROUTES),'all registered methods')
    return res


def type_key(f):
    return f['service']+'.'+f['state']['active_intent']


def observe(history,t):
    """Same service-name and field, earlier turns only. Never inspect later responses here."""
    user=t['speaker']=='USER'
    for f in t['frames']:
        bucket=history[f['service']]
        if user:
            for k,vs in f['state']['slot_values'].items():
                bucket[k].update(aliases(vs))
        else:
            for row in f.get('service_results',[]):
                for k,v in row.items():
                    bucket[k].update(aliases([v]))
            for k,v in f.get('service_call',{}).get('parameters',{}).items():
                bucket[k].update(aliases([v]))
            for a in f['actions']:
                if a.get('slot'):
                    bucket[a['slot']].update(aliases(a.get('values',[])+a.get('canonical_values',[])))


def analyze_fields(frame,utterance,m,users,systems):
    state=frame['state']['slot_values']
    registered=set(m['required']+m['optional'])
    # Fields for a different API, even if present in state, are not this method's arguments.
    fields={k:aliases(v) for k,v in state.items() if k in registered and aliases(v)}
    spans=defaultdict(set)
    for sp in frame['slots']:
        lo,hi=sp['start'],sp['exclusive_end']
        need(0<=lo<hi<=len(utterance),'span bounds')
        spans[sp['slot']].add(utterance[lo:hi])
    informed=defaultdict(set)
    for action in frame['actions']:
        if action['act']=='INFORM':
            informed[action['slot']].update(aliases(action.get('values',[])+action.get('canonical_values',[])))
    attrs={}
    for field,vs in fields.items():
        raw=[x for x in vs if in_text(x,utterance)]
        explicit_span=bool(vs&spans[field])
        marked=explicit_span or bool(vs&informed[field])
        u=bool(users[field]&vs)
        s=bool(systems[field]&vs)
        source=('current_tag' if marked else 'literal_only' if raw else 'prior_user_state' if u else
                'prior_system' if s else 'untraced')
        attrs[field]=dict(source=source,tag=marked,copy=bool(raw),marked_span=explicit_span,
                          past_user=u,past_system=s,fits=any(map(fits,vs)),copy_fits=any(map(fits,raw)),
                          minimum=min(len(x.encode()) for x in vs))
    return attrs


def field_set(counts,name,keys,attrs,hit):
    """The nonempty requirement avoids crediting an empty search with argument recovery."""
    n=len(keys)
    if n==0 or not keys<=attrs.keys():
        return
    stats=counts[name]
    selected=[attrs[k] for k in keys]
    def all_field(*flags):
        return all(any(a[f] for f in flags) for a in selected)
    copied=all_field('copy')
    tagged=all_field('tag')
    current=all_field('tag','copy')
    with_user=all_field('tag','copy','past_user')
    with_system=all_field('tag','copy','past_user','past_system')
    one=n==1
    card=one and all_field('fits')
    card_copy=one and all_field('copy_fits')
    total=sum(a['minimum'] for a in selected)
    stats.update(dict(nonempty_complete=1,all_current_tag=tagged,all_matched_span=all_field('marked_span'),
                  all_current_literal=copied,all_current_tag_or_literal=current,
                  including_prior_user_state=with_user,including_prior_system=with_system,
                  requires_prior_user_match=with_user and not current,
                  gains_with_prior_system=with_system and not with_user,untraced=not with_system,
                  one_field=one,multiple_fields=not one,minimum_bytes_over14=total>14,
                  one_field_too_long=one and total>14,
                  one_field_bad_alphabet_or_edges=one and total<=14 and not card,
                  single_card_alias=card,single_card_current_literal=card_copy,
                  new_label=hit,new_label_single_card_alias=hit and card,
                  new_label_single_card_current_literal=hit and card_copy))


def _canonical_call(response):
    call=response['service_call']
    return dict(service=response['service'],method=call['method'],
                parameters=dict(sorted(call['parameters'].items())))


def _fold(v):
    return ' '.join(v.casefold().split())


def api_projection(counts,frame,m,next_frame,hit):
    """Retrospective literal preservation of simulator arguments, not a source for prediction."""
    if next_frame is None:
        return
    params=next_frame['service_call']['parameters']
    need(set(params)<=set(m['required']+m['optional']),'simulator parameter names')
    need(all(isinstance(v,str) and v for v in params.values()),'simulator parameters')
    req=set(m['required'])
    state=frame['state']['slot_values']
    found=next_frame.get('service_results',[])
    arity=len(params)
    exact=bool(params) and all(v in aliases(state.get(k,[])) for k,v in params.items())
    exact_req=bool(req) and all(params.get(k) in aliases(state.get(k,[])) for k in req)
    normmatch={k:any(_fold(v)==_fold(a) for a in aliases(state.get(k,[]))) for k,v in params.items()}
    req_norm=bool(req) and all(normmatch.get(k) for k in req)
    bytes_n=sum(len(v.encode()) for v in params.values())
    card=arity==1 and all(map(fits,params.values()))
    counts['simulator'].update(dict(calls=1,required_names_present=req<=params.keys(),
        concrete_required_values_match_state=exact_req,all_parameters_match_state=exact,
        folded_required_values_match_state=req_norm,folded_parameters_match_state=bool(params) and all(normmatch.values()),
        no_parameters=arity==0,one_parameter=arity==1,multiple_parameters=arity>1,
        raw_value_bytes_over14=bytes_n>14,single_card_exact_argument=card,
        new_label_and_single_card_exact_argument=hit and card,
        results_nonempty=bool(found),results_empty=not found,
        probe_in_any_result=any(m['response_probe'] in row for row in found),
        new_label=hit))


def count_row(b,m,frame,attrs,code,next_frame):
    req=set(m['required'])
    hit=(code[2]+1)==m['one_based_card']
    complete=req<=attrs.keys()
    one=b['population']
    one.update(dict(n=1,new_label=hit,old_label=code[0]==m['zero_based'],
               no_mandatory_fields=not req,required_missing_or_dontcare=not complete,
               no_concrete_constraint=not attrs,any_concrete_optional=bool(attrs.keys()-req),
               nonempty_required_complete=bool(req) and complete,
               nonempty_complete_input_state=complete and bool(attrs),
               state_has_fields_outside_method=bool(set(frame['state']['slot_values'])-set(m['required']+m['optional']))))
    for field in req:
        hist=b['required_'+field]
        if field not in attrs:
            hist['missing_or_dontcare']+=1
        else:
            a=attrs[field]
            hist[a['source']]+=1
            hist['copy_any']+=a['copy']
            hist['any_card_alias']+=a['fits']
            hist['any_early_system_match']+=a['past_system']
    field_set(b,'mandatory',req,attrs,hit)
    field_set(b,'plus_preferences',req|attrs.keys(),attrs,hit)
    api_projection(b,frame,m,next_frame,hit)


def totals(panel):
    total=defaultdict(Counter)
    for service in panel.values():
        for group,measure in service.items():
            if group.startswith('required_'):
                continue
            total[group].update(measure)
    return total


def _projection_stats(buckets):
    counts=[sum(b.values()) for b in buckets.values()]
    best=sum(max(b.values()) for b in buckets.values())
    return dict(input_patterns=len(counts),rows=sum(counts),
                conflicting_patterns=sum(len(b)>1 for b in buckets.values()),
                any_deterministic_decoder_at_most_correct=best,necessarily_wrong=sum(counts)-best)


def iter_calls(corpus,test_schema,predictions):
    """In-memory consumer only. No samples are emitted before the complete source pin checks.
    Returns each matching simulator call once, in original source order, with parameter
    names sorted. Parameter values are original strings, including case and punctuation.
    """
    calls=[]
    result=audit(Path(corpus),Path(test_schema),Path(predictions),_collect=calls)
    need(len(calls)==result['panels']['before_matching_call']['total']['population']['n']==2190,
         'simulator call set')
    yield from calls


def audit(test,spec,pred,_collect=None):
    rules=schema(spec)
    raw=pred.read_bytes()
    need(sha(raw)==PRED,'prediction pin')
    predictions=json.loads(raw)
    ids={f'{i:03}' for i in range(1,35)}
    need(set(predictions)==ids,'34 sealed files')
    globals_=Counter()
    mixed=Counter()
    panels={k:{name:defaultdict(Counter) for name in rules} for k in
            ['first_user','later_user','all_users','last_per_dialogue_method','before_matching_call']}
    projections={k:defaultdict(Counter) for k in
                 ['new_seven_and_field','all_nine_bytes','all_nine_bytes_nonempty']}
    aggregate=sha256()
    for ix in sorted(ids):
        path=f'test/dialogues_{ix}.json'
        raw=(test/path).read_bytes()
        oid=sha1(b'blob %d\0'%len(raw)+raw).hexdigest()
        aggregate.update(f'{path} {len(raw)} {oid}\n'.encode())
        codes=bytes.fromhex(predictions[ix]['rows'])
        pos=0
        sealed=sha256()
        for di,record in enumerate(json.loads(raw)):
            users=defaultdict(lambda:defaultdict(set))
            systems=defaultdict(lambda:defaultdict(set))
            turns=record['turns']
            globals_['dialogues']+=1
            need(turns and len(turns)%2==0,'pair structure')
            last={}
            for ti in range(0,len(turns),2):
                user,system=turns[ti:ti+2]
                need(user['speaker']=='USER' and system['speaker']=='SYSTEM','turn order')
                sealed.update(sha(f'{COMMIT}/{path}/{di}/{ti}'.encode()).encode())
                code=codes[pos:pos+9]
                need(len(code)==9 and max(code[:3])<7 and max(code[4:7])<64 and code[8]<32,'row')
                pos+=9
                frames=[f for f in user['frames'] if f['state']['active_intent']!='NONE']
                globals_['users']+=1
                if len(frames)==1 and type_key(frames[0]) in rules:
                    globals_['mapped_single']+=1
                    f=frames[0]
                    k=type_key(f)
                    s=f['service']
                    attrs=analyze_fields(f,user['utterance'],rules[k],users[s],systems[s])
                    after=[q for q in system['frames'] if
                           q['service']+'.'+q.get('service_call',{}).get('method','')==k]
                    need(len(after)<=1,'simulator duplicate')
                    args=(rules[k],f,attrs,code,after[0] if after else None)
                    if after:
                        call=_canonical_call(after[0])
                        target=(call['service'],call['method'],tuple(call['parameters'].items()))
                        projections['new_seven_and_field'][(code[2],code[8])][target]+=1
                        projections['all_nine_bytes'][code][target]+=1
                        if call['parameters']:
                            projections['all_nine_bytes_nonempty'][code][target]+=1
                        if _collect is not None:
                            _collect.append(call)
                    last[k]=args
                    for phase in (['all_users','first_user' if not ti else 'later_user']+
                                  (['before_matching_call'] if after else [])):
                        count_row(panels[phase][k],*args)
                elif len(frames)>1:
                    globals_['multiple_active']+=1
                    mixed.update(type_key(f) for f in frames if type_key(f) in rules)
                else:
                    globals_['none_or_unmapped']+=1
                observe(users,user)
                observe(systems,system)
            for k,args in last.items():
                count_row(panels['last_per_dialogue_method'][k],*args)
        need(pos==len(codes) and sealed.hexdigest()==predictions[ix]['uids'],'prediction order')
    need(aggregate.hexdigest()==CORPUS,'test source pin')
    for phase,groups in panels.items():
        groups['total']=totals(groups)
        for row in groups.values():
            n=row['population']['n']
            if phase=='before_matching_call':
                need(n==row['simulator']['calls'],'immediate simulator')
            for name in ('mandatory','plus_preferences'):
                v=row[name]
                need(v['nonempty_complete']==v['all_current_tag_or_literal']+v['requires_prior_user_match']+
                     v['gains_with_prior_system']+v['untraced'],'provenance sums')
                need(v['nonempty_complete']==v['multiple_fields']+v['one_field_too_long']+
                     v['one_field_bad_alphabet_or_edges']+v['single_card_alias'],'card exclusions')
                need(v['new_label_single_card_current_literal']<=v['single_card_current_literal']<=
                     v['single_card_alias']<=v['nonempty_complete']<=n,'field bounds')
    need(panels['all_users']['total']['population']['n']==globals_['mapped_single'],'population')
    return dict(source=dict(repository='google-research-datasets/dstc8-schema-guided-dialogue',
                   commit=COMMIT,test_34_blobs_digest=CORPUS,digest_rule=PIN_RULE,test_schema_sha256=SCHEMA,
                   predictions_commit=SEAL,predictions_sha256=PRED,script_sha256=sha(Path(__file__).read_bytes())),
                schema=rules,counts=globals_,excluded_multi_frame_counts=mixed,panels=panels,
                exact_simulator_call_limits={k:_projection_stats(v) for k,v in projections.items()})


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('corpus',type=Path)
    cli.add_argument('test_schema',type=Path)
    cli.add_argument('predictions',type=Path)
    args=cli.parse_args()
    print(json.dumps(audit(args.corpus,args.test_schema,args.predictions),sort_keys=True,indent=2))
