"""A 5-bit side channel on the two HIA intent readout passes, no device or authority."""
from collections import Counter,defaultdict
from contextlib import closing
from hashlib import sha1,sha256
from pathlib import Path
import argparse
import json
import math
import multiprocessing as mp
import os
import re
import sqlite3
import struct
import tempfile

PUBLIC={'seq.in':'cfec7c042b91d5380cec594829eb72391ac8a94f','label':'7545e21c5f07076591730cf394b54987b43c22f4'}
Q,S=1<<24,1<<38
UNIT=Q//32
ZERO=(0,)*20
W=('zero','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve')
DAYS=('today','tomorrow','tonight','this weekend','next week')
NUM={s:i for i,name in enumerate(W) for s in (name,str(i))}
N='('+'|'.join(NUM)+')'
RATING=re.compile(r'\b'+N+r'(?: (?:points?|stars?))? out of '+N+r'\b')
PARTY=re.compile(r'\b(?:for |party of |group of )'+N+r'\b(?! (?:am|pm|a m|p m|o clock|hours?|minutes?|days?|weeks?|stars?|points?|[0-9]+)\b)')
TIME=re.compile(r'\b('+'|'.join(DAYS)+r')\b')
PREFIX=0xb800


def check(ok,why):
    if not ok:
        raise ValueError(why)


def tokens(line):
    return ' '.join(re.findall('[a-z0-9]+',line.lower()))


def field(line):
    """One recognized numeric or temporal field. Does not consult labels or a proposed action."""
    s=tokens(line)
    out=[]
    if re.search(r'\b(?:rate|rating|stars?|points?|novel|book|essay|textbook)\b',s):
        for left,right in RATING.findall(s):
            a,b=NUM[left],NUM[right]
            if b not in (5,6) or a>b:
                return 31
            out.append((13 if b==6 else 20)+a)
    if re.search(r'\b(?:reserve|reservation|reservations|dinner|table|restaurant|bistro|pub|pizzeria|cafe)\b',s):
        for x in PARTY.findall(s):
            if not 1<=NUM[x]<=12:
                return 31
            out.append(NUM[x])
    if re.search(r'\b(?:weather|forecast|temperature|rain|snow|windy|sunny|cloudy|warm|cold|hot)\b',s):
        out.extend(26+DAYS.index(day) for day in TIME.findall(s))
    if not out:
        return 0
    if len(out)!=1 or re.search(r'\b(?:not|never|cancel|instead|dont|don t|or|unless)\b',s):
        return 31
    return out[0]


def decode(n):
    check(type(n) is int and 0<=n<32,'symbol')
    if n==0:
        return ('absent',)
    if n<13:
        return ('party',n)
    if n<20:
        return ('rating',n-13,6)
    if n<26:
        return ('rating',n-20,5)
    if n<31:
        return ('weather_relative',DAYS[n-26])
    return ('uncertain',)


def packet(a,b):
    decode(a)
    decode(b)
    return struct.pack('>H',PREFIX+(a<<5)+b)


def unpack(raw):
    check(type(raw) is bytes and len(raw)==2,'length')
    n=int.from_bytes(raw,'big')
    check(n&0xfc00==PREFIX,'tag')
    return (n>>5)&31,n&31


def profile(half,combine):
    ref1=tuple((i,i+14,S//2,S//2,0) for i in range(14))+((0,)*5,)*6
    ref2=tuple((i,i+7,S//2,S//2,0) for i in range(7))+((0,)*5,)*13
    check(tuple(map(tuple,half))==ref1 and tuple(map(tuple,combine))==ref2,'old readout differs')
    edit1=ref1[:14]+((28,0,S,0,0),)+ref1[15:]
    edit2=ref2[:7]+((14,0,S,0,0),)+ref2[8:]
    return ((ref1,ref2),(edit1,edit2))


def execute_edited(engine,rows,word,extra):
    check(len(word)==28 and all(type(x) is int and 0<=x<=31 for x in word),'alphabet')
    decode(extra)
    x=tuple(x*UNIT for x in word)+(extra*UNIT,0,0,0)
    u,r=engine.step(x,rows[0],ZERO)
    v,t=engine.step(u+(0,)*12,rows[1],ZERO)
    check(not any(r+t),'nonzero carry')
    return u,v


def compare(engine,profiles,word,n,priority):
    a,b=execute_edited(engine,profiles[0],word,0)
    x,y=execute_edited(engine,profiles[1],word,n)
    check(a[:14]+a[15:]==x[:14]+x[15:] and b[:7]+b[8:]==y[:7]+y[8:],'non-target row changed')
    check(a[14]==b[7]==0 and x[14]==y[7]==n*UNIT,'side passage')
    check(all(y[k]==sum(word[k::7])*(Q//128) for k in range(7)),'score disagreement')
    return max(priority,key=lambda i:y[i]),y[7]//UNIT


def bound(visible,target):
    groups=defaultdict(Counter)
    for key,value in zip(visible,target,strict=True):
        groups[key][value]+=1
    m=max(map(len,groups.values()))
    correct=sum(max(c.values()) for c in groups.values())
    entropy=math.fsum(n*math.log2(sum(c.values())/n) for c in groups.values() for n in c.values())/len(target)
    return dict(n=len(target),distinct_visible=len(groups),distinct_target=len(set(target)),
        conflicting_groups=sum(len(c)>1 for c in groups.values()),max_targets_per_group=m,
        fixed_extra_bits=(m-1).bit_length(),conditional_bits=entropy,
        best_exact=correct,unavoidable_errors=len(target)-correct)


def paired(x):
    return list(zip(x[::2],x[1::2],strict=True))


def limits(text,gold,model,word,fields):
    normalized=[tokens(t) for t in text]
    variants={'gold':gold,'v3':model,'raw28':word,'v3_and_raw28':list(zip(model,word)),
              'v3_and_symbol':list(zip(model,fields))}
    return {key:{'exact_raw':bound(v,text),'normalized':bound(v,normalized),
                 'field_only':bound(v,fields),'ordered_text':bound(paired(v),paired(normalized)),
                 'ordered_field':bound(paired(v),paired(fields))}
            for key,v in variants.items()}


def get(root,key):
    data=(root/key).read_bytes()
    check(sha1(b'blob %d\0'%len(data)+data).hexdigest()==PUBLIC[key],'wrong public object')
    lines=data.decode('utf8').splitlines()
    check(len(lines)==13084,'row count')
    return lines,sha256(data).digest()


def seal(source,frames):
    h=sha256(b'hepta.slot-channel.ordered-pair.v1\0'+source+struct.pack('>I',len(frames)))
    for i,raw in enumerate(frames):
        unpack(raw)
        h.update(struct.pack('>I',i)+raw)
    return h.digest()


def interrupted(db,frames,phase):
    """One private writer. Simulate process death by exiting without connection cleanup."""
    c=sqlite3.connect(db,isolation_level=None)
    c.executescript('PRAGMA journal_mode=DELETE;PRAGMA synchronous=FULL;PRAGMA cache_size=8;BEGIN IMMEDIATE;')
    c.executemany('INSERT INTO frames VALUES(?,?)',enumerate(frames))
    check(c.in_transaction and c.execute('SELECT count(*) FROM frames').fetchone()[0]==len(frames),'write')
    if phase=='before':
        os._exit(61)
    c.commit()
    os._exit(62)


def persistence(source,frames):
    pin=seal(source,frames)
    observed=[]
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/'side.sqlite'
        with closing(sqlite3.connect(db)) as c:
            c.execute('CREATE TABLE frames(seq INTEGER PRIMARY KEY,payload BLOB CHECK(length(payload)=2))')
            c.commit()
        for phase,expected in [('before',61),('after',62)]:
            p=mp.get_context('spawn').Process(target=interrupted,args=(db,frames,phase))
            p.start()
            p.join(40)
            if p.is_alive():
                p.terminate()
                p.join()
            check(p.exitcode==expected,'worker phase')
            # Opening read-write allows SQLite to roll back an interrupted transaction.
            with closing(sqlite3.connect(db)) as c:
                check(c.execute('PRAGMA quick_check').fetchall()==[('ok',)],'integrity')
            with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
                rows=c.execute('SELECT seq,payload FROM frames ORDER BY seq').fetchall()
            expected_rows=0 if phase=='before' else len(frames)
            observed.append(len(rows))
            check(len(rows)==expected_rows and all(i==j for i,(j,_) in enumerate(rows)),'order')
        cold=[r[1] for r in rows]
        check(seal(source,cold)==pin and cold==frames,'disk bytes')
        check(seal(source,cold[::-1])!=pin and seal(source,cold[:-1])!=pin,'reorder/truncate')
        changed=list(cold)
        changed[0]=bytes((changed[0][0],changed[0][1]^1))
        check(seal(source,changed)!=pin,'modified valid code')
        check(seal(bytes(32),cold)!=pin,'wrong source')
        size=db.stat().st_size
    return dict(cold_rows_before_after=observed,payload_bytes=sum(map(len,frames)),database_bytes=size,
                batch_sha256=pin.hex(),manipulations_detected=4,physical_power_loss_tested=False)


def cases(lines,gold,model,word,fields):
    # Fixed narrowly worded public examples, with 1-based source indices. Do not emit the text.
    patterns=[r'rate (?:my|the|this) (?:current )?(?:book|essay|novel) ([0-6]) out of 6',
              r'(?:what s|what is) the weather in ([a-z]+)',
              r'book (?:me )?a table for ([a-z]+|[1-9][0-9]?) (?:in|at) .+']
    out=[]
    for ix,pat in enumerate(patterns):
        groups=defaultdict(dict)
        for i,s in enumerate(lines):
            m=re.fullmatch(pat,tokens(s))
            if not m or model[i]!=gold[i] or gold[i]!=(4,2,1)[ix]:
                continue
            value=m[1]
            if ix in (0,2):
                if value not in NUM:
                    continue
                value=NUM[value]
            key=(word[i],re.sub(' '+re.escape(m[1])+r'(?= |$)',' _',tokens(s),count=1))
            if ix==2:
                if fields[i]!=value:
                    continue
                key=(word[i],'party_size')
            groups[key].setdefault(value,i)
        check(groups,'collision witness')
        rows=list(max(groups.values(),key=len).values())
        check(len(rows)>1,'not a collision')
        out.append(dict(label=(4,2,1)[ix],public_lines=[k+1 for k in rows],
                        different_values=len(rows),symbols=[fields[k] for k in rows],
                        representation_sha256=sha256(word[rows[0]]).hexdigest()))
    return out


def main(root,corpus,elf):
    import numpy as np
    import intent_patch as patch
    import feedback_cells as fc
    import hia_q38 as h
    text,source=get(corpus,'seq.in')
    fields=[field(s) for s in text]
    check(len({decode(i) for i in range(32)})==32,'codec not injective')
    samples=['x']+['table for '+str(i) for i in range(1,13)]
    samples+=['rate this book %s out of %s'%(n,d) for d in (6,5) for n in range(d+1)]
    samples+=['weather '+day for day in DAYS]+['weather today or tomorrow']
    check(list(map(field,samples))==list(range(32)),'code coverage')
    eng=h.CarryNative(elf)
    with patch.candidate(root) as (path,metadata):
        check(metadata['manifest']=='ceb578a0de89c6279f8b10eb80461449983de98f065f297a825e08ee72914b61','lexicon')
        x,priority=patch.cell.tc.features(text,path)
        priority=priority.tolist()
        words=[bytes(r) for r in np.rint(x[:,:,:14]*32).astype('u1').reshape(-1,28)]
        with np.load(path/'intent.npz',allow_pickle=False) as z:
            profiles=profile(z['half'].tolist(),z['combine'].tolist())
    for a in range(32):
        for b in range(32):
            check(unpack(packet(a,b))==(a,b),'pair')
            compare(eng,profiles,bytes([a,b]*14),a,priority)
    refused=0
    for i in range(65536):
        try:
            unpack(i.to_bytes(2,'big'))
        except ValueError:
            refused+=1
    check(refused==65536-1024,'frame envelope')
    tests=eng.calls
    actual=[compare(eng,profiles,row,n,priority) for row,n in zip(words,fields,strict=True)]
    base,readback=map(list,zip(*actual))
    check(readback==fields,'field')
    frames=[packet(a,b) for a,b in paired(readback)]
    persistence_stats=persistence(source,frames)
    calls=eng.calls-tests
    fb=Path(fc.__file__).parent/'weights'/'feedback_cells.json'
    check(fc.sha(fb)=='f8de1475521958736be082a01fcc389a4b45b37415bb1b1d985770403745c5a3','V3')
    model,trace=fc.predict(text,base,json.loads(fb.read_text())['fields']['7'],7,eng)
    labels,_=get(corpus,'label')
    gold=[patch.names.index(y) for y in labels]
    hits=[x==y for x,y in zip(gold,model)]
    check(sum(hits)==12569 and sum(a and b for a,b in paired(hits))==6040,'prior readout')
    counts=Counter(decode(x)[0] for x in fields)
    coded=[v not in (0,31) for v in fields]
    role={'party':1,'rating':4,'weather_relative':2}
    owner=[role.get(decode(x)[0]) for x in fields]
    matching=[k is not None and k==m for k,m in zip(owner,model)]
    incorrect=[i+1 for i,(k,g) in enumerate(zip(owner,gold)) if k is not None and k!=g]
    stats=dict(one=sum(coded),class_conflict_public_lines=incorrect,
               type_matches_v3=sum(matching),type_matches_v3_and_gold=sum(a and b for a,b in zip(matching,hits)),
               both_type_match_v3=sum(a and b for a,b in paired(matching)),
               correct_class_also=sum(x and y for x,y in zip(hits,coded)),
               both=sum(x and y for x,y in paired(coded)),
               either=sum(x or y for x,y in paired(coded)),total=len(coded))
    return dict(public=PUBLIC,code_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                count_by_symbol=[fields.count(i) for i in range(32)],kind_counts=counts,parsed=stats,
                previous_class_hits=sum(hits),feedback_trace=trace,backend=eng.backend,native_elf=h.ELF,
                alphabet_pairs=1024,invalid_encodings_refused=refused,boundary_calls=tests,
                comparison_calls=calls,feedback_calls=eng.calls-calls-tests,
                changed_scores=0,field_errors=0,persistence=persistence_stats,
                bounds=limits(text,gold,model,words,fields),examples=cases(text,gold,model,words,fields))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('workbench',type=Path)
    cli.add_argument('corpus',type=Path)
    cli.add_argument('--elf',type=Path)
    args=cli.parse_args()
    print(json.dumps(main(args.workbench,args.corpus,args.elf),sort_keys=True,indent=2))
