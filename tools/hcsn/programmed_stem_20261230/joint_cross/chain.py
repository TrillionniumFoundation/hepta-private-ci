"""Use the actual Calc output in the editor. Never feed the editor the reference instead."""
from pathlib import Path
from hashlib import sha256
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_hosts'))
from bundle import source
def script():
    base=source('05',True)
    assert sha256(base.encode()).hexdigest()=='ccb42c15d082ef44d65eabbe1156ccfdef15c22b2ba7e372b27f2ce976d99011'
    a='raw,method=ui.edit(expected)'
    b="raw,method=ui.edit(report['calc_results'])"
    assert base.count(a)==1
    old=(D.parent/'joint_desktop'/'desktop.py').read_text()
    assert base.count(repr(old))==1
    result=base.replace(repr(old),repr(old.replace(a,b)))
    compile(result,'<office>','exec')
    return result
if __name__=='__main__':
    out=Path(sys.argv[1])/'office.py'
    with out.open('xb') as f:f.write(script().encode())
    print(sha256(out.read_bytes()).hexdigest())
