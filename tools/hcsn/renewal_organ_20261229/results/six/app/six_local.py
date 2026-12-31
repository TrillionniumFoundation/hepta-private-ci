"""Local-only AWT plus private SQLite test. No system event injection."""
import sys,subprocess,sqlite3,json,time,tempfile,hashlib,os
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import six_score as host
from six_pack import PHASES

def read_db(folder):
    db=sqlite3.connect((Path(folder).resolve()/'actions.db').as_uri()+'?mode=ro',uri=True)
    try:
        host.need(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)])
        raw=''.join(f'{i}|{v}|{s}\n'for i,v,s in db.execute('SELECT id,v,seq FROM picks ORDER BY id'))
        return hashlib.sha256(raw.encode('ascii')).hexdigest()
    finally:db.close()

def sqlite():
    db=sqlite3.connect('actions.db')
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS picks(id INTEGER PRIMARY KEY,v INTEGER NOT NULL,seq TEXT NOT NULL)')
    for line in sys.stdin:
        op,*args=line.split();response=''
        if op=='FINISH':
            db.close();print('OK'+read_db('.'),flush=True);return
        row=int(args[0])
        if op=='GET':
            found=db.execute('SELECT v,seq FROM picks WHERE id=?',(row,)).fetchone()
            if found:response=str(found[0])+found[1]
        else:
            v=int(args[1]);seq=args[2]
            host.need(seq.isascii() and seq.isdecimal() and len(seq)==8)
            host.need(op=='NEXT' or (op=='ROLL' and v==2))
            if v==0:res=db.execute('INSERT INTO picks(id,v,seq) VALUES(?,1,?)',(row,seq))
            elif v==1:res=db.execute("UPDATE picks SET v=2 WHERE id=? AND v=1 AND seq=?",(row,seq))
            elif v==2:res=db.execute("UPDATE picks SET v=3,seq='' WHERE id=? AND v=2 AND seq=?",(row,seq))
            else:raise ValueError('state')
            host.need(res.rowcount==1)
            if op=='ROLL':db.rollback()
            else:db.commit()
        print('OK'+response,flush=True)
    raise ValueError('incomplete sequence')

def run(fixture):
    """Returns private logs, stage times and javac time, after independent validation."""
    fixture=Path(fixture).resolve()
    _,expected,_,_=host.expect(fixture)
    with tempfile.TemporaryDirectory(prefix='six_awt_') as td:
        def jvm(*args):
            p=subprocess.run(['java','-Xmx256m','-Djava.awt.headless=true','-Duser.home='+td,'-Djava.io.tmpdir='+td,*args],
                cwd=td,text=True,stdout=subprocess.PIPE,check=True,timeout=600)
            return p.stdout
        names=['SixBoard','SixSight','SixFlow','SixDesktop']
        start=time.perf_counter()
        jvm(str(HERE/'BuildLocal.java'),'-encoding','UTF-8','-d',td,*(str(HERE/(n+'.java'))for n in names))
        compile_time=time.perf_counter()-start
        d={};dur={}
        for stage in PHASES:
            start=time.perf_counter()
            raw=jvm('-cp',td,'org.hepta.sixpanel.SixDesktop',stage,str(fixture/'packet.bin'),
                    str(fixture/'order.bin'),sys.executable,str(HERE/'six_local.py'))
            d[stage]=dict(x.split('=',1)for x in raw.splitlines())
            host.need(read_db(td)==d[stage]['state'])
            if stage=='ingest':
                host.need(read_db(td)==host.dbhash(expected,1))
                # Controlled loss of an isolated writer after a real uncommitted UPDATE.
                child=subprocess.run([sys.executable,'-I','-B','-c',
                 "import sqlite3,os;d=sqlite3.connect('actions.db');d.execute('PRAGMA cache_size=1');"
                 "d.execute('BEGIN IMMEDIATE');c=d.execute('UPDATE picks SET v=2 WHERE v=1');"
                 "os._exit(84 if c.rowcount>0 and d.in_transaction else 99)"],cwd=td,timeout=15)
                host.need(child.returncode==84)
                # An ordinary writer open allows SQLite to replay any hot rollback journal.
                recover=sqlite3.connect(Path(td)/'actions.db')
                try:host.need(recover.execute('SELECT count(*) FROM picks WHERE v=1').fetchone()==(len(expected),))
                finally:recover.close()
                host.need(read_db(td)==host.dbhash(expected,1))
            dur[stage]=time.perf_counter()-start
        host.verify(fixture,d,False)
        return d,dur,compile_time
if __name__=='__main__':
    if sys.argv[1]=='sqlite':sqlite()
    else:
        d,t,c=run(sys.argv[1])
        report=host.verify(sys.argv[1],d,False)
        report.update(stage_seconds=t,javac_seconds=c,writer_exit_before_commit='pending_preserved')
        print(json.dumps(report,sort_keys=True,indent=1))
