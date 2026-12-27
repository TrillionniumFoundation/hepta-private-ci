"""Freeze complete action choices separately from task success replay."""
import json
import sys
from .desk_columns import prepare,train,predict,assign,choose,METHODS
from .wide_peer import need
from .wide_archive import digest


def encode(row):
    return "".join(map(str,row))


def lock(args):
    spaces,labels,source,group,randomized,_ = prepare(args)
    predictions = {}
    for name,x in spaces.items():
        for who,y in labels.items():
            a,b = source[str(who)+"/chat_"+name]
            for method in METHODS:
                out = predict(x,train(x[:30],y,method))
                if method in ("ridge","bp"):
                    target = a if method=="ridge" else b
                    need("1"+encode(choose(out))==target,"archived predictions")
                test = out[60:]
                policies = [choose(test),assign(test,group),assign(test,randomized)]
                predictions[f"{name}.{who}.{method}"] = [encode(v) for v in policies]
    return dict(choices=predictions,rows={k:y.tolist() for k,y in labels.items()},
                catalog=digest(group),scrambled=digest(randomized))


if __name__=="__main__":
    print(json.dumps(lock(sys.argv[1:]),separators=(",",":"),sort_keys=True))
