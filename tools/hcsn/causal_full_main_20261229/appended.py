"""Reconcile the 212 additions with a separate complete GitHub Trees listing."""
import hashlib,json,sys
from pathlib import Path
from scan import scan
from complete import complete
from augment import need

HERE=Path(__file__).resolve().parent
PIN='a8119162d689c9b5ee950ff85bad29226a501c78'
LISTING='57a8214dbda0bc0e16075bfdfbd713ff8cf4f8af78b23aff45d69daa5e9bd358'
PREVIOUS='e4dd3ae7fb27d7ccac0fc0c50981a97d8ecbb84f7e0be7521cac0bafc8b0813b'


def updated(archive,updates,extra):
    rows=json.loads((HERE/'DELTA.json').read_bytes())['files']
    added=json.loads((HERE/'APPEND.json').read_bytes())
    old={p for p,h,s in rows}
    meta=[]
    def prev(p,b):
        meta.append('%s\t%d\t%s\n'%(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest(),len(b),p))
        return p,b
    for p,b in complete(archive):
        if p not in old:yield prev(p,b)
    for p,h,s in rows:
        f=updates/p
        need(not f.is_symlink() and updates.resolve() in f.resolve().parents,'path')
        yield prev(p,f.read_bytes())
    need(hashlib.sha256(''.join(sorted(meta)).encode()).hexdigest()==PREVIOUS,'previous')
    need(len(added)==212,'new paths')
    for p,(h,n) in added.items():
        f=extra/h
        need(not f.is_symlink() and extra.resolve() in f.resolve().parents,'path')
        b=f.read_bytes()
        need(n==len(b) and hashlib.sha1(b'blob %d\0'%n+b).hexdigest()==h,p)
        yield p,b


def run():
    focused=set()
    def gather():
        for p,b in updated(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[4])):
            if 'hcsn' in p.lower() or (b'\0' not in b and b'hcsn' in b.lower()):focused.add(p)
            yield p,b
    out=scan(gather())
    need(out['git_listing']==LISTING and out['paths']==24129,'last full listing')
    prior=json.loads((HERE/'LATEST.json').read_bytes())
    need(out['rs']==prior['rs'] and out['rs_all_sha256']==prior['rs_all_sha256'],'rust tree')
    del out['match']
    out.update(pin=PIN,focal_paths=len(focused),named_focal=sum('hcsn' in p.lower() for p in focused),
               other_focal=sorted(p for p in focused if 'hcsn' not in p.lower()))
    raw=json.dumps(out,sort_keys=True,indent=2,ensure_ascii=False)+'\n'
    dest=HERE/'A811.json'
    if '--record' in sys.argv[5:]:
        with dest.open('x') as f:f.write(raw)
    need(dest.read_text()==raw,'replay')
    print({k:v for k,v in out.items() if k not in ('rs','first_path_outside_hcsn','other_focal')})


if __name__=='__main__':run()
