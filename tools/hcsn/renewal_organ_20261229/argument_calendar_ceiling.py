"""Retrospective support of schema-scoped value transforms. No model inference.
Python 3.10+, run next to argument_score, argument_field and argument_observable.
"""
import argparse
from collections import Counter
from datetime import date,timedelta
from functools import lru_cache
from hashlib import sha1,sha256
import json
from pathlib import Path
import re,sys
# Allow a standalone test from the project directory before installation.
for base in (Path(__file__).resolve().parent,Path.cwd(),Path.cwd()/'tools/hcsn/renewal_organ_20261229'):
    if (base/'argument_field.py').is_file():
        sys.path.insert(0,str(base))
        break
import argument_score as score
import argument_field as field
import argument_observable as obs

PINS={'argument_score':'74539cf4cc6c77e3ba0760a1a6fb39ebb752fa6efaa792bf2f8c59084d754c8b',
      'argument_observable':'809d5ebb50363d6cc1d5874c69bcf2ea1e1ade27cc3ca1087fc49b5bc52d04d8',
      'argument_field':'a3a100ed5d83c912d70526ccef439033834066a68069abfb857acddd8f54a4d0'}
need=score.need
BASE=date(2019,3,1)
ANCHORS=tuple(BASE+timedelta(days=n) for n in (-1,0,1))
SEATS=('one','two','three','four','five','six')
MONTH=re.compile('|'.join(field.MONTHS))
DAY=re.compile(r'(?=([0-9]{4}-[0-9]{2}-[0-9]{2}|today|tonight|tomorrow|'
               r'(?:the\s+)?day\s+after\s+tomorrow|(?:(?:this|next|coming)\s+)?(?:'+
               '|'.join(field.DAYS)+r')))')
CLOCK=(re.compile(r'(?=([0-9]{1,2}:[0-9]{2}))'),
       re.compile(r'(?=([0-9]{1,2}(?::[0-9]{2})?\s*(?:am|pm)))'))
NUMBERS=re.compile('(?=('+'|'.join(SEATS)+'))')
STEPS=('literal','day','clock','seats','schema_case','initial','common_case','ideal_casefold')
EXTRA=('word_calendar_common','schema_defaults_common','literal_or_casefold')
ALL=STEPS+EXTRA


def fold(text):
    s=text.casefold()
    if len(s)==len(text):
        return s,None
    offsets={0:0}
    pos=0
    for i,c in enumerate(text):
        pos+=len(c.casefold())
        offsets[pos]=i+1
    need(pos==len(s),'fold boundaries')
    return s,offsets


def spans(text,folded,offsets,kind):
    """Lexical prefilters for exact day, clock or one-six support."""
    def correctly_split(i,j):
        if offsets is None:
            return i,j
        if i in offsets and j in offsets:
            return offsets[i],offsets[j]
    patterns={'day':(DAY,),'clock':CLOCK,'seats':(NUMBERS,)}[kind]
    for pattern in patterns:
        for m in pattern.finditer(folded):
            ix=correctly_split(*m.span(1))
            if ix is not None:
                yield ix
    # day() also tolerates commas, ordinals and 'the'/'of' around a spelled
    # month and decimal day. Enumerate ALL month-containing spans with digits.
    if kind=='day' and MONTH.search(folded.replace(',','')) and any(c.isdecimal() for c in folded):
        for i in range(len(text)):
            if text[i].isspace():
                continue
            for j in range(i+4,len(text)+1):
                if text[j-1].isspace():
                    continue
                raw=text[i:j]
                if MONTH.search(raw.casefold().replace(',','')) and any(c.isdecimal() for c in raw):
                    yield i,j


def word(text,i,j):
    return (i==0 or not text[i-1].isalnum()) and (j==len(text) or not text[j].isalnum())


def transform(kind,raw):
    if kind=='day':
        d=field.day(raw,BASE)
        if not d:
            return ()
        return tuple((a.isoformat(),field.day(raw,a)) for a in ANCHORS)
    if kind=='clock':
        return (('time',field.clock(raw)),)
    return (('number_of_seats',str(SEATS.index(raw.casefold())+1)),)


@lru_cache(maxsize=4096)
def candidates(text):
    """Only visible utterance enters candidate generation. No labels or frames."""
    f,ix=fold(text)
    out={}
    for kind in ('day','clock','seats'):
        for i,j in spans(text,f,ix,kind):
            raw=text[i:j]
            for key,x in transform(kind,raw):
                if x is not None:
                    out.setdefault(key,set()).add(x)
                    if word(text,i,j):
                        out.setdefault('word_'+key,set()).add(x)
    return f,ix,out


def visible(texts):
    folded=[]
    options={}
    for t in texts:
        f,ix,c=candidates(t)
        folded.append((t,f,ix))
        for k,vals in c.items():
            options.setdefault(k,set()).update(vals)
    return folded,options


def casing(folded,v):
    """Inverse membership in the listed casefold-preserving span transforms."""
    wanted=v.casefold()
    initial=common=ideal=False
    for t,f,ix in folded:
        start=f.find(wanted)
        while start>=0:
            end=start+len(wanted)
            ideal=True
            if ix is None or (start in ix and end in ix):
                x=t[start:end] if ix is None else t[ix[start]:ix[end]]
                initial|=v in (x[:1].upper()+x[1:],x[:1].lower()+x[1:])
                common|=v in (x.lower(),x.upper(),x.capitalize(),x.title())
            start=f.find(wanted,start+1)
    return initial,common,ideal


def signatures(split,specs):
    data=json.loads((Path(specs)/split/'schema.json').read_bytes(),object_pairs_hook=score.unique)
    result={}
    for service in data:
        slots={s['name']:s for s in service['slots']}
        for intent in service['intents']:
            route=(service['service_name'],intent['name'])
            if route not in score.ROUTES[split]:
                continue
            args={}
            for k in score.ROUTES[split][route]:
                default=intent['optional_slots'].get(k)
                if default=='dontcare':
                    default=None
                s=slots[k]
                possible=set(s['possible_values']) if s['is_categorical'] else set()
                if k=='number_of_seats':
                    need(possible==set('123456'),'seat alphabet')
                if k=='date':
                    need(default==BASE.isoformat(),'schema date')
                args[k]=(possible,default)
            result[route]=args
    need(result.keys()==score.ROUTES[split].keys(),'interfaces')
    return result


def evaluate(texts,folded,options,key,v,spec,anchor):
    enum,default=spec
    literal=any(v in t for t in texts)
    first,common,ideal=casing(folded,v)
    kind=anchor.isoformat() if key in ('date','show_date') else key if key in ('time','number_of_seats') else None
    offered=options.get(kind,set()) if kind else set()
    bounded=options.get('word_'+kind,set()) if kind else set()
    is_candidate=v in offered
    categorical=v in enum and ideal
    raw=(literal, is_candidate and key in ('date','show_date'), is_candidate and key=='time',
         is_candidate and key=='number_of_seats',categorical,first,common,ideal)
    flags={}
    state=False
    for k,bit in zip(STEPS,raw,strict=True):
        state=state or bit
        flags[k]=state
    flags['word_calendar_common']=literal or categorical or first or common or v in bounded
    flags['schema_defaults_common']=flags['common_case'] or v==default
    flags['literal_or_casefold']=ideal
    need(literal<=ideal and flags['word_calendar_common']<=flags['common_case'] and
         flags['common_case']<=flags['schema_defaults_common'],'nested supports')
    diag=Counter(values=1,typed_hit=int(is_candidate),typed_word_hit=int(v in bounded),
                 typed_nonempty=int(bool(offered)),typed_multi=int(len(offered)>1),
                 typed_unique_hit=int(is_candidate and len(offered)==1),
                 typed_hit_multi=int(is_candidate and len(offered)>1),
                 literal=int(literal),any_fold=int(ideal),
                 categorical_case=int(categorical),first_case=int(first),
                 common_only_case=int(common),default_equal=int(v==default))
    return flags,diag


def counters():
    return {k:0 for k in ALL}


def group():
    return dict(calls=0,nonempty=0,fields=0,complete=counters(),nonempty_complete=counters(),
                field_support=counters(),common_unmet=Counter(),by_field={})


def add(stat,rows,detail):
    stat['calls']+=1
    stat['nonempty']+=int(bool(rows))
    stat['fields']+=len(rows)
    complete={k:all(f[k] for f,_ in rows.values()) for k in ALL}
    for k,val in complete.items():
        stat['complete'][k]+=int(val)
        stat['nonempty_complete'][k]+=int(bool(rows) and val)
        stat['field_support'][k]+=sum(f[k] for f,_ in rows.values())
    misses=sum(not f['common_case'] for f,_ in rows.values())
    if rows:
        stat['common_unmet'][str(misses)]+=1
    if detail:
        for key,(f,d) in rows.items():
            slot=stat['by_field'].setdefault(key,dict(support=counters(),diag=Counter()))
            slot['diag'].update(d)
            slot['diag']['only_common_failure']+=int(misses==1 and not f['common_case'])
            for k,val in f.items():
                slot['support'][k]+=int(val)
    return complete


def verify(stat):
    need(sum(stat['common_unmet'].values())==stat['nonempty'],'misses')
    need(stat['nonempty_complete']['common_case']==stat['common_unmet']['0'],'completeness')
    for k in ALL:
        need(stat['complete'][k]-stat['nonempty_complete'][k]==stat['calls']-stat['nonempty'],'empty')
    for k in ('complete','nonempty_complete','field_support'):
        xs=[stat[k][s] for s in STEPS]
        need(xs==sorted(xs),'monotonic ladder')
    for entry in stat['by_field'].values():
        d=entry['diag']
        need(d['typed_hit']==d['typed_unique_hit']+d['typed_hit_multi'],'typed count')


def audit(split,root,specs):
    table=signatures(split,specs)
    plan=score.load_plan(split)
    total=group()
    api={'.'.join(k):group() for k in table}
    anchors={a.isoformat():dict(nonempty_complete=counters(),dates=0,generated=0,
              multi=0,unique_hit=0,common_gain_vs_base=0,common_loss_vs_base=0,
              day_gain_vs_base=0,day_loss_vs_base=0) for a in ANCHORS}
    uid=sha256()
    users=0
    for path,oid,n in plan:
        raw=(Path(root)/path).read_bytes()
        need(len(raw)==n and sha1(b'blob %d\0'%n+raw).hexdigest()==oid,'source pin')
        records=json.loads(raw,object_pairs_hook=score.unique)
        for (u,phase,reason,gold),(p,views) in zip(score._rows(split,records,path),obs._views(records),strict=True):
            need(phase==p,'alignment')
            users+=1
            uid.update(u.encode())
            if gold is None:
                continue
            texts=views[2]
            folded,options=visible(texts)
            route,args=gold
            rows={k:evaluate(texts,folded,options,k,v,table[route][k],BASE) for k,v in args}
            base_done=add(total,rows,False)
            add(api['.'.join(route)],rows,True)
            for anchor in ANCHORS:
                record=anchors[anchor.isoformat()]
                alt=dict(rows)
                for key,v in args:
                    if key not in ('date','show_date'):
                        continue
                    if anchor!=BASE:
                        alt[key]=evaluate(texts,folded,options,key,v,table[route][key],anchor)
                    f,d=alt[key]
                    record['dates']+=1
                    record['generated']+=d['typed_hit']
                    record['multi']+=d['typed_multi']
                    record['unique_hit']+=d['typed_unique_hit']
                    record['day_gain_vs_base']+=int(f['day'] and not rows[key][0]['day'])
                    record['day_loss_vs_base']+=int(not f['day'] and rows[key][0]['day'])
                if args:
                    for step in ALL:
                        record['nonempty_complete'][step]+=all(f[step] for f,_ in alt.values())
                    now=all(f['common_case'] for f,_ in alt.values())
                    record['common_gain_vs_base']+=int(now and not base_done['common_case'])
                    record['common_loss_vs_base']+=int(not now and base_done['common_case'])
    verify(total)
    for stat in api.values():
        verify(stat)
    need(total['nonempty_complete']==anchors[BASE.isoformat()]['nonempty_complete'],'anchor agreement')
    need(total['calls']==sum(d['calls'] for d in api.values()),'coverage')
    for d in anchors.values():
        need(d['nonempty_complete']['common_case']==total['nonempty_complete']['common_case']+
             d['common_gain_vs_base']-d['common_loss_vs_base'],'paired anchor')
    need((users,total['calls'],total['nonempty'],total['nonempty_complete']['literal'],
          total['nonempty_complete']['literal_or_casefold'])==
         dict(test=(42297,2190,1977,547,832),dev=(24363,1370,1259,335,526))[split],
         'prior visibility counts')
    candidates.cache_clear()
    return dict(users=users,uids_sha256=uid.hexdigest(),total=total,by_api=api,anchors=anchors)


def self_test():
    # Compare the lexical prefilter against every contiguous span, including
    # spans beginning inside a token. No dialogue material used in these checks.
    inputs=['xFriday','today and tomorrow','thursday, tonight','next Friday',
            'the day after tomorrow','2019-03-02','the 2nd of March','March 31st, 2019',
            'M,arch 8, 2019','29 February 2020','March the 1st','first of June',
            '7:00PM','11:09 am','20:35','4pm 13pm','123:59 am','twone six',
            'THREE and FOUR','xßaturday','İMonday','\ttoday    tonight\t']
    checked=0
    for text in inputs:
        expected={}
        for i in range(len(text)):
            for j in range(i+1,len(text)+1):
                raw=text[i:j]
                checked+=1
                if raw.strip()!=raw:
                    continue
                for kind in ('day','clock','seats'):
                    if kind=='seats' and raw.casefold() not in SEATS:
                        continue
                    for key,value in transform(kind,raw):
                        if value is not None:
                            expected.setdefault(key,set()).add(value)
                            if word(text,i,j):
                                expected.setdefault('word_'+key,set()).add(value)
        need(candidates(text)[2]==expected,'exhaustive span check')
    return dict(synthetic_texts=len(inputs),spans=checked,passed=True)


def main(test,dev,specs):
    for m in (field,obs,score):
        need(score.digest(Path(m.__file__).read_bytes())==PINS[m.__name__],'source pin')
    need(field.ANCHOR==BASE,'anchor')
    score.schema_check(specs)
    result=dict(source=dict(commit=score.COMMIT,inventory_sha256=score.TREE_SHA,schemas=score.SCHEMA_SHA,
               imports=PINS,script_sha256=score.digest(Path(__file__).read_bytes()),
               base=BASE.isoformat(),service_invocations=0),synthetic=self_test(),ladder=STEPS)
    for split,path in [('test',test),('dev',dev)]:
        result[split]=audit(split,path,specs)
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('test',type=Path)
    cli.add_argument('dev',type=Path)
    cli.add_argument('specs',type=Path)
    args=cli.parse_args()
    print(json.dumps(main(args.test,args.dev,args.specs),sort_keys=True,indent=2,allow_nan=False))
