"""Directed floor of one-sided optimal grid-policy values under event contamination."""
import argparse
import json
from math import floor
from real import HERE, Path, Q, UNIT, compiler, empirical, law, np
from tree import example, tree


def convert(events):
    ptr = np.cumsum([0] + list(map(len, events)), dtype=np.int32)
    atoms = [e for group in events for e in group]
    succ = np.array([n for n,*_ in atoms], dtype=np.int32)
    pay = np.array([[floor(max(Q(-8), min(Q(8), r))*UNIT) for r in ev[1:]]
                    for ev in atoms], dtype=np.int64)
    return ptr, succ, pay


def run(solver, vectors, eps, n, T=40):
    out = np.full((T,9,3,3), -10*UNIT, dtype=np.int64)
    solver(T,n,eps,*vectors,out)
    return out


def validate(solver):
    count = 0
    for name,T in (("branch",5),("saturated",4),("reset",8),("opposed",1),("ties",3)):
        spec = example(name)
        inputs = convert(spec)
        for eps in (0,165,2500,5000,10000):
            y = run(solver, inputs, eps, 8, T)
            for t in range(T):
                for s in range(3):
                    for b in range(3):
                        exact = tree(spec,T,Q(eps,10000),t,s,b,(-4,4))
                        for a, u in enumerate(exact):
                            assert Q(int(y[t,s,b,a]), UNIT) <= u
                            count += 1
    return count


def main(path, settings):
    events, _ = empirical(law.load(path))
    inputs = convert(events)
    solver = compiler(lower=True)
    rec = dict(tests=validate(solver), unit=UNIT, observations=[])
    for setting in settings:
        n, eps = map(int, setting.split(","))
        y = run(solver, inputs, eps, n)
        i = np.unravel_index(y[0,:,2,:].argmax(), (9,3))
        j = np.unravel_index(y[:,:,:,1:].argmax(), y[:,:,:,1:].shape)
        row = dict(n=n, eps=eps, root_max=int(y[0,:,2,:].max()),
                   root_state=int(i[0]), root_action=int(i[1]),
                   all_root_min=int(y[0,:,2,:].max(1).min()), exercise=int(y[:,:,:,1:].max()),
                   location=[int(c) for c in j], by_state=y[0,:,2,:].max(1).tolist())
        print(row, flush=True)
        rec["observations"].append(row)
    (HERE/"witness.json").write_text(json.dumps(rec, indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("settings", nargs="+")
    args = p.parse_args()
    main(args.input,args.settings)
