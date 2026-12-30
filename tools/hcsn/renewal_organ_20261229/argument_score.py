"""Aggregate-only scoring of precomputed USER-turn task arguments. No service calls.
Python >= 3.10, standard library. CLI only runs synthetic/schema checks.
"""
import argparse
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import re

COMMIT = 'e852981ae34990f4358979625854259302feaa78'
TREE_SHA = '5b6b9d6b9ae38e169d4199dd5006e1c68e629b0daed6ac2fef67ceb884874391'
SCHEMA_SHA = {
    'test': '0b4af32e01695aec4788681fe6b22fb7ee908907269f5ac7167d01f4c4132bcb',
    'dev': '8fee8b1211500a4a1fb071765150e3267d20148bcad72a22c04bb1fdcd649366'}
# test API, dev API, literal input-slot inventories (only). No values or defaults.
REGISTRY = (
    ('Restaurants_2.ReserveRestaurant','Restaurants_2.ReserveRestaurant',
        'restaurant_name location time number_of_seats date','restaurant_name location time number_of_seats date'),
    ('Weather_1.GetWeather','Weather_1.GetWeather','city date','city date'),
    ('Music_3.PlayMedia','Music_1.PlaySong','track artist device album','song_name artist playback_device'),
    ('Music_3.LookupMusic','Music_1.LookupSong','artist album genre year','artist album genre year'),
    ('Media_3.FindMovies','Media_2.FindMovies','genre starring','genre actors director'),
    ('Movies_3.FindMovies','Movies_2.FindMovies','genre cast directed_by','genre starring director'),
    ('Movies_1.GetTimesForMovie',None,'movie_name location show_date theater_name show_type',''))
ROUTES = {'test': {}, 'dev': {}}
FAMILY = {}
for test_api, dev_api, test_keys, dev_keys in REGISTRY:
    for split_name, api, keys in [('test',test_api,test_keys),('dev',dev_api,dev_keys)]:
        if api:
            pair = tuple(api.split('.'))
            FAMILY[pair] = test_api
            ROUTES[split_name][pair] = frozenset(keys.split())
SLOTS = {**ROUTES['test'], **ROUTES['dev']}
RENAMES = {
    'Music_3.PlayMedia': {'song_name':'track','playback_device':'device'},
    'Media_3.FindMovies': {'actors':'starring'},
    'Movies_3.FindMovies': {'starring':'cast','director':'directed_by'}}
NEGATIVE = ('mapped_without_call','multi_active','none_active','unmapped')
PHASES = ('all','first','later')
MODES = ('strict','semantic')


def need(ok, cause):
    if not ok:
        raise ValueError(cause)


def unique(pairs):
    d = {}
    for k, v in pairs:
        need(k not in d, 'duplicate JSON key')
        d[k] = v
    return d


def digest(raw):
    return sha256(raw).hexdigest()


def load_plan(split):
    need(split in ROUTES, 'split')
    for root in (Path(__file__).resolve().parent, Path.cwd(), Path.cwd()/'tools/hcsn/renewal_organ_20261229'):
        src = root/'sgd_tree.json'
        if src.is_file():
            break
    raw = src.read_bytes()
    need(digest(raw) == TREE_SHA, 'tree pin')
    tree = json.loads(raw, object_pairs_hook=unique)
    need(tree['sha'] == COMMIT and not tree['truncated'], 'commit')
    plan = sorted((p,b,s) for p,_,kind,b,s in tree['entries'] if kind=='blob'
                  and re.fullmatch(split+r'/dialogues_[0-9]{3}\.json',p))
    n = {'test':34,'dev':20}[split]
    need([x[0] for x in plan]==[f'{split}/dialogues_{i:03d}.json' for i in range(1,n+1)], 'coverage')
    return plan


def freeze(obj):
    """Make an immutable copy even if an iterator reuses a mutable object."""
    if obj is None:
        return None
    need(type(obj) is dict and obj.keys()=={'service','method','parameters'}, 'call structure')
    service, method, args = obj['service'], obj['method'], obj['parameters']
    need(type(service) is str and type(method) is str and type(args) is dict and
         all(type(k) is str and type(v) is str for k,v in args.items()), 'call types')
    return ((service,method), tuple(sorted(args.items())))


def _rows(split, records, path):
    need(type(records) is list and records, 'records')
    for di, dialog in enumerate(records):
        turns = dialog['turns']
        need(type(turns) is list and turns and len(turns)%2 == 0, 'paired turns')
        for ti in range(0,len(turns),2):
            user, system = turns[ti:ti+2]
            need(user['speaker']=='USER' and system['speaker']=='SYSTEM', 'turn order')
            active = [(f['service'],f['state']['active_intent']) for f in user['frames']
                      if f['state']['active_intent'] != 'NONE']
            target = None
            if len(active) != 1:
                reason = 'multi_active' if active else 'none_active'
            elif active[0] not in ROUTES[split]:
                reason = 'unmapped'
            else:
                reason = 'mapped_without_call'
                after = [f for f in system['frames'] if
                         (f['service'],f.get('service_call',{}).get('method'))==active[0]]
                need(len(after)<=1, 'duplicate matching call')
                if after:
                    call = after[0]['service_call']
                    args = call['parameters']
                    target = freeze(dict(service=active[0][0], method=call['method'], parameters=args))
                    need(args.keys()<=ROUTES[split][active[0]] and all(args.values()), 'reference fields')
                    reason = None
            uid = digest(f'{COMMIT}/{path}/{di}/{ti}'.encode())
            yield uid, ('first' if ti==0 else 'later'), reason, target


def _references(split, root, plan):
    for path, oid, n in plan:
        raw = (root/path).read_bytes()
        need(len(raw)==n and sha1(b'blob %d\0'%n+raw).hexdigest()==oid, 'dialogue pin')
        yield from _rows(split, json.loads(raw,object_pairs_hook=unique), path)


def _compare(gold, pred, semantic):
    g, ga = gold
    p, pa = pred if pred is not None else (None,())
    family = FAMILY[g]
    route = FAMILY.get(p)==family if semantic else p==g
    aliases = RENAMES.get(family,{}) if route and semantic else {}
    # Wrong API gives no slot credit. Alias collisions remain counted as
    # separate predictions and the ambiguous slot earns no credit.
    canon = lambda k: aliases.get(k,k)
    target = {canon(k):v for k,v in ga}
    need(len(target)==len(ga), 'reference alias collision')
    names = Counter(canon(k) for k,_ in pa)
    actual = {canon(k):v for k,v in pa if names[canon(k)]==1} if route else {}
    common = actual.keys() & target.keys()
    match = sum(actual[k]==target[k] for k in common)
    same_keys = route and len(common)==len(ga)==len(pa)
    exact = same_keys and match==len(ga)
    if not semantic:
        need(exact == (gold==pred), 'strict dictionary equality')
    return Counter(calls=1, predicted=int(pred is not None), abstained=int(pred is None),
        route=int(route), wrong_route=int(pred is not None and not route), exact=int(exact),
        keys_exact=int(same_keys), empty_calls=int(not ga), empty_exact=int(exact and not ga),
        nonempty_calls=int(bool(ga)), nonempty_exact=int(exact and bool(ga)),
        reference_fields=len(ga), predicted_fields=len(pa), key_overlap=len(common),
        matched_fields=match, wrong_value_fields=len(common)-match,
        missing_fields=len(ga)-len(common), extra_fields=len(pa)-len(common),
        alias_collision_rows=int(any(n>1 for n in names.values())),
        unknown_api=int(p is not None and p not in SLOTS),
        off_signature_fields=sum(k not in SLOTS.get(p,()) for k,_ in pa))


def _empty():
    zero = Counter({k:0 for k in _compare((next(iter(SLOTS)),()),None,False)})
    return {m:zero.copy() for m in MODES}


def _panel(split):
    return dict(**_empty(),users=0, emitted=0,
        outside={k:dict(users=0,emitted=0,fields=0) for k in NEGATIVE},
        by_api={'.'.join(api):_empty() for api in ROUTES[split]})


def _check(x):
    a, b = x['strict'], x['semantic']
    need(a['calls']==b['calls'] and a['exact']<=b['exact'] and a['route']<=b['route'], 'versions')
    for c in (a,b):
        need(c['exact']==c['nonempty_exact']+c['empty_exact'] and
             c['exact']<=c['keys_exact']<=c['route']<=c['predicted']<=c['calls'] and
             c['calls']==c['nonempty_calls']+c['empty_calls']==c['predicted']+c['abstained'] and
             c['predicted']==c['route']+c['wrong_route'] and
             c['key_overlap']==c['matched_fields']+c['wrong_value_fields'] and
             c['reference_fields']==c['key_overlap']+c['missing_fields'] and
             c['predicted_fields']==c['key_overlap']+c['extra_fields'], 'accounting')


def _evaluate(split, predictions, refs):
    panels = {k:_panel(split) for k in PHASES}
    uid_hash, pred_hash = sha256(), sha256()
    for (uid,phase,reason,gold),pred in zip(refs,predictions,strict=True):
        uid_hash.update(uid.encode())
        pred_hash.update(json.dumps([uid,pred],ensure_ascii=True,separators=(',',':')).encode()+b'\n')
        if gold is not None:
            api = '.'.join(gold[0])
            delta = {m:_compare(gold,pred,m=='semantic') for m in MODES}
        for group in ('all',phase):
            p = panels[group]
            p['users'] += 1
            p['emitted'] += int(pred is not None)
            if gold is None:
                n = p['outside'][reason]
                n['users'] += 1
                n['emitted'] += int(pred is not None)
                n['fields'] += len(pred[1]) if pred is not None else 0
            else:
                for mode in MODES:
                    p[mode].update(delta[mode])
                    p['by_api'][api][mode].update(delta[mode])
    for p in panels.values():
        _check(p)
        for a in p['by_api'].values():
            _check(a)
        for k,inside in [('users','calls'),('emitted','predicted')]:
            need(p[k]==p['strict'][inside]+sum(z[k] for z in p['outside'].values()), 'scope sum')
        for mode in MODES:
            for k,v in p[mode].items():
                need(v==sum(a[mode][k] for a in p['by_api'].values()),'API sum')
    for mode in MODES:
        for k,v in panels['all'][mode].items():
            need(v==panels['first'][mode][k]+panels['later'][mode][k],'phase sum')
    panels['uids_sha256'] = uid_hash.hexdigest()
    panels['predictions_sha256'] = pred_hash.hexdigest()
    return panels


def score(split, corpus_root, predictions, *, expected_uids_sha256=None):
    """Pass predictions for ALL USER turns in source order. No text is returned.
    Optional expected_uids_sha256 is the model-side UID order commitment.
    """
    plan = load_plan(split)
    sealed = tuple(freeze(x) for x in predictions)
    result = _evaluate(split,sealed,_references(split,Path(corpus_root),plan))
    if expected_uids_sha256 is not None:
        need(result['uids_sha256']==expected_uids_sha256,'prediction UID order')
    if split=='test':
        p = result['all']
        need((p['users'],p['strict']['calls'],p['strict']['nonempty_calls'])==(42297,2190,1977),
             'test population')
    result['source'] = dict(version='sgd-argument-1',split=split,commit=COMMIT,tree_sha256=TREE_SHA,
        schema_sha256=SCHEMA_SHA[split],files=len(plan),script_sha256=digest(Path(__file__).read_bytes()))
    return result


def schema_check(specs):
    for split, routes in ROUTES.items():
        raw = (Path(specs)/split/'schema.json').read_bytes()
        need(digest(raw)==SCHEMA_SHA[split], 'schema pin')
        schema = json.loads(raw,object_pairs_hook=unique)
        names = {(s['service_name'],i['name']):frozenset(i['required_slots'])|frozenset(i['optional_slots'])
                 for s in schema for i in s['intents']}
        need({p:names[p] for p in routes}==routes, 'registered method fields')
        need(set(names)&SLOTS.keys()==routes.keys(), 'API coverage')
    return {s:len(r) for s,r in ROUTES.items()}


def self_test():
    """Only invented symbols and schemas. No corpus directory is opened."""
    def call(s,m,**params):
        return dict(service=s,method=m,parameters=params)

    def turns(active, after):
        return [dict(speaker='USER',frames=[
            dict(service=x['service'],state=dict(active_intent=x['method'])) for x in active]),
            dict(speaker='SYSTEM',frames=[dict(service=x['service'],
                service_call=dict(method=x['method'],parameters=x['parameters'])) for x in after])]

    def reject(fn):
        try:
            fn()
        except ValueError:
            return
        raise AssertionError('expected rejection')

    def run(pred):
        return _evaluate('dev',tuple(freeze(x) for x in pred),_rows('dev',records,'synthetic'))

    song = call('Music_1','PlaySong',song_name='A',playback_device='B')
    old_song = call('Music_3','PlayMedia',track='A',device='B')
    movie = call('Movies_2','FindMovies',starring='X',director='Y')
    old_movie = call('Movies_3','FindMovies',cast='X',directed_by='Y')
    media = call('Media_2','FindMovies',actors='F',genre='G')
    old_media = call('Media_3','FindMovies',starring='F',genre='G')
    weather = call('Weather_1','GetWeather',city='C',date='D')
    empty = call('Music_1','LookupSong')
    none = call('Music_1','NONE')
    other = call('Movies_1','GetTimesForMovie')
    records = [dict(turns=turns([song,none],[movie,song])+turns([empty],[empty])+
                    turns([movie],[movie])+turns([media],[media])+turns([song],[empty])),
               dict(turns=turns([weather],[weather])+turns([song,weather],[weather])+
                    turns([none],[])+turns([other],[other])+turns([song],[song]))]
    predictions = [old_song,empty,old_movie,old_media,empty,weather,None,None,None,None]
    result = run(predictions)
    j = result['all']
    need((j['users'],j['emitted'],j['strict']['calls'],j['strict']['exact'],
          j['semantic']['exact'],j['semantic']['abstained'])==(10,6,6,2,5,1), 'synthetic totals')
    need(result['first']['strict']['calls']==2 and result['later']['strict']['calls']==4 and
         all(n['users']==1 for n in j['outside'].values()), 'synthetic scope')
    need((j['semantic']['matched_fields'],j['semantic']['missing_fields'],
          j['semantic']['extra_fields'])==(8,2,0), 'synthetic overlap')
    need('parameters' not in json.dumps(result), 'aggregate only')
    for gold, guess in [(song,old_song),(movie,old_movie),(media,old_media),
                        (empty,call('Music_3','LookupMusic'))]:
        for x,y in [(gold,guess),(guess,gold)]:
            need(_compare(freeze(x),freeze(y),True)['exact'] and
                 not _compare(freeze(x),freeze(y),False)['exact'], 'bidirectional mapping')
    mixed = call('Music_1','PlaySong',track='A',device='B')
    bad = call('Music_1','PlaySong',track='A',song_name='A',playback_device='B')
    need(_compare(freeze(song),freeze(mixed),True)['exact'] and
         _compare(freeze(song),freeze(mixed),True)['off_signature_fields']==2, 'mixed keys')
    c = _compare(freeze(song),freeze(bad),True)
    need((c['alias_collision_rows'],c['exact'],c['matched_fields'],
          c['missing_fields'],c['extra_fields'])==(1,0,1,1,2), 'alias collision')
    c = _compare(freeze(weather),freeze(call('Weather_1','GetWeather',city='c',extra='E')),False)
    need((c['key_overlap'],c['wrong_value_fields'],c['missing_fields'],c['extra_fields'])==(1,1,1,1),
         'field disagreement')
    need(not _compare(freeze(movie),freeze(call('Media_3','FindMovies',starring='X',director='Y')),
                      True)['route'], 'movie services must stay distinct')
    need(not _compare(freeze(song),freeze(call('Music_3','PlayMedia',track='A',device='b')),
                      True)['exact'], 'no normalization')
    need(not _compare(freeze(empty),None,True)['exact'], 'empty arguments require a call')
    reject(lambda:run(predictions[:-1]))
    reject(lambda:run(predictions+[None]))
    reject(lambda:freeze(call('Weather_1','GetWeather',city=42)))
    reject(lambda:freeze(dict(weather,utterance='hidden')))
    reject(lambda:list(_rows('dev',[dict(turns=turns([song],[song,song]))],'synthetic')))
    reject(lambda:json.loads('{"k":"a","k":"b"}',object_pairs_hook=unique))
    return dict(synthetic_users=j['users'],synthetic_calls=j['strict']['calls'],
                strict_exact=j['strict']['exact'],semantic_exact=j['semantic']['exact'],
                dialogue_files_read=0,checks='passed')


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--specs',type=Path,help='optional directory containing test and dev schema files')
    args = cli.parse_args()
    checks = self_test()
    if args.specs is not None:
        checks['schema_interfaces'] = schema_check(args.specs)
        checks['inventory_counts'] = {s:len(load_plan(s)) for s in ROUTES}
    print(json.dumps(checks,sort_keys=True))
