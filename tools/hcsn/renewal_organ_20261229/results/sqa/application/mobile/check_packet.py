"""A separate CPU/SQLite compatibility check. Does not access Android."""
import gzip,json,hashlib,sqlite3,struct,sys,tempfile
from pathlib import Path
def need(x):
    if not x:raise ValueError('packet or snapshot')
def run(p):
    x=(p/'wire.bin').read_bytes();m=json.loads((p/'handoff.json').read_bytes())
    need(hashlib.sha256(x).hexdigest()==m['wire'])
    z=gzip.decompress(x)
    need(z.startswith(b'CAL1'));k=4;rows=[]
    for i in range(m['rows']):
        shape=z[k:k+3];r,c,t=shape
        need(1<=r<=30 and 1<=c<=10 and 1<=t<=8)
        k+=3;l=(r*c+7)//8
        a=z[k:k+l];b=z[k+l:k+2*l];k+=2*l
        need(len(a)==len(b)==l)
        for u in [a,b]:need(int.from_bytes(u,'little')<2**(r*c))
        rows.append((i,shape,a,b))
    need(k==len(z))
    with tempfile.TemporaryDirectory(prefix='private-sqa-binary-')as d:
        f=Path(d)/'probe'
        def check(tag):
            h=hashlib.sha256()
            with sqlite3.connect(f.as_uri()+'?mode=ro',uri=True)as conn:
                for i,shape,v,bits in conn.execute('SELECT id,shape,version,sel FROM p ORDER BY id'):
                    h.update(i.to_bytes(2,'big')+shape+bytes([v])+bits)
            need(h.hexdigest()==m[tag])
        with sqlite3.connect(f)as conn:
            conn.execute('CREATE TABLE p(id INTEGER PRIMARY KEY, shape BLOB, version INTEGER, sel BLOB, prior BLOB)')
            conn.executemany('INSERT INTO p VALUES(?,?,0,?,?)',((i,s,a,a)for i,s,a,b in rows))
        check('baseline')
        with sqlite3.connect(f)as conn:
            for i,shape,a,b in rows:
                if a!=b:
                    need(conn.execute('UPDATE p SET version=1,sel=? WHERE id=? AND version=0 AND sel=?',(b,i,a)).rowcount==1)
        check('edited')
        with sqlite3.connect(f)as conn:
            need(conn.execute('UPDATE p SET version=2,sel=prior WHERE version=1').rowcount==m['revisions'])
        check('undo')
    return dict(cpu_only=True,turns=len(rows),changed=m['revisions'],three_snapshot_identities=True,
             count_initial=sum(int.from_bytes(z[2],'little').bit_count()for z in rows),
             count_edited=sum(int.from_bytes(z[3],'little').bit_count()for z in rows))
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True))
