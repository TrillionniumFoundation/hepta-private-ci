"""Separate synthetic regression for a one-row private movie and revocation.
Does not load FSDD, Fashion-MNIST, predictions, real appliances or accounts.
"""
from pathlib import Path
import sys,os,tempfile,json,time
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[name]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_joint_check as trial
from av_joint_check import draft,must
import av_verify_store as store
from contextlib import closing
def run(root,elf,flag):
    must(flag=='--synthetic-local-recovery')
    frozen=json.loads((ROOT/'av_joint_lock.json').read_bytes())
    must(frozen['engine']==trial.digest(root/'hia_q38.py') and frozen['native']==trial.digest(elf))
    sys.path.insert(0,str(root));from hia_q38 import CarryNative
    h=CarryNative(elf);tic=time.perf_counter()
    rows=[[2,2]for _ in range(120)]
    movie=trial.produce((2,2),trial.ink.Strap(h),trial.make_bank(h,True))[-1]
    data=[(0,2,2,movie)]
    with draft.temporary()as path,tempfile.TemporaryDirectory(prefix='av-visibility-',dir=ROOT)as tmp:
        db=Path(tmp)/'trial.sqlite'
        store.bootstrap(db);a={}
        with trial.grant(path,rows,1,a)as lease:
            smoke=store.exercise(db,lease,rows,data)
        must(store.invoke(db,path,rows,1,'resume')=='refused')
        # A second generation has a prepared but uncommitted payload. Retire
        # only the Rust authority here, then attempt a fresh authorized open.
        with trial.grant(path,rows,2,{})as lease:
            with lease.hold():store.prepare(db,lease,data)
            must(store.snapshots(db,2)==['prepared',1,0,1,0])
            must(store.invoke(db,path,rows,1,'resume')=='refused')
        must(store.invoke(db,path,rows,2,'resume')=='refused')
        pending=store.snapshots(db,2)
        must(pending==['prepared',1,0,1,0])
        # One additional recovery after approval, before local retirement.
        with trial.grant(path,rows,3,{})as lease:
            with lease.hold():store.prepare(db,lease,data)
            must(store.invoke(db,path,rows,3,'resume')=='new')
            must(store.invoke(db,path,rows,3,'resume')=='unchanged')
        must(store.invoke(db,path,rows,3,'resume')=='refused')
        stale=store.snapshots(db,3)
        must(stale==['shown',1,1,0,1])
        # A DB row is not a read authorization. This deliberate reverse-order
        # closure retains a local copy until fixture cleanup; do not hide it.
        return dict(ordinary=smoke,pending_after_rust_only_withdraw=pending[3],
          visible_pending_after_rust_only_withdraw=pending[4],residual_after_reverse_order=stale[4],
          live_reopen_refused=True,ordinary_rust_kills=3,total_consumer_kills=3,
          raw_data='synthetic_only',external_actions=0,seconds=time.perf_counter()-tic)
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),sort_keys=True,indent=2))
