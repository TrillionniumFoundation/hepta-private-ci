"""Activation and sample-budget controls with one schedule held fixed."""
from matched import train, data, Path, sys, T, np, json, full, solve, score, clock, wall, Receiver


def main(corpus,folder,out):
    cfg=json.loads((folder/"matched.json").read_text())["config"]
    x,valid,test,sizes=train.read(corpus)
    rows=data.windows(x)
    result=dict(hash=data.HASH,config=cfg,sizes=sizes,test_n=len(test)*T,rows=[])
    # Methods are timed sequentially; architecture order is fixed.
    for mode in ("put","two_hits","no_put","tanh"):
        op=Receiver(mode) if mode!="tanh" else train.Kernel()
        reader="tanh" if mode=="tanh" else "decode"
        sender="tanh" if mode=="tanh" else "equal"
        train.loss(op,reader,train.init(3),rows[:64],True)
        for i,seed in enumerate(train.SEEDS):
            methods=("lag","matched") if mode!="put" else ("lag","matched","epoch")
            order=methods[i%len(methods):]+methods[:i%len(methods)]
            line=dict(mode=mode,seed=seed,order=order)
            for method in order:
                params=cfg.copy()
                if method=="epoch":
                    params[0]=122*64//params[1]
                cpu,start=clock(),wall()
                if method=="lag":
                    p=solve(op,rows,seed,*params,sender=sender)
                else:
                    p=full(op,rows,seed,*params,reader=reader)
                rec=score(op,reader,p,valid,test,cpu,start)
                rec["targets"]=params[0]*params[1]*T
                print(mode,seed,method,rec["valid"],rec["test"],rec["cpu_s"],flush=True)
                line[method]=rec
            result["rows"].append(line)
            tmp=out.with_suffix(".part")
            tmp.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
            tmp.replace(out)


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
