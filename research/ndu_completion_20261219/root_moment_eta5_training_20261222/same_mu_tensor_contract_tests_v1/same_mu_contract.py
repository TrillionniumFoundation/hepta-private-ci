"""Fixed-history same-mu constraints over an unchanged uniform root-M objective.
Pure Tensor contract: no model, RNG, optimizer, I/O, log or physical acceptance.
"""
import torch

EPSILON = 1.0 / 512
DUAL_STEP = 1.0 / 512
DUAL_CAP = 1.0
METRICS = ("moment_eta5", "negative_quality", "pixel", "mac_over_18000")
MAX_SCALAR = 131072
MAX_VALIDATED = 65536
MAX_INDEX = 16384
MAX_CLONED_BYTES = 262144


def need(condition, message):
    if not condition:
        raise ValueError(message)


def new_work():
    return dict(schema="hepta.same-mu.tensor-work.v1", events=[], scalar_attempted=0,
                scalar_returned=0, validated_elements=0, index_elements=0,
                cloned_bytes=0, sort_elements=0, phase="new", first_error=None)


def _failure(work, error):
    if work["first_error"] is None:
        work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
    work["phase"] = "failed"


def _charge(work, key, count, cap):
    need(type(count) is int and 0 <= count <= cap - work[key], key + "_budget")
    work[key] += count


def _scalar(work, name, count, operation):
    _charge(work, "scalar_attempted", count, MAX_SCALAR)
    event = dict(name=name, scalar_ops=count, returned=False)
    work["events"].append(event)
    value = operation()
    work["scalar_returned"] += count
    event["returned"] = True
    return value


def _clone(work, value):
    _charge(work, "cloned_bytes", value.numel() * value.element_size(), MAX_CLONED_BYTES)
    return value.detach().clone()


def _tensor(work, value, dtype, shape, *, fixed):
    need(type(value) is torch.Tensor and value.device.type == "cpu"
         and value.layout == torch.strided and value.dtype == dtype
         and tuple(value.shape) == tuple(shape), "plain_cpu_tensor_shape")
    _charge(work, "validated_elements", value.numel(), MAX_VALIDATED)
    need(not fixed or not value.requires_grad, "predictable_tensor_requires_grad")
    if dtype == torch.float64:
        need(bool(torch.isfinite(value).all()), "finite_tensor")


def _indices(work, values):
    _charge(work, "index_elements", values.numel(), MAX_INDEX)
    return values.tolist()


def project_dual(value, work):
    """Ideal operation is Euclidean projection on {lambda>=0, sum lambda<=1}.
    A recorded inward floating correction is used only if the saved sum exceeds 1.
    """
    need(type(value) is torch.Tensor and value.ndim == 2
         and 1 <= value.shape[0] <= 512 and value.shape[1] == 4, "dual_projection_shape")
    count = value.numel()
    _tensor(work, value, torch.float64, value.shape, fixed=True)
    positive = value.clamp_min(0)
    total = _scalar(work, "dual_positive_sum", count, lambda: positive.sum())
    correction = False
    if float(total) <= DUAL_CAP:
        result = positive
    else:
        _charge(work, "sort_elements", count, 2048)
        ordered = positive.flatten().sort(descending=True).values
        cumulative = _scalar(work, "dual_cumulative", count - 1, lambda: ordered.cumsum(0))
        shifted = _scalar(work, "dual_cumulative_minus_cap", count,
                          lambda: cumulative - DUAL_CAP)
        ranks = torch.arange(1, count + 1, dtype=torch.float64)
        thresholds = _scalar(work, "dual_thresholds", count, lambda: shifted / ranks)
        active = ordered > thresholds
        need(bool(active.any()), "dual_projection_active")
        last = int(torch.nonzero(active, as_tuple=False)[-1, 0])
        theta = thresholds[last]
        result = _scalar(work, "dual_threshold_subtract", count,
                         lambda: (positive - theta).clamp_min(0))
    saved_sum = _scalar(work, "dual_saved_sum", count, lambda: result.sum())
    if float(saved_sum) > DUAL_CAP:
        result = _scalar(work, "dual_inward_roundoff", count,
                         lambda: result * (1.0 - 2.0 ** -40))
        saved_sum = _scalar(work, "dual_inward_saved_sum", count, lambda: result.sum())
        correction = True
    need(bool(torch.isfinite(result).all()) and bool((result >= 0).all())
         and float(saved_sum) <= DUAL_CAP, "saved_dual_cap")
    return result.detach(), correction


class Contract:
    """The source caller authenticates the decoded IDs and baseline before creation.
    Copies prevent later changes to the original input tensors from changing this table.
    """
    def __init__(self, train_ids, constraint_ids, baseline, *, work, synthetic=False):
        need(type(work) is dict and work == new_work(), "fresh_contract_work")
        self._work = work
        try:
            need(type(synthetic) is bool, "explicit_scope")
            n, m = train_ids.numel(), constraint_ids.numel()
            need((n == 1078 and m == 512) if not synthetic else (1 <= m <= n <= 8),
                 "fixed_population_sizes")
            _tensor(work, train_ids, torch.int64, (n,), fixed=True)
            _tensor(work, constraint_ids, torch.int64, (m,), fixed=True)
            _tensor(work, baseline, torch.float64, (m, 4), fixed=True)
            ids, subset = _indices(work, train_ids), _indices(work, constraint_ids)
            need(len(set(ids)) == n and len(set(subset)) == m
                 and all(0 <= x < 1797 for x in ids), "distinct_training_ids")
            lookup = {value: index for index, value in enumerate(ids)}
            need(all(value in lookup for value in subset), "constraint_ids_subset")
            lower = baseline.new_tensor([0, -1, 0, 0])
            upper = baseline.new_tensor([2, 0, 1, 1])
            need(bool((baseline >= lower - 2e-13).all())
                 and bool((baseline <= upper + 2e-13).all())
                 and bool((baseline[:, 0] > 0).all()), "baseline_metric_range")
            self.n, self.m, self.synthetic = n, m, synthetic
            self._lookup = lookup
            self._subset = {value: index for index, value in enumerate(subset)}
            self._base = _clone(work, baseline)
            self._ids = tuple(ids)
            self._constraint_ids = tuple(subset)
            self._pending = None
            self._serial = 0
            work["phase"] = "complete"
        except BaseException as error:
            _failure(work, error)
            raise

    def begin(self, dual, *, work, context_counts=None):
        """Must be called before sampling this batch's contexts or leaves.
        The caller's draws must follow this frozen proposal; the API does not draw.
        """
        need(type(work) is dict and work == new_work(), "fresh_step_work")
        try:
            need(self._pending is None, "previous_step_not_closed")
            _tensor(work, dual, torch.float64, (self.m, 4), fixed=True)
            need(bool((dual >= 0).all()), "nonnegative_dual")
            total = _scalar(work, "old_dual_sum", dual.numel(), lambda: dual.sum())
            need(float(total) <= DUAL_CAP, "old_dual_cap")
            fixed = _clone(work, dual)
            aggregate = _scalar(work, "old_dual_column_sum", 4 * (self.m - 1),
                                lambda: fixed.sum(0))
            common = _scalar(work, "uniform_vertex_weight", 8,
                             lambda: aggregate * (1.0 - EPSILON) / self.m)
            direct = _scalar(work, "point_vertex_weight", 4 * self.m,
                             lambda: fixed * EPSILON)
            weights = _scalar(work, "same_mu_coefficients", 4 * self.m,
                              lambda: direct + common)
            if context_counts is None:
                inverse = torch.full((self.n,), float(self.n), dtype=torch.float64)
                counts = None
            else:
                _tensor(work, context_counts, torch.int64, (self.n,), fixed=True)
                values = _indices(work, context_counts)
                denominator = 1 << 20
                floor = (denominator + 8 * self.n - 1) // (8 * self.n)
                need(all(floor <= v <= denominator for v in values)
                     and sum(values) == denominator, "context_proposal_support")
                counts = _clone(work, context_counts)
                inverse = _scalar(work, "context_inverse_proposal", self.n,
                                  lambda: denominator / counts.to(torch.float64))
            ticket = Prepared(self, fixed, weights, inverse, counts, work, self._serial)
            self._serial += 1
            self._pending = ticket
            work["phase"] = "prepared_before_draws"
            return ticket
        except BaseException as error:
            _failure(work, error)
            raise


class Prepared:
    def __init__(self, contract, dual, weights, inverse, counts, work, serial):
        self._contract, self._dual, self._weights = contract, dual, weights
        self._inverse, self._counts, self.work = inverse, counts, work
        self.serial, self._phase, self._vertices = serial, "prepared", None

    def _need_phase(self, phase):
        need(self._contract._pending is self and self._phase == phase,
             "same_batch_state_order")

    def bind(self, batch_ids):
        try:
            self._need_phase("prepared")
            b = batch_ids.numel()
            need(1 <= b <= 64, "batch_size")
            _tensor(self.work, batch_ids, torch.int64, (b,), fixed=True)
            ids = _indices(self.work, batch_ids)
            c = self._contract
            need(all(value in c._lookup for value in ids), "batch_ids_in_training")
            self._rows = torch.tensor([c._lookup[v] for v in ids], dtype=torch.int64)
            self._local = torch.tensor([c._subset.get(v, -1) for v in ids], dtype=torch.int64)
            self._mask = self._local >= 0
            self._phase = "bound"
            self.work["phase"] = "bound_after_draws"
            return self
        except BaseException as error:
            _failure(self.work, error)
            self._phase = "failed"
            raise

    def form(self, metrics):
        try:
            self._need_phase("bound")
            c, w, b = self._contract, self.work, len(self._rows)
            _tensor(w, metrics, torch.float64, (b, 4), fixed=False)
            need(bool((metrics.abs() <= 16384).all())
                 and bool((metrics[:, 0] >= 0).all()) and bool((metrics[:, 1] <= 0).all())
                 and bool((metrics[:, 2:] >= 0).all()), "canonical_raw_metric_envelope")
            inverse = self._inverse[self._rows]
            root_terms = _scalar(w, "uniform_root_terms", 2 * b,
                                 lambda: metrics[:, 0] * inverse / c.n)
            root = _scalar(w, "uniform_root_mean", b, lambda: root_terms.mean())
            hit = int(self._mask.sum())
            local = self._local[self._mask]
            difference = _scalar(w, "fixed_baseline_difference", 4 * hit,
                                 lambda: metrics[self._mask] - c._base[local])
            importance = _scalar(w, "constraint_context_weight", 4 * hit,
                                 lambda: difference * inverse[self._mask, None])
            primal_terms = _scalar(w, "old_dual_primal_terms", 4 * hit,
                                   lambda: importance * self._weights[local])
            constraint = _scalar(w, "constraint_primal_mean", 4 * hit + 1,
                                 lambda: primal_terms.sum() / b)
            loss = _scalar(w, "lagrangian_loss", 1, lambda: root + constraint)
            point = metrics.new_zeros((c.m, 4))
            scaled = _scalar(w, "dual_point_scale", 4 * hit,
                             lambda: importance.detach() / b)
            point = _scalar(w, "dual_point_scatter", 4 * hit,
                            lambda: point.index_add(0, local, scaled))
            mean = _scalar(w, "dual_mean", 4 * c.m,
                           lambda: point.mean(0))
            average = _scalar(w, "dual_uniform_component", 4,
                              lambda: mean * (1.0 - EPSILON))
            vertex = _scalar(w, "dual_point_component", 4 * c.m,
                             lambda: point * EPSILON)
            vertex = _scalar(w, "dual_vertex_sum", 4 * c.m,
                             lambda: vertex + average)
            need(bool(torch.isfinite(loss)) and bool(torch.isfinite(vertex).all()),
                 "finite_primal_dual_statistics")
            self._vertices = _clone(w, vertex)
            self._phase = "formed"
            w["phase"] = "loss_formed_with_old_dual"
            return dict(loss=loss, uniform_root=root, constraints=constraint,
                        vertices=_clone(w, vertex), point_differences=_clone(w, point),
                        dual_used=_clone(w, self._dual), serial=self.serial,
                        physical_hard_gate="not_evaluated",
                        baseline_scope="frozen_F64_table_not_certified_qplus")
        except BaseException as error:
            _failure(self.work, error)
            self._phase = "failed"
            raise

    def next_dual(self):
        try:
            self._need_phase("formed")
            step = _scalar(self.work, "next_dual_step", self._dual.numel(),
                           lambda: self._vertices * DUAL_STEP)
            proposed = _scalar(self.work, "next_dual_proposal", self._dual.numel(),
                               lambda: self._dual + step)
            result, inward = project_dual(proposed, self.work)
            saved = _clone(self.work, result)
            self._phase = "closed"
            self._contract._pending = None
            self.work["phase"] = "complete"
            return dict(dual=saved, inward_roundoff=inward,
                        serial=self.serial, applies_from_next_batch=True,
                        hard_feasibility_proved=False)
        except BaseException as error:
            _failure(self.work, error)
            self._phase = "failed"
            raise
