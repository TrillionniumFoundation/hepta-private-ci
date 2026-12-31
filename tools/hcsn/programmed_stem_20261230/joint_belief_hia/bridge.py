"""Single-writer in-process CPU inference for the frozen bank. No label input or task action."""
from pathlib import Path
import sys,base64,contextlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import *

@contextlib.contextmanager
def reader(payload,precision=28):
    """Accept the exact original 2x60 F32 block or the 256-byte lossless executable packet."""
    need(type(precision)==int and precision in TYPES)
    need(type(payload)==bytes)
    w,_,_,source=collect()
    need(payload==w.tobytes() or payload==source,"wrong field")
    need(base64.b64decode((D/"BANK.base64").read_bytes().strip(),validate=True)==source)
    cells=load()
    B.mkdir(exist_ok=True,parents=True)
    old=tempfile.tempdir
    previous=os.environ.get("TMPDIR")
    valid=False
    try:
        with tempfile.TemporaryDirectory(dir=B) as path:
            engine=Native(path,source,(precision,))
            need(engine.receipt==json.loads((D/"RESULTS.json").read_bytes())["compiled"][str(precision)])
            valid=True
            def infer(symbols):
                need(valid,"closed")
                need(isinstance(symbols,np.ndarray) and symbols.dtype==np.int8 and symbols.ndim==2)
                need(0<len(symbols)<=16384 and symbols.shape[1] in (64,96,128))
                x=np.ascontiguousarray(symbols).copy()
                need(np.isin(x,[-1,1]).all(),"symbols")
                h=features(cells,x)
                raw=engine.run(package(x,h))
                start=48+2*TYPES.index(precision)
                original,score,redirect=decide(raw[:,start:start+2],precision,x.shape[1],x,h,w)
                return dict(score=score,positive=score>0,redirect=redirect,fixed=original)
            yield infer
    finally:
        valid=False
        tempfile.tempdir=old
        if previous is None:os.environ.pop("TMPDIR",None)
        else:os.environ["TMPDIR"]=previous

def exercise():
    parts_record=readfile("RESULTS.json")
    w,_,_,bank=collect()
    def fail(action):
        try:action()
        except ValueError:return 1
        raise AssertionError("unexpected acceptance")
    refused=0
    for payload in (bank,w.tobytes()):
        def invalid():
            with reader(payload[:-1]+bytes([payload[-1]^1])) as run:raise AssertionError
        refused+=fail(invalid)
    for precision,payload in ((28,bank),(10,w.tobytes())):
        with reader(payload,precision) as run:
            for i,meta,x in panels():
                # Replay only rows already processed by measure.py.
                output=run(x)
                expected=parts_record["rows"][i]["cases"][str(precision)]
                need(digest(output["score"].tobytes())==expected["protected_score"])
                need(int(output["redirect"].sum())==expected["redirect"])
            refused+=fail(lambda:run(x[:,:20]))
            refused+=fail(lambda:run(x[:0]))
            refused+=fail(lambda:run(x.astype("f8")))
            invalid_symbols=x[:1].copy()
            invalid_symbols[0,0]=0
            refused+=fail(lambda:run(invalid_symbols))
        refused+=fail(lambda:run(x[:1]))
    need(refused==12)
    print("bridge",refused,"rejected, both protected streams identical")
def readfile(name):return json.loads((D/name).read_bytes())
if __name__=="__main__":exercise()
