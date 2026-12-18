"""The same decoder and the same nonlinear sender for all three optimizers."""
from local import train, data, Path, sys, np, T, B
from receiver import Receiver
from bench import bp, local_solve, HYPER, ROUNDS
import json


def main(corpus,out,linear):
    x,valid,test,sizes=train.read(corpus)
    rows=data.windows(x)
    op=Receiver(linear=linear)
    base=train.init(3)
    train.loss(op,"decode",base,rows[:B],True)
    train.evaluate(op,"decode",base,valid[:B])
    tags=("local","bp","fast")
    result=dict(hash=data.HASH,sizes=sizes,test_n=len(test)*T,
                settings=HYPER,rounds=ROUNDS,linear=linear,lag=op.lag,eta=op.eta,rows=[])
    for i,seed in enumerate(train.SEEDS):
        order=tags[i:]+tags[:i]
        line=dict(seed=seed,order=order)
        for method in order:
            if method=="local":
                r=local_solve(op,"equal","decode",rows,valid,test,seed)
            else:
                r=bp(op,"decode",x,rows,valid,test,seed,False,12. if method=="fast" else 1.)
            line[method]=r
            print(seed,method,r["valid"],r["test"],r["cpu_s"],flush=True)
        result["rows"].append(line)
        tmp=out.with_suffix(".part")
        tmp.write_text(json.dumps(result,allow_nan=False,indent=2)+"\n")
        tmp.replace(out)


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),"--simple" not in sys.argv)
