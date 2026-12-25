"""Five new fixed mechanism fixtures; none invokes the old fourteen-case suite."""
from fractions import Fraction as F
import hashlib
from reuse_dependencies import reference

ref = reference()
C = ref.contracts


def family(name, weights):
    ids = tuple("l" + str(i) for i in range(len(weights)))
    digests = tuple(hashlib.sha256(("exact-reuse-v1:" + name + ":" + k).encode()).hexdigest()
                    for k in ids)
    return C.Family(ids, digests, tuple(zip(ids, map(F, weights))))


def leaf(name, ids, risks, works=None):
    works = (1,) * len(risks) if works is None else works
    return C.Node(name, ids, tuple(C.Stop("s" + str(i), tuple(zip(ids, map(F, values))), w)
                                  for i, (values, w) in enumerate(zip(risks, works))))


def continuation(name, ids, children, probabilities=None, factors=(F(1), F(1)), **kw):
    probabilities = tuple((k, (F(1, 2), F(1, 2))) for k in ids) if probabilities is None else probabilities
    return C.Node(name, ids, (C.Continue("query", children, probabilities, factors, **kw),))


def cases():
    f = family("duplicates", (F(1, 2), F(1, 2)))
    risks = ((F(1, 4), F(3, 4)), (F(1, 4), F(3, 4)), (F(1, 2), F(1, 2)))
    a = C.Model(f, "r", (continuation("r", f.law_ids, ("m", "p")),
                         leaf("m", f.law_ids, risks, (1, 2, 1)), leaf("p", f.law_ids, risks, (1, 2, 1))))
    zf = family("nominal_zero", (1, 0))
    zp = (("l0", (F(1), F(0))), ("l1", (F(0), F(1))))
    z = C.Model(zf, "r", (continuation("r", zf.law_ids, ("m", "p"), zp),
        leaf("m", ("l0",), ((F(1, 2),), (F(1, 2),), (F(3, 4),)), (1, 2, 1)),
        leaf("p", ("l1",), ((F(1, 4),), (F(1, 2),), (F(3, 4),)))))
    df = family("two_stage", (1,))
    dn = (continuation("r", df.law_ids, ("m", "p")),
          continuation("m", df.law_ids, ("mm", "mp")),
          continuation("p", df.law_ids, ("pm", "pp")))
    d = C.Model(df, "r", dn + tuple(leaf(n, df.law_ids, ((F(1, 2),),) * 2)
                                    for n in ("mm", "mp", "pm", "pp")))
    cf = family("costs", (F(1, 3), F(2, 3)))
    cp = (("l0", (F(3, 4), F(1, 4))), ("l1", (F(1, 4), F(3, 4))))
    c = C.Model(cf, "r", (continuation("r", cf.law_ids, ("m", "p"), cp, (F(5, 4), F(3, 2)),
                 features=(1., -.5, .25, 0., 0., 0., 0., 0.), current_ndu_fee=.01),
        leaf("m", cf.law_ids, ((F(1, 4), F(1, 2)),) * 2, (1, 2)),
        leaf("p", cf.law_ids, ((F(1, 2), F(1, 4)),) * 2, (1, 2))))
    ef = family("endpoint_one", (1,))
    e = C.Model(ef, "r", (continuation("r", ef.law_ids, (None, "p"), (("l0", (F(0), F(1))),)),
                         leaf("p", ef.law_ids, ((F(2, 5),),) * 3)))
    return (("duplicates", a, 3, 9, 15, 1, 8), ("nominal_zero", z, 3, 9, 15, 2, 7),
            ("two_stage", d, 3, 16, 32, 3, 21), ("costs", c, 3, 4, 8, 1, 3),
            ("endpoint_one", e, 2, 3, 6, 1, 2))


def failure_models():
    f = family("failed_numeric", (1,))
    post_box = C.Model(f, "r", (continuation("r", f.law_ids, (None, "p"),
        (("l0", (F(0), F(1))),), current_ndu_fee=.1), leaf("p", f.law_ids, ((F(4),),))))
    large = (1 << 2999) + 1
    overflow = C.Model(f, "r", (continuation("r", f.law_ids, (None, "p"),
        (("l0", (F(0), F(1))),), (F(1), F(large, 1 << 2999))),
        leaf("p", f.law_ids, ((F(large, 1 << 3000),),))))
    return post_box, overflow
