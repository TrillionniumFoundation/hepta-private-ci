"""Compare all schedule endpoints to direct controls given exactly the same history length."""
from fractions import Fraction
from assess import *


def controls(data, generation):
    prior = data["prior"][:4*(44+32*generation)]
    gate = data["gate"]
    x = prior[:,2:8]/prior[:,:1]
    y = prior[:,8:]/prior[:,1:2]
    z = gate[:,1:]/gate[:,:1]
    fixed = y.mean(axis=0).argmax()
    x, y = demean(x), demean(y)
    X = x - x.mean(0)
    Y = y - y.mean(0)
    coefficient = np.linalg.solve(X.T@X+.0004*len(x)*np.eye(6), X.T@Y)
    score = y.mean(0) + (demean(z)-x.mean(0)) @ coefficient
    return fixed, score.round(11).argmax(1)


def compare(data,workers,table):
    result = []
    for g in (8,9,10):
        fixed, shrink = controls(data,g)
        for d,panel in enumerate(("time","sim")):
            pos = np.where(data["panel"]==d)[0]
            def measure(a):
                return sum(Fraction(int(data["pay"][i,j]), int(data["denom"][i]*data["weight"][i]))
                           for i,j in zip(pos,a,strict=True))
            a = measure([fixed]*len(pos))
            b = measure(shrink[pos])
            v = table[g-8,:,d]
            eligible = workers[:,:,g-8]
            n = [len(np.unique(row)) for row in eligible]
            upper = Fraction(int(v[eligible].max(1).sum())+64,64*SCALE)
            result.append(dict(panel=panel,generation=g,history=44+32*g,
                               fixed_code=[71,70,50,49,53,69][fixed],fixed=float(a),shrink=float(b),
                               untouched_paths=n.count(1),mean_reachable=sum(n)/64,
                               active=float(v[eligible[:,-1]].mean()/SCALE),
                               full_256_upper=float((v.max()+1)/SCALE),
                               path_conditional_upper=float(upper),
                               fixed_gap=float(upper-a),shrink_gap=float(upper-b)))
    return result


if __name__=="__main__":
    data = dict(np.load("v10_inputs.npz"))
    workers = np.load("workers.npz")["workers"]
    ans = compare(data,workers,payoffs(data))
    Path("direct.json").write_text(json.dumps(ans,indent=2)+"\n")
    print(json.dumps(ans,indent=2))
