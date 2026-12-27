"""Consent-group checkpoint. Persist no event payload log, no old coefficients."""
from pathlib import Path
from hashlib import sha256
from collections import defaultdict
import json,sqlite3,sys,os
D=Path(__file__).resolve().parent
OLD=D.parent/'agent_replica'
for f,h in {'common.py':'f594d6cb8b6f035841d6eb3661a7a792b6284710581ecf694cffb499cb55e4d7',
            'worker.py':'c3d432a8b2ad3cf128669d09c73b0abf696a9ecb4315b92579c8ee0a6fb32700'}.items():
    if sha256((OLD/f).read_bytes()).hexdigest()!=h:raise ValueError('replica source')
sys.path.insert(0,str(OLD))
from common import EPOCH,EPOCH_KEY,digest,pack,need,fit,identity,outcomes,row_check
from worker import new,delta,head

def sha(s):
    return type(s)==str and len(s)==64 and not set(s)-set('0123456789abcdef')

def commit_group(tag,values):
    # Rows ordered by immutable decision. No aggregate slope or feature in a mark.
    need(sha(tag) and type(values)==list and bool(values),'group')
    indexes=[]
    for k,x,y in values:
        need(sha(k),'key')
        row_check([tag,x,y])
        indexes.append(k)
    need(indexes==sorted(set(indexes)),'canonical group')
    return [len(values),digest([EPOCH_KEY,tag,values])]

def marker(rev,groups,retired):
    return dict(epoch=EPOCH_KEY,rev=rev,groups={g:commit_group(g,rows)
                   for g,rows in groups.items()},retired=sorted(retired))

def validate(m):
    need(set(m)=={'epoch','rev','groups','retired'} and m['epoch']==EPOCH_KEY,'marker fields')
    need(type(m['rev'])==int and m['rev']>=0,'revision')
    need(type(m['groups'])==dict and
         all(sha(g) and type(c)==int and c>0 and sha(h) for g,(c,h) in m['groups'].items()),'digest')
    need(all(sha(b) for b in m['retired']) and m['retired']==sorted(set(m['retired'])) and
         not set(m['groups']).intersection(m['retired']),'retirement')
    return True

def rows_of(db):
    groups=defaultdict(list)
    for g,k,x,y in db.execute('SELECT grp,decision,x,y FROM live ORDER BY grp,decision'):
        groups[g].append([k,x,y])
    return dict(groups)

def status(db):
    m=json.loads(db.execute('SELECT mark FROM current WHERE id=1').fetchone()[0])
    validate(m)
    rows=rows_of(db)
    for tag,r in rows.items():
        need(commit_group(tag,r)==m['groups'].get(tag),'contradictory row group')
    missing=sorted(m['groups'].keys()-rows.keys())
    z=new()
    for g,r in rows.items():
        for k,x,y in r:
            item=[g,x,y]
            z['rows'][k]=item
            delta(z,item,1)
    h=None if missing else head(z)
    hist=db.execute('SELECT COUNT(*) FROM history').fetchone()[0]
    return dict(rev=m['rev'],root=digest(m),ready=not missing,missing=missing,n=len(z['rows']),
                decision_set=digest(sorted(z['rows'].items())),live_groups=len(rows),history=hist,
                revoked=len(m['retired']),head=h,outputs=outcomes(h))

class Compact:
    def __init__(self,path):
        self.db=sqlite3.connect(path,isolation_level=None)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS live(grp TEXT, decision TEXT PRIMARY KEY, x INTEGER, y INTEGER);
          CREATE TABLE IF NOT EXISTS current(id INTEGER PRIMARY KEY,mark TEXT);
          CREATE TABLE IF NOT EXISTS history(rev INTEGER PRIMARY KEY,digest TEXT);
        ''')
        self.db.execute('INSERT OR IGNORE INTO current VALUES(1,?)',(pack(marker(0,{},set())),))
        status(self.db)
    def current(self):
        return json.loads(self.db.execute('SELECT mark FROM current WHERE id=1').fetchone()[0])
    def install(self,m):
        # A trusted current revision can skip lost publications. Superseded and
        # withdrawn groups leave the logical tables before any new samples arrive.
        validate(m)
        old=self.current()
        if m['rev']<old['rev']:return dict(result='stale')
        if m['rev']==old['rev']:
            return dict(result='duplicate' if m==old else 'conflict')
        if not set(old['retired'])<=set(m['retired']):return dict(result='tombstone_lost')
        if not (old['groups'].keys()-m['groups'].keys())<=set(m['retired']):
            return dict(result='unexplained_removal')
        removed=0
        for tag,v in old['groups'].items():
            if m['groups'].get(tag)!=v:
                removed+=self.db.execute('DELETE FROM live WHERE grp=?',(tag,)).rowcount
        self.db.execute('INSERT INTO history VALUES(?,?)',(m['rev'],digest(m)))
        self.db.execute('UPDATE current SET mark=? WHERE id=1',(pack(m),))
        return dict(result='installed',removed=removed)
    def receive(self,packet):
        m=self.current()
        g=packet['tag']
        if g in m['retired']:return 'retired'
        if packet['anchor']!=digest(m):return 'wrong_revision'
        if g not in m['groups']:return 'not_in_scope'
        rows=packet['rows']
        if commit_group(g,rows)!=m['groups'][g]:return 'wrong_commitment'
        existing=rows_of(self.db).get(g)
        if existing is not None:return 'duplicate' if existing==rows else 'conflict'
        keys={k for k, in self.db.execute('SELECT decision FROM live')}
        if any(k in keys for k,_,_ in rows):return 'duplicate_key'
        self.db.executemany('INSERT INTO live VALUES(?,?,?,?)',[(g,*r) for r in rows])
        return 'filled'
    def begin(self,m):
        self.db.execute('BEGIN IMMEDIATE')
        changed=self.install(m)
        return dict(**changed,status=status(self.db))
    def commit(self):
        need(self.db.in_transaction,'prepared')
        self.db.commit()
        return status(self.db)
    def fill(self,packet):
        self.db.execute('BEGIN IMMEDIATE')
        reason=self.receive(packet)
        result=status(self.db)
        self.db.commit()
        return dict(reason=reason,status=result)
    def publish(self,groups,retired):
        m=marker(self.current()['rev']+1,groups,retired)
        z=self.begin(m)
        need(z['result']=='installed','authority update')
        for g in z['status']['missing']:
            rc=self.receive(dict(tag=g,anchor=digest(m),rows=groups[g]))
            need(rc=='filled','authority update group')
        need(self.commit()['ready'],'all groups')
        return m
    def packet(self,tag):
        m=self.current()
        need(tag in m['groups'] and tag not in m['retired'],'no retired distribution')
        return dict(tag=tag,anchor=digest(m),rows=rows_of(self.db)[tag])

def independent_audit(path,removed):
    """Read every application table from a separate read-only SQLite connection."""
    db=sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True,isolation_level=None)
    try:
        db.execute('BEGIN')
        need(db.execute('PRAGMA quick_check').fetchall()==[('ok',)],'sqlite integrity')
        names={n for n, in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        need(names=={'current','history','live'},'extra application table')
        app={name:db.execute('SELECT * FROM '+name).fetchall() for name in sorted(names)}
        need(len(app['current'])==1 and app['current'][0][0]==1,'metadata')
        m=json.loads(app['current'][0][1])
        validate(m)
        hist=dict(app['history'])
        need(all(type(k)==int and sha(x) for k,x in hist.items()),'history shape')
        if m['rev']:need(max(hist)==m['rev'] and hist[m['rev']]==digest(m),'tip')
        raw=pack(app)
        # Decision keys are high-cardinality labels of specific withdrawn examples.
        # This checks logical records, not released pages or file-system bytes.
        need(all(k not in raw for k in removed),'removed identifier remains')
        need(not any(g in m['retired'] for g,k,x,y in app['live']),'retired group remains')
        check=status(db)
        need(check['n']==len(app['live']),'count')
        return check
    finally:db.close()

def child(path):
    w=Compact(path)
    print(pack(dict(pid=os.getpid(),state=status(w.db))),flush=True)
    for line in sys.stdin:
        q=json.loads(line)
        k=q['op']
        if k=='stage':response=w.begin(q['mark'])
        elif k=='commit':response=w.commit()
        elif k=='fill':response=w.fill(q['packet'])
        elif k in ('crash_before','crash_after'):
            need(w.db.in_transaction,'no staged transaction')
            if k=='crash_after':w.commit()
            os._exit(42 if k=='crash_before' else 43)
        elif k=='stop':
            need(not w.db.in_transaction,'pending')
            w.db.close()
            return
        elif k=='status':
            need(not w.db.in_transaction,'pending')
            response=status(w.db)
        else:raise ValueError('bad operation')
        print(pack(response),flush=True)

if __name__=='__main__':child(Path(sys.argv[1]))
