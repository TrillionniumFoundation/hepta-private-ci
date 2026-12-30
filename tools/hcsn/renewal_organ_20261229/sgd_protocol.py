"""Offline schema-only pre-registration for SGD. No sample file reader or model imports.

CLI reads the pinned tree and optionally the four allowed metadata files. The
future in-memory parser functions are never called by the CLI. A separate
coordinator must isolate inputs and predictions before presenting references.
"""
import argparse
from collections import defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import re

ROOT='b0f4f6de5848756fe19a6f1bf04f6ea73a11581d'
COMMIT='e852981ae34990f4358979625854259302feaa78'
REPO='google-research-datasets/dstc8-schema-guided-dialogue'
TREE_SHA='5b6b9d6b9ae38e169d4199dd5006e1c68e629b0daed6ac2fef67ceb884874391'
ALLOW=('LICENSE.txt','README.md','train/schema.json','test/schema.json')
TARGET7={
 'Restaurants_2.ReserveRestaurant':1, 'Weather_1.GetWeather':2,
 'Music_3.PlayMedia':3, 'Media_3.FindMovies':5, 'Movies_3.FindMovies':5,
 'Music_3.LookupMusic':5, 'Movies_1.GetTimesForMovie':6,
}
TARGET64={
 'Alarm_1.GetAlarms':0, 'Alarm_1.AddAlarm':2, 'Music_3.PlayMedia':44,
 'Events_3.FindEvents':52, 'Travel_1.FindAttractions':53,
 'Movies_3.FindMovies':54, 'Media_3.FindMovies':54,
 'Buses_3.FindBus':59, 'Trains_1.FindTrains':59, 'RideSharing_2.GetRide':60,
 'Buses_3.BuyBusTicket':61,'Trains_1.GetTrainTickets':61,'Weather_1.GetWeather':63,
}
# These broader or ambiguous associations do not contribute to primary accuracy.
NEAR7={'Movies_1.FindMovies':[5,6]}
NEAR64={'Music_3.LookupMusic':[39],'Movies_1.FindMovies':[54],
        'Restaurants_2.FindRestaurants':[53],'Flights_4.SearchOnewayFlight':[59],
        'Flights_4.SearchRoundtripFlights':[59]}
DAY={'today':26,'tomorrow':27,'tonight':28,'this weekend':29,'next week':30}


def require(test,reason):
    if not test:
        raise ValueError(reason)


def object_id(kind,raw):
    return sha1(kind.encode('ascii')+b' %d\0'%len(raw)+raw).hexdigest()


def metadata():
    """All tree bodies are reconstructed from path, mode, and object ID only."""
    raw=Path(__file__).with_name('sgd_tree.json').read_bytes()
    require(sha256(raw).hexdigest()==TREE_SHA,'tree inventory identity')
    t=json.loads(raw)
    require(t['sha']==COMMIT and t['repo']==REPO and not t['truncated'] and
            t['tree']==ROOT and t['license']=='CC-BY-SA-4.0','repository pin')
    listing={}
    children=defaultdict(list)
    for path,mode,kind,oid,size in t['entries']:
        require(path not in listing and kind in ('tree','blob'),'tree entry')
        listing[path]=(oid,size)
        parent,_,name=path.rpartition('/')
        require(mode==('040000' if kind=='tree' else '100644'),'file mode')
        key=(name+('/' if kind=='tree' else '')).encode()
        data=mode.lstrip('0').encode()+b' '+name.encode()+b'\0'+bytes.fromhex(oid)
        children[parent].append((key,data))
    for path,entries in children.items():
        buf=b''.join(v for _,v in sorted(entries))
        require(object_id('tree',buf)==(listing[path][0] if path else ROOT),'Git tree mismatch')
    return t,listing


def plan(listing):
    paths=sorted(p for p in listing if re.fullmatch(r'test/dialogues_[0-9]{3}\.json',p))
    require(paths==['test/dialogues_%03d.json'%i for i in range(1,35)],'test coverage')
    return [(p,*listing[p]) for p in paths]


def build(specs):
    t,listing=metadata()
    ids={};schemas={}
    for key in ALLOW:
        raw=(specs/key).read_bytes()
        oid=object_id('blob',raw)
        require((oid,len(raw))==listing[key],'source identity')
        ids[key]=dict(git_blob=oid,size=len(raw),sha256=sha256(raw).hexdigest())
        if key.endswith('/schema.json'):
            d=json.loads(raw)
            idx={item['service_name']:item for item in d}
            require(len(idx)==len(d),'duplicate service')
            schemas[key.split('/')[0]]=idx
    train=schemas['train'];test=schemas['test']
    seen=sorted(set(train)&set(test))
    maps={}
    for service,obj in test.items():
        for intent in obj['intents']:
            k=service+'.'+intent['name']
            req=intent['required_slots'];opt=sorted(intent['optional_slots'])
            require(k not in maps and not set(req)&set(opt),'duplicate mapping')
            maps[k]=dict(primary7=TARGET7.get(k),primary64=TARGET64.get(k),
                near7=NEAR7.get(k,[]),near64=NEAR64.get(k,[]),
                transactional=intent['is_transactional'],required=req,optional=opt,
                seen_service=service in train)
    require((set(TARGET7)|set(TARGET64)|set(NEAR7)|set(NEAR64))<=set(maps),'unknown label')
    require(not set(TARGET7)&set(NEAR7) and not set(TARGET64)&set(NEAR64),'overlap')
    for service,slot in [('Restaurants_2','number_of_seats'),('Weather_1','date')]:
        desc=next(item for item in test[service]['slots'] if item['name']==slot)
        if service.startswith('Restaurants'):
            require(desc['is_categorical'] and desc['possible_values']==list('123456'),'seat domain')
        else:
            require(not desc['is_categorical'],'date domain')
    dirs={split:dict(services=len(schema),intent_pairs=sum(len(s['intents']) for s in schema.values()),
                     slots=sum(len(s['slots']) for s in schema.values()))
          for split,schema in schemas.items()}
    selection=plan(listing)
    return dict(repo=REPO,commit=COMMIT,tree=ROOT,date=t['date'],license=t['license'],archived=t['archived'],
          script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),metadata_sha256=TREE_SHA,
          allowed_objects=ids,tree_entries=len(listing),schemas=dirs,shared_services=seen,
          identical_services=[s for s in seen if train[s]==test[s]],
          test_only_services=sorted(set(test)-set(train)),mappings=maps,
          main7=len(TARGET7),main64=len(TARGET64),test_objects=selection,
          test_bytes=sum(s for p,b,s in selection),num_sample_blobs_read=0,
          variant='sgd-offline-first-user-v1',usage='schema-only review, no dialogue files or turn annotations accessed')


# Proposed downstream API. No path I/O. raw is provided only by a future
# coordinator authorized to open the test split, outside this preflight.
def _verified(raw,entry,listing):
    entry=tuple(entry)
    require(listing==metadata()[1] and entry in plan(listing),'not an admitted test entry')
    path,oid,size=entry
    require(type(raw) is bytes and len(raw)==size and object_id('blob',raw)==oid,'input pin')
    records=json.loads(raw)
    require(type(records) is list and records,'file root')
    for di,record in enumerate(records):
        turns=record['turns']
        require(type(turns) is list,'turns')
        first=True
        for ti,turn in enumerate(turns):
            require(turn['speaker'] in ('SYSTEM','USER'),'role')
            if turn['speaker']!='USER':
                continue
            uid=sha256(f'{COMMIT}/{path}/{di}/{ti}'.encode()).hexdigest()
            yield uid,first,turn
            first=False
        require(not first,'missing user')


def input_stream(raw,entry,listing):
    """UID and first are bookkeeping for the coordinator. Send ONLY text to a model."""
    for uid,first,turn in _verified(raw,entry,listing):
        t=turn['utterance']
        require(type(t) is str,'utterance type')
        yield uid,first,t


def _project(name,targets,near):
    if name in targets:
        return ('mapped',targets[name])
    if name in near:
        return ('near',None)
    return ('outside',None)


def _field(turn,frame,key):
    # Score explicit state values only. Never insert optional defaults.
    state=frame['state']['slot_values']
    if key=='Restaurants_2.ReserveRestaurant':
        values=state.get('number_of_seats',[])
        if not values:
            return ('missing',None)
        if len(values)==1 and values[0] in tuple('123456'):
            return ('party',int(values[0]))
        return ('other_seats',None)
    if key=='Weather_1.GetWeather':
        values=state.get('date',[])
        if not values:
            return ('missing',None)
        norm=lambda s:' '.join(s.lower().split())
        present={norm(x) for x in values}
        ranges=[sp for sp in frame['slots'] if sp['slot']=='date']
        for span in ranges:
            lo,hi=span['start'],span['exclusive_end']
            require(0<=lo<hi<=len(turn['utterance']),'date span')
            present.add(norm(turn['utterance'][lo:hi]))
        active={DAY[v] for v in present if v in DAY}
        return ('weather_relative',next(iter(active))) if len(active)==1 else ('other_date',None)
    return ('not_applicable',None)


def reference_stream(raw,entry,listing,contract):
    """For a later evaluator only, after complete prediction bytes have been sealed."""
    for uid,first,t in _verified(raw,entry,listing):
        active=[]
        for f in t['frames']:
            a=f['state']['active_intent']
            if a!='NONE':
                key=f['service']+'.'+a
                require(key in contract['mappings'],'unknown service or intent')
                active.append((key,f))
        if len(active)!=1:
            yield uid,first,dict(scope='multi' if active else 'none')
            continue
        key,f=active[0]
        info=contract['mappings'][key]
        values=f['state']['slot_values']
        required=info['required']
        complete=bool(required) and all(values.get(x) and values[x]!=['dontcare'] for x in required)
        yield uid,first,dict(scope='single',service_intent=key,
            seven=_project(key,TARGET7,NEAR7),sixty_four=_project(key,TARGET64,NEAR64),
            known_service=info['seen_service'],transactional=info['transactional'],
            required_slots_present=complete if required else None,field=_field(t,f,key))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description='Static SGD metadata checks only')
    cli.add_argument('--metadata',type=Path,help='root with the four pinned metadata files')
    args=cli.parse_args()
    if args.metadata:
        result=build(args.metadata)
    else:
        tree,files=metadata()
        selection=plan(files)
        result=dict(repo=REPO,commit=COMMIT,tree=ROOT,entries=len(files),
                    n_test_blobs=len(selection),bytes=sum(s for _,_,s in selection))
    print(json.dumps(result,sort_keys=True,indent=2))
