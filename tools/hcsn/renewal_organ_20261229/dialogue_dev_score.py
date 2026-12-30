"""Pre-registered, aggregate-only SGD dev scorer. Standard library, no model imports."""
from collections import Counter,defaultdict
from decimal import Decimal,localcontext
from hashlib import sha1,sha256
from pathlib import Path
import argparse,json,re

ROOT='b0f4f6de5848756fe19a6f1bf04f6ea73a11581d'
COMMIT='e852981ae34990f4358979625854259302feaa78'
REPO='google-research-datasets/dstc8-schema-guided-dialogue'
TREE_SHA='5b6b9d6b9ae38e169d4199dd5006e1c68e629b0daed6ac2fef67ceb884874391'
SCHEMA_SHA='8fee8b1211500a4a1fb071765150e3267d20148bcad72a22c04bb1fdcd649366'
MAP_SHA='b3b22e5daf598702e3fdc24526224aed2b2b804befdd9bfa2c34fafd576c56cd'
HEAD='9ec6d5398761aef8acfa30474f16cc850729dd1681203dcad182ed3033e545f3'
PROTOCOL='965c1bd52276f6ae50e06dff08d0b20e00643e862e40afdb91bcc1fefc4f5498'
PRIOR_SCORER='49f68473c5ab74280cf83c9e8ce3a03949e922019ed5cecc0ada13a529e452db'
TARGET7={'Restaurants_2.ReserveRestaurant':1,'Weather_1.GetWeather':2,
         'Music_1.PlaySong':3,'Music_1.LookupSong':5,'Media_2.FindMovies':5,'Movies_2.FindMovies':5}
TARGET64={'Alarm_1.GetAlarms':0,'Alarm_1.AddAlarm':2,'Music_1.PlaySong':44,
          'Events_1.FindEvents':52,'Travel_1.FindAttractions':53,'Media_2.FindMovies':54,
          'Movies_2.FindMovies':54,'Buses_1.FindBus':59,'RideSharing_1.GetRide':60,
          'Buses_1.BuyBusTicket':61,'Weather_1.GetWeather':63}
NEAR7={}
NEAR64={'Music_1.LookupSong':[39],'Restaurants_2.FindRestaurants':[53],
        'Flights_3.SearchOnewayFlight':[59],'Flights_3.SearchRoundtripFlights':[59]}
DAY={'today':26,'tomorrow':27,'tonight':28,'this weekend':29,'next week':30}
VETO=((0,2),(59,61),(52,53))
INDEX={'seven':(0,7,TARGET7),'sixty_four':(4,64,TARGET64)}
# Seven-class label 6 remains a valid prediction even without a matching dev intent.
DEST={'seven':{1,2,3,5,6},'sixty_four':{0,2,44,52,53,54,59,60,61,63}}
ARMS=('original','feedback','unprotected','protected')
PAIRS=((0,1),(0,2),(0,3),(1,3),(2,3))
PHASES=('first','later')
MODES=('all','dedup','fresh','fresh_dedup')
SCOPES=('mapped','near','outside','none','multi')
FIELDS={'Restaurants_2.ReserveRestaurant':'restaurant','Weather_1.GetWeather':'weather'}
# Names explicitly appearing in the prior protocol, not training-set membership.
NAMED={'Alarm_1','Travel_1','Weather_1','Restaurants_2'}


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    result={}
    for k,v in pairs:
        require(k not in result,'duplicate JSON key')
        result[k]=v
    return result


def parse_json(raw):
    return json.loads(raw,object_pairs_hook=unique)


def object_id(kind,raw):
    return sha1(kind.encode('ascii')+b' %d\0'%len(raw)+raw).hexdigest()


def adjacent(name):
    for root in (Path(__file__).resolve().parent,Path.cwd(),Path.cwd()/'tools/hcsn/renewal_organ_20261229'):
        if (root/name).is_file():
            return root/name
    raise FileNotFoundError(name)


def metadata():
    raw=adjacent('sgd_tree.json').read_bytes()
    require(digest(raw)==TREE_SHA,'SGD inventory')
    tree=parse_json(raw)
    require(tree['repo']==REPO and tree['sha']==COMMIT and tree['tree']==ROOT and
            not tree['truncated'] and tree['license']=='CC-BY-SA-4.0','tree revision')
    listing={};children=defaultdict(list)
    for path,mode,kind,oid,size in tree['entries']:
        require(path not in listing and kind in ('tree','blob') and
                mode==('040000' if kind=='tree' else '100644'),'tree entry')
        listing[path]=(oid,size)
        parent,_,name=path.rpartition('/')
        sortkey=(name+('/' if kind=='tree' else '')).encode()
        value=mode.lstrip('0').encode()+b' '+name.encode()+b'\0'+bytes.fromhex(oid)
        children[parent].append((sortkey,value))
    for path,parts in children.items():
        require(object_id('tree',b''.join(b for _,b in sorted(parts)))==
                (listing[path][0] if path else ROOT),'tree object')
    return tree,listing


def plan(listing,split='dev'):
    require(split in ('dev','test'),'split')
    paths=sorted(p for p in listing if re.fullmatch(split+r'/dialogues_[0-9]{3}\.json',p))
    n=20 if split=='dev' else 34
    require(paths==[split+'/dialogues_%03d.json'%i for i in range(1,n+1)],'coverage')
    return [(p,*listing[p]) for p in paths]


def build(specs):
    # Schema-only operation. Does not read or inspect any dialogue files.
    tree,listing=metadata()
    raw=(Path(specs)/'dev/schema.json').read_bytes()
    require(digest(raw)==SCHEMA_SHA and (object_id('blob',raw),len(raw))==listing['dev/schema.json'],'schema')
    services=parse_json(raw)
    maps={}; names=set()
    for service in services:
        name=service['service_name']
        require(name not in names,'service duplicate')
        names.add(name)
        slots={s['name']:s for s in service['slots']}
        if name=='Restaurants_2':
            require(slots['number_of_seats']['possible_values']==list('123456') and
                    slots['number_of_seats']['is_categorical'],'party domain')
        if name=='Weather_1':
            require(not slots['date']['is_categorical'],'date domain')
        for intent in service['intents']:
            key=name+'.'+intent['name']
            required=intent['required_slots'];optional=sorted(intent['optional_slots'])
            require(key not in maps and not set(required)&set(optional) and
                    (set(required)|set(optional))<=set(slots),'intent schema')
            maps[key]=dict(primary7=TARGET7.get(key),primary64=TARGET64.get(key),
                near7=NEAR7.get(key,[]),near64=NEAR64.get(key,[]),
                required=required,optional=optional,transactional=intent['is_transactional'],
                named_in_prior_protocol=name in NAMED,field=FIELDS.get(key))
    require((set(TARGET7)|set(TARGET64)|set(NEAR7)|set(NEAR64))<=set(maps) and
            not set(TARGET7)&set(NEAR7) and not set(TARGET64)&set(NEAR64),'mapping')
    return dict(variant='sgd-dev-first-fresh-v1',commit=COMMIT,tree=ROOT,repo=REPO,
        license=tree['license'],tree_sha256=TREE_SHA,dev_schema_sha256=SCHEMA_SHA,
        services=len(names),intent_pairs=len(maps),mappings=maps,
        main7=len(TARGET7),main64=len(TARGET64),dev_objects=plan(listing),
        previous_objects=plan(listing,'test'),veto=VETO,day=DAY,num_dialogue_files_read=0)


def contract():
    raw=adjacent('dialogue_dev_mapping.json').read_bytes()
    require(digest(raw)==MAP_SHA,'mapping pin')
    return parse_json(raw)


def _verified(raw,entry,listing,split):
    require(listing==metadata()[1] and tuple(entry) in plan(listing,split),'entry')
    path,oid,size=entry
    require(type(raw)==bytes and len(raw)==size and object_id('blob',raw)==oid,'corpus identity')
    yield from _users(parse_json(raw),path)


def _users(records,path):
    require(type(records)==list and records,'dialogues')
    for di,record in enumerate(records):
        first=True
        require(type(record['turns'])==list,'turns')
        for ti,turn in enumerate(record['turns']):
            require(turn['speaker'] in ('USER','SYSTEM'),'speaker')
            if turn['speaker']=='USER':
                uid=digest(f'{COMMIT}/{path}/{di}/{ti}'.encode())
                yield uid,first,turn
                first=False
        require(not first,'missing user')


def input_stream(raw,entry,listing):
    for uid,first,turn in _verified(raw,entry,listing,'dev'):
        text=turn['utterance']
        require(type(text)==str,'text type')
        yield uid,first,text


def _project(key,targets,near):
    if key in targets:
        return 'mapped',targets[key]
    return ('near',None) if key in near else ('outside',None)


def _field(turn,frame,key):
    vals=frame['state']['slot_values']
    if key=='Restaurants_2.ReserveRestaurant':
        v=vals.get('number_of_seats',[])
        if not v:
            return 'missing',None
        return ('party',int(v[0])) if len(v)==1 and v[0] in tuple('123456') else ('other_seats',None)
    if key=='Weather_1.GetWeather':
        v=vals.get('date',[])
        if not v:
            return 'missing',None
        seen={' '.join(s.lower().split()) for s in v}
        text=turn['utterance']
        for sp in frame['slots']:
            if sp['slot']=='date':
                a,b=sp['start'],sp['exclusive_end']
                require(type(a)==type(b)==int and 0<=a<b<=len(text),'date span')
                seen.add(' '.join(text[a:b].lower().split()))
        codes={DAY[s] for s in seen if s in DAY}
        return ('weather_relative',next(iter(codes))) if len(codes)==1 else ('other_date',None)
    return 'not_applicable',None


def reference(turn,contract):
    active=[]
    for frame in turn['frames']:
        name=frame['state']['active_intent']
        if name!='NONE':
            key=frame['service']+'.'+name
            require(key in contract['mappings'],'unknown intent')
            active.append((key,frame))
    if len(active)!=1:
        return dict(scope='multi' if active else 'none')
    key,frame=active[0]
    meta=contract['mappings'][key]
    values=frame['state']['slot_values']
    req=meta['required']
    complete=all(values.get(s) and values[s]!=['dontcare'] for s in req) if req else None
    return dict(scope='single',service_intent=key,service=frame['service'],
        seven=_project(key,TARGET7,NEAR7),sixty_four=_project(key,TARGET64,NEAR64),
        named=meta['named_in_prior_protocol'],transactional=meta['transactional'],
        required_slots_present=complete,field=_field(turn,frame,key))


def reference_stream(raw,entry,listing,contract):
    for uid,first,turn in _verified(raw,entry,listing,'dev'):
        yield uid,first,reference(turn,contract)


def normalize(text):
    return ' '.join(re.findall('[a-z0-9]+',text.lower()))


def text_key(text):
    require(type(text)==str,'utterance')
    return sha256(normalize(text).encode('ascii')).digest()


def verify_row(row):
    require(len(row)==10 and all(type(v)==int for v in row) and
            0<=row[8]<32 and 0<=row[9]<64,'ten-byte record')
    for head,(off,width,_) in INDEX.items():
        old,fb,new,strong=row[off:off+4]
        require(all(0<=x<width for x in (old,fb,new)) and strong in (0,1),'range')
        require(new in DEST[head] if strong else new==old,'nomination')
    expected=row[4] if (row[4],row[6]) in VETO else row[6]
    require(row[9]==expected,'protected label mismatch')


def predictions(raw,seal,keys):
    require(type(seal)==dict and seal.get('sha256')==digest(raw),'seal')
    decoded=parse_json(raw)
    require(type(decoded)==dict and set(decoded)==set(keys),'file set')
    out={}
    for k in keys:
        item=decoded[k]
        require(type(item)==dict and set(item)=={'uids','rows'},'file metadata')
        u,x=item['uids'],item['rows']
        require(type(u)==str and re.fullmatch('[0-9a-f]{64}',u),'UID hash')
        require(type(x)==str and len(x)%20==0 and re.fullmatch('[a-fA-F0-9]+',x),'10-byte rows')
        rows=bytes.fromhex(x)
        for j in range(0,len(rows),10):
            verify_row(rows[j:j+10])
        out[k]=u,rows
    return out


def align(inputs,pred):
    h=sha256()
    entries=[]
    for uid,first,text in inputs:
        require(type(first)==bool and re.fullmatch('[0-9a-f]{64}',uid),'uid')
        h.update(uid.encode('ascii'))
        entries.append((uid,first,text_key(text)))
    require(h.hexdigest()==pred[0] and len(entries)*10==len(pred[1]),'file UID or count')
    return entries


def ratio(n,d):
    return n/d if d else None


def binomial(gains,losses):
    require(type(gains)==type(losses)==int and min(gains,losses)>=0,'paired counts')
    n=gains+losses
    den=1<<n
    term=1
    total=0
    for k in range(min(gains-1,losses)+1):
        total+=term
        term=term*(n-k)//(k+1)
    num=total if losses<gains else den-total
    with localcontext() as ctx:
        ctx.prec=18
        p=format(Decimal(num)/Decimal(den),'.16E')
    return dict(gains=gains,losses=losses,net=gains-losses,discordant=n,
                p_scientific=p,p_one_sided=num/den or None,p_le_0_025=40*num<=den)


def calls(row,head):
    offset=INDEX[head][0]
    old,fb,new,strong=row[offset:offset+4]
    return (old,fb,new,new if head=='seven' else row[9]),strong


def tick(counter,arms,gold,strong):
    counter['n']+=1
    for j,name in enumerate(ARMS):
        counter[name]+=int(arms[j]==gold)
    for a,b in PAIRS:
        x,y=arms[a],arms[b]
        if x!=y:
            counter[a,b,'changed']+=1
            counter[a,b,'gains']+=int(y==gold)
            counter[a,b,'losses']+=int(x==gold)
    counter['strong']+=strong
    for j in (2,3):
        counter['strong',j]+=int(strong and arms[j]==gold)
    retained=strong and arms[2]==arms[3]
    counter['retained']+=int(retained)
    counter['retained_hit']+=int(retained and arms[3]==gold)


def diff(c,a,b):
    gain=c[a,b,'gains']
    loss=c[a,b,'losses']
    change=c[a,b,'changed']
    require(c[ARMS[b]]-c[ARMS[a]]==gain-loss and change>=gain+loss,'paired totals')
    return dict(gains=gain,losses=loss,net=gain-loss,changed=change,both_wrong_changed=change-gain-loss)


def summary(c,full=False):
    n=c['n']
    result=dict(n=n,correct={a:c[a] for a in ARMS},accuracy={a:ratio(c[a],n) for a in ARMS},
                strong=c['strong'],strong_coverage=ratio(c['strong'],n),
                strong_correct=c['strong',2],strong_accuracy=ratio(c['strong',2],c['strong']),
                offered_after_protection_correct=c['strong',3],
                accepted_strong=c['retained'],accepted_strong_correct=c['retained_hit'],
                accepted_strong_accuracy=ratio(c['retained_hit'],c['retained']),
                accepted_strong_coverage=ratio(c['retained'],n),
                **diff(c,0,3))
    if full:
        result['changes']={ARMS[a]+'_to_'+ARMS[b]:diff(c,a,b) for a,b in PAIRS}
    else:
        result['unprotected_net']=c['unprotected']-c['original']
        result['veto_net']=c['protected']-c['unprotected']
    return result


def macro(groups):
    return {a:ratio(sum(c[a]/c['n'] for c in groups.values()),len(groups)) for a in ARMS}


def veto_counts(c):
    require(c['retained_correct']+c['forgone_correction']+c['both_wrong']==c['mapped'],'veto totals')
    return dict(total=c['total'],mapped=c['mapped'],unscorable=c['total']-c['mapped'],
        retained_correct=c['retained_correct'],forgone_correction=c['forgone_correction'],
        both_wrong=c['both_wrong'],net=c['retained_correct']-c['forgone_correction'])


class Head:
    def __init__(self,key):
        self.key=key
        self.t=Counter()
        self.service=defaultdict(Counter)
        self.groups=defaultdict(Counter)
        self.classes=defaultdict(Counter)
        self.cross=defaultdict(Counter)
        self.scopes={s:Counter() for s in SCOPES}
        self.veto={p:Counter() for p in VETO} if key=='sixty_four' else {}

    def add(self,row,ref):
        arms,strong=calls(row,self.key)
        old,_,new,protected=arms
        scope,gold=ref[self.key] if ref['scope']=='single' else (ref['scope'],None)
        bag=self.scopes[scope]
        bag['n']+=1
        bag['strong']+=strong
        bag['accepted']+=int(strong and new==protected)
        bag['changed']+=int(protected!=old)
        if new!=protected:
            require((old,new) in self.veto and strong==1 and protected==old,'veto interpretation')
            v=self.veto[old,new]
            v['total']+=1
            if scope=='mapped':
                v['mapped']+=1
                v['retained_correct' if gold==old else 'forgone_correction' if gold==new else 'both_wrong']+=1
        if scope!='mapped':
            return
        key=ref['service_intent']
        require(INDEX[self.key][2][key]==gold,'mapping mismatch')
        for t in (self.t,self.groups[key],self.service[ref['service']],self.classes[gold],
                  self.cross['named_in_prior_protocol' if ref['named'] else 'different_service_name'],
                  self.cross['transactional' if ref['transactional'] else 'read_only']):
            tick(t,arms,gold,strong)

    def result(self):
        veto={f'{a}->{b}':veto_counts(c) for (a,b),c in self.veto.items()}
        require(sum(v['net'] for v in veto.values())==self.t['protected']-self.t['unprotected'],'veto net')
        require(sum(v['mapped'] for v in veto.values())==self.t[2,3,'changed'],'veto denominator')
        return dict(main=summary(self.t,True),
            service_intent={k:summary(v) for k,v in self.groups.items()},
            service={k:summary(v) for k,v in self.service.items()},
            target={str(k):summary(v) for k,v in self.classes.items()},
            macro_service_intent=macro(self.groups),macro_target=macro(self.classes),
            unobserved=sorted(set(INDEX[self.key][2])-set(self.groups)),
            mapped_strata={k:summary(v) for k,v in self.cross.items()},veto=veto,
            scope={k:dict(n=v['n'],forced=v['n'],strong=v['strong'],
                  strong_rate=ratio(v['strong'],v['n']),accepted_strong=v['accepted'],
                  accepted_rate=ratio(v['accepted'],v['n']),changed=v['changed'])
                  for k,v in self.scopes.items()})


class Panel:
    def __init__(self):
        self.n=0
        self.heads={k:Head(k) for k in INDEX}
        self.fields={k:Counter() for k in ('restaurant','weather')}
        self.required=defaultdict(Counter)
        self.other=Counter()

    def add(self,row,ref):
        self.n+=1
        for head in self.heads.values():
            head.add(row,ref)
        code=row[8]
        family=('restaurant' if 1<=code<=12 else 'rating' if 13<=code<=25 else
                'weather' if 26<=code<=30 else 'uncertain' if code==31 else 'none')
        if ref['scope']=='single':
            r=self.required[ref['service_intent']]
            r['n']+=1
            complete=ref['required_slots_present']
            r['no_required' if complete is None else 'present' if complete else 'missing']+=1
        group=FIELDS.get(ref.get('service_intent'))
        if group is None:
            self.other[family]+=1
            return
        c=self.fields[group]
        kind,value=ref['field']
        c['n']+=1
        c['output_'+family]+=1
        c['reference_'+kind]+=1
        if kind=='missing':
            c['extraneous_if_missing']+=int(group==family)
            return
        c['explicit']+=1
        if kind not in ('party','weather_relative'):
            c['not_expressible']+=1
            return
        c['eligible']+=1
        c['correct']+=int(code==value)
        c['wrong_value']+=int(family==group and code!=value)
        c['absent_or_wrong_family']+=int(family!=group)
        for head in INDEX:
            scope,gold=ref[head]
            if scope!='mapped':
                continue
            arms,strong=calls(row,head)
            c[head+'_eligible']+=1
            for name,label in zip(ARMS,arms):
                c[head+'_'+name+'_and_field']+=int(label==gold and code==value)
            c[head+'_strong_and_field']+=int(strong and arms[2]==gold and code==value)
            c[head+'_accepted_strong_and_field']+=int(strong and arms[2]==arms[3]==gold and code==value)

    def result(self):
        fields={}
        for key,c in self.fields.items():
            require(c['correct']+c['wrong_value']+c['absent_or_wrong_family']==c['eligible'],'field totals')
            joint={}
            for h in INDEX:
                n=c[h+'_eligible']
                joint[h]=dict(n=n,correct={a:c[h+'_'+a+'_and_field'] for a in ARMS},
                              rates={a:ratio(c[h+'_'+a+'_and_field'],n) for a in ARMS})
            fields[key]=dict(counts=dict(c),n=c['n'],explicit=c['explicit'],representable=c['eligible'],
                correct=c['correct'],rate_given_representable=ratio(c['correct'],c['eligible']),
                represented_hits_per_explicit=ratio(c['correct'],c['explicit']),joint=joint)
        return dict(n=self.n,**{k:h.result() for k,h in self.heads.items()},fields=fields,
                    field_output_elsewhere=dict(self.other),
                    reference_required_presence={k:dict(c) for k,c in self.required.items()})


def gate(full,dedup,arm='protected'):
    base=full['main']
    change=base['changes']['original_to_'+arm]
    paired=binomial(change['gains'],change['losses'])
    def decline(group):
        return sorted(k for k,s in full[group].items() if s['correct'][arm]<s['correct']['original'])
    bad=decline('service_intent')
    services=decline('service')
    delta=dedup['main']['correct'][arm]-dedup['main']['correct']['original']
    cond=dict(positive=change['net']>0,p_le_0_025=paired['p_le_0_025'],
              no_group_decline=not bad,no_service_decline=not services,dedup_positive=delta>0)
    return dict(passed=all(cond.values()),arm=arm,conditions=cond,paired=paired,
                declining_groups=bad,declining_services=services,
                n=base['n'],correct=base['correct'],dedup_n=dedup['main']['n'],dedup_net=delta)


def evaluate(records,previous):
    panels={(p,m):Panel() for p in PHASES for m in MODES}
    seen={p:set() for p in PHASES}
    removed={p:Counter() for p in PHASES}
    for first,key,row,ref in records:
        verify_row(row)
        phase='first' if first else 'later'
        new=key not in seen[phase]
        seen[phase].add(key)
        panels[phase,'all'].add(row,ref)
        if new:
            panels[phase,'dedup'].add(row,ref)
        if key in previous:
            removed[phase]['rows']+=1
            removed[phase]['unique']+=int(new)
            continue
        panels[phase,'fresh'].add(row,ref)
        if new:
            panels[phase,'fresh_dedup'].add(row,ref)
    out={p:{m:panels[p,m].result() for m in MODES} for p in PHASES}
    def choose(mode,dedup,arm):
        result={k:gate(out['first'][mode][k],out['first'][dedup][k],arm) for k in INDEX}
        ok=all(v['passed'] for v in result.values())
        return dict(**result,passed=ok,decision='eligible_for_research_review' if ok else 'keep_parent')
    out['gate']=choose('fresh','fresh_dedup','protected')
    out['diagnostic_gates']=dict(unprotected_fresh=choose('fresh','fresh_dedup','unprotected'),
                                 protected_all=choose('all','dedup','protected'))
    out['test_overlap']={p:dict(rows=c['rows'],unique=c['unique']) for p,c in removed.items()}
    return out


def align_files(root,entries,listing,preds):
    ready=[]
    for entry in entries:
        path=entry[0]
        pred=preds[Path(path).stem[-3:]]
        items=align(input_stream((root/path).read_bytes(),entry,listing),pred)
        ready.append((entry,pred[1],items))
    return ready


def references(root,ready,listing,mapping):
    for entry,packed,items in ready:
        refs=reference_stream((root/entry[0]).read_bytes(),entry,listing,mapping)
        for j,(item,ref) in enumerate(zip(items,refs,strict=True)):
            uid,first,norm=item
            require((uid,first)==ref[:2],'reference alignment')
            yield first,norm,packed[j*10:j*10+10],ref[2]


def verified_records(root,plan,listing,contract,preds):
    ready=align_files(root,plan,listing,preds)
    yield from references(root,ready,listing,contract)


def prior_keys(test_root,listing):
    # Never access test frames, service names or annotation state.
    keys=set()
    n=0
    for entry in plan(listing,'test'):
        raw=(test_root/entry[0]).read_bytes()
        for _,_,turn in _verified(raw,entry,listing,'test'):
            n+=1
            keys.add(text_key(turn['utterance']))
    return n,keys


def main(root,seal_dir,test_root):
    _,listing=metadata()
    mapping=contract()
    entries=plan(listing)
    require([list(t) for t in entries]==mapping['dev_objects'] and
            [list(t) for t in plan(listing,'test')]==mapping['previous_objects'] and
            [list(t) for t in VETO]==mapping['veto'],'contract plan')
    seal=(seal_dir/'seal.json').read_bytes()
    raw=(seal_dir/'predictions.json').read_bytes()
    preds=predictions(raw,parse_json(seal),[Path(p).stem[-3:] for p,_,_ in entries])
    # Only after all twenty file pins, row counts and UID sequences pass
    # may the previous-text set or any dev frame be used for scoring.
    ready=align_files(root,entries,listing,preds)
    n,previous=prior_keys(test_root,listing)
    result=evaluate(references(root,ready,listing,mapping),previous)
    result['pins']=dict(source_commit=COMMIT,tree=ROOT,objects=len(entries),previous_objects=34,
        previous_user_rows=n,previous_unique=len(previous),tree_sha256=TREE_SHA,
        dev_schema_sha256=SCHEMA_SHA,contract_sha256=MAP_SHA,predictions_sha256=digest(raw),
        seal_sha256=digest(seal),scorer_sha256=digest(Path(__file__).read_bytes()),
        declared_original_head=HEAD,previous_protocol=PROTOCOL,previous_scorer=PRIOR_SCORER)
    result['interpretation']=dict(
        main='First USER, fresh versus every test USER, paired protected versus original at both widths.',
        dedup='Within each phase in file order before reference filtering. ASCII alphanumeric tokens lowercased.',
        arms='original V2/home, feedback V3/adapted, unprotected lexical override, protected pair veto.',
        fields='Same byte 9 in every arm. Joint correctness changes only through the label.',
        strong='Offered uses the original strong flag. Accepted strong removes vetoed offers.',
        strata='Named means named in the prior protocol mapping, not training membership.',
        groups='No negative aggregate net in any observed service or service-intent group.',
        inference='One-sided exact paired sign test, nominal threshold 0.025 per head. Later turns diagnostic.',
        authority='Digest checks prove file equality only. No inference attestation or authorization.')
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('corpus',type=Path)
    cli.add_argument('sealdir',type=Path)
    cli.add_argument('test_corpus',type=Path)
    args=cli.parse_args()
    print(json.dumps(main(args.corpus,args.sealdir,args.test_corpus),sort_keys=True,indent=2,allow_nan=False))
