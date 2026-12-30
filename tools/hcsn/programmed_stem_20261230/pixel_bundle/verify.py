"""Execute local stage proposals in SQLite. The application and model cannot commit anything."""
from pathlib import Path
import hashlib,json,sqlite3,sys,tempfile
from prepare import HERE,desktop,materialize,need,sha
ARMS=['screen','precheck','readback']
FAULTS=['panel','stored_clock','item_binding','neighbor','expired','shared_target','later_writer']
COUNTS=['n','rejected','committed','wrong','duplicate_blocked','undone','resubmit_blocked','conflicted']

def digest(records):
    def java_hash(xs):
        h=1
        for k in xs:h=(31*h+k)&0xffffffff
        return h if h<2**31 else h-2**32
    return java_hash(map(java_hash,records))

def exercise(proposals):
    db=sqlite3.connect(':memory:',isolation_level=None)
    db.executescript('CREATE TABLE book(id INTEGER PRIMARY KEY,item INTEGER,hhmm INTEGER,rev INTEGER);'
                     'CREATE TABLE spent(id INTEGER PRIMARY KEY);')
    def snapshot():
        return list(db.execute('SELECT * FROM book ORDER BY id')),list(db.execute('SELECT * FROM spent'))
    baseline=[(0,42,710,1)]
    def run(arm,row,f,stat):
        q,seed,mode,noise,index,goal,v,done,taps,seq,edits,probe,inferred=row
        db.execute('DELETE FROM spent')
        db.execute('DELETE FROM book')
        db.execute('INSERT INTO book VALUES(0,42,710,1)')
        initial=baseline,[]
        item=100+index
        if f==5:v=0 if goal else 1
        told=goal if f!=5 else v
        def expected(t):return baseline+[(q,item,t,1)],[(q,)]
        def offer(fault):
            if not done or fault==4 or q<1 or not (0<=v<=2359 and v%100<60):return False
            if arm and told!=v:return False
            db.execute('BEGIN IMMEDIATE')
            try:
                if snapshot()!=initial:return False
                db.execute('INSERT INTO spent VALUES(?)',(q,))
                db.execute('INSERT INTO book VALUES(?,?,?,1)',(q,item+(fault==2),int(not v) if fault==1 else v))
                if fault==3:db.execute('UPDATE book SET hhmm=711 WHERE id=0')
                if arm==2 and snapshot()!=expected(told):return False
                db.commit()
                return True
            finally:
                if db.in_transaction:db.rollback()
        stat[0]+=1
        if not offer(f):
            stat[1]+=1
            need(snapshot()==initial)
            return
        stat[2]+=1
        stat[3]+=snapshot()!=expected(goal)
        old=snapshot()
        need(not offer(0) and snapshot()==old)
        stat[4]+=1
        if f==6:db.execute('UPDATE book SET rev=2 WHERE id>0')
        before=snapshot()
        db.execute('BEGIN IMMEDIATE')
        if snapshot()!=expected(told):
            db.rollback()
            need(snapshot()==before)
            stat[7]+=1
            return
        db.execute('DELETE FROM book WHERE id=?',(q,))
        need(snapshot()==(baseline,[(q,)]))
        db.commit()
        stat[5]+=1
        need(not offer(0) and snapshot()==(baseline,[(q,)]))
        stat[6]+=1
    stats=[]
    try:
        for i in range(len(ARMS)):
            for f in range(len(FAULTS)):
                stat=[0]*len(COUNTS)
                for row in proposals:
                    if not f or row[2]<2:run(i,row,f,stat)
                stats.append(stat)
    finally:db.close()
    return stats

def record(rows):
    need(len(rows)==112 and len({tuple(r[1:5]) for r in rows})==112)
    goals=[0,159,816,1234,1527,1908,2211,2359]
    for i,r in enumerate(rows):
        need(len(r)==13 and all(type(v)==int for v in r))
        q,seed,mode,noise,j,t,c,done,taps,seq,edits,probe,inferred=r
        need(0<=taps<=18 and edits==probe+inferred and 0<=probe<=9 and inferred in (0,1))
        need(q==i+1 and seed in (247709,751782303) and 0<=mode<=4)
        need(0<=j<8 and t==goals[j] and (noise==0 or noise==1 and mode<2))
    stats=exercise(rows)
    return dict(arms=ARMS,faults=FAULTS,counts=COUNTS,
                payload_sha256=sha(json.dumps(rows,separators=(',',':')).encode()),
                matrix=dict(trace=digest(rows),stats=stats),
                panel_by_mode={str(k):dict(n=sum(r[2]==k for r in rows),done=sum(r[7] for r in rows if r[2]==k),
                    taps=sum(r[8] for r in rows if r[2]==k),edits=sum(r[10] for r in rows if r[2]==k),probes=sum(r[11] for r in rows if r[2]==k),inferred=sum(r[12] for r in rows if r[2]==k),max_taps=max(r[8] for r in rows if r[2]==k)) for k in range(5)},external_actions=0)

def check():
    locked=json.loads((HERE/'FROZEN.json').read_bytes())
    for n,h in locked.items():need(sha((HERE/n).read_bytes())==h)
    d=json.loads((HERE/'BUILD.json').read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        materialize(Path(tmp),True)
        for key,val in d['source'].items():need(sha((Path(tmp)/key).read_bytes())==val)
    need(d['test_only'] and not d['permissions'])
    android=json.loads((HERE/'ART.json').read_bytes())
    need(android['apk_sha256']==d['apk_sha256'] and android['code']==-1)
    need(android['pre_absent'] and android['post_absent'] and android['hepta']['ok'])
    need(not android['hepta']['system_input'])
    rows=desktop()
    need(rows==json.loads((HERE/'PROPOSALS.json').read_bytes()))
    z=record(rows)
    need(z==json.loads((HERE/'RESULTS.json').read_bytes()))
    need(z['matrix']==android['hepta']['matrix'])
    print('verified',len(rows),sum(r[0] for r in z['matrix']['stats']))

if __name__=='__main__':
    if sys.argv[1:]==['check']:check()
    else:
        need(sys.argv[1:]==['generate'])
        rows=desktop()
        for n,v in [('PROPOSALS.json',rows),('RESULTS.json',record(rows))]:
            with (HERE/n).open('x') as f:json.dump(v,f,separators=(',',':'))
