"""Host checks include a one-byte model error and a damaged patch."""
from pathlib import Path
import json,sys,hashlib,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import redial_install as r

def refused(fn,error):
    try:
        fn()
    except error:
        return 1
    raise AssertionError('accepted corruption')
def run(src,child):
    payload=r.read_packet(r.HERE)
    bad=refused(lambda:r.decode(payload[:-1]+b' '),ValueError)
    bad+=refused(lambda:r.decode(payload[1:]),ValueError)
    forward=r.apply(src,child)
    bad+=refused(lambda:r.apply(src,child),FileExistsError)
    with tempfile.TemporaryDirectory(dir=child.parent) as d:
        inverse=Path(d)/'inverse'
        extra=Path(d)/'extra'
        backward=r.apply(child,inverse,True)
        with inverse.open('rb+') as f:
            r.check(r.file_hash(f)==r.OLD,'round trip')
            f.seek(11)
            bit=f.read(1)[0]
            f.seek(11)
            f.write(bytes([bit^1]))
        bad+=refused(lambda:r.apply(inverse,extra),ValueError)
        bad+=refused(lambda:r.apply(src,extra,True),ValueError)
        r.check(not extra.exists(),'rollback')
        bad+=refused(lambda:r.apply(child,src,True),FileExistsError)
    for path,pin in ((src,r.OLD),(child,r.NEW)):
        with path.open('rb') as f:r.check(r.file_hash(f)==pin,'unchanged')
    return dict(forward=forward,backward=backward,negative=bad)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
