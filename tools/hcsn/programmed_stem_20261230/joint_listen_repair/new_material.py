"""Pinned public AudioMNIST recordings only. Run after the second lock."""
from pathlib import Path
import os,subprocess,sys,shutil,hashlib

HERE=Path(__file__).resolve().parent
ORIGIN='https://raw.githubusercontent.com/soerenab/AudioMNIST/630d7dab4c040882834de6fa21baf9a60372accd/data/'


def need(cond):
    if not cond:raise ValueError('unexpected source or lock')


def verify():
    previous=HERE.parent/'joint_listen'/'RELEASE.sha256'
    need(hashlib.sha256(previous.read_bytes()).hexdigest()=='aef4bf121153d8003f81bc2ddcb341f80f27c2af683373ffd623c807acb75df0')
    for path in [HERE/'FREEZE.sha256',previous,HERE.parent/'joint_spoken'/'BASE.sha256',
                 HERE.parent/'joint_spoken'/'SOURCES.sha256']:
        for row in path.read_text().splitlines():
            h,n=row.split()
            need(hashlib.sha256((path.parent/n).read_bytes()).hexdigest()==h)


def selection():
    a=[j for j in range(1,61) if j%5!=1]
    return [f'{j:02d}/{d}_{j:02d}_{k}.wav' for k,digits in [(37,range(10)),(43,[6,8])] for j in a for d in digits]


def name(i):
    return f'r{i:03d}.bin'


def present(p):
    if not p.is_file() or p.is_symlink() or p.stat().st_size>420000:return False
    b=p.read_bytes()
    return len(b)>=44 and b[:4]==b'RIFF' and b[8:12]==b'WAVE' and int.from_bytes(b[4:8],'little')+8==len(b)


def fetch(folder):
    verify()
    paths=selection()
    need(len(paths)==576 and len(set(paths))==576)
    folder.mkdir(mode=0o700,exist_ok=True)
    need(folder.is_dir() and not folder.is_symlink())
    expected={name(i)for i in range(576)}
    need(all(p.name in expected and present(p) for p in folder.iterdir()))
    for attempt in range(3):
        missing=[i for i in range(576) if not (folder/name(i)).exists()]
        if not missing:break
        for offset in range(0,len(missing),30):
            need(shutil.disk_usage(folder).free>4500000000)
            batch=missing[offset:offset+30]
            cmd=['curl','--disable','--silent','--show-error','--fail','--parallel','--parallel-max','6',
                 '--connect-timeout','12','--max-time','50','--max-filesize','420000']
            for i in batch:
                need(not (folder/name(i)).exists())
                cmd+=['--output',name(i),ORIGIN+paths[i]]
            r=subprocess.run(cmd,cwd=folder,env=dict(PATH=os.defpath,HOME=str(folder)),
                             capture_output=True,timeout=600)
            for i in batch:
                p=folder/name(i)
                if p.is_file() and not p.is_symlink() and not present(p):p.unlink()
            print(attempt,offset,r.returncode,len(list(folder.iterdir())),flush=True)
    print('present',sum(present(folder/name(i))for i in range(576)),flush=True)


if __name__=='__main__':
    fetch(Path(sys.argv[1]))
