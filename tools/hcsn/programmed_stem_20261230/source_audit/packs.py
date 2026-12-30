"""Fetch named public blobs as packs into an isolated, bare object database. No checkout."""
from pathlib import Path
import os,subprocess,sys,re,shutil
REPO="https://github.com/TrillionniumFoundation/hepta-private-ci.git"
def run(root,ids):
    if not root.is_dir() or root.is_symlink():raise ValueError('bare root')
    env={'HOME':str(Path.cwd()),'PATH':'/usr/bin:/bin','LC_ALL':'C','GIT_CONFIG_NOSYSTEM':'1','GIT_TERMINAL_PROMPT':'0','GIT_PROTOCOL_FROM_USER':'0','GIT_ALLOW_PROTOCOL':'https','GIT_CONFIG_GLOBAL':os.devnull}
    def git(args,names,timeout):
        return subprocess.run(['git',*args],cwd=root,env=env,text=True,input=''.join(k+'\n' for k in names),
             timeout=timeout,capture_output=True,check=True).stdout.splitlines()
    def absent(names):
        z=git(['cat-file','--batch-check'],names,1800)
        out=[]
        for k,r in zip(names,z,strict=True):
            if r==k+' missing':out.append(k)
            elif r!=f'{k} blob {ids[k]}':raise ValueError('type or size mismatch')
        return out
    keys=absent(list(ids))
    print('unique',len(ids),'pending',len(keys),sum(ids[k] for k in keys),flush=True)
    start=0
    while start<len(keys):
        if shutil.disk_usage(root).free<12*(1<<30):raise OSError('free space')
        size=0
        stop=start
        while stop<len(keys) and stop-start<400 and (stop==start or size+ids[keys[stop]]<=32<<20):
            size+=ids[keys[stop]]
            stop+=1
        parts=keys[start:stop]
        for tries in range(3):
            try:
                git(['-c','protocol.version=2','fetch','--no-tags','--no-recurse-submodules','--no-write-fetch-head',
                     '--no-auto-maintenance','--stdin',REPO],parts,360)
                if not absent(parts):break
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
                parts=absent(parts)
                if not parts:break
        else:raise RuntimeError(f'failed batch at {start}')
        start=stop
        print(start,len(keys),size,flush=True)
    if absent(list(ids)):raise RuntimeError('missing blobs')
def read(file):
    ids={}
    for s in file.read_text().splitlines():
        k,size,g=s.split('\t')
        if not re.fullmatch('[a-f0-9]{40}',k) or not size.isdigit() or k in ids or g not in ['0','1','2']:raise ValueError('inventory')
        ids[k]=int(size)
    return ids
if __name__=='__main__':run(Path(sys.argv[1]),read(Path(sys.argv[2])))
