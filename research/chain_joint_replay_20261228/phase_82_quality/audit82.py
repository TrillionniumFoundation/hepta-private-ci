"""Offline, research-only paired audit over the unmodified step37 declarations."""
import argparse
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from types import ModuleType

HERE = Path(__file__).resolve().parent
REVIEW = "76a2e8a519dd0f3cc84f3207a45c8213a870fe5208f817f7f84d127020d941e3"
PROJECTION = "6333a81bf548883eac2aa8ae48b64137b728c72b8c6fe56f7d464a18ef4e9f3b"
REPORT = "c6a1e8b3bb72085bc497aac7ed9a55c37038b962f82b8126f4c8712cf5d4a26b"
INTENT = ("window preregistration prior_history_pin calibration_lock source_rule role_policy "
          "budget_contract generator observer evaluator custodian frozen_us minimum_window_us "
          "start_us end_us selected artifacts").split()
RECEIPTS = "rights_receipt grouping_receipt no_feedback_receipt alignment_receipt custody_receipt".split()
BASE = dict(production_activation=False, adoption_authorized=False, external_acceptance=False,
            authority_verified=False, independence_verified=False, model_execution=False)
MILLION = 1_000_000


def legacy():
    path = HERE / "review37.py"
    body = path.read_bytes()
    if sha256(body).hexdigest() != REVIEW:
        raise ValueError("REVIEW_PIN")
    mod = ModuleType("review37")
    mod.__file__ = str(path)
    exec(compile(body, str(path), "exec"), vars(mod))
    return mod


r = legacy()
need, oid, num, fields = r.need, r.oid, r.num, r.fields


def digest(obj):
    return sha256(r.canonical(obj)).hexdigest()


def file_pair(path):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 96 * 1024**2, "FILE")
    b = path.read_bytes()
    return json.loads(b, object_pairs_hook=r.unique), sha256(b).hexdigest()


def pin(path, expected):
    value, h = file_pair(path)
    need(h == oid(expected), "PIN")
    return value


def keyed(obj, ids):
    need(type(obj) is dict and obj.keys() == set(ids), "KEY_ALIGNMENT")
    return obj


def summarize(groups):
    """Each group retains the full 2x2 table. Use exact rational differences."""
    need(bool(groups), "NO_GROUPS")
    total = [0] * 4
    differences = []
    for cell in groups:
        need(len(cell) == 4 and sum(cell) > 0, "EMPTY_CELL")
        for i, count in enumerate(cell):
            total[i] += num(count, 0)
        differences.append(Q(cell[1] - cell[2], sum(cell)))
    d = sum(differences) / len(differences)
    return dict(groups=len(differences), assigned=sum(total), counts=total, equal_difference=str(d),
                equal_pp=round(float(100 * d), 6),
                pooled_pp=round(float(Q(100 * (total[1] - total[2]), sum(total))), 6))


def paired(x, y, groups):
    keyed(x, groups)
    keyed(y, groups)
    tables = {}
    for ident, group in groups.items():
        need(type(x[ident]) is bool and type(y[ident]) is bool, "SCORE_TYPE")
        tables.setdefault(group, [0] * 4)[(0 if x[ident] else 2) + (0 if y[ident] else 1)] += 1
    return summarize(tables.values())


def historical(path):
    p = pin(path / "projection.json", PROJECTION)
    archive = pin(path / "report.json", REPORT)
    need(p["pairs"][0] == ["quadratic3", "lexical3"], "HISTORICAL_ENDPOINT")
    result = {}
    for name, key in (("history", "phase61"), ("later", "phase63")):
        by_package = {}
        cells = []
        for source, _, n, pairs in p[name]["files"]:
            t = pairs[0]
            need(n == sum(t), "HISTORICAL_GROUP")
            cells.append(t)
            before = by_package.setdefault(source, [0] * 4)
            by_package[source] = [a + b for a, b in zip(before, t, strict=True)]
        levels = {"file": cells}
        if name == "later":
            levels["crate"] = by_package.values()
        result[key] = {}
        for unit, parts in levels.items():
            a = summarize(parts)
            b = archive[key]["fixed_primary_by_" + unit]
            need(a["counts"] == [b[k] for k in ("both_correct", "left_only", "right_only", "both_wrong")]
                 and (a["groups"], a["assigned"], a["equal_difference"]) ==
                 (b["groups"], b["rows"], b["equal_group_fraction"]), "HISTORICAL_REPLAY")
            result[key][unit] = a
    return dict(**BASE, historical_reconciled=True, eligible_new_windows=0, decision="HOLD",
                original_decision=archive["decision"], stops=["HISTORICAL_ONLY"], panels=result)


def forecast(window, task, arm, artifact, state, token):
    # A digest binds the opaque prediction to one arm and task, without opening a label.
    return digest(["b03-call-v1", window, task, arm, artifact, state, token])


def gains(result, rules, controls):
    # Additional research rule. No change to legacy decisions or thresholds.
    a = Q(rules["alpha_ppm"], MILLION * 3 * controls)
    radius = math.sqrt(2 * math.log(float(1 / a)) / result["groups"])
    # Compare the lower limit rounded down to whole ppm, never the display value.
    floor = max(-MILLION, math.floor(MILLION * (float(Q(result["equal_difference"])) - radius)))
    return dict(result, alpha_fraction=str(a), lower_ppm=floor, meets=floor > rules["minimum_gain_ppm"])


class Series:
    def __init__(self, prior, prior_pin, rules, rule_pin):
        self.legacy = r.Audit(prior)
        self.held = {t: g for t, g, _ in prior["prior_exposure"] if t in self.legacy.retained}
        fields(rules, "schema prior_sha256 primary metric alpha_ppm minimum_gain_ppm retention_drop_ppm "
                      "unit windows controls control_methods strong_artifacts training_rule")
        need(rules["schema"] == "b03-outer-design-v1" and rules["prior_sha256"] == oid(prior_pin)
             and rules["primary"] == "lexical3" and rules["unit"] == "independent_lineage"
             and num(rules["windows"], 3, 3) == 3, "DESIGN")
        self.controls = sorted(set(self.legacy.arms) - {"candidate"})
        need(set(("lexical3", "mixture3")) <= set(self.controls) and rules["controls"] == self.controls,
             "STRONG_CONTROLS")
        for x in keyed(rules["control_methods"], self.controls).values():
            oid(x)
        for x in keyed(rules["strong_artifacts"], prior["extra_controls"]).values():
            oid(x)
        oid(rules["training_rule"])
        oid(rules["metric"])
        num(rules["alpha_ppm"], 1, MILLION - 1)
        num(rules["minimum_gain_ppm"], 0, MILLION)
        num(rules["retention_drop_ppm"], 0, MILLION)
        self.rules, self.rule_pin = rules, oid(rule_pin)
        self.ancestry = {}
        self.original, self.targets = None, None
        self.seen_targets = set()
        self.observed = []
        self.stops = set()
        self.waiting = self.catalog = None

    def declare(self, intent, intent_pin):
        a = self.legacy
        need(not self.stops and not a.stopped and len(a.rows) < 3 and self.waiting is None
             and self.catalog is None, "PREVIOUS_STOP")
        fields(intent, "schema " + " ".join(INTENT))
        need(intent["schema"] == "b03-intent-v1" and intent["selected"] in r.CONTROLS, "INTENT")
        need(intent["prior_history_pin"] == a.history and intent["source_rule"] == a.source and
             intent["role_policy"] == a.roles and intent["budget_contract"] == a.contract, "CONTEXT")
        need(len({oid(intent[k]) for k in ("observer", "generator", "evaluator", "custodian")}) == 4, "ROLES")
        oid(intent["calibration_lock"])
        window = r.binding(a.ordinal + 1, a.head, a.context, intent["window"], oid(intent["preregistration"]))
        need(intent["window"]["run_plan"] not in a.used_plans, "PLAN_REUSE")
        arts = keyed(intent["artifacts"], a.arms)
        need(arts["current"] == a.parent and arts["candidate"] not in a.candidates and
             len({oid(x) for x in arts.values()}) == len(arts), "ARM_IDENTITY")
        need(all(arts[k] == v for k, v in self.rules["strong_artifacts"].items()), "CONTROL_DRIFT")
        f, s, e, m = [num(intent[k]) for k in ("frozen_us", "start_us", "end_us", "minimum_window_us")]
        need(a.after < f < s < e and e - s >= m, "EARLY_FREEZE")
        return digest(["b03-register-v1", self.rule_pin, oid(intent_pin), window])

    def sources(self, folder, register_sha):
        intent, ip = file_pair(folder / "intent.json")
        need(self.declare(intent, ip) == oid(register_sha), "REGISTRATION")
        p, pp = file_pair(folder / "plan.json")
        need(all(p[k] == intent[k] for k in INTENT), "INTENT_DRIFT")
        a = self.legacy
        blocked = set(a.groups) | r.opaque_set(p["training_groups"]) | {line[1] for line in p["calibration_roster"]}
        a.plan(p, pp)
        group = {i: g for i, g, _ in p["roster"]}
        source, sp = file_pair(folder / "sources.json")
        fields(source, "schema registration plan_sha256 custodian target_pin active blocked stamp_us "
                       "independence_receipt " + " ".join(RECEIPTS))
        need(source["schema"] == "b03-unlabeled-v1" and source["registration"] == register_sha and
             source["plan_sha256"] == pp and source["custodian"] == p["custodian"] and
             all(source[k] == p[k] for k in RECEIPTS), "SOURCE_BINDING")
        oid(source["target_pin"])
        a.use(source["independence_receipt"])
        need(num(source["stamp_us"]) >= p["sealed_us"], "CATALOG_SEAL")
        projects, families = set(), set()
        for g, entry in keyed(source["blocked"], blocked).items():
            project, family = map(oid, r.vec(entry, 2, 2))
            need(self.ancestry.setdefault(g, (project, family)) == (project, family), "ANCESTRY_DRIFT")
            projects.add(project)
            families.add(family)
        for g, entry in keyed(source["active"], group.values()).items():
            project, family, acquired = r.vec(entry, 3, 3)
            oid(project)
            oid(family)
            need(p["start_us"] <= num(acquired) <= p["end_us"], "SOURCE_TIME")
            need(g not in self.ancestry and project not in projects and family not in families, "SHARED_LINEAGE")
            self.ancestry[g] = (project, family)
            projects.add(project)
            families.add(family)
        catalog = digest(["b03-catalog-v1", register_sha, pp, sp])
        self.catalog = (p, group, source, catalog)
        return catalog

    def freeze(self, folder, register_sha, catalog):
        need(self.sources(folder, register_sha) == oid(catalog), "CATALOG_DRIFT")
        p, group, source, _ = self.catalog
        a = self.legacy
        sealed, cp = file_pair(folder / "commitments.json")
        fields(sealed, "schema catalog observer stamp_us seal_receipt calls")
        need(sealed["schema"] == "b03-forecasts-v1" and sealed["catalog"] == catalog and
             sealed["observer"] == p["observer"] and num(sealed["stamp_us"]) > source["stamp_us"], "PREDICTION_SEAL")
        a.use(sealed["seal_receipt"])
        for rows in keyed(sealed["calls"], a.arms).values():
            for h in keyed(rows, set(group) | a.retained).values():
                oid(h)
        lock = digest(["b03-lock-v1", catalog, cp])
        self.catalog = None
        self.waiting = (p, group, source, sealed, lock)
        return lock

    def open(self, folder, freeze_sha, terminal_pin):
        p, fresh, source, sealed, lock = self.waiting
        a = self.legacy
        need(lock == oid(freeze_sha), "FREEZE_MISMATCH")
        terminal = pin(folder / "terminal.json", terminal_pin)
        fields(terminal, "schema lock usage_sha256 scores_sha256 evaluator observer release_receipt")
        need(terminal["schema"] == "b03-terminal-v1" and terminal["lock"] == lock and
             terminal["evaluator"] == p["evaluator"] and terminal["observer"] == p["observer"], "TERMINAL")
        a.use(terminal["release_receipt"])
        usage = pin(folder / "usage.json", terminal["usage_sha256"])
        a.reconcile(p, usage, set(fresh))
        need(sealed["stamp_us"] < usage["disclosure_us"], "REVEAL_ORDER")
        self.stops.update(a.notes)
        if usage["status"] == "aborted" and terminal["scores_sha256"] is None:
            self.stops.add("ABORT_WITHOUT_SCORES")
            self.waiting = None
            return
        scores = pin(folder / "scores.json", terminal["scores_sha256"])
        fields(scores, "schema lock evaluator metric disclosure_us targets predictions")
        need(scores["schema"] == "b03-opened-v1" and scores["lock"] == lock and
             scores["evaluator"] == p["evaluator"] and scores["metric"] == self.rules["metric"] and
             num(scores["disclosure_us"]) == usage["disclosure_us"], "OPENING")
        ids = set(fresh) | a.retained
        truth = keyed(scores["targets"], ids)
        need(digest(truth) == source["target_pin"] and len(set(map(oid, truth.values()))) == len(ids),
             "TARGET_BINDING")
        known = {i: truth[i] for i in self.held}
        if self.targets is None:
            self.targets = known
        need(self.targets == known, "RETENTION_LABEL_DRIFT")
        need(self.seen_targets.isdisjoint(truth[i] for i in fresh), "TASK_TOKEN_REUSE")
        self.seen_targets.update(truth.values())
        hits = {"fresh": {}, "retention": {}}
        for arm, answers in keyed(scores["predictions"], a.arms).items():
            outcomes = {}
            for task, answer in keyed(answers, ids).items():
                state = usage["arms"][arm]["tasks"][task]["state"]
                if state == "completed":
                    oid(answer)
                else:
                    need(answer is None, "FAILED_OUTPUT")
                expected = forecast(a.rows[-1]["window"], task, arm, p["artifacts"][arm], state, answer)
                need(expected == sealed["calls"][arm][task], "PREDICTION_DRIFT")
                outcomes[task] = state == "completed" and answer == truth[task]
            hits["fresh"][arm] = {i: outcomes[i] for i in fresh}
            hits["retention"][arm] = {i: outcomes[i] for i in self.held}
        new, old = hits["fresh"], hits["retention"]
        if self.original is None:
            self.original = old["current"]
        effects = {arm: gains(paired(new["candidate"], new[arm], fresh), self.rules, len(self.controls))
                   for arm in self.controls}
        keeps = {k: paired(old["candidate"], x, self.held)
                 for k, x in (("current", old["current"]), ("initial", self.original))}
        if not all(z["meets"] for z in effects.values()):
            self.stops.add("GAIN_UNPROVEN")
        if any(Q(z["equal_difference"]) < -Q(self.rules["retention_drop_ppm"], MILLION) for z in keeps.values()):
            self.stops.add("RETENTION_DROP")
        cost_stops = set(a.notes) - {"PARENT_RETAINED"}
        self.observed.append(dict(primary=self.rules["primary"], fresh=effects, retention=keeps,
                                  execution_and_budget_complete=not cost_stops,
                                  lock=lock, terminal_sha256=terminal_pin, window=a.rows[-1]["window"]))
        self.waiting = None

    def result(self, **extra):
        meta = self.legacy.result()
        stop = set(self.stops)
        if len(self.observed) < 3:
            stop.add("THREE_GENERATIONS_INCOMPLETE")
        if self.catalog is not None:
            stop.add("AWAITING_FORECAST_SEAL")
        if self.waiting is not None:
            stop.add("AWAITING_DISCLOSURE")
        eligible = not stop and meta["metadata_complete"]
        return dict(**BASE, decision="REVIEW_ONLY" if eligible else "HOLD", rule_sha256=self.rule_pin,
                    suggested_action="INDEPENDENT_REVIEW" if eligible else "NO_UPDATE",
                    stops=sorted(stop), legacy=meta, paired=self.observed, research_rule_only=True, **extra)


def run(args):
    if args.historical:
        need(not any((args.prior, args.rules, args.window, args.declare, args.sources, args.freeze)), "MIXED_HISTORY")
        return historical(args.historical)
    if not any((args.prior, args.rules, args.window, args.declare, args.sources, args.freeze)):
        return dict(**BASE, decision="HOLD", suggested_action="NO_UPDATE", observed_windows=0,
                    declared_spent=None, stops=["NO_CLOSED_PRIOR", "NO_DESIGN", "NO_EXTERNAL_WINDOWS"])
    need(args.prior and args.rules and (args.window or args.declare or args.sources or args.freeze), "DESIGN_REQUIRED")
    p, pp = args.prior
    rfile, rp = args.rules
    series = Series(pin(Path(p), pp), pp, pin(Path(rfile), rp), rp)
    for index, (folder, registered, catalog, locked, opened) in enumerate(args.window):
        loc = Path(folder)
        series.freeze(loc, registered, catalog)
        series.open(loc, locked, opened)
        if series.stops:
            return series.result(later_windows_not_read=len(args.window) - index - 1)
    if args.declare:
        intent, ip = file_pair(args.declare / "intent.json")
        return series.result(registration=series.declare(intent, ip), phase="DECLARED")
    if args.sources:
        folder, registered = args.sources
        return series.result(catalog=series.sources(Path(folder), registered), phase="SOURCE_SEALED")
    if args.freeze:
        folder, registered, catalog = args.freeze
        return series.result(lock=series.freeze(Path(folder), registered, catalog), phase="SEALED")
    return series.result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", nargs=2, metavar=("FILE", "SHA"))
    parser.add_argument("--rules", nargs=2, metavar=("FILE", "SHA"))
    parser.add_argument("--window", nargs=5, action="append", default=[],
                        metavar=("DIR", "REG", "CATALOG", "LOCK", "END"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--historical", type=Path)
    mode.add_argument("--declare", type=Path)
    mode.add_argument("--sources", nargs=2, metavar=("DIR", "REG"))
    mode.add_argument("--freeze", nargs=3, metavar=("DIR", "REG", "CATALOG"))
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args)
    except (TypeError, ValueError, KeyError, IndexError, AttributeError, OverflowError, RecursionError, OSError) as exc:
        reason = str(exc) if type(exc) is ValueError and re.fullmatch("[A-Z_]+", str(exc)) else "MALFORMED_INPUT"
        print(json.dumps(dict(**BASE, decision="HOLD", suggested_action="NO_UPDATE", stops=[reason]), sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 3 if args.require_complete and result["decision"] == "HOLD" else 0


if __name__ == "__main__":
    raise SystemExit(main())
