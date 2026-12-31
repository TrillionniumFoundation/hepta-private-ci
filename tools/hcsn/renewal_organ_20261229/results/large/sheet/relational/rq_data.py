"""Program-level blind projection. Raw source objects never enter model scope."""
import json,hashlib,tarfile,collections,io,unicodedata,re
from pathlib import Path
from sheet_split import canonical,sha,check
from rq_get import SIZE,ARCHIVE
FULL='755c728ab188e364575705c8641f3fafd86fb089cb8b08e8c03f01832aae0881'
def parts(folder,split):
    check(split in ('dev','test'),'partition')
    obj=(folder/'data.tar.bz2').read_bytes()
    check(len(obj)==SIZE and sha(obj)==FULL and hashlib.sha1(b'blob '+str(SIZE).encode()+b'\0'+obj).hexdigest()==ARCHIVE,'package')
    names={f'data/{split}.jsonl':None,f'data/{split}.tables.jsonl':None}
    with tarfile.open(fileobj=io.BytesIO(obj),mode='r|bz2')as arc:
        for m in arc:
            if m.name in names:
                check(m.isfile()and m.size<33554432 and names[m.name]is None,'record')
                names[m.name]=arc.extractfile(m).read()
                if all(names.values()):break
    return tuple(names.values())
def parse(folder,split,labels=False):
    qb,tb=parts(folder,split)
    tables={}
    for x in tb.splitlines():
        raw=json.loads(x)
        keep={k:raw[k]for k in ('header','types','rows')}
        check(raw['id']not in tables and len(keep['header'])==len(keep['types']),'shape')
        tables[raw['id']]=keep
    pairs=[];answers=[]
    for x in qb.splitlines():
        obj=json.loads(x)
        pairs.append((obj['table_id'],obj['question']))
        if labels:answers.append(obj['sql'])
    check(set(k for k,q in pairs)<=set(tables),'mapping')
    return tables,pairs,answers
def view(table,text):
    return (text,table['header'],table['types'],table['rows'])
def summary(w):
    tables,pairs,labels=parse(w,'dev',True)
    cols=collections.Counter(t for x in tables.values()for t in x['types'])
    roles=collections.Counter()
    for a in labels:
        roles['agg'+str(a['agg'])]+=1
        roles['len'+str(len(a['conds']))]+=1
        for j,k,c in a['conds']:roles['pred'+str(k)]+=1
    return dict(tables=len(tables),questions=len(pairs),types=cols,roles=roles,maxrows=max(len(v['rows'])for v in tables.values()),maxcols=max(len(v['types'])for v in tables.values()))
