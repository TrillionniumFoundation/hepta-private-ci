"""Sharper independently rounded lower and upper brackets for the archived finite law."""
import argparse
import json
from witness import HERE, Path, compiler, convert, empirical, law, np, run
from real import convert as up_atoms


def main(path, cases, destination, affine, right):
    data = law.load(path)
    event, _ = empirical(data)
    baseline = law.empirical(data, "joint")[0]
    lower, upper = convert(event), up_atoms(event,baseline)
    # Match the exact-decimal fee bound to the frozen binary64 reward version too.
    binary = np.floor(np.concatenate([r for _,r in baseline]).clip(-8,8) * (1 << 24))
    assert np.array_equal(lower[2],binary)
    low = compiler(lower=True,affine=affine,right=right)
    high = compiler(affine=affine,right=right)
    res = []
    for name in cases:
        mode, n, eps = name.split(",")
        assert mode in ("L", "U")
        n, eps = int(n), int(eps)
        f, args = (low,lower) if mode=="L" else (high,upper)
        out = run(f,args,eps,n)
        valid = out[:,1:,1:,1:]
        record = dict(side=mode,n=n,eps=eps,root=out[0,:,2,:].max(1).tolist(),
                      max_exercise=int(valid.max()), max_wait=int(out[:,:,:,0].max()),
                      by_phase=[int(valid[i::4].max()) for i in range(4)])
        if right:
            record.update(width=right,denominator=1000000)
        if affine or right:
            record["affine"]=True
        print(record, flush=True)
        res.append(record)
    (HERE/destination).write_text(json.dumps(res, indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("cases", nargs="+")
    p.add_argument("--output", default="bracket.json")
    p.add_argument("--affine", action="store_true")
    p.add_argument("--right", type=int)
    args = p.parse_args()
    main(args.input,args.cases,args.output,args.affine,args.right)
