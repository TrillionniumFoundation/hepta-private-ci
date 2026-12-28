"""Freeze verified aggregate statistics only, with no individual trajectories in the cloud input."""
from pathlib import Path
import hashlib,sys,json,lzma
ROOT=Path(__file__).resolve().parent
def make(parent):
    old=parent/'dyadic_exact'
    assert hashlib.sha256((old/'CHECKSUMS.sha256').read_bytes()).hexdigest()=='ab77a6b9531a225a4197eef274781b307b9198d0894cfd52e4a149a5b87fe3ed'
    for line in (old/'CHECKSUMS.sha256').read_text().splitlines():
        key,name=line.split('  ')
        assert hashlib.sha256((old/name).read_bytes()).hexdigest()==key
    sys.path.insert(0,str(old))
    sys.argv[1:]=[str(parent)]
    import source,integer as it
    meta,t,z,data,groups,budget=source.load()
    assert all((old/f).read_bytes()==(ROOT/f).read_bytes() for f in ('integer.py','certified.py'))
    results=[]
    for group in groups:
        for n,scope in [(264,'full'),(200,'held')]:
            name=group[0]
            K,D,_=it.moments(z[name]['features'],data[:,3],n)
            assert it.wire(K,D)==t[name]['solvers'][scope]['exact_sha256']
            results.append(dict(group=name,n=n,gram=K,denominator=D))
    return (json.dumps(results,separators=(',',':'))+'\n').encode()
if __name__=='__main__':
    body=make(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT.parent)
    p=ROOT/'MOMENTS.json'
    if p.exists():assert p.read_bytes()==body
    else:
        with p.open('xb') as f:f.write(body)
