"""Check exact permutation scale, contamination bounds and paired actor NLLs."""

import numpy as np
import roll_calibrate as c
import roll_switch as sw


def oracle():
    rng = np.random.default_rng(308)
    s = rng.normal(size=(5, 6, 6))
    a = rng.normal(size=(5, 6, 1))
    b = rng.normal(size=(5, 1, 6))
    r = c.radius(s).ravel()
    assert np.allclose(r, np.std(s.reshape(5, -1) @ sw.orders().T, axis=1))
    assert np.allclose(c.radius(s + a + b).ravel(), r)
    assert np.allclose(c.radius(c.transform(s, "norm", 2)), 2)
    assert np.allclose(c.radius(c.transform(s, "cap", 2)).ravel(), np.minimum(r, 2))
    assert np.allclose(c.transform(np.zeros_like(s), "norm", 2), 0)
    t = np.tile(np.eye(6, dtype=bool), (len(s), 1, 1))
    x = np.tile([1.0, -1.0], (len(s), 3))
    for v in (np.zeros_like(s), s, 100 * s):
        d = c.assess(v, t, np.arange(len(v)), 0.25)
        assert abs(sw.loss(v, t, 1, "set") - d["none"]["nll"]) < 1e-9
        if not np.any(v):
            assert np.isclose(d["none"]["brier"], 5 / 6) and np.isclose(d["mix"]["ece"], 0)
    fit = c.choose(s, x, x)
    for k, v in fit.items():
        assert v["alpha"] == c.MIX[np.argmin(v["val"])]


def contrast(d):
    idx = np.random.default_rng(261224).integers(len(d), size=(20000, len(d)))
    return np.array([d.mean(), *np.quantile(d[idx].mean(1), [0.025, 0.975])])


def audit():
    docs = [sw.read(f"roll_calibrate_{i}") for i in range(5)]
    external = sw.read("roll_rav")
    for path in c.wk.PATHS:
        for k in c.MODELS:
            a = [z[path][k] for z in docs]
            for q, n in (("source", 27), ("external", 24)):
                for i, item in enumerate(a):
                    data = item[q]
                    assert np.all(np.diff(data["spread"]) >= 0)
                    if q == "external":
                        ref = external["keys"][path][k][i]
                        assert np.allclose(
                            data["rows"]["base"]["none"]["people"], np.mean(ref["nll"], 1)
                        )
                    for rule, sel in item["choices"].items():
                        assert (
                            sel["alpha"] == c.MIX[np.argmin(sel["val"])]
                            and sel["best"] == sel["val"][0]
                        )
                        assert sel["k"] == {"base": 1.0, "unit2": 2.0}.get(
                            rule, c.SCALES[sel["index"]]
                        )
                        r = data["rows"][rule]
                        for tag, alpha in (("none", 0.0), ("mix", 0.125), ("valid", sel["alpha"])):
                            z = r[tag]
                            assert z["alpha"] == alpha and len(z["people"]) == n
                            assert np.allclose(z["fair"], r["none"]["fair"])
                            assert z["ece"] >= abs(z["gap"]) - 1e-10
                            assert 0 <= z["brier"] <= 2
                            assert (
                                abs(z["conf"] - (1 - alpha) * r["none"]["conf"] - alpha / 6) < 1e-10
                            )
                            assert z["nll"] <= r["none"]["nll"] - np.log1p(-alpha) + 1e-10
                            assert abs(z["gap"] - z["conf"] + z["fair"]) < 1e-10
                            if alpha:
                                assert z["worst"] <= np.log(6 / alpha) + 1e-10

                def people(rule, tag):
                    return np.mean([v[q]["rows"][rule][tag]["people"] for v in a], axis=0)

                if k == "joint_8":
                    for rule, tag in (("unit2", "none"), ("base", "mix"), ("unit2", "mix")):
                        print(
                            q,
                            path,
                            k,
                            rule,
                            tag,
                            contrast(people(rule, tag) - people("base", "none")),
                        )


if __name__ == "__main__":
    oracle()
    audit()
