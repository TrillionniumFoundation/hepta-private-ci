"""Independent relational test using string columns, no Cinema runtime, vocabulary or head."""
from pathlib import Path
from collections import Counter
from itertools import product,islice
import sqlite3,sys,json,hashlib,re
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from acquire import raw,pull
NAMES=['','starred_actors','directed_by','written_by','release_year','has_genre','in_language',
       'has_tags','has_imdb_rating','has_imdb_votes']
def h(b):return hashlib.sha256(b).hexdigest()
def sql(db,world,root,program,exclude=True):
    # Build a DISTINCT subquery per hop. Use the raw UTF-8 strings, no case normalization.
    query='SELECT ? AS value'
    p=[root]
    for r in program:
        c,e=('x','y') if r<10 else ('y','x')
        query=f'SELECT DISTINCT {e} AS value FROM {world} WHERE r=? AND {c} IN ({query})'
        p=[NAMES[r%10],*p]
        if exclude:
            query+=f' AND {e}<>?'
            p.append(root)
    return {t[0] for t in db.execute(query,p)}
def choices(n):
    # All 1-hop forwards & inverses. Two-hop films/person co-credit or same relation,
    # person to movie to attribute, plus shared credit followed by any direct attribute.
    if n==1:
        for i in range(1,10):
            yield (i,)
            yield (10+i,)
    if n==2:
        for i in (1,2,3):
            yield i,10+i
            for j in range(1,10):yield 10+i,j
    if n==3:
        for i in (1,2,3):
            for j in range(1,10):yield i,10+i,j
def engine(folder):
    db=sqlite3.connect(':memory:')
    data={}
    for world,file in [('base','kb.txt'),('edited','kb_deleted.txt'),('sw','kb_swapped.txt')]:
        rows=[tuple(line.strip().split('|')) for line in raw(folder,file).decode().splitlines()]
        db.execute(f'CREATE TABLE {world}(x TEXT,r TEXT,y TEXT)')
        db.executemany(f'INSERT INTO {world} VALUES(?,?,?)',rows)
        for idx in ['x,r,y','y,r,x']:
            db.execute(f'CREATE INDEX {world}_{idx[0]} ON {world}({idx})')
        data[world]=Counter(rows)
    db.commit()
    removed=Counter(map(tuple,json.loads(raw(folder,'deleted.json'))))
    assert data['base']-data['edited']==removed and not data['edited']-data['base']
    swapped=data['base'].copy()
    for pair in json.loads(raw(folder,'swaps.json')):
        a,r,b=pair['a']
        x,f,y=pair['b']
        assert f==r
        swapped[a,r,b]-=1
        swapped[x,r,y]-=1
        swapped[a,r,y]+=1
        swapped[x,r,b]+=1
    return db,dict(removed_rows=removed.total(),lost_facts=len(data['base'].keys()-data['edited'].keys()),
           swap_pairs_reconstruct=swapped==data['sw'],swap_missing=(data['sw']-swapped).total(),
           swap_unexpected=(swapped-data['sw']).total())
def check(folder,stream):
    meta=json.loads((D/'PREDICTIONS.json').read_bytes())
    with stream.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==meta['log']
    db,versions=engine(folder)
    a=Counter()
    b=Counter()
    rows=[]
    with stream.open('rb') as f:
        for _ in range(39093):next(f)
        for x in json.loads(raw(folder,'swapped_eval.json')):
            entry=json.loads(next(f))
            spec=re.fullmatch(r'START "(.*?)" (.*?) RETURN \?x(?: EXCEPT "(.*?)")?',x['dsl'])
            assert spec
            root=spec[1]
            assert not spec[3] or spec[3]==root
            steps=spec[2].split()
            p=[NAMES.index(r)+10*(t=='<-') for t,r in zip(steps[::2],steps[1::2],strict=True)]
            assert len(p)==x['hop']
            old=sql(db,'base',root,p,bool(spec[3]))
            new=sql(db,'sw',root,p,bool(spec[3]))
            correct=new==set(x['gold_swap'])
            a.update(n=1,orig=int(old==set(x['gold_orig'])),matches=int(correct),
                program=int(p==entry[0][1][2]),same=int(new==set(entry[1][1][3])),
                no_match_neither=int(not correct and new==set(entry[1][1][3])),
                unchanged=int(old==new),changed=int(old!=new))
        for _ in range(531):next(f)
        for i,x in enumerate(json.loads(raw(folder,'deleted_eval.json'))):
            root=re.search(r'\[(.*)\]',x['question'])[1]
            entry=json.loads(next(f))
            y=set(x['gold'])
            paths=[p for p in choices(x['hop']) if sql(db,'base',root,p)==y]
            results=[sql(db,'edited',root,p) for p in paths]
            assert paths and all(v<y for v in results)
            u=set(entry[3][1][3])
            plain=set(entry[3][0][3])
            assert u in results
            old=set(entry[0][1][3])
            assert old==y
            b.update(n=1,unique=int(len(paths)==1),all_remain_nonempty=int(all(results)),
                all_disconnect=int(not any(results)),agree=int(all(v==u for v in results)),
                retained=len(u),original=len(y),removed=len(y-u),plain_verified=int(plain==u),
                marked_verified=int(u in results),plain_stale=len(plain-u),
                marked_stale=len(u-set.union(*results)))
            rows.append([i,x['hop'],len(paths),len(y),len(u),len(plain-u),
                         int(all(v==u for v in results)),int(plain==u)])
        assert not f.read(1)
    return dict(versions=versions,swap=a,delete=b,detail=rows,
                columns=['index','hops','candidate_plans','gold_count','surviving','extraneous_plain',
                         'agree','plain_correct'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if sys.argv[1]=='fetch':
        for k in ('swaps.json','deleted.json'):pull(Path(sys.argv[2]),k)
    else:print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
