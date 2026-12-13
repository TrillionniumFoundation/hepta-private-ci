"""Two isolated owners, one trusted ordered handoff chain. Offline request data only."""
import sys,os,sqlite3 as db,json,hashlib,ctypes as ct,subprocess,pathlib,concurrent.futures
p=pathlib.Path(__file__).resolve().parent
q=json.loads((p/'requests.json').read_bytes())
lib=p/'build'/'score.so'
assert hashlib.sha256(lib.read_bytes()).hexdigest()=='ab037a97cc7c3063b78eb204fe2e5d4a70dc99401e2f42005a13ec317d465d13'
tool=ct.CDLL(str(lib)).score;tool.argtypes=[ct.c_int64]*3;tool.restype=ct.c_int64
host,step=sys.argv[1:3]
assert host in 'AB' and len(host)==1 and __debug__
def canon(a):return json.dumps(a,separators=(',',':'),sort_keys=True)
def sha(a):return hashlib.sha256(canon(a).encode()).hexdigest()
def open_db():
    d=db.connect(p/'book.db',timeout=35,isolation_level=None)
    d.execute('pragma synchronous=FULL')
    return d
def header(d):return d.execute('select seq,live,predecessor from role').fetchone()
def content(d):return d.execute('select idx,doc,seq,charge from effects order by idx').fetchall()
def state(d):
    a=content(d)
    return dict(head=header(d),rows=len(a),charges=sum(x[3]for x in a),digest=sha(a))
def origin(d):
    d.execute('pragma journal_mode=WAL')
    d.execute('create table role(seq integer,live integer,predecessor text)')
    d.execute('insert into role values(?,?,?)',(0 if host=='A' else -1,int(host=='A'),'-'))
    d.execute('create table effects(idx integer primary key,business text unique,body text,doc integer,seq integer,charge integer)')
    d.execute('create table outbound(seq integer primary key,snapshot text)')
def do(i,v,test='normal'):
    d=open_db();d.execute('begin immediate')
    seq,active,_=header(d)
    m=q[i];key=m['id'];body=sha([m,'grid-1270' if test!='alter' else 'different-tool'])
    prior=d.execute('select body,doc,seq from effects where business=?',(key,)).fetchone()
    if prior:
        d.commit();d.close()
        return [i,'prior' if prior[0]==body else 'conflict',prior[1] if prior[0]==body else None,prior[2]]
    if seq!=v or not active:
        d.rollback();d.close();return [i,'closed',None,seq]
    rows=m['facts'];assert len(rows)==32
    def rate(x):
        r=tool(*x[1:4]);assert r>=0;return r
    doc=max(rows,key=rate)[0]
    d.execute('insert into effects values(?,?,?,?,?,?)',(i,key,body,doc,v,1))
    if test=='before':os._exit(71)
    d.commit()
    if test=='after':os._exit(72)
    d.close();return [i,'done',doc,v]
def serialize(d,v):
    return dict(source=host,target='B' if host=='A' else 'A',epoch=v+1,binding=sha(q),items=content(d))
def freeze(v,fail):
    d=open_db();d.execute('begin immediate')
    earlier=d.execute('select snapshot from outbound where seq=?',(v,)).fetchone()
    if earlier:
        d.commit();return json.loads(earlier[0])
    seq,active,_=header(d)
    assert seq==v and active
    block=serialize(d,v)
    d.execute('update role set live=0')
    d.execute('insert into outbound values(?,?)',(v,canon(block)))
    if fail=='before':os._exit(73)
    d.commit()
    if fail=='after':os._exit(74)
    return block
def activate(block,fail):
    d=open_db();d.execute('begin immediate')
    seq,live,tx=header(d);v=block['epoch']
    assert block['target']==host and block['source']!=host and block['binding']==sha(q)
    if v<=seq:
        d.rollback()
        return 'seen' if seq==v and tx==sha(block) else 'obsolete'
    assert not live and v==seq+2
    incoming=block['items']
    keep={i:(doc,g,n)for i,doc,g,n in incoming}
    assert len(keep)==len(incoming) and all(keep[i]==(doc,g,n)for i,doc,g,n in content(d))
    for i,doc,g,n in incoming:
        assert 0<=i<len(q) and 0<=g<v and n==1
        d.execute('insert or ignore into effects values(?,?,?,?,?,?)',(i,q[i]['id'],sha([q[i],'grid-1270']),doc,g,n))
    assert sha(content(d))==sha(incoming)
    d.execute('update role set seq=?,live=1,predecessor=?',(v,sha(block)))
    if fail=='before':os._exit(75)
    d.commit()
    if fail=='after':os._exit(76)
    return 'active'
def sub(step,z):
    o=subprocess.run([sys.executable,'-B',__file__,host,step],input=canon(z),capture_output=True,text=True,timeout=65)
    if o.returncode:
        assert 71<=o.returncode<=76,(step,o.stderr[-420:])
        return o.returncode
    return json.loads(o.stdout)
def batch(first,v):
    assert sub('one',[first,v,'before'])==71
    assert sub('one',[first+1,v,'after'])==72
    todo=[[i,v,'normal'] for i in range(first+11,first-1,-1)]*2
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        res=list(pool.map(lambda cfg:sub('one',cfg),todo))
    assert sum(x[1]=='done' for x in res)==11
    assert do(first,v,'alter')[1]=='conflict'
    return res
def run():
    if step=='one':return do(*json.load(sys.stdin))
    if step=='freeze':return freeze(*json.load(sys.stdin))
    if step=='activate':return activate(*json.load(sys.stdin))
    d=open_db()
    if step in ('init','wait'):origin(d)
    result={'host':host,'phase':step,'before':state(d)}
    if step=='wait':
        result['probe']=do(13,1)
    if step in ('receive','return','replay'):
        block=json.load(sys.stdin);v=block['epoch']
        result['block_hash']=sha(block)
        if step=='replay':
            result['retired']=activate(block,'normal');result['probe']=do(35,1)
        else:
            assert sub('activate',[block,'before'])==75
            result['gap']=do(v*12,v);assert result['gap'][1]=='closed'
            assert sub('activate',[block,'after'])==76
            assert activate(block,'normal')=='seen'
            result['transport_crash']=[75,76]
            result['old_retry']=[do(i,v) for i in range(12*v)]
            assert all(x[1]=='prior'for x in result['old_retry'])
    if step in ('init','receive','return'):
        v={'init':0,'receive':1,'return':2}[step]
        if v:
            result['fenced']=do(12*v,v-1)
            assert result['fenced'][1]=='closed'
        result['activity']=batch(v*12,v);result['effect_crash']=[71,72]
        if v<2:
            assert sub('freeze',[v,'before'])==73
            assert header(d)[1]==1
            assert sub('freeze',[v,'after'])==74
            result['freeze_crash']=[73,74]
            result['probe']=do(12*(v+1),v)
            assert result['probe'][1]=='closed'
            result['out']=freeze(v,'normal')
            assert result['out']==freeze(v,'normal')
    if step=='last':
        result['prior']=[do(i,2)for i in reversed(range(36))]
        assert all(x[1]=='prior'for x in result['prior'])
        result['items']=content(d)
    result['after']=state(d);d.close()
    return result
print(canon(run()))
