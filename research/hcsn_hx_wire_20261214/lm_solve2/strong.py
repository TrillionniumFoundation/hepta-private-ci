"""Test the sensitivity to AdamW step size, including the same-order prefix."""
from bench import train, Path, data, json, mixer, bp, local_solve, argparse

RATES=(1.,1.5,2.,3.,4.)


def tune(corpus):
    x,valid,_,_=train.read(corpus)
    rows=data.windows(x)
    op,_,reader=mixer("put")
    scores=[]
    for rate in RATES:
        # Keep the test partition out of the grid search.
        fit=bp(op,reader,x,rows,valid,valid,13,False,rate)
        score=dict(multiplier=rate,valid=fit["valid"],short=fit["prefix"]["valid"],
                   cpu_s=fit["cpu_s"])
        print(score,flush=True)
        scores.append(score)
    return dict(hash=data.HASH,seed=13,scores=scores,
                choice=min(scores,key=lambda s:s["valid"])["multiplier"])


def compare(corpus,grid):
    x,valid,test,sizes=train.read(corpus)
    rows=data.windows(x)
    op,sender,reader=mixer("put")
    rate=grid["choice"]
    out=dict(hash=data.HASH,sizes=sizes,test_n=len(test)*128,multiplier=rate,rows=[])
    p=train.init(3)
    train.loss(op,reader,p,rows[:64],True)
    for i,seed in enumerate(train.SEEDS):
        line=dict(seed=seed,order=["bp","local"] if i%2==0 else ["local","bp"])
        for method in line["order"]:
            if method=="bp":
                rec=bp(op,reader,x,rows,valid,test,seed,False,rate)
            else:
                rec=local_solve(op,sender,reader,rows,valid,test,seed)
            print(method,seed,rec["valid"],rec["test"],rec["cpu_s"],flush=True)
            line[method]=rec
        out["rows"].append(line)
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path)
    parser.add_argument("grid",type=Path)
    parser.add_argument("--test-out",type=Path)
    args=parser.parse_args()
    if args.test_out:
        result=compare(args.corpus,json.loads(args.grid.read_text()))
        args.test_out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    else:
        result=tune(args.corpus)
        args.grid.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
