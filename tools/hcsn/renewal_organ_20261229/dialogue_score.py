"""Independent, aggregate-only SGD scorer. No predictor imports or external operations."""
from collections import Counter,defaultdict
from decimal import Decimal, localcontext
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import sgd_protocol as protocol

CONTRACT='c429166bb5a7ed6cc1575980fb0128429d1324974b0d32a127afa1feecc45385'
PREP='965c1bd52276f6ae50e06dff08d0b20e00643e862e40afdb91bcc1fefc4f5498'
HEAD='9ec6d5398761aef8acfa30474f16cc850729dd1681203dcad182ed3033e545f3'
GATE='0c3f3561a2feafa4b28f3cf402d5d74a9d9bb5aa1165518b593163015c7f969f'
INDEX={'seven':(0,7,protocol.TARGET7),'sixty_four':(4,64,protocol.TARGET64)}
ARMS=('original','feedback','new')
PHASES=('first','later')
MODES=('all','dedup')
SCOPES=('mapped','near','outside','none','multi')


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def ratio(n,d):
    return n/d if d else None


def digest(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    obj={}
    for key,value in pairs:
        require(key not in obj,'duplicate JSON key')
        obj[key]=value
    return obj


def parse_json(raw):
    return json.loads(raw,object_pairs_hook=unique)


def binomial(gains,losses):
    """P[X >= gains], X ~ Binomial(gains+losses,1/2). Threshold compared as integers."""
    require(type(gains) is int and type(losses) is int and min(gains,losses)>=0,'paired counts')
    n=gains+losses
    denom=1<<n
    k=min(losses,gains-1)
    term,total=1,0
    for i in range(k+1):
        total+=term
        term=term*(n-i)//(i+1)
    num=total if losses<=gains-1 else denom-total
    with localcontext() as ctx:
        ctx.prec=18
        as_text=format(Decimal(num)/Decimal(denom),'.16E')
    numeric=num/denom
    return dict(discordant=n,gains=gains,losses=losses,net=gains-losses,
                p_one_sided=numeric or None,p_scientific=as_text,p_le_0_025=40*num<=denom)


def verify_row(row):
    require(len(row)==9 and all(type(x) is int for x in row) and 0<=row[8]<32,'prediction shape')
    for start,width,targets in INDEX.values():
        old,fb,new,flag=row[start:start+4]
        require(all(0<=v<width for v in (old,fb,new)) and flag in (0,1),'label range')
        require(new in targets.values() if flag else new==old,'inconsistent override')


def predictions(raw,seal,keys):
    require(type(seal) is dict and seal.get('sha256')==digest(raw),'unsealed predictions')
    decoded=parse_json(raw)
    require(type(decoded) is dict and set(decoded)==set(keys),'prediction coverage')
    out={}
    for k in keys:
        item=decoded[k]
        require(type(item) is dict and set(item)=={'uids','rows'},'prediction metadata')
        u,x=item['uids'],item['rows']
        require(type(u) is str and re.fullmatch('[a-f0-9]{64}',u),'UID digest')
        require(type(x) is str and len(x)%18==0 and re.fullmatch('[a-fA-F0-9]+',x),'9-byte rows')
        rows=bytes.fromhex(x)
        for i in range(0,len(rows),9):
            verify_row(rows[i:i+9])
        out[k]=(u,rows)
    return out


def normalize(s):
    return ' '.join(re.findall('[a-z0-9]+',s.lower()))


def align(inputs,pred):
    """Retain only hashes for each text. No decoded text is emitted."""
    uid_hash=sha256()
    entries=[]
    for uid,first,text in inputs:
        require(type(first) is bool and re.fullmatch('[a-f0-9]{64}',uid),'input identity')
        uid_hash.update(uid.encode('ascii'))
        entries.append((uid,first,sha256(normalize(text).encode('ascii')).digest()))
    require(uid_hash.hexdigest()==pred[0] and len(entries)*9==len(pred[1]),'input alignment')
    return entries


def tick(t,row,gold):
    old,feedback,new,strong=row
    t['n']+=1
    for pred,arm in zip((old,feedback,new),ARMS):
        t[arm]+=int(pred==gold)
    t['gains']+=int(new==gold and old!=gold)
    t['losses']+=int(old==gold and new!=gold)
    t['changed']+=int(new!=old)
    t['strong']+=strong
    t['strong_correct']+=int(strong and new==gold)


def summary(t):
    n=t['n']
    return dict(n=n,correct={a:t[a] for a in ARMS},accuracy={a:ratio(t[a],n) for a in ARMS},
        gains=t['gains'],losses=t['losses'],net=t['new']-t['original'],changed=t['changed'],
        strong=t['strong'],strong_correct=t['strong_correct'],strong_coverage=ratio(t['strong'],n),
        strong_accuracy=ratio(t['strong_correct'],t['strong']),strong_abstentions=n-t['strong'])


def macro(groups):
    return {a:ratio(sum(t[a]/t['n'] for t in groups.values()),len(groups)) for a in ARMS}


class Head:
    def __init__(self,key):
        self.key=key
        self.t=Counter()
        self.groups=defaultdict(Counter)
        self.classes=defaultdict(Counter)
        self.cross=defaultdict(Counter)
        self.scopes={scope:Counter() for scope in SCOPES}

    def add(self,row,ref):
        offset=INDEX[self.key][0]
        x=row[offset:offset+4]
        scope,gold=ref[self.key] if ref['scope']=='single' else (ref['scope'],None)
        c=self.scopes[scope]
        c['n']+=1
        c['strong']+=x[3]
        if scope!='mapped':
            return
        key=ref['service_intent']
        require(INDEX[self.key][2][key]==gold,'mapping mismatch')
        for bag in (self.t,self.groups[key],self.classes[gold],
                    self.cross['seen' if ref['known_service'] else 'unseen'],
                    self.cross['transactional' if ref['transactional'] else 'read_only']):
            tick(bag,x,gold)

    def result(self):
        return dict(main=summary(self.t),
              service_intent={k:summary(v) for k,v in self.groups.items()},
              target={str(k):summary(v) for k,v in self.classes.items()},
              macro_service_intent=macro(self.groups),macro_target=macro(self.classes),
              unobserved=sorted(set(INDEX[self.key][2])-set(self.groups)),
              mapped_strata={k:summary(v) for k,v in self.cross.items()},
              scope={k:dict(n=v['n'],strong=v['strong'],strong_rate=ratio(v['strong'],v['n']),
                            forced=v['n']) for k,v in self.scopes.items()})


class Panel:
    def __init__(self):
        self.n=0
        self.heads={k:Head(k) for k in INDEX}
        self.fields={k:Counter() for k in ('restaurant','weather')}
        self.other=Counter()
        self.required=defaultdict(Counter)

    def add(self,row,ref):
        self.n+=1
        for head in self.heads.values():
            head.add(row,ref)
        code=row[8]
        family=('restaurant' if 1<=code<=12 else 'weather' if 26<=code<=30
                else 'rating' if 13<=code<=25 else 'uncertain' if code==31 else 'none')
        if ref['scope']=='single':
            needed=self.required[ref['service_intent']]
            needed['n']+=1
            p=ref['required_slots_present']
            needed['no_required' if p is None else 'present' if p else 'missing']+=1
        key=ref.get('service_intent')
        group={'Restaurants_2.ReserveRestaurant':'restaurant','Weather_1.GetWeather':'weather'}.get(key)
        if not group:
            self.other[family]+=1
            return
        bag=self.fields[group]
        kind,value=ref['field']
        bag['n']+=1
        bag['output_'+family]+=1
        bag['reference_'+kind]+=1
        if kind=='missing':
            bag['extraneous_if_missing']+=int(family==group)
            return
        bag['explicit']+=1
        if kind not in ('party','weather_relative'):
            bag['not_expressible']+=1
            return
        bag['eligible']+=1
        bag['correct']+=int(code==value)
        bag['wrong_value']+=int(family==group and code!=value)
        bag['absent_or_wrong_family']+=int(family!=group)
        for head,(offset,_,_) in INDEX.items():
            scope,target=ref[head]
            if scope!='mapped':
                continue
            for j,arm in enumerate(ARMS):
                bag[head+'_'+arm+'_and_field']+=int(row[offset+j]==target and code==value)
            bag[head+'_strong_and_field']+=int(row[offset+3] and row[offset+2]==target and code==value)

    def result(self):
        fields={}
        for key,c in self.fields.items():
            fields[key]=dict(counts=dict(c),n=c['n'],explicit=c['explicit'],representable=c['eligible'],
                             correct=c['correct'],rate_given_representable=ratio(c['correct'],c['eligible']),
                             represented_hits_per_explicit=ratio(c['correct'],c['explicit']))
        return dict(n=self.n,**{k:head.result() for k,head in self.heads.items()},fields=fields,
                    field_output_elsewhere=dict(self.other),
                    reference_required_presence={k:dict(v) for k,v in self.required.items()})


def gate(all_rows,dedup):
    b=all_rows['main']
    paired=binomial(b['gains'],b['losses'])
    bad=sorted(k for k,v in all_rows['service_intent'].items() if v['net']<0)
    cond=dict(positive=b['net']>0,p_le_0_025=paired['p_le_0_025'],
              no_group_decline=not bad,dedup_positive=dedup['main']['net']>0)
    return dict(passed=all(cond.values()),conditions=cond,paired=paired,declining_groups=bad,
                n=b['n'],correct=b['correct'],dedup_n=dedup['main']['n'],dedup_net=dedup['main']['net'])


def evaluate(records):
    panels={(p,m):Panel() for p in PHASES for m in MODES}
    seen={p:set() for p in PHASES}
    for first,normalized_hash,row,ref in records:
        verify_row(row)
        phase='first' if first else 'later'
        panels[phase,'all'].add(row,ref)
        if normalized_hash not in seen[phase]:
            seen[phase].add(normalized_hash)
            panels[phase,'dedup'].add(row,ref)
    out={p:{m:panels[p,m].result() for m in MODES} for p in PHASES}
    decisions={k:gate(out['first']['all'][k],out['first']['dedup'][k]) for k in INDEX}
    ok=all(v['passed'] for v in decisions.values())
    out['gate']=dict(**decisions,passed=ok,decision='eligible_for_research_review' if ok else 'keep_parent')
    return out


def verified_records(root,plan,listing,contract,preds):
    ready=[]
    # Check every UID digest and every file before accessing any state labels.
    for entry in plan:
        path=entry[0]
        pred=preds[Path(path).stem[-3:]]
        stream=protocol.input_stream((root/path).read_bytes(),entry,listing)
        ready.append((entry,pred[1],align(stream,pred)))
    for entry,rows,indices in ready:
        refs=protocol.reference_stream((root/entry[0]).read_bytes(),entry,listing,contract)
        for j,(item,reference) in enumerate(zip(indices,refs,strict=True)):
            uid,first,norm=item
            require((uid,first)==reference[:2],'reference alignment')
            yield first,norm,rows[j*9:j*9+9],reference[2]


def main(root,seal_dir):
    source=Path(protocol.__file__)
    check_bytes=source.with_name('sgd_protocol.json').read_bytes()
    require(digest(check_bytes)==CONTRACT and digest(source.read_bytes())==PREP,'protocol pin')
    contract=parse_json(check_bytes)
    _,listing=protocol.metadata()
    plan=protocol.plan(listing)
    require([list(row) for row in plan]==contract['test_objects'] and len(plan)==34,'tree plan')
    seal=(seal_dir/'seal.json').read_bytes()
    raw=(seal_dir/'predictions.json').read_bytes()
    preds=predictions(raw,parse_json(seal),[Path(p).stem[-3:] for p,_,_ in plan])
    result=evaluate(verified_records(root,plan,listing,contract,preds))
    result['pins']=dict(source_commit=protocol.COMMIT,tree=protocol.ROOT,objects=len(plan),
        predictions_sha256=digest(raw),seal_sha256=digest(seal),scorer_sha256=digest(Path(__file__).read_bytes()),
        protocol_sha256=CONTRACT,declared_gate=GATE,declared_head=HEAD)
    result['interpretation']=dict(
        phases='First USER per dialogue only for gate. Later turns evaluated context-free.',
        dedup='First normalized text in file and turn order within each phase, before mapping.',
        arms='original=V2/home, feedback=V3/adapted, new=event override. Strong uses new when flag=1.',
        fields='Reference-state and relative-word matches only. No absolute date or required object recovery.',
        test='One-sided exact sign test on discordant first-turn correctness. Both widths must pass.',
        authority='Offline research only. File equality does not authenticate inference or grant execution.')
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('corpus',type=Path)
    cli.add_argument('sealdir',type=Path)
    a=cli.parse_args()
    print(json.dumps(main(a.corpus,a.sealdir),sort_keys=True,indent=2,allow_nan=False))
