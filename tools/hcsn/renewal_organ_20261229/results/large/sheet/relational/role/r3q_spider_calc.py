"""CALC reproduction on all changed SUM candidates in Spider dev and NLQ post."""
import gzip,hashlib,json
from pathlib import Path
from collections import Counter,defaultdict
from sheet_split import check,sha,canonical,write
from rq_xcalc import record,ranks
from r2q_vote import VoteVM
from r3q_spider_scope import Scope
from r3q_spider_io import identifier,PRIMARY,Source,SPLITS
from r3q_spider_main import protocol
from r3q_spider_judge import REL,parse,Unsupported,run,same,number
def stage(source,k,p):
    t,j,a,conditions=p
    check(j>0 and a==4,'target')
    labels=source.schema[k]
    table=identifier(labels['table_names_original'][t])
    cols=labels['column_names_original']
    def col(i):
        check(type(i)is int and 0<i<len(cols)and cols[i][0]==t,'column')
        return identifier(cols[i][1])
    db=source.db(k)
    fields=[col(j)]+[col(c)for c,op,x in conditions]
    if len(conditions)>12:return 'scope'
    sql='SELECT rowid,'+','.join(fields)+' FROM '+table+' ORDER BY rowid LIMIT 5001'
    rows=db.execute(sql).fetchall()
    if not 0<len(rows)<=5000:return 'size'
    vectors=list(zip(*rows))
    if not all(number(z)for z in vectors[1]):return 'numeric'
    pred=[];threshold=[];arg=[];cmp=[];parts=[]
    for d,(c,op,x)in enumerate(conditions):
        check(type(op)is int and 0<=op<3 and (type(x)is str or number(x)),'clause')
        v=list(vectors[d+2])
        if not all(type(z)is str or number(z)for z in v):return 'predicate'
        x1=x
        if labels['column_types'][c]=='number'and type(x)is str:
            try:x1=float(x)
            except ValueError:pass
        if labels['column_types'][c]=='text'and type(x)is not str:
            x1=db.execute('SELECT CAST(? AS TEXT)',[x]).fetchone()[0]
        z,_=ranks(v+[x1])
        pred.append(z[:-1]);threshold.append(z[-1]);arg.append(x);cmp.append(REL[op])
        parts.append(col(c)+' '+REL[op]+' ?')
    item=dict(agg=4,source=vectors[1],index=vectors[0],book=None,columns=pred,cmp=cmp,threshold=threshold)
    sql='SELECT rowid FROM '+table+(' WHERE '+' AND '.join(parts)if parts else '')+' ORDER BY rowid'
    ids=[r[0]for r in db.execute(sql,arg)]
    expected=run(source,k,p)
    check(expected is not None and sum(expected.values())==1,'SQL result')
    return item,(list(expected),ids)
def replay(a,seal):
    folder=a.dest/'spider';source=Source(a.corpus)
    raw=(folder/'r3q_spider_scope.json').read_bytes()
    check(sha(raw)==seal,'scope')
    rec=json.loads(raw)
    master=(folder/'r3q_spider_seal.json').read_bytes()
    check(rec['source']==sha(master)and json.loads(master)['protocol']==protocol(a,source),'first transfer')
    h=hashlib.sha256();vm=VoteVM(a.deps);head=Scope(vm)
    queue=[]
    with gzip.open(folder/'private_spider.gz','rb')as f:
        for split in SPLITS:
            for i,(k,text) in enumerate(source.project(split)):
                p=json.loads(next(f))['typed']
                opts=[p]+head.revise(source,k,text,p)
                h.update(canonical(opts))
                if (split==PRIMARY or split.endswith('/post'))and p!=opts[1]:
                    queue.append((split,i,k,opts[1]))
        check(not f.read(1)and h.hexdigest()==rec['forecasts'],'predictions')
    flags=[];items=[];stats=dict(batches=0,formulas=0)
    trace=hashlib.sha256();size=0;excluded=Counter()
    for index,(_,_,k,p)in enumerate(queue):
        data=stage(source,k,p)
        if type(data)is str:
            excluded[data]+=1;continue
        item,target=data
        items.append(dict(item=item,target=target,position=index,admitted=False))
        size+=len(item['index'])+1
        if size>=5200:
            record(items,stats,trace,a.pack,flags);items=[];size=0
    if items:record(items,stats,trace,a.pack,flags)
    check(len(queue)==len(flags)+sum(excluded.values()),'coverage')
    # Join only after formula results, edit and undo.
    c=defaultdict(Counter);last=None
    for idx,strict,near,undo,empty,n in flags:
        split,i,k,p=queue[idx]
        key='dev'if split==PRIMARY else 'post'
        if last!=split:rows=source.rows(split);last=split
        c[key].update(runs=1,exact=strict,numeric=near,undo=undo,empty=empty)
        try:g=parse(rows[i]['sql'],source.schema[k])
        except Unsupported:continue
        right=same(g,p)and run(source,k,g)==run(source,k,p)
        c[key].update(supported=1,joint=right,exact_joint=right and strict,numeric_joint=right and near,
                      nonempty_joint=right and near and n>0)
    source.close()
    result=dict(source=seal,changed=len(queue),declined=excluded,execution=stats,flags=trace.hexdigest(),
                script=sha(Path(__file__).read_bytes()),verification=c)
    print(write(folder/'r3q_spider_office.json',result),result)
