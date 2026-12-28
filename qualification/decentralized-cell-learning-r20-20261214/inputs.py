"""List or verify the pinned public files, without mutating either repository."""
from pathlib import Path
import argparse,hashlib,json,subprocess
D=Path(__file__).resolve().parent
Q=D.parent
PIN='d92229001ad574251e4696545abcae1e74c3edaf'
def manifest():
    basic=json.loads((D/'telecom/manifest.json').read_bytes())
    repl=json.loads((D/'replication/manifest.json').read_bytes())
    prior=json.loads((Q/'decentralized-cell-learning-r13-20261212/organic/archive.json').read_bytes())
    general={k['path']:k['sha256']for k in prior['archives'].values()}
    all_files=basic|repl|general
    if not len(all_files)==len(basic)+len(repl)+len(general)==28:raise ValueError('files')
    return all_files
def verify(repo):
    files=manifest()
    items=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r',PIN,'--',*files]).decode()
    objects={parts[3]:parts[2]for line in items.splitlines() if (parts:=line.split())}
    size=0
    for name,key in sorted(files.items()):
        p=repo/name
        if p.is_symlink() or not p.resolve().is_relative_to(repo.resolve()):raise ValueError(name)
        h=hashlib.sha256()
        n=p.stat().st_size
        raw=hashlib.sha1(b'blob '+str(n).encode()+b'\0')
        with p.open('rb') as stream:
            while chunk:=stream.read(1<<20):
                h.update(chunk)
                raw.update(chunk)
        if raw.hexdigest()!=objects[name] or h.hexdigest()!=key:raise ValueError('mismatch '+name)
        size+=n
    return dict(count=len(files),size=size,commit=PIN)
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('tau',type=Path,nargs='?')
    args=cli.parse_args()
    if args.tau:print(json.dumps(verify(args.tau),sort_keys=True))
    else:print(*sorted(manifest()),sep='\n')
