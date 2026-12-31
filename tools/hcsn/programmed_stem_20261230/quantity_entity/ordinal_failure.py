"""Reproduce the initial aborted request from the pinned earlier source. No model change."""
from pathlib import Path
import sys,tempfile,subprocess,hashlib
D=Path(__file__).resolve().parent
src=(D/"surface.py").read_bytes()
assert src.count(b"ORDINAL_INDEX")==2
old=src.replace(b"ORDINAL_INDEX",b"ORDINAL")
assert hashlib.sha256(old).hexdigest()=="679b9fe497430130637fbbbcbb9eb9781778396153f0499e8a6dcf8e57bd707e"
driver="""
import sys
sys.path[:0]=[sys.argv[1],sys.argv[2]]
from surface import symbolic
from entity_field import selection
m=symbolic("the third device writes")
try:
    i=selection(m.kind,3,True,True,True,m.rank<=3)
except ValueError as problem:
    assert str(problem)=="mention" and isinstance(m.kind,dict)
    print("invalid mention")
else:
    assert m.kind==4
    print(i)
"""
def run(root):
    return subprocess.check_output([sys.executable,"-IB","-c",driver,str(root),str(D)]).decode().strip()
if __name__=="__main__":
    if not __debug__:raise RuntimeError
    with tempfile.TemporaryDirectory(dir=D) as folder:
        (Path(folder)/"surface.py").write_bytes(old)
        before=run(folder)
    after=run(D)
    assert (before,after)==("invalid mention","2556")
    print(before,after)
