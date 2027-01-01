"""One fixed Phase4 neural guard, using the original frozen flow.
No financial formula is copied. This module is prepared, not executed.
"""
import math
from fractions import Fraction
import numpy as np
from scipy.integrate import solve_ivp

SCHEMA = "hepta.hcsn.phase-event-bridge.v1"
COLUMNS = (0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 15)
T = 1 / 8
INITIAL = (0., -16., 0., 0.)
RTOL, ATOL = 2e-10, 2e-12
FLOW_CAP, SOLVE_CAP, RUN_CAP = 6000, 16, 7


class Rejected(ValueError):
    pass


def array(value, shape):
    if np.iscomplexobj(value):
        raise Rejected("complex data")
    result = np.asarray(value, dtype=np.float64)
    if result.shape != shape or not np.isfinite(result).all():
        raise Rejected("nonfinite or wrong shape")
    return result


def count(trace, name, limit=None):
    value = trace.get(name, 0) + 1
    trace[name] = value
    if limit is not None and value > limit:
        raise Rejected(name + " exceeded fixed cap")
    return value


def make_ledger():
    return dict(schema=SCHEMA, runs=[], integrations=[], exact_calls=[],
                flow_by_stage={}, minimum_sampled_log_distance=None,
                primitive_by_stage={}, scope="callback counts, not all scalar operations")


class PhaseBridge:
    def __init__(self, feature_module, event_module, geometry_module, ledger):
        self.fc, self.event, self.geo = feature_module, event_module, geometry_module
        self.ledger = ledger
        if tuple(geometry_module.SEVEN_COLUMNS) != COLUMNS:
            raise Rejected("source coordinate mapping mismatch")
        count(ledger, "adapter_construction_attempted")
        self.adapter = feature_module.FeaturePhaseNetwork(
            maturity=1., coupon_ref=6.39, segment_duration=T, rtol=RTOL, atol=ATOL)
        self.net = self.adapter.network
        if (self.net.width != .08 or self.net.input_gain != .04
                or self.net.coupling != .05 or self.net.epsilon != .1
                or self.net.adaptation != 1.
                or not np.array_equal(self.net.gains, np.array([5.9, 5.2]))):
            raise Rejected("original Phase configuration mismatch")
        count(ledger, "adapter_construction_returned")

    def exact(self, api, *args, **kwargs):
        row = dict(api=api, status="attempted", trace={})
        self.ledger["exact_calls"].append(row)
        count(self.ledger, "exact_api_attempted", 5)
        try:
            result = getattr(self.event if api in (
                "event_pullback", "total_static_gradient") else self.geo, api)(
                    *args, trace=row["trace"], **kwargs)
            count(self.ledger, "exact_api_returned")
            row["result"] = self.event.json_ready(result)
            row["status"] = "returned"
            return result
        except BaseException as error:
            row.update(status="failed", error_type=type(error).__name__)
            raise

    def floats(self, values, shape):
        count(self.ledger, "rational_conversion_batches")
        self.ledger["rational_values_converted"] = (
            self.ledger.get("rational_values_converted", 0) + math.prod(shape))
        return array(values, shape)

    def cells(self, parameters, gradient):
        eta = parameters[:14].reshape(2, 7)
        count(self.ledger, "chart_expand_attempted")
        expanded = self.adapter._expand(eta)
        count(self.ledger, "chart_expand_returned")
        count(self.ledger, "canonical_map_attempted")
        theta = self.net.chart.to_theta(expanded)
        count(self.ledger, "canonical_map_returned")
        parent = self.fc.NETWORK.CachedFinancialCell
        owner = self

        class ObservedCell(parent):
            def primitive(self, asset):
                stage = getattr(self, "stage", "cell_reference")
                rec = owner.ledger["primitive_by_stage"].setdefault(stage, {})
                count(rec, "attempted")
                result = super().primitive(asset)
                count(rec, "returned")
                if not math.isfinite(result[0]) or abs(result[0]) > 1.01:
                    raise Rejected("primitive escaped fixed numerical range")
                count(rec, "validated")
                return result

        result = []
        for row, asset in zip(theta, self.net.reference_assets):
            count(self.ledger, "cell_construction_attempted")
            cell = ObservedCell(row, self.net.chart, asset, gradient, "full")
            count(self.ledger, "cell_construction_returned")
            result.append(cell)
        boundaries = array([c.boundary for c in result], (2,))
        lower = np.log(self.net.reference_assets / boundaries) - self.net.width
        lower[1] -= 2 * abs(self.net.coupling)
        if not np.isfinite(lower).all() or float(np.min(lower)) <= .01:
            raise Rejected("original whole-chart log-distance gate")
        return result, theta, boundaries, lower

    def flow(self, q, cells, gradient, stage):
        count(self.ledger, "flow_attempted", FLOW_CAP)
        rec = self.ledger["flow_by_stage"].setdefault(stage, {})
        count(rec, "attempted")
        q = array(q, (4,))
        for cell in cells:
            cell.stage = stage
        output = self.net._flow(q, 0., cells, gradient)
        count(self.ledger, "flow_returned")
        count(rec, "returned")
        f, fq, fp, fu, margins = output
        f, fq = array(f, (4,)), array(fq, (4, 4))
        fp, fu, margins = array(fp, (4, 16)), array(fu, (4,)), array(margins, (2,))
        minimum = float(np.min(margins))
        if minimum <= .01:
            raise Rejected("sampled original continuation margin")
        old = self.ledger["minimum_sampled_log_distance"]
        self.ledger["minimum_sampled_log_distance"] = minimum if old is None else min(old, minimum)
        ft = np.zeros((4, 16))
        ft[:, :14] = fp[:, COLUMNS]
        count(self.ledger, "flow_validated")
        count(rec, "validated")
        return f, fq, ft, fp

    def solve(self, label, rhs, interval, start, dense):
        count(self.ledger, "integrations_attempted", SOLVE_CAP)
        row = dict(label=label, status="attempted", nfev=None, accepted_steps=None)
        self.ledger["integrations"].append(row)
        width = abs(interval[1] - interval[0])
        if not math.isfinite(width) or width <= 0:
            raise Rejected("empty integration interval")
        try:
            sol = solve_ivp(rhs, interval, start, method="DOP853",
                            rtol=RTOL, atol=ATOL, dense_output=dense,
                            max_step=width / 16, first_step=width / 32)
            count(self.ledger, "integrations_returned")
            row.update(nfev=int(sol.nfev), accepted_steps=len(sol.t) - 1,
                       solver_status=int(sol.status), message=str(sol.message))
            if (not sol.success or sol.status != 0
                    or len(sol.t) - 1 > 256
                    or not np.isfinite(sol.y).all()
                    or sol.t[-1] != interval[1]):
                raise Rejected("bounded ODE completion gate")
            count(self.ledger, "integrations_validated")
            row["status"] = "validated"
            return sol
        except BaseException as error:
            row.update(status="failed", error_type=type(error).__name__)
            raise

    def run(self, parameters, *, name, differentiate=False):
        count(self.ledger, "hybrid_attempted", RUN_CAP)
        rec = dict(name=name, status="attempted", differentiate=bool(differentiate))
        self.ledger["runs"].append(rec)
        try:
            p = array(parameters, (16,))
            h, reset = float(p[14]), float(p[15])
            if not 1 / 16 <= h <= 3 / 16 or not -257 / 64 <= reset <= -255 / 64:
                raise Rejected("fixed transverse chart only")
            cells, theta, boundaries, lower = self.cells(p, differentiate)
            rec.update(parameters=p.tolist(), canonical_theta=theta.tolist(),
                       boundaries=boundaries.tolist(), whole_chart_lower=lower.tolist())
            extra = 64 if differentiate else 0
            pre_start = np.r_[0., INITIAL[1:], np.zeros(extra)]

            def pre_rhs(z, augmented):
                q = np.r_[float(z), augmented[1:4]]
                f, fq, ft, _ = self.flow(q, cells, differentiate, name + ":pre")
                if f[0] <= 3.:
                    raise Rejected("positive-speed hodograph gate")
                out = np.r_[1., f[1:4]] / f[0]
                if differentiate:
                    sensitivity = augmented[4:].reshape(4, 16)
                    out = np.r_[out, ((fq @ sensitivity + ft) / f[0]).reshape(-1)]
                return out

            pre = self.solve(name + ":pre_z", pre_rhs, (0., h), pre_start, differentiate)
            end = pre.y[:, -1]
            tau = float(end[0])
            if not 1 / 512 < tau < 1 / 16:
                raise Rejected("event time outside fixed interior window")
            qminus = np.r_[h, end[1:4]]
            qplus = qminus.copy()
            qplus[0] = reset
            if qminus[0] != h:
                raise Rejected("guard coordinate construction failed")
            rec.update(event_time=tau, q_minus=qminus.tolist(), q_plus=qplus.tolist(),
                       guard_residual=0., state_projection_performed=False,
                       locator="monotone-z0 ODE coordinate, not time-grid root projection")
            if differentiate:
                sm = array(end[4:].reshape(4, 16), (4, 16))
                fm, _, ftm, raw_fpm = self.flow(qminus, cells, True, name + ":event_minus")
                fp, _, _, _ = self.flow(qplus, cells, True, name + ":event_plus")
                if fm[0] <= 3.:
                    raise Rejected("event transversality numerical gate")
                geometry = self.exact("phase_reset_geometry", qminus.tolist(), h, reset)
                mapped = self.exact("phase_parameter_columns", raw_fpm.tolist())
                if any(mapped["f_theta"][i][j] != Fraction.from_float(float(ftm[i, j]))
                       for i in range(4) for j in range(16)):
                    raise Rejected("fourteen physical columns were remapped incorrectly")
                junction_q = [Fraction(0), Fraction.from_float(float(qminus[1])) / 64,
                              Fraction(0), Fraction(0)]
                direct = [Fraction(0) for _ in range(16)]
                direct[14], direct[15] = Fraction(1, 8), Fraction(1, 32)
                jet = dict(segment_left=0., time=tau, segment_right=T,
                           guard_value=geometry["guard_value"],
                           f_minus=fm.tolist(), f_plus=fp.tolist(),
                           lambda_plus=[0.] * 4,
                           guard_q=geometry["guard_q"], guard_t=geometry["guard_t"],
                           reset_q=geometry["reset_q"], reset_t=geometry["reset_t"],
                           running_minus=Fraction(3, 8), running_plus=Fraction(1, 8),
                           junction_q=junction_q, junction_t=Fraction(1, 16),
                           guard_theta=geometry["guard_theta"],
                           reset_theta=geometry["reset_theta"], junction_theta=direct)
                forward_event = self.exact("event_pullback", jet)
                saltation = self.floats(forward_event["saltation"], (4, 4))
                event_theta = self.floats(forward_event["event_state_theta"], (4, 16))
                sp = saltation @ sm + event_theta
                gt = np.zeros(16)
                gt[14] = -1.
                dtau = -(sm[0] + gt) / fm[0]
                post_start = np.r_[qplus, sp.reshape(-1)]
            else:
                post_start = qplus

            def post_rhs(_time, augmented):
                f, fq, ft, _ = self.flow(augmented[:4], cells, differentiate, name + ":post")
                if differentiate:
                    s = augmented[4:].reshape(4, 16)
                    return np.r_[f, (fq @ s + ft).reshape(-1)]
                return f

            post = self.solve(name + ":post_t", post_rhs, (tau, T), post_start, differentiate)
            final = array(post.y[:4, -1], (4,))
            if np.max(post.y[0]) >= h or final[0] >= 1 / 16:
                raise Rejected("post-reset no-return numerical gate")
            terminal = .5 * float(final @ final)
            junction = float(qminus[1] ** 2 / 128 + tau / 16 + h / 8 + reset / 32)
            running = 3 / 8 * tau + 1 / 8 * (T - tau)
            value = terminal + junction + running
            if not math.isfinite(value):
                raise Rejected("nonfinite objective")
            result = dict(value=value, terminal=terminal, junction=junction, running=running,
                          final_state=final.tolist(), event_time=tau,
                          numerical_root_error_certified=False,
                          brownian_path_or_first_passage=False)
            if differentiate:
                st = array(post.y[4:, -1].reshape(4, 16), (4, 16))
                eq = np.array([0., qminus[1] / 64, 0., 0.])
                direct_float = np.zeros(16)
                direct_float[14], direct_float[15] = 1 / 8, 1 / 32
                b = 3 / 8 - 1 / 8 + 1 / 16 + float(eq @ fm)
                forward_gradient = final @ st + eq @ sm + direct_float + b * dtau

                def post_reverse(t, aug):
                    count(self.ledger, "dense_queries_attempted")
                    dense_value = post.sol(t)
                    count(self.ledger, "dense_queries_returned")
                    q = array(dense_value[:4], (4,))
                    _, fq, ft, _ = self.flow(q, cells, True, name + ":reverse_post")
                    lam = aug[:4]
                    return np.r_[-fq.T @ lam, -ft.T @ lam]

                rp = self.solve(name + ":reverse_post_t", post_reverse, (T, tau),
                                np.r_[final, np.zeros(16)], False)
                lambda_plus = array(rp.y[:4, -1], (4,))
                post_integral = array(rp.y[4:, -1], (16,))
                reverse_jet = dict(jet)
                reverse_jet["lambda_plus"] = lambda_plus.tolist()
                reverse_event = self.exact("event_pullback", reverse_jet)
                lambda_minus = self.floats(reverse_event["lambda_minus"], (4,))

                def pre_reverse(z, aug):
                    count(self.ledger, "dense_queries_attempted")
                    point = pre.sol(z)
                    count(self.ledger, "dense_queries_returned")
                    q = np.r_[float(z), point[1:4]]
                    f, fq, ft, _ = self.flow(q, cells, True, name + ":reverse_pre")
                    if f[0] <= 3.:
                        raise Rejected("reverse hodograph gate")
                    lam = aug[:4]
                    return np.r_[-fq.T @ lam, -ft.T @ lam] / f[0]

                rm = self.solve(name + ":reverse_pre_z", pre_reverse, (h, 0.),
                                np.r_[lambda_minus, np.zeros(16)], False)
                lambda_initial = array(rm.y[:4, -1], (4,))
                pre_integral = array(rm.y[4:, -1], (16,))
                total = self.exact("total_static_gradient",
                                  [pre_integral.tolist(), post_integral.tolist()],
                                  reverse_event["event_theta_gradient"], [0.] * 16,
                                  [[0.] * 16 for _ in range(4)], lambda_initial.tolist())
                reverse_gradient = self.floats(total["gradient"], (16,))
                result.update(
                    forward_gradient=array(forward_gradient, (16,)).tolist(),
                    reverse_gradient=reverse_gradient.tolist(),
                    event_time_gradient=dtau.tolist(),
                    sensitivity_before=sm.tolist(), sensitivity_after=sp.tolist(),
                    final_sensitivity=st.tolist(),
                    lambda_plus=lambda_plus.tolist(), lambda_minus=lambda_minus.tolist(),
                    lambda_initial=lambda_initial.tolist(),
                    segment_gradients=[pre_integral.tolist(), post_integral.tolist()],
                    omitted_clock_reset_only_difference=float(
                        np.max(np.abs(event_theta[:, 14]))),
                    exact_supplied_guard_zero=True,
                    exact_jet_status="conditional algebra on numerical ODE jets")
            rec.update(status="returned", result=result)
            count(self.ledger, "hybrid_returned")
            return result
        except BaseException as error:
            rec.update(status="failed", error_type=type(error).__name__)
            raise
