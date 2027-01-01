"""Stage only the frozen sources and five original metadata receipts."""
import base64,hashlib,json,os,resource,signal,stat,sys,time
from pathlib import Path

ROOT=Path('/home/qian-qi/wsp0b80-development177-safe-ray-proposal-v1')
NAMES={'affine_regions.py','dyadic_direction.py','input_io.py','ray_pipeline.py',
       'run_once.py','prepare_protocol.py','DIRECTIONAL_PROPOSAL_METHOD_ZH.md',
       'PROTOCOL_FROZEN.json','SYNTHETIC_QUALIFICATION_RESULT.json',
       'SYNTHETIC_QUALIFICATION_EXECUTION.json','REWARD_H_STATUS.json',
       'REWARD_H_LOG.json','GATE_H_ORIGINAL.json'}

def need(ok,message):
    if not ok:raise ValueError(message)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def main():
    start=time.monotonic()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(5,6))
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    need(os.getpriority(os.PRIO_PROCESS,0)>=15,'nice15')
    signal.alarm(10)
    raw=sys.stdin.buffer.read((128<<10)+1)
    need(len(raw)<=128<<10,'bounded transport input')
    payload=json.loads(raw)
    need(set(payload)==NAMES and ROOT.parent.resolve()==ROOT.parent,'exact staging set/root')
    decoded={}
    for name,row in payload.items():
        need(set(row)=={'bytes','sha256','base64'} and type(row['bytes']) is int and
             0<=row['bytes']<=64<<10,'bounded source entry')
        body=base64.b64decode(row['base64'],validate=True)
        need(pin(body)=={k:row[k] for k in ('bytes','sha256')},'transport full byte identity')
        decoded[name]=body
    need(sum(map(len,decoded.values()))<=96<<10,'complete source/receipt budget')
    ROOT.mkdir(mode=0o700,exist_ok=False)
    identities={}
    for name,body in decoded.items():
        path=ROOT/name
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as file:
            file.write(body);file.flush();os.fsync(file.fileno())
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:
            s=os.fstat(fd)
            need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==len(body),'readback regular exact extent')
            with os.fdopen(fd,'rb',closefd=False) as file:back=file.read(len(body)+1)
            need(back==body,'complete staged byte readback')
        finally:os.close(fd)
        identities[name]=pin(back)
    need({p.name for p in ROOT.iterdir()}==NAMES,'no unexpected staged entries')
    for path in (ROOT,ROOT.parent):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        os.fsync(fd);os.close(fd)
    print(json.dumps({'complete':True,'files':identities,'bytes':sum(map(len,decoded.values())),
        'science_inputs_read':0,'target_modules_imported':0,'model_or_arithmetic_calls':0,
        'CPU_after_fsync':time.process_time(),'wall_after_fsync':time.monotonic()-start}),flush=True)
    need(time.process_time()<5 and time.monotonic()-start<10,'complete transport budget')

if __name__=='__main__':main()
