"""Linux replay and exhaustive native validation of the 20-bit instruction word."""
from reg108_review import audit,GRID,HERE,check,wire,digest,code,S,Q,predict,product,read
from lineage_arithmetic import sealed_load
from pathlib import Path
from hashlib import sha256
import json,sys


def run(folder):
    handles=[]
    raw=(folder/"manifest.json").read_bytes()
    check(raw==(HERE/"reg108_native.json").read_bytes())
    check(sha256(raw).hexdigest()=="5b56e0637473419642ce7e461009f84b4da2b4318ec2f12de744fb38017d212f")
    item=json.loads(raw)["artifacts"]["mixrule"]
    check(sha256((HERE/"mixrule.hepta").read_bytes()).hexdigest()==item["source_sha256"])
    fn=sealed_load(folder/"mixrule.so",item,handles,{"mixrule":5})["mixrule"]
    bad=(1<<64)-1
    legal={code(w):w for w in GRID}
    check(len(legal)==969)
    for key in range(S):
        x=(1,S//4,S//2+1,S)
        check(fn(key,*x)==(predict(x,legal[key]) if key in legal else bad))
    outliers=boundary=0
    for key in [0,S,S+1,1<<63,bad,*legal]:
        for x in product((0,S,S+1,bad),repeat=4):
            ok=(key in legal and max(x)<=S)
            check(fn(key,*x)==(predict(x,legal[key]) if ok else bad))
            boundary+=1
            outliers+=not ok
    calls=0
    def measured(*args):
        nonlocal calls
        calls+=1
        return fn(*args)
    replay=audit(measured)
    return dict(words=S,valid=len(legal),boundaries=boundary,invalid_bounds=outliers,
                calls=calls,replay=replay,manifest=sha256(raw).hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
