"""Separate public commands and independent slot/intent keys in a private work area."""
from mass_partition import norm,ARCHIVE,LABELS,LOCALES,sha,dump,need
from mass_lex import read
from mass_prompts import Extension
from clock_draw import save
import re,json
TAG=re.compile(r'\[\s*([a-z0-9_]+)\s*:\s*([^\]]*)\]')
def parse(s,plain):
    # alphanumeric offsets match the previously fixed NFKC-casefold deduplicator
    seen='';pos=0;slots=[]
    for m in TAG.finditer(s):
        seen+=norm(s[pos:m.start()])
        n=len(seen)
        seen+=norm(m.group(2))
        slots.append([n,len(seen),m.group(1)])
        pos=m.end()
    seen+=norm(s[pos:])
    return slots,seen==norm(plain) and '['not in TAG.sub('',s)
def project(d,source,prior,part):
    need(part in ('dev','train'),'split')
    X=read(prior,part,'x')
    Y=read(prior,part,'y')
    first=[set(),set()]
    if part=='train':
        for q in ('dev','test'):
            for row in read(prior,q,'x'):
                for j,x in enumerate(row):first[j].add(norm(x))
    for row in Extension().items:first[0].add(norm(row[1]))
    for line in (d/'requests.tsv').read_text().splitlines():
        for q in first:q.add(norm(line.split('\t')[1]))
    keys=[]
    for loc in LOCALES:
        raw=(source/(loc+'.jsonl')).read_bytes()
        need(sha(raw)==ARCHIVE['members'][loc+'.jsonl'][1],'member')
        group={}
        for line in raw.splitlines():
            row=json.loads(line)
            if row['partition']!=part:continue
            i=int(row['id'])
            t=row['utt']
            labels,ok=parse(row['annot_utt'],t)
            need(i not in group and loc==row['locale'],'group')
            group[i]=[t,LABELS.index(row['intent']),labels,ok]
        keys.append(group)
    need(keys[0].keys()==keys[1].keys()and len(keys[0])==len(X),'ids')
    y=[];keep=[]
    for i,item in enumerate(sorted(keys[0])):
        a=[group[item]for group in keys]
        need([r[0]for r in a]==X[i] and [r[1]for r in a]==Y[i],'identity')
        y.append([r[1:]for r in a])
        st=[norm(r[0])for r in a]
        keep.append(all(t and t not in first[j]for j,t in enumerate(st)))
        for j,t in enumerate(st):first[j].add(t)
    save(d,'slot_source.json',dict(part=part,n=len(X),novel=sum(keep),x=dump(d,'utterances.json',X),
        y=dump(d,'answers.json',y),keep=dump(d,'filter.json',keep)))
def get(src,n):
    meta=json.loads((src/'slot_source.json').read_bytes())
    b=(src/{'x':'utterances.json','y':'answers.json','keep':'filter.json'}[n]).read_bytes()
    need(sha(b)==meta[n],'pin')
    return json.loads(b)
