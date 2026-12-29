"""Combine an interrupted archive prefix with directly validated files, without extraction."""
from pathlib import Path
import hashlib,json,sys,tarfile
import augment
from scan import PIN,EXPECTED,entries,scan


def complete(path):
    count=0
    try:
        for row in entries(path):
            yield row
            count+=1
    except (EOFError,tarfile.ReadError):
        if count!=23325 or path.stat().st_size!=184549376:raise
    else:
        if count!=23725:raise ValueError('incomplete input')
        return
    folder=Path(sys.argv[3])
    obj=json.loads(Path(__file__).with_name('RECOVERY.json').read_bytes())
    if len(obj)!=400:raise ValueError('recovery size')
    for name,(git,n) in sorted(obj.items(),key=lambda x:x[0].encode()):
        f=folder/git
        if not f.is_file() or f.is_symlink() or folder.resolve() not in f.resolve().parents:raise ValueError(name)
        b=f.read_bytes()
        if len(b)!=n or hashlib.sha1(b'blob %d\0'%n+b).hexdigest()!=git:raise ValueError(name)
        yield name,b


def run(path,updates):
    old=scan(complete(path))
    if not old['match'] or old['paths']!=23725:raise ValueError('old tree')
    augment.entries=complete
    new=augment.main(path,updates)
    if new['rs']!=old['rs']:raise ValueError('Rust locations')
    return old,new


if __name__=='__main__':
    for name,report in zip(['BASE','LATEST'],run(Path(sys.argv[1]),Path(sys.argv[2])),strict=True):
        raw=json.dumps(report,sort_keys=True,indent=2,ensure_ascii=False)+'\n'
        dest=Path(__file__).with_name(name+'.json')
        if '--record' in sys.argv[4:]:
            with dest.open('x') as f:f.write(raw)
        if dest.read_text()!=raw:raise ValueError(name)
        print(name,{k:v for k,v in report.items() if k not in ('rs','first_path_outside_hcsn','other_focal')})
