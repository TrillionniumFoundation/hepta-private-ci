"""Private local sheet state. Only JSON actions from sheet_demo.py, never SQL from data."""
import json,os,sqlite3,sys
from pathlib import Path
class Rejected(ValueError):pass
def need(ok):
    if not ok:raise Rejected()
def cellset(a,r,c):
    need(type(a)is list)
    live=set()
    for p in a:
        need(type(p)is list and len(p)==2)
        i,j=p
        need(type(i)is int and type(j)is int and 0<=i<r and 0<=j<c)
        live.add((i,j))
    return live
def encode(a):
    return json.dumps(a,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def view(db):
    out=[]
    for id,table,version,origin,mode,cells,prompt in db.execute(
        'SELECT g.id,g.grid,s.v,s.t,s.op,s.cells,s.prompt FROM grid g JOIN state s ON s.id=g.id ORDER BY g.id'):
        grid=json.loads(table)
        base=[str(id),str(version),str(origin),mode,prompt]
        coords=json.loads(cells)
        for i,j in coords:
            out.append(base+[str(i),str(j),grid[0][j],grid[i+1][j]])
        if not coords:out.append(base+['','','',''])
    return out
def step(db,a):
    need(type(a)is list and len(a)==5)
    id,v,op,x,q=a
    need(type(id)is int and type(v)is int and type(q)is str)
    old=db.execute('SELECT g.grid,s.v,s.ack,s.cells,s.op,s.t FROM grid g JOIN state s ON s.id=g.id WHERE s.id=?',(id,)).fetchone()
    need(old and old[1]==old[2]==v)
    tab=json.loads(old[0]);r=len(tab)-1;c=len(tab[0])
    prior=cellset(json.loads(old[3]),r,c)
    origin=old[5]+1
    if op=='SEED':
        need(v==0 and x==[])
        nextset={(i,0)for i in range(min(r,4))}
    elif op=='PROJECT':
        need(v==1 and c>=2 and prior and x==[])
        nextset={(i,1)for i,j in prior if i%2==0}
    elif op=='APPLY':
        nextset=cellset(x,r,c)
        need(nextset)
    elif op=='BLANK':
        need(x==[])
        nextset=set()
    elif op=='UNDO':
        need(v>=2 and old[4]=='BLANK' and x==[] and q=='')
        obj=db.execute('SELECT t,cells,prompt FROM journal WHERE id=? AND v=?',(id,v-1)).fetchone()
        need(obj)
        origin,y,q=obj
        nextset=cellset(json.loads(y),r,c)
    else:raise Rejected()
    removed=prior-nextset;added=nextset-prior
    # Persist changes to the previous live selection, not just an imported snapshot.
    for i,j in removed:
        need(db.execute('DELETE FROM live WHERE id=? AND r=? AND c=?',(id,i,j)).rowcount==1)
    db.executemany('INSERT INTO live VALUES(?,?,?)',((id,i,j)for i,j in added))
    actual=list(db.execute('SELECT r,c FROM live WHERE id=? ORDER BY r,c',(id,)))
    need(actual==sorted(nextset))
    cells=encode(actual)
    need(db.execute('UPDATE state SET v=?,t=?,op=?,cells=?,prompt=? WHERE id=? AND v=? AND ack=?',
                    (v+1,origin,op,cells,q,id,v,v)).rowcount==1)
    db.execute('INSERT INTO journal SELECT id,v,t,op,cells,prompt FROM state WHERE id=?',(id,))
    return len(removed),len(added),len(nextset),int(bool(prior)and not nextset)
def run(path,verb,req):
    write=verb!='review'
    if verb=='create':need(not path.exists())
    else:need(path.is_file())
    with sqlite3.connect(path.as_uri()+('?mode=rwc'if verb=='create'else '?mode=rw'if write else '?mode=ro'),uri=True)as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA foreign_keys=ON')
        if write:db.execute('PRAGMA synchronous=FULL')
        else:db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN IMMEDIATE'if write else 'BEGIN')
        if verb=='create':
            need(req)
            db.execute('CREATE TABLE grid(id INTEGER PRIMARY KEY,grid TEXT NOT NULL)')
            db.execute('CREATE TABLE state(id INTEGER PRIMARY KEY REFERENCES grid(id),v INTEGER,t INTEGER,op TEXT,cells TEXT,prompt TEXT,ack INTEGER)')
            db.execute('CREATE TABLE journal(id INTEGER REFERENCES grid(id),v INTEGER,t INTEGER,op TEXT,cells TEXT,prompt TEXT, PRIMARY KEY(id,v))')
            db.execute('CREATE TABLE live(id INTEGER REFERENCES grid(id),r INTEGER,c INTEGER,PRIMARY KEY(id,r,c))')
            for i,tab in enumerate(req):
                need(len(tab)>1 and len(tab[0])>0 and all(len(r)==len(tab[0])for r in tab))
                db.execute('INSERT INTO grid VALUES(?,?)',(i,encode(tab)))
                db.execute("INSERT INTO state VALUES(?,0,0,'NEW','[]','',0)",(i,))
            return len(req)
        if verb in ('steps','break'):
            need(type(req)is list and req)
            need(not db.execute('SELECT 1 FROM state WHERE v!=ack').fetchone())
            counts=[step(db,a)for a in req]
            if verb=='break':os._exit(73)
            return [sum(x) for x in zip(*counts)]
        if verb=='current':
            return list(db.execute('SELECT id,v,t,op,prompt,cells FROM state ORDER BY id'))
        if verb=='ack':
            need(db.execute('SELECT 1 FROM state WHERE v!=ack').fetchone())
            need(req==view(db))
            return db.execute('UPDATE state SET ack=v WHERE v!=ack').rowcount
        if verb=='review':
            need(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)])
            need(not db.execute('SELECT 1 FROM state WHERE v!=ack').fetchone())
            need(req==view(db))
            pending=list(db.execute('SELECT id,v,cells FROM state'))
            for i,v,cells in pending:
                need(db.execute('SELECT COUNT(*) FROM journal WHERE id=?',(i,)).fetchone()[0]==v)
                need(encode(list(db.execute('SELECT r,c FROM live WHERE id=? ORDER BY r,c',(i,))))==cells)
            return len(pending)
        raise Rejected()
if __name__=='__main__':
    os.umask(0o077)
    try:
        out=run(Path(sys.argv[1]).resolve(),sys.argv[2],json.loads(sys.stdin.buffer.read()))
    except Rejected:sys.exit(65)
    print(encode(out))
