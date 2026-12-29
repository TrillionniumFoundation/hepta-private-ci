"""Local two-frame changeover. Use the same database for payload and history retention."""
from pathlib import Path
from contextlib import closing
import json,sqlite3,sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify as m
from verify import check,sha,identity,pack

def slices(plan,raw):
    check(len(raw)==plan['size'] and sha(raw)==plan['frame'],'declared frame')
    for p in plan['parts']:
        o,n=p['offset'],p['length']
        chunk=raw[o:o+n]
        check(len(chunk)==n and sha(chunk)==p['sha256'],'member')
        yield p,chunk

def reference(plan,raw,f):
    check(sha(raw)==f['sha'] and len(raw)==plan['size']==f['length'],'other frame')
    out=json.loads(pack(plan))
    out.update(receipt='local-reference-only',frame=f['sha'])
    for item in out['parts']:
        off=item['offset']
        item['sha256']=sha(raw[off:off+item['length']])
        item['member']='local-'+item['sha256']
    return out

def stage(db,plan,raw):
    for item,data in slices(plan,raw):
        with m.transaction(db):
            db.execute('INSERT OR IGNORE INTO content VALUES(?,?)',(item['sha256'],data))
            check(fetch(db,item)==data,'reload')
        m.stage(db,plan,item)

def fetch(db,item):
    data,=db.execute('SELECT bytes FROM content WHERE digest=?',(item['sha256'],)).fetchone()
    check(len(data)==item['length'] and sha(data)==item['sha256'],'stored bytes')
    return data

def read(db,group=None):
    gen,ref,items=m.view(db,group)
    return gen,ref,b''.join(fetch(db,i) for i in items)

def reopen(path,gen,plan,saved):
    output=subprocess.check_output([sys.executable,'-ISBO',__file__,'--export',str(path)])
    check(len(output)==plan['size'] and sha(output)==plan['frame'],'independent export')
    with saved.open('xb')as f:f.write(output)
    return {'generation':gen,'plan':identity(plan),'frame':sha(output),'length':len(output)}

def run(original,first,d):
    _,a=m.plans()
    manifest=(original/'manifest.json').read_bytes()
    check(sha(manifest)==a['manifest'],'manifest')
    meta=json.loads(manifest)
    raw=(original/'model.bin').read_bytes()
    check(sha(raw)==meta['data'],'source')
    f=meta['frames'][1]
    check(f['fold']==1 and f['offset']==a['size'],'reference layout')
    rb=raw[f['offset']:f['offset']+f['length']]
    b=reference(a,rb,f)
    ra=first.read_bytes()
    check(ra==raw[:a['size']],'receiver equals original')
    dbpath=d/'catalog.sqlite'
    check(not dbpath.exists(),'fresh path')
    with closing(m.connect(dbpath,True))as w:
        w.execute('CREATE TABLE content(digest TEXT PRIMARY KEY, bytes BLOB NOT NULL)')
        stage(w,b,rb)
        check(m.publish(w,0,b,'reference')==(1,True),'initial')
        stage(w,a,ra)
        stage(w,a,ra)
        check(m.view(w)==m.expected(1,b),'no implicit activation')
    exports=[reopen(dbpath,1,b,d/'1.bin')]
    held=[]
    for i,(source,to,rq) in enumerate([(b,a,'accept'),(a,b,'return'),(b,a,'adopt')],1):
        with closing(m.connect(dbpath))as w,closing(m.connect(dbpath))as old,closing(m.connect(dbpath))as cur:
            old.execute('BEGIN')
            chunks=[read(old,0)]
            def mid():
                chunks.append(read(old,1))
                check(read(cur)==(i,identity(source),[ra,rb][i%2]),'old visible')
                check(read(w)==(i+1,identity(to),[rb,ra][i%2]),'pending whole frame')
            check(m.publish(w,i,to,rq,mid)==(i+1,True),'activate')
            chunks.append(read(old,2))
            check({(g,r)for g,r,z in chunks}=={(i,identity(source))},'stable selection')
            x=b''.join(z for g,r,z in chunks)
            check(sha(x)==source['frame'],'pinned payload')
            check(read(cur)==(i+1,identity(to),[rb,ra][i%2]),'fresh whole frame')
            old.commit()
            check(read(old)==read(cur),'reader refresh')
            held.append([i,[len(y[-1])for y in chunks],sha(x),sha(read(cur)[2])])
            check(m.publish(w,1,a,'accept')==(2,False),'receipt replay')
            check(m.view(w)==m.expected(i+1,to),'replay inert')
            rows=w.execute('SELECT count(*),sum(length(bytes)) FROM content').fetchone()
        exports.append(reopen(dbpath,i+1,to,d/(str(i+1)+'.bin')))
    return dict(exports=exports,held=held,unique=rows)

if __name__=='__main__':
    if sys.argv[1]=='--export':
        with closing(sqlite3.connect(Path(sys.argv[2]).resolve().as_uri()+'?mode=ro',uri=True))as conn:
            conn.execute('BEGIN')
            sys.stdout.buffer.write(read(conn)[2])
    else:
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
