"""Post-hoc reuse of known UCI 864 outcomes. Train jointly on A1 and A2."""
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import raw,label,FRONTIER
from site_native import bound
from readout_model import loss,reference,score,train,validate


def evaluate(views,archive,abi,libs):
    root = Path(views)
    oracle = reference(abi)
    def joint(a,b):
        def read(name):
            return bound(root/"prefix",a+name+".json")+bound(root/"prefix",b+name+".json")
        return read(""),read("_outcomes")

    model = train(*joint("a1","a2"),oracle)
    selection = validate(libs,model,*joint("b1","b2"),oracle)
    test = bound(root/"test_features","c.json")
    p,detail = score(libs,model["models"],test,oracle)
    data = raw(archive)
    target = [label(data[i]) for i in range(FRONTIER+16,len(data),17)]
    check(len(test)==len(target)==211,"previous site")
    return dict(posthoc=True,train=model,validation=selection,test=dict(n=len(test),
                positives=sum(target),predictions=digest(encode(p)),loss_q44=loss(p,target),**detail))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(evaluate(*sys.argv[1:])))
