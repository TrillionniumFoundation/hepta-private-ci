"""Run four entirely separate headless AWT/JVM and sqlite3/Python processes."""
import sys,subprocess,sqlite3,json,time,tempfile,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent

def sqlite():
    db=sqlite3.connect('actions.db')
    db.execute('CREATE TABLE IF NOT EXISTS picks(id INTEGER PRIMARY KEY,v INTEGER NOT NULL,seq TEXT NOT NULL)')
    for line in sys.stdin:
        op,*args=line.split()
        response=''
        if op=='FINISH':
            db.close()
            ro=sqlite3.connect('file:actions.db?mode=ro',uri=True)
            assert ro.execute('PRAGMA integrity_check').fetchone()==('ok',)
            checked=''.join(f'{i}|{v}|{s}\n'for i,v,s in ro.execute('SELECT id,v,seq FROM picks ORDER BY id'))
            ro.close()
            print('OK'+hashlib.sha256(checked.encode('ascii')).hexdigest(),flush=True)
            return
        row=int(args[0])
        if op=='GET':
            found=db.execute('SELECT v,seq FROM picks WHERE id=?',(row,)).fetchone()
            if found:response=str(found[0])+found[1]
        else:
            seq=args[1]
            assert set(seq)<=set('0123') and len(seq)in (4,5)
            if op=='SAVE':res=db.execute('INSERT INTO picks(id,v,seq) VALUES(?,1,?)',(row,seq))
            elif op in ('ROLL','UNDO'):
                res=db.execute("UPDATE picks SET v=2,seq='' WHERE id=? AND v=1 AND seq=?",(row,seq))
            else:raise ValueError('operation')
            assert res.rowcount==1
            if op=='ROLL':db.rollback()
            else:db.commit()
        print('OK'+response,flush=True)
    raise ValueError('incomplete sequence')

def run(fixture,outfile=None):
    with tempfile.TemporaryDirectory()as td:
        def jvm(*args):
            result=subprocess.run(['java','-Djava.awt.headless=true','-Duser.home='+td,'-Djava.io.tmpdir='+td,*args],
                cwd=td,text=True,stdout=subprocess.PIPE,check=True,timeout=60)
            return result.stdout
        items=['Grid','GridDesktop','PaletteBoard','PanelSight','PanelFlow','ActionDesktop']
        start=time.perf_counter()
        jvm(str(HERE/'BuildLocal.java'),'-encoding','UTF-8','-d',td,*(str(HERE/(n+'.java'))for n in items))
        compile_time=time.perf_counter()-start
        d={};dur={}
        for stage in ('ingest','interrupt','undo','read'):
            t=time.perf_counter()
            raw=jvm('-cp',td,'org.hepta.chromaread.ActionDesktop',stage,str(fixture/'packet.bin'),
                    str(fixture/'order.bin'),sys.executable,str(HERE/'action_local.py'))
            d[stage]=dict(x.split('=',1)for x in raw.splitlines())
            dur[stage]=time.perf_counter()-t
        if outfile:Path(outfile).write_text(json.dumps(d))
        return d,dur,compile_time

if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    if sys.argv[1]=='sqlite':sqlite()
    else:
        sys.path.insert(0,str(HERE))
        from action_score import verify
        folder=Path(sys.argv[1]).resolve()
        d,r,c=run(folder)
        result=verify(json.loads((folder/'blind.json').read_bytes()),d,android=False)
        result.update(process_seconds=r,compile_seconds=c)
        print(json.dumps(result,sort_keys=True,indent=1))
