"""Exact-record posterior for two shared static drift environments.

An observation-model component. It does not execute controls, establish
physical completeness, or establish an owner connection. Only drift varies
between environments. Exact model records are distinct from owner evidence.
"""
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction

from outward_decimal import Outward, encode, rational


def _number_list(values, n, label):
    if type(values) is not list or len(values) != n:
        raise ValueError(label + " must contain one scalar per cell")
    return tuple(rational(x) for x in values)


def posterior_from_statistics(beta_by_environment, diffusion, prior_one,
                              displacement, active_time, *, precision=100):
    """Enclose the posterior for already validated exact sufficient statistics."""
    if type(diffusion) is not list or not 1 <= len(diffusion) <= 8:
        raise ValueError("one to eight cells required")
    n = len(diffusion)
    ds = _number_list(diffusion, n, "diffusion")
    if any(d <= 0 for d in ds):
        raise ValueError("positive diffusion required")
    if type(beta_by_environment) is not list or len(beta_by_environment) != 2:
        raise ValueError("exactly two drift environments required")
    beta = tuple(_number_list(row, n, "drift environment")
                 for row in beta_by_environment)
    p = rational(prior_one)
    if not 0 <= p <= 1:
        raise ValueError("prior must lie in [0,1]")
    ss = _number_list(displacement, n, "displacement")
    aa = _number_list(active_time, n, "active time")
    if any(a < 0 or (a == 0 and s != 0) for s, a in zip(ss, aa)):
        raise ValueError("nonnegative activity and no displacement without activity required")
    ell = rational(sum(
        (-(b1-b0)*s/(2*d)-(b1*b1-b0*b0)*a/(4*d)
         for b0, b1, d, s, a in zip(beta[0], beta[1], ds, ss, aa)),
        Fraction(0)))
    ar = Outward(precision)
    status = "enclosed"
    if p == 0 or p == 1 or ell == 0:
        interval = ar.probability(ar.point(p))
    elif abs(ell) > 20000:
        interval, status = (Decimal(0), Decimal(1)), "numeric_domain_unresolved"
    else:
        try:
            if ell > 0:
                factor = ar.exp(ar.point(-ell))
                numerator = ar.point(p)
                interval = ar.probability(ar.div(
                    numerator, ar.add(numerator, ar.mul(ar.point(1-p), factor))))
            else:
                numerator = ar.mul(ar.point(p), ar.exp(ar.point(ell)))
                interval = ar.probability(ar.div(
                    numerator, ar.add(ar.point(1-p), numerator)))
        except (ArithmeticError, ValueError):
            interval, status = (Decimal(0), Decimal(1)), "numeric_domain_unresolved"
    return dict(log_likelihood_ratio_exact=str(ell),
                prior_one_exact=str(p), posterior_one=encode(interval),
                numerical_status=status, precision=precision)


class ObservedStaticDrift:
    """Atomic complete held-window observations on a fixed absolute horizon.

    Every cell covers the same complete window. Actions are fixed inside that
    window and gated during refractory periods. Records assert exact events
    and endpoints; acceptance does not establish physical origin.
    """
    _MODEL_KEYS = frozenset((
        "beta_by_environment", "diffusion", "reset", "refractory", "caps",
        "prior_one", "absolute_start", "absolute_deadline", "initial_states"))

    def __init__(self, model, *, precision=100):
        if type(model) is not dict or set(model) != self._MODEL_KEYS:
            raise ValueError("exact static-drift model fields required")
        if type(model["diffusion"]) is not list or not 1 <= len(model["diffusion"]) <= 8:
            raise ValueError("one to eight cells required")
        n = len(model["diffusion"])
        ds = _number_list(model["diffusion"], n, "diffusion")
        aa = _number_list(model["reset"], n, "reset")
        rr = _number_list(model["refractory"], n, "refractory")
        uu = _number_list(model["caps"], n, "caps")
        beta_raw = model["beta_by_environment"]
        if type(beta_raw) is not list or len(beta_raw) != 2:
            raise ValueError("exactly two drift environments required")
        beta = tuple(_number_list(row, n, "drift environment") for row in beta_raw)
        if any(d <= 0 or a <= 0 or r <= 0 or u < 0
               for d, a, r, u in zip(ds, aa, rr, uu)):
            raise ValueError("positive diffusion/reset/refractory and nonnegative caps required")
        p = rational(model["prior_one"])
        start, end = rational(model["absolute_start"]), rational(model["absolute_deadline"])
        if not 0 <= p <= 1 or end < start:
            raise ValueError("valid prior and ordered absolute root times required")
        if type(model["initial_states"]) is not list or len(model["initial_states"]) != n:
            raise ValueError("one initial state per cell required")
        states = []
        for row, refractory in zip(model["initial_states"], rr):
            if type(row) is not dict:
                raise ValueError("state must be an object")
            if row.get("phase") == "active" and set(row) == {"phase", "distance"}:
                x = rational(row["distance"])
                if x <= 0:
                    raise ValueError("positive initial active distance required")
                states.append(dict(phase="active", distance=x, age=Fraction(0), count=0))
            elif row.get("phase") == "refractory" and set(row) == {"phase", "age"}:
                age = rational(row["age"])
                if not 0 <= age < refractory:
                    raise ValueError("initial refractory age must be in [0,r)")
                states.append(dict(phase="refractory", distance=Fraction(0), age=age, count=0))
            else:
                raise ValueError("initial phase fields do not match the observation contract")
        Outward(precision)
        self._n, self._beta = n, beta
        self._diffusion, self._reset, self._refractory, self._caps = ds, aa, rr, uu
        self._prior, self._start, self._deadline, self._now = p, start, end, start
        self._precision, self._states = precision, states
        self._s, self._a = [Fraction(0)]*n, [Fraction(0)]*n
        self._windows = 0
        self._initial_states = deepcopy(states)

    def _posterior(self, ss=None, aa=None):
        return posterior_from_statistics(
            [list(row) for row in self._beta], list(self._diffusion), self._prior,
            list(self._s if ss is None else ss), list(self._a if aa is None else aa),
            precision=self._precision)

    def snapshot(self):
        def encode_state(row):
            return dict(phase=row["phase"], distance_exact=str(row["distance"]),
                        age_exact=str(row["age"]), future_count=row["count"])
        return dict(
            model_contract=dict(
                beta_by_environment_exact=[[str(x) for x in row] for row in self._beta],
                diffusion_exact=[str(x) for x in self._diffusion],
                reset_exact=[str(x) for x in self._reset],
                refractory_exact=[str(x) for x in self._refractory],
                caps_exact=[str(x) for x in self._caps],
                prior_one_exact=str(self._prior), absolute_start_exact=str(self._start),
                absolute_deadline_exact=str(self._deadline),
                initial_states=[encode_state(row) for row in self._initial_states]),
            observed_through_exact=str(self._now), windows=self._windows,
            displacement_exact=[str(x) for x in self._s],
            active_time_exact=[str(x) for x in self._a],
            states=[encode_state(row) for row in self._states],
            posterior=self._posterior(),
            completed=self._now == self._deadline,
            physical_observations_proved=False, owner_executions=0)

    def observe_held_window(self, absolute_end, actions, records_by_cell):
        """Validate complete observations, calculate posterior, then commit.

        Each cell's records are a nonempty ordered list. A nohit record gives
        duration and positive end distance; hit gives duration; wait gives
        duration. Reset/release occurs only at the known end of a wait.
        """
        stop = rational(absolute_end)
        if not self._now < stop <= self._deadline:
            raise ValueError("new complete window must end within the unchanged deadline")
        if self._windows >= 4096:
            raise ValueError("observation-window work budget exhausted")
        controls = _number_list(actions, self._n, "known held actions")
        if any(not -cap <= value <= cap for value, cap in zip(controls, self._caps)):
            raise ValueError("known action exceeds the declared physical amplitude")
        if type(records_by_cell) is not list or len(records_by_cell) != self._n:
            raise ValueError("complete records for every cell required")
        states = deepcopy(self._states)
        ss, aa = self._s.copy(), self._a.copy()
        normalized = []
        for i, records in enumerate(records_by_cell):
            if type(records) is not list or not 1 <= len(records) <= 256:
                raise ValueError("one to 256 records per cell/window required")
            elapsed = Fraction(0)
            cell_rows = []
            for rec in records:
                if type(rec) is not dict:
                    raise ValueError("record must be an object")
                kind = rec.get("kind")
                fields = ({"kind", "duration", "end_distance"}
                          if kind == "nohit" else {"kind", "duration"})
                if kind not in ("nohit", "hit", "wait") or set(rec) != fields:
                    raise ValueError("record fields do not match an admitted observation")
                dt = rational(rec["duration"])
                if dt <= 0:
                    raise ValueError("strictly positive record durations required")
                elapsed = rational(elapsed+dt)
                if elapsed > stop-self._now:
                    raise ValueError("cell records extend beyond the common window")
                row = states[i]
                out = dict(kind=kind, duration_exact=str(dt))
                if kind == "wait":
                    if row["phase"] != "refractory":
                        raise ValueError("waiting record requires refractory phase")
                    age = rational(row["age"]+dt)
                    if age > self._refractory[i]:
                        raise ValueError("waiting record extends past known release")
                    if age == self._refractory[i]:
                        row["phase"], row["distance"], row["age"] = (
                            "active", self._reset[i], Fraction(0))
                    else:
                        row["age"] = age
                else:
                    if row["phase"] != "active":
                        raise ValueError("active observation before known release")
                    before = row["distance"]
                    after = rational(rec["end_distance"]) if kind == "nohit" else Fraction(0)
                    if kind == "nohit" and after <= 0:
                        raise ValueError("nohit endpoint must be strictly positive")
                    ss[i] = rational(ss[i]+after-before-controls[i]*dt)
                    aa[i] = rational(aa[i]+dt)
                    out["start_distance_exact"], out["end_distance_exact"] = str(before), str(after)
                    if kind == "hit":
                        row["phase"], row["distance"], row["age"] = (
                            "refractory", Fraction(0), Fraction(0))
                        row["count"] += 1
                    else:
                        row["distance"] = after
                cell_rows.append(out)
            if elapsed != stop-self._now:
                raise ValueError("missing cell observation tail in the common window")
            normalized.append(cell_rows)
        posterior = self._posterior(ss, aa)
        result = dict(
            window=self._windows, absolute_start_exact=str(self._now),
            absolute_end_exact=str(stop), actions_exact=[str(x) for x in controls],
            records=normalized, displacement_exact=[str(x) for x in ss],
            active_time_exact=[str(x) for x in aa], posterior=posterior,
            physical_observations_proved=False, owner_executions=0)
        self._states, self._s, self._a = states, ss, aa
        self._now, self._windows = stop, self._windows+1
        return result

    def planned_coefficients(self, absolute_end, resource_weights):
        """Conditional expected-drift bounds for one future fixed held window.

        This method neither chooses actions nor debits a root risk ledger.
        Its posterior weights are valid at the current observed time only.
        A consumer must prepay and preserve the theorem's hold semantics.
        """
        from hold_budget import gradient_integral

        end = rational(absolute_end)
        if not self._now < end <= self._deadline:
            raise ValueError("planned endpoint must follow now within the root deadline")
        if (type(resource_weights) is not list or len(resource_weights) != self._n
                or any(type(w) is not int or not 0 <= w <= 1_000_000
                       for w in resource_weights)):
            raise ValueError("one bounded nonnegative integer resource weight per cell required")
        posterior = self._posterior()
        plo, phi = [Fraction(Decimal(x)) for x in posterior["posterior_one"]]
        rows, coefficients = [], []
        for i, weight in enumerate(resource_weights):
            pair = []
            for theta in (0, 1):
                pair.append(gradient_integral(
                    self._beta[theta][i], self._diffusion[i], self._reset[i],
                    self._refractory[i], self._caps[i], self._deadline-self._start,
                    self._deadline-self._now, self._deadline-end,
                    resource_weight=weight, precision=self._precision))
            c0, c1 = [Fraction(Decimal(item["interval"][1])) for item in pair]
            bound = max((1-p)*c0+p*c1 for p in (plo, phi))
            rows.append(pair)
            coefficients.append(str(bound))
        return dict(
            absolute_start_exact=str(self._now), absolute_end_exact=str(end),
            absolute_deadline_exact=str(self._deadline),
            posterior=posterior, environment_coefficients=rows,
            resource_weights=resource_weights.copy(),
            coefficient_upper_exact=coefficients,
            bound_semantics="conditional_expected_drift_prepayment",
            pathwise_drift_bound=False, debited=False,
            physical_observations_proved=False, owner_executions=0)
