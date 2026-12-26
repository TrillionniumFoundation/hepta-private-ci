"""HIA comparator, ordered by block. Scores must be shifted before the call."""
if not __debug__:raise RuntimeError('assertions required')
from pathlib import Path
import sys, tempfile, ctypes, hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]/'decentralized-cell-learning-r15-20261213/native'))
from build import compiler
Q=2**24

def native(repo,tmp):
    fn,digest=compiler(repo,tmp)(tmp/'winner.so',(D/'winner.hia').read_bytes())
    fn.argtypes=[ctypes.c_uint32]*4
    checks=0
    for a in (0,1,8*Q-1,8*Q,8*Q+1,16*Q-1,16*Q,16*Q+1,2**32-1):
        for b in (0,1,8*Q-1,8*Q,8*Q+1,16*Q-1,16*Q,16*Q+1,2**32-1):
            for i in (*range(17),2**32-1):
                for j in (*range(15,28),2**32-1):
                    expected=(i if a>=b else j) if max(a,b)<=16*Q and i<16 and 16<=j<=26 else 31
                    decision=fn(a,b,i,j)
                    assert decision==expected
                    checks+=1
    return fn,dict(sha256=digest,cases=checks)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as name:print(native(Path(sys.argv[1]),Path(name))[1])
