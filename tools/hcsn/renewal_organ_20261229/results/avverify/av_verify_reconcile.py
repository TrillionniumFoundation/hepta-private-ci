"""Terminal-only removal of stale private previews following an early Rust
withdrawal. This synthetic experiment can only remove local data. It cannot
issue a grant, create a preview, or rewrite the Rust owner on recovery."""
from pathlib import Path
import sys,os,tempfile,json,time,struct,hashlib,fcntl,subprocess,sqlite3
from contextlib import closing
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[name]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_joint_check as trial
from av_joint_check import draft,must
import av_verify_store as store

EVENT=74
def cleanup(db,path,rows,g,stop):
    # Verify terminal status via the pinned Rust code; require the exact same
    # state after taking the process-shared lock. No stale generation cleanup.
    snap=draft.image(path)
    r=draft.ok(path,rows,g,'status',state='Withdrawn')
    must(not r['approval'] and r['stage']==3 and not r['visible_rows'] and r['generation']==g)
    with (path/'owner').open('rb')as owner:
        fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
        must(snap==draft.image(path))
        records=owner.read()
        must(len(records)%EVENT==0 and records[-EVENT]==ord('X') and records[-2*EVENT]==ord('C'))
        # Terminal X must be a single successor of the previously committed C.
        # All files except the appended owner record must be unchanged. This
        # reconstructs the old digest for deletion only, never a live lease.
        previous=dict(snap)
        previous['owner']=hashlib.sha256(records[:-EVENT]).digest()
        with closing(store.connect(db))as c:
            c.execute('BEGIN IMMEDIATE')
            phase,d,n,commits=c.execute(
                'SELECT phase,digest,n,commits FROM receipts WHERE g=?',(g,)).fetchone()
            values=[]
            for tab in ['pending','visible']:
                values.append(c.execute('SELECT i,category,quantity,movie FROM '+tab+
                                       ' WHERE g=? ORDER BY i',(g,)).fetchall())
            if phase=='revoked':
                must(not any(values))
                c.execute('ROLLBACK')
                return 'already'
            must(phase in ('prepared','shown')and commits==int(phase=='shown'))
            must(len(values[commits])==n and not values[1-commits])
            h=hashlib.sha256(b'HCSN-offline-private-projection-v1')
            h.update(struct.pack('>II',g,n))
            for k,v in sorted(previous.items()):h.update(k.encode());h.update(v)
            last=-1
            for i,category,quantity,movie in values[commits]:
                must(last<i<120 and list(rows[i])==[category,quantity]);last=i
                h.update(struct.pack('>HBBI',i,category,quantity,len(movie)));h.update(movie)
            must(h.digest()==d)
            for table in ('pending','visible'):c.execute('DELETE FROM '+table+' WHERE g=?',(g,))
            c.execute("UPDATE receipts SET phase='revoked' WHERE g=?",(g,))
            if stop=='before':store.barrier(stop)
            c.execute('COMMIT')
            if stop=='after':store.barrier(stop)
            return 'removed'
def clean_call(db,path,rows,g,mode='go'):
    p=subprocess.Popen([sys.executable,'-I','-B',__file__,'--cleanup',str(db),str(path),str(g),mode],
          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        p.stdin.write(json.dumps(rows,separators=(',',':')).encode());p.stdin.close();p.stdin=None
        with store.selectors.DefaultSelector()as sel:
            sel.register(p.stdout,store.selectors.EVENT_READ);must(sel.select(45))
            resp=json.loads(p.stdout.readline())
        if mode!='go':
            must(resp=={'barrier':mode})
            draft.denied(path,rows,g,'status','','writer_busy')
            p.kill();p.communicate(timeout=10)
            must(p.returncode==-9);return 'killed'
        _,err=p.communicate(timeout=10);must(p.returncode==0 and not err)
        return resp['result']
    finally:
        if p.poll()is None:p.kill();p.communicate(timeout=10)
def run(root,elf,flag):
    must(flag=='--synthetic-local-reconciliation')
    frozen=json.loads((ROOT/'av_joint_lock.json').read_bytes())
    must(frozen['engine']==trial.digest(root/'hia_q38.py') and frozen['native']==trial.digest(elf))
    sys.path.insert(0,str(root));from hia_q38 import CarryNative
    h=CarryNative(elf);tic=time.perf_counter()
    rows=[[2,2]for _ in range(120)]
    movie=trial.produce((2,2),trial.ink.Strap(h),trial.make_bank(h,True))[-1]
    data=[(0,2,2,movie)]
    report=[]
    with draft.temporary()as path,tempfile.TemporaryDirectory(prefix='av-visibility-',dir=ROOT)as tmp:
        db=Path(tmp)/'trial.sqlite'
        store.bootstrap(db)
        for g in (1,2,3):
            shown=int(g>=2)
            with trial.grant(path,rows,g,{})as lease:
                with lease.hold():store.prepare(db,lease,data)
                if shown:must(store.invoke(db,path,rows,g,'resume')=='new')
                initial=store.snapshots(db,g)
                must(initial==['shown' if shown else 'prepared',1,shown,1-shown,shown])
                must(clean_call(db,path,rows,g)=='refused')
            snap=draft.image(path)
            must(store.invoke(db,path,rows,g,'resume')=='refused')
            must(clean_call(db,path,draft.changed(rows),g)=='refused')
            must(store.snapshots(db,g)==initial)
            if g==3:
                # A deliberately corrupted disposable test receipt must not
                # cause a blind purge. No edits to the Rust owner.
                with closing(store.connect(db))as c:
                    c.execute('UPDATE receipts SET digest=zeroblob(32) WHERE g=?',(g,))
                must(clean_call(db,path,rows,g)=='refused'and store.snapshots(db,g)==initial)
                must(clean_call(db,path,rows,2)=='refused')
                must(draft.image(path)==snap)
                break
            must(clean_call(db,path,rows,g,'before')=='killed'and store.snapshots(db,g)==initial)
            must(clean_call(db,path,rows,g,'after')=='killed')
            must(clean_call(db,path,rows,g)=='already')
            final=store.snapshots(db,g)
            must(final==['revoked',1,shown,0,0]and draft.image(path)==snap)
            must(store.invoke(db,path,rows,g,'resume')=='refused')
            report.append(dict(start=initial,final=final,retry_unchanged=True,
                live_denied=True,changed_input_denied=True,kills=2,owner_unchanged=True))
    return dict(trials=report,stale_terminal_denied=True,corrupt_receipt_denied=True,
        malformed_trial_residual_until_fixture_close=1,external_actions=0,seconds=time.perf_counter()-tic)
if __name__=='__main__':
    if sys.argv[1]=='--cleanup':
        _,_,db,path,g,mode=sys.argv
        try:
            rows=draft.validate(json.loads(sys.stdin.buffer.read(4096)))
            result=cleanup(Path(db),Path(path),rows,int(g),mode)
        except (ValueError,RuntimeError,OSError,sqlite3.Error,TypeError,IndexError,KeyError):
            result='refused'
        print(json.dumps(dict(result=result)))
    else:print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),sort_keys=True,indent=2))