"""Replay saved checkpoints and cross-check the independent runs."""
import sys
sys.dont_write_bytecode = True
import json
import probe as q
import jet
import compact
import factor
import verify
import summarize_pairs as sp
import numpy as np


def load(name):
    return json.loads((q.HERE/name).read_text())


def main():
    saved = load("summary.json")
    direct = load("jet.json")
    old = load("../runs.json")
    compressed = load("compact.json")
    factors = load("factor.json")
    time = load("runtime.json")
    scales = load("radial.json")
    np.testing.assert_allclose(factor.test_factorization(), factors["volterra_errors"], atol=1e-13)
    compact.verify()
    validated = 0
    for name in ("digits", "audio"):
        test, target, _ = q.exp.load_data(name, q.HERE.parents[1]/"audio")[-1]
        n = len(target)
        for task in ("clean","pair"):
            stem = f"{name}_{task}"
            rows = load(f"{stem}.json")
            ok = sp.scores(rows, n, task=="pair", q.METHODS)
            for k, correct in ok.items():
                r = saved[stem]["variants"][k]
                np.testing.assert_allclose(correct.mean(), r["acc"], atol=1e-14)
                if task=="pair":
                    np.testing.assert_allclose(correct.all(1).mean(),r["both_correct"],atol=1e-14)
            if task=="clean":
                for r in rows:
                    if r["kind"] not in q.OFFSET:
                        continue
                    baseline = old[f"{name}_{r['seed']}_{r['kind']}"]
                    assert r["correct"] == baseline["test"]["correct"]
                    assert r["epoch"] == baseline["selected_epoch"]
                    np.testing.assert_allclose(r["ce"], baseline["test"]["ce"], atol=1e-10)
                    validated += 1
        for method in ("jet", "compact_square", "compact_hx", "kernel"):
            timings = [r for r in time[name]["runs"] if r["method"]==method]
            assert len(timings)==5
            assert all(t["correct"]==scales[name][method]["raw"]["1.0"]["correct"] for t in timings)
        for method, summary in time[name]["summary"].items():
            timings = [r for r in time[name]["runs"] if r["method"]==method]
            for field in ("cpu","wall"):
                np.testing.assert_allclose(summary[field]["median"],np.median([r[field] for r in timings]))
        for kind, model in compressed[name]["models"].items():
            score = compact.replay(model, test)
            assert q.exp.metrics(score, target, None)["correct"]==compressed[name]["rows"][kind]["correct"]
        selected = compressed[name]["rows"]
        assert selected["square_own"]["chosen"]==selected["hx_small_own"]["chosen"]
        assert selected["square_own"]["correct"]==selected["hx_small_own"]["correct"]
        for label in ("plain", "tail"):
            model = direct["runs"][f"{name}_{label}"]["models"]["jet"]
            pred = jet.replay(model["model"], test)
            assert q.exp.metrics(pred,target,None)["correct"] == model["correct"]
            np.testing.assert_allclose(pred, jet.replay(model["model"], -test), atol=1e-10)
            print(name, label, model["acc"])
    assert validated==40
    print(validated, "clean run correctness vectors and chosen epochs match")
    witness = verify.separation()
    np.testing.assert_allclose(witness["raw"],load("verified.json")["witness"]["raw"],atol=1e-12)
    print("two-step witness and direct models verified")


if __name__=="__main__":
    main()
