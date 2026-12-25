"""Three k0 training pairs in one fixed ray profile; every baseline is a fresh forward."""
import hashlib
import numpy as np
import torch
from endpoint_row import attempt
from e96_work import Work as OriginalWork
from saved_error_budget import Work as Arithmetic
from forward_ledger import need, raw

SELECTED = ((7103, 0), (8207, 0), (9301, 0))


def input_identity(public, targets, labels, ids):
    need(isinstance(public, torch.Tensor) and public.device.type == "cpu"
         and public.dtype == torch.float64 and tuple(public.shape) == (512, 128)
         and type(targets) is type(labels) is type(ids) is np.ndarray
         and targets.dtype.str == "<f8" and targets.shape == (512, 64)
         and labels.dtype.str == ids.dtype.str == "<i8" and labels.shape == ids.shape == (512,)
         and len(set(ids.tolist())) == 512 and torch.isfinite(public).all()
         and ((public >= 0) & (public <= 1)).all()
         and np.isfinite(targets).all() and ((targets >= 0) & (targets <= 1)).all()
         and ((labels >= 0) & (labels < 10)).all(), "fixed_training_input_layout")
    return dict(x_sha256=hashlib.sha256(raw(public)).hexdigest(),
        target_sha256=hashlib.sha256(targets.tobytes()).hexdigest(),
        label_sha256=hashlib.sha256(labels.tobytes()).hexdigest(),
        input_order_sha256=hashlib.sha256(ids.tobytes()).hexdigest())


class Work(OriginalWork):
    def __init__(self, checkpoint):
        super().__init__()
        self.robust_arithmetic = Arithmetic(checkpoint)

    def reserve(self, seed, k, reuse=False):
        need(reuse is False and len(self.reservations) < 3
             and (seed, k) == SELECTED[len(self.reservations)], "three_fixed_pairs_no_search")
        return super().reserve(seed, k, False)

    def check(self, completed):
        need(completed == 3 and self.cache_attempts == self.cache_hits == 0,
             "three_fresh_pairs_and_no_reused_rows")
        super().check(completed)
        self.robust_arithmetic.checkpoint()
        need(self.robust_arithmetic.first_failure is None, "complete_robust_arithmetic")

    def report(self):
        value = super().report()
        value["robust_arithmetic"] = self.robust_arithmetic.report()
        value["fixed_training_ray_pairs"] = [list(v) for v in SELECTED]
        value["historical_9216_reverse_calls_are_not_new_work"] = True
        value["new_reference_or_optimizer_calls"] = 0
        return value


class FreshBaseline:
    def __init__(self, seed, k, identifiers):
        need((seed, k) in SELECTED, "fixed_training_seed_and_k0")
        self.seed, self.k = seed, k
        self.identifiers = tuple(int(v) for v in identifiers)
        need(len(self.identifiers) == len(set(self.identifiers)) == 512,
             "complete_frozen_training_order")
        self.active = dict(k=k, kind="fresh_training_ray_forward", origin_k=None)
        self.attempts, self.returned, self.volumes = 0, 0, 0
        self.open_start, self.failed = None, False

    def open_volume(self, seed, k, start):
        need(not self.failed and self.open_start is None and (seed, k) == (self.seed, self.k)
             and start == 32 * self.volumes == self.attempts == self.returned
             and 0 <= start < 512, "ordered_fresh_baseline_volume")
        self.open_start = start

    def attempt(self, model, public, spec, edit, checkpoint, record, arrays, target, label):
        need(not self.failed and self.open_start is not None
             and spec["seed"] == self.seed and spec["weight_role"] == "baseline"
             and spec["input_index"] == self.attempts < self.open_start + 32
             and spec["identifier"] == self.identifiers[self.attempts],
             "one_new_baseline_forward_per_training_row")
        self.attempts += 1
        record["baseline_evaluation"] = dict(kind="fresh_training_ray_forward",
            historical_cache_consumed=False, physical_forward_requested=True)
        try:
            result = attempt(model, public, spec, edit, checkpoint, record, arrays)
            self.returned += 1
            return result
        except BaseException:
            self.failed = True
            raise

    def close_volume(self):
        need(not self.failed and self.open_start is not None
             and self.attempts == self.returned == self.open_start + 32,
             "all_fresh_baseline_volume_rows")
        self.volumes += 1
        self.open_start = None

    def report(self):
        return dict(attempts=self.attempts, returned=self.returned, volumes=self.volumes,
            active_start=self.open_start, failed=self.failed, cache_hits=0,
            historical_forward_in_new_totals=False, physical_origin_artifact_reused=False)

