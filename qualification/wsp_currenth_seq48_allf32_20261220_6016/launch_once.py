"""One process with create-only output; no child/native evaluation."""
from pathlib import Path
import os,resource,runpy,signal,sys
ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
assert len(sys.argv)==3 and sys.flags.isolated==sys.flags.no_site==1
for kind,value in ((resource.RLIMIT_CPU,(5,6)),(resource.RLIMIT_AS,(268435456,268435456)),
                   (resource.RLIMIT_FSIZE,(4194304,4194304)),(resource.RLIMIT_NOFILE,(64,64)),
                   (resource.RLIMIT_CORE,(0,0))):resource.setrlimit(kind,value)
os.sched_setaffinity(0,{0})
os.setpriority(os.PRIO_PROCESS,0,max(15,os.getpriority(os.PRIO_PROCESS,0)))
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(15)
def guard(event,args):
    if event.startswith('socket.') or event.startswith('ctypes.') or event in {
            'subprocess.Popen','os.system','os.fork','os.forkpty','os.exec','os.posix_spawn'}:
        raise RuntimeError('network_process_native_execution_forbidden')
    if event=='import' and args[0].split('.')[0] in {'numpy','scipy','torch','jax','ctypes','colab_cli'}:
        raise RuntimeError('model_science_native_import_forbidden')
sys.addaudithook(guard)
sys.argv=[str(ROOT/'qualify_bound.py'),*sys.argv[1:]]
runpy.run_path(str(ROOT/'qualify_bound.py'),run_name='__main__')
