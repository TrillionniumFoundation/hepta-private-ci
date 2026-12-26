"""Full-epoch 16-row control after the selected schedule. No extra tuning."""
from matched import train, data, Path, sys, T, np, json, full, solve, score, clock, wall, Receiver


def main(corpus,folder,out):
    cfg=json.loads((folder/"matched.json").read_text())["config"]
    x,valid,test,sizes=train.read(corpus)
    rows=data.windows(x)
    cfg[0]=122*64//cfg[1]
    op=Receiver()
    train.loss(op,"decode",train.init(3),rows[:64],True)
    result=dict(hash=data.HASH,config=cfg,sizes=sizes,test_n=len(test)*T,rows=[])
    for i,seed in enumerate(train.SEEDS):
        methods=("lag","matched") if i%2==0 else ("matched","lag")
        line=dict(seed=seed,order=methods)
        for method in methods:
            cpu,start=clock(),wall()
            fn=solve if method=="lag" else full
            p=fn(op,rows,seed,*cfg)
            rec=score(op,"decode",p,valid,test,cpu,start)
            rec["targets"]=cfg[0]*cfg[1]*T
            print(seed,method,rec["valid"],rec["test"],rec["cpu_s"],flush=True)
            line[method]=rec
        result["rows"].append(line)
        tmp=out.with_suffix(".part")
        tmp.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        tmp.replace(out)


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
