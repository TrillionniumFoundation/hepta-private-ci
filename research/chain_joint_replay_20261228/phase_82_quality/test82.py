"""Logic-only examples in memory. No filesystem fixtures, real parties or scientific trials."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
import importlib.util

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("audit82", HERE / "audit82.py")
x = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(x)


def token(*nums):
    return x.digest(["LOGIC_ONLY", *nums])


def tiny(n=1, case=None, branch=None):
    """One opaque bit per logical group. 20 is the unchanged step37 lower bound."""
    docs = {}

    def save(key, value):
        docs[key] = value
        return x.digest(value)

    def read(key):
        value = docs[str(key)]
        return value, x.digest(value)

    extra = ["lexical3", "mixture3"]
    arms = list(x.r.BASE) + extra
    anchor = token("hold")
    b = dict(meter=token("meter"), currency="USD", per_arm=[50, 0, 0], total=[2000, 0, 0])
    if case == "total":
        b["total"][0] = 60
    past = dict(schema="b05-prior-usage-1", context=token("context"), head=token("head", 0), ordinal=0,
                observed_us=1, owner_history_pin=token("owner", 0), parent=token("c", 0),
                prior_exposure=[[anchor, token("prior"), token("prior-content")]],
                prior_prompts=[token("historical-prompt")], prior_training_groups=[], retention=[anchor],
                source_rule=token("src"), role_policy=token("role"), budget_contract=x.digest(b), budget=b,
                extra_controls=extra, history_status="closed")
    pp = save("prior", past)
    controls = sorted(arms[1:])
    spec = dict(schema="b03-outer-design-v1", prior_sha256=pp, primary="lexical3", metric=token("bit"),
                alpha_ppm=50000, minimum_gain_ppm=0, retention_drop_ppm=0, unit="independent_lineage",
                windows=3, controls=controls, control_methods={k: token("method", k) for k in controls},
                strong_artifacts={k: token("artifact", k) for k in extra}, training_rule=token("train"))
    rp = save("rules", spec)
    args = SimpleNamespace(historical=None, prior=("prior", pp), rules=("rules", rp), window=[],
                           declare=None, sources=None, freeze=None)
    history = {token("prior")}
    for j in range(1, n + 1):
        q = str(j) + "/"
        z = 10 * j

        def h(*parts):
            return token(j, *parts)

        a = {k: h("artifact", k) for k in arms}
        a.update(current=token("c", j - 1), candidate=token("c", j), **spec["strong_artifacts"])
        if case == "strong":
            a["lexical3"] = h("new")
        w = dict(schema="pon-model-exposure-window-v2", scope="reported-disclosure-continuity-no-independent-acceptance",
                 context=past["context"], ordinal=j, previous=token("head", j-1), preregistration=h("reg"),
                 run_plan=h("plan"))
        wi = x.r.window_id(w)
        intent = dict(schema="b03-intent-v1", window=w, prior_history_pin=token("owner", j-1),
                      preregistration=h("reg"), calibration_lock=h("lock"), source_rule=past["source_rule"],
                      role_policy=past["role_policy"], budget_contract=past["budget_contract"], generator=h("gen"),
                      evaluator=h("eval"), observer=h("obs"), custodian=h("cust"), frozen_us=z, start_us=z+1,
                      end_us=z+2, minimum_window_us=1, selected="current", artifacts=a)
        ip = save(q+"intent.json", intent)
        reg = x.digest(["b03-register-v1", rp, ip, wi])
        if branch == "declare":
            args.declare = Path(str(j))
            break
        rows = [[h("i", k), h("g", k), h("content", k)] for k in range(19 if case == "few" else 20)]
        cal = [[h("ci"), h("cg"), h("cc")]]
        tasks = [dict(id=i, group=g, prompt=h("p", i), partition="evaluation" if [i, g, c] in rows else "calibration")
                 for i, g, c in sorted(rows + cal)]
        receipts = {name: h(name) for name in x.RECEIPTS}
        plan = dict(intent, schema="b05-blind-window-1", roster=rows, calibration_roster=cal, tasks=tasks,
                    probe_prompts=[], training_groups=[], sealed_us=z+2, sealed_sha256=h("sealed"), **receipts)
        plan_pin = save(q+"plan.json", plan)
        history.add(h("cg"))

        def source(g):
            return [token(g, "project"), token(g, "family")]

        active = {g: source(g) + [z+1] for _, g, _ in rows}
        if case == "lineage":
            active[rows[0][1]][1] = active[rows[1][1]][1]
        if case == "earlier":
            active[rows[0][1]][0] = source(token("prior"))[0]
        ids = [anchor] + [t[0] for t in rows]
        truth = {i: token("equal", i) for i in ids}
        if case == "lineage_remap" and j == 2:
            old_id = token("prior")
            original = source

            def source(g):
                return [token("replacement"), token("family")] if g == old_id else original(g)

        if case == "retention_token" and j == 2:
            truth[anchor] = token("remapped")
        sp = save(q+"sources.json", dict(schema="b03-unlabeled-v1", registration=reg, plan_sha256=plan_pin,
                  custodian=h("cust"), target_pin=x.digest(truth), active=active, blocked={g: source(g) for g in history},
                  stamp_us=z+3, independence_receipt=h("ind"), **receipts))
        history.update(active)
        cat = x.digest(["b03-catalog-v1", reg, plan_pin, sp])
        if branch == "sources":
            args.sources = (str(j), reg)
            break
        calls, meters, answers = {}, {}, {}
        for k in arms:
            calls[k], answers[k] = {}, {}
            runs = {}
            for i in ids:
                ok = k == "candidate" or i == anchor
                if k == "candidate" and (case == "drop" and i == anchor or case == "flat" and i != anchor):
                    ok = False
                state = "timeout" if case == "exit" and k == "candidate" and i == ids[1] else "completed"
                runs[i] = dict(state=state, usage_receipt=h("run", k, i), cost=[1, 0, 0])
                v = (truth[i] if ok else token("other", i)) if state == "completed" else None
                calls[k][i] = x.forecast(wi, i, k, a[k], state, v)
                answers[k][i] = v
            meters[k] = dict(artifact=a[k], fixed_cost=[40 if case == "cost" else 1, 0, 0],
                             meter_receipt=h("meter", k), tasks=runs)
        cp = save(q+"commitments.json", dict(schema="b03-forecasts-v1", catalog=cat, observer=h("obs"),
                  stamp_us=z+4, seal_receipt=h("stamp"), calls=calls))
        lock = x.digest(["b03-lock-v1", cat, cp])
        if branch == "freeze":
            args.freeze = (str(j), reg, cat)
            break
        if case == "edit":
            answers["current"][ids[1]] = truth[ids[1]]
        if case == "missing":
            del answers["pooled"][ids[1]]
        if case == "target":
            truth[ids[2]] = token("bad")
        opening = z + (4 if case == "early" else 5)
        scores = dict(schema="b03-opened-v1", lock=lock, evaluator=h("eval"), metric=spec["metric"],
                      disclosure_us=opening, targets=truth, predictions=answers)
        g = dict(window=wi, run_plan=w["run_plan"], predecessor_model=a["current"], candidate_model=a["candidate"],
                 adopted_model=a["current"] if case == "retain" else a["candidate"],
                 decision="no_update" if case == "retain" else "adopted", consumer_receipt=h("consumer"))
        stop = case == "abort"
        usage = dict(schema="b05-blind-usage-1", plan_sha256=plan_pin, sealed_sha256=plan["sealed_sha256"],
                     usage_receipt=h("usage"), next_history_pin=token("owner", j), next_head=token("head", j),
                     disclosure_us=opening, terminal_us=z+6, status="aborted" if stop else "completed",
                     arms=meters, generation=None if stop else g)
        end = save(q+"terminal.json", dict(schema="b03-terminal-v1", lock=lock, usage_sha256=save(q+"usage.json", usage),
                   scores_sha256=None if stop else save(q+"scores.json", scores), evaluator=h("eval"),
                   observer=h("obs"), release_receipt=h("release")))
        args.window.append((str(j), reg, cat, lock, end))
    with patch.object(x, "file_pair", read):
        return x.run(args)


class Logic(TestCase):
    def test_equal_group_arithmetic(self):
        d = x.paired({"a": True, "b": True, "c": False}, {"a": False, "b": False, "c": True},
                     {"a": 1, "b": 1, "c": 2})
        self.assertEqual((d["equal_difference"], d["counts"], d["pooled_pp"]), ("0", [0, 2, 1, 0], 33.333333))

    def test_no_early_opening(self):
        for step, item in [("declare", "registration"), ("sources", "catalog"), ("freeze", "lock")]:
            report = tiny(branch=step)
            self.assertEqual(report["decision"], "HOLD")
            self.assertIn(item, report)
            self.assertEqual(report["paired"], [])

    def test_original_threshold_and_bindings(self):
        for case, why in [("few", "INSUFFICIENT_GROUPS"), ("lineage", "SHARED_LINEAGE"),
                          ("strong", "CONTROL_DRIFT"), ("edit", "PREDICTION_DRIFT"), ("earlier", "SHARED_LINEAGE"),
                          ("target", "TARGET_BINDING"), ("early", "REVEAL_ORDER"), ("missing", "KEY_ALIGNMENT")]:
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, why):
                tiny(case=case)

    def test_previous_window_pins(self):
        with self.assertRaisesRegex(ValueError, "ANCESTRY_DRIFT"):
            tiny(n=2, case="lineage_remap")
        with self.assertRaisesRegex(ValueError, "RETENTION_LABEL_DRIFT"):
            tiny(n=2, case="retention_token")

    def test_cost_and_retention(self):
        for case, why in [("drop", "RETENTION_DROP"), ("flat", "GAIN_UNPROVEN"),
                          ("cost", "ARM_OVER_BUDGET"), ("total", "TOTAL_OVER_BUDGET"),
                          ("retain", "PARENT_RETAINED"), ("abort", "ABORT_WITHOUT_SCORES")]:
            d = tiny(case=case)
            self.assertEqual(d["decision"], "HOLD")
            self.assertIn(why, d["stops"])

    def test_exits_remain_assigned(self):
        d = tiny(n=2, case="exit")
        self.assertIn("NONCOMPLETION", d["stops"])
        self.assertEqual(d["later_windows_not_read"], 1)
        self.assertEqual(d["paired"][0]["fresh"]["lexical3"]["counts"], [0, 19, 0, 1])
        self.assertEqual(d["legacy"]["declared_spent"], [154, 0, 0])

    def test_complete_logic_never_activates(self):
        d = tiny(n=3)
        self.assertEqual(d["decision"], "REVIEW_ONLY")
        self.assertEqual(d["legacy"]["decision"], "NO_UPDATE")
        self.assertEqual(d["legacy"]["declared_spent"], [462, 0, 0])
        self.assertFalse(any(d[k] for k in x.BASE))
        self.assertEqual(len(d["paired"]), 3)
        self.assertEqual(d["paired"][0]["fresh"]["lexical3"]["alpha_fraction"], "1/360")

    def test_incomplete(self):
        d = tiny()
        self.assertEqual(d["decision"], "HOLD")
        self.assertIn("THREE_GENERATIONS_INCOMPLETE", d["stops"])


if __name__ == "__main__":
    main()
