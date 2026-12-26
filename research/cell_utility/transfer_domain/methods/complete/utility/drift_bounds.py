"""Aggregate sensitivity under two fixed-mass shifts. No action or person-level outputs."""
from fractions import Fraction as F
from runpy import run_path
from types import SimpleNamespace

from .aggregate import require,digest
from .group_bounds import net,validate


ENGINE = "34c5c95e1890f0cfee3a59ca0e0f01ad8b1cef6211368860c5af10efa971831b"
GRID = (F(),F(1,100),F(1,20),F(1,10),F(1,4),F(1,2),F(1))
MODES = ("bounded","concentrated")


def load(path):
    require(path.is_file() and digest(path)==ENGINE,"unrecognized interval engine")
    model = SimpleNamespace(**run_path(str(path)))
    require(digest(path)==ENGINE and model.MODELS==MODES,"changed engine")
    return model


def window(item):
    return dict(end=str(item.end) if item.end is not None else None,included=item.included)


def direct(values,mode,r):
    n = len(values)
    total = sum(values)
    if mode=="bounded":
        middle = sorted(values)[n//2]
        spread = sum(abs(x-middle) for x in values)
        return total-r*spread,total+r*spread
    scores = [(1-r)*total+r*n*v for v in values]
    return min(scores),max(scores)


def verify_ratio(pairs,mode,r,ratio):
    den = [b for a,b in pairs]
    require((direct(den,mode,r)[0]==0)==ratio.zero_possible,"denominator boundary")
    if ratio.defined is None:
        require(sum(den)==0,"missing attainable ratio")
        return
    if mode=="concentrated":
        n = len(den)
        a,b = map(sum,zip(*pairs))
        values = [(F((r.denominator-r.numerator)*a+r.numerator*n*p,
                     (r.denominator-r.numerator)*b+r.numerator*n*q))
                  for p,q in pairs if (r.denominator-r.numerator)*b+r.numerator*n*q]
        require((min(values),max(values))==ratio.defined,"wrong concentration ratio")
        return
    for sign,q in zip((1,-1),ratio.defined,strict=True):
        residual = [(sign*(a*q.denominator-b*q.numerator),b) for a,b in pairs]
        # Among optimal residual sums choose the one with largest denominator.
        ordered = sorted(residual,key=lambda t:(t[0],-t[1]))
        k = len(pairs)//2
        u,v = r.numerator,r.denominator
        w = [v+u]*k+[v]*(len(pairs)%2)+[v-u]*k
        require(sum(s*z for s,(z,b) in zip(w,ordered))==0 and
                sum(s*b for s,(z,b) in zip(w,ordered))>0 and
                direct([z for z,b in residual],mode,r)[0]==0,
                "missing optimal positive-denominator witness")


def signed(values,engine):
    low,high = min(values),max(values)
    result = dict(total=sum(values),least=low,greatest=high,at_least=values.count(low),
                  at_greatest=values.count(high),negative=sum(v<0 for v in values),
                  positive=sum(v>0 for v in values),zero=values.count(0))
    for mode in MODES:
        term = engine.coefficients(values,mode)
        neg = engine.coefficients([-v for v in values],mode)
        limits = {}
        for q in GRID:
            bounds = term.limits(q)
            require(bounds==direct(values,mode,q),"signed bound mismatch")
            limits[str(q)] = list(map(str,bounds))
        result[mode] = dict(strict_positive=window(term.valid(strict=True)),
                            strict_negative=window(neg.valid(strict=True)),limits=limits)
    return result


def measure(rows,engine):
    validate(rows)
    result = dict(net=signed(net(rows),engine),groups=len(rows),
                  active=sum(p>0 for p,c,m,a in rows))
    precision = [(c,p) for p,c,m,a in rows]
    recall = [(m,a) for p,c,m,a in rows]
    for mode in MODES:
        p = engine.threshold(precision,mode,F(4,5))
        r = engine.threshold(recall,mode,F(1,10))
        out = dict(point_both=window(engine.both(p,r)),precision_at_least=window(p),
                   recall_at_least=window(r),ratios={})
        for q in GRID:
            at = out["ratios"][str(q)] = {}
            for name,pairs,cut,w in (("precision",precision,F(4,5),p),("recall",recall,F(1,10),r)):
                ratio = engine.ratios(pairs,mode,q)
                verify_ratio(pairs,mode,q,ratio)
                require((not ratio.zero_possible and ratio.defined[0]>=cut)==w.contains(q),
                        "threshold discrepancy")
                at[name] = dict(bounds=list(map(str,ratio.defined)) if ratio.defined else None,
                                possible_undefined=ratio.zero_possible)
        result[mode] = out
    return result


def analyze(records,engine):
    groups = records["screen"]["products"]
    expected = tuple(r[-1] for r in groups)
    result = {}
    for name,policies in records.items():
        result[name] = {}
        for role,rows in policies.items():
            require(tuple(r[-1] for r in rows)==expected,"unpaired counts")
            result[name][role] = measure(rows,engine)
    paired = {}
    main = dict(screen=net(groups),expand=net(records["expand"]["products"]),
                repair=net(records["repair"]["signed"]))
    for new,old in (("repair","screen"),("expand","screen"),("repair","expand")):
        paired[new+"_minus_"+old] = signed(tuple(a-b for a,b in zip(main[new],main[old],strict=True)),engine)
    return dict(policies=result,paired=paired)
