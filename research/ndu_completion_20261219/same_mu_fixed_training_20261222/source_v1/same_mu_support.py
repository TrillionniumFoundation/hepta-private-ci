"""Paid four-column snapshots and copied C512 baseline for one fixed same-mu fit."""
import hashlib
import json
import os
import time
import numpy as np
import torch
from common import require, tensor_data
from train import check_outcome
import full_metrics
import same_mu_contract as sm

STATE_CAPS = dict(scalar_attempted=21931800, scalar_returned=21931800,
    validated_elements=2653238, index_elements=39990, cloned_bytes=58998784, sort_elements=1228800)
JOURNAL_LINE_CAP, JOURNAL_CAP = 32768, 600 * 32768
DUAL_RECORD_BYTES, DUAL_RECORDS = 16384, 601


def fold_state(state, work):
    for name, cap in STATE_CAPS.items():
        work["state_totals"][name] += state[name]
        require(work["state_totals"][name] <= cap, "Fixed whole-fit Tensor work cap:" + name)


def write_dual(stream, dual, work):
    require(type(dual) is torch.Tensor and dual.device.type == "cpu"
            and dual.dtype == torch.float64 and tuple(dual.shape) == (512, 4)
            and dual.is_contiguous() and not dual.requires_grad, "Saved dual layout")
    require(work["dual_write_attempted"] < DUAL_RECORDS
            and work["dual_bytes_reserved"] + DUAL_RECORD_BYTES <= DUAL_RECORDS * DUAL_RECORD_BYTES,
            "Fixed complete dual trajectory cap")
    work["dual_write_attempted"] += 1; work["dual_bytes_reserved"] += DUAL_RECORD_BYTES
    raw = dual.numpy().tobytes(order="C")
    require(len(raw) == DUAL_RECORD_BYTES, "Little-endian F64 dual record")
    row = dict(index=work["dual_records"], offset=work["dual_bytes_returned"],
               bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), durable=False)
    work["active_dual_write"] = row
    returned = stream.write(raw)
    work["dual_bytes_returned"] += returned
    require(returned == len(raw), "Complete dual trajectory write")
    stream.flush(); os.fsync(stream.fileno())
    row["durable"] = True
    work["dual_records"] += 1; work["dual_write_returned"] += 1
    work["last_dual_record"] = dict(row); work["active_dual_write"] = None
    return row


def journal(stream, event, work):
    line = json.dumps(event, sort_keys=True, allow_nan=False) + "\n"
    size = len(line.encode("utf-8"))
    require(size <= JOURNAL_LINE_CAP and work["selected_log_reserved_bytes"] + size <= JOURNAL_CAP,
            "Fixed same-mu work journal cap")
    work["selected_log_reserved_bytes"] += size
    require(stream.write(line) == len(line), "Complete same-mu journal write")
    stream.flush(); os.fsync(stream.fileno())
    work["selected_log_bytes"] += size; work["selected_log_records"] += 1


@torch.no_grad()
def full_score(model, data, deadline, phase, work):
    work["phase"] = phase + "_full_score"
    collected = {name: [] for name in
        ("metrics", "root_moment_eta5", "quality", "pixel", "macs", "utility", "route_mass")}
    for offset in range(0, len(data["id"]), 64):
        require(time.monotonic() < deadline, "Deadline before full four-metric scoring batch")
        count = min(64, len(data["id"]) - offset)
        row = dict(phase=phase, offset=offset, contexts=count, returned=False,
                   work=full_metrics.new_work())
        work["full_score_calls"].append(row)
        result = full_metrics.full_metrics(model, *tensor_data(data, slice(offset, offset + 64)),
                                          work=row["work"], forward_mac_limit=646432 * count)
        check_outcome(result)
        for name in collected:
            collected[name].append(result[name].detach().cpu().numpy().copy())
        row["returned"] = True
    values = {name: np.concatenate(parts) for name, parts in collected.items()}
    values["id"] = data["id"].copy()
    summary = {name: float(values[name].mean()) for name in
               ("root_moment_eta5", "quality", "pixel", "macs", "utility")}
    summary["route_probability"] = values["route_mass"].mean(0).tolist()
    summary["metric_mean"] = values["metrics"].mean(0).tolist()
    summary["scope"] = "continuous_F64_P1078; not physical_qplus or external acceptance"
    work["full_summary_contexts"] += len(data["id"])
    return values, summary


class FrozenBaseline:
    """Copy the actual initial table by real ID; verify this copy and Contract's copy."""
    def __init__(self, work):
        self.work, self.value, self.ids, self.constraint_ids, self.contract = work, None, None, None, None

    def _pin(self, value):
        w = self.work
        require(type(value) is np.ndarray and value.dtype in (np.dtype("<i8"), np.dtype("<f8"))
                and value.flags.c_contiguous and value.nbytes <= 16384
                and w["baseline_hash_attempted"] < 8
                and w["baseline_hash_bytes_reserved"] + value.nbytes <= 90976,
                "Fixed baseline hashing budget")
        w["baseline_hash_attempted"] += 1; w["baseline_hash_bytes_reserved"] += value.nbytes
        raw = value.tobytes(order="C")
        result = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        w["baseline_hash_returned"] += 1; w["baseline_hash_bytes_returned"] += len(raw)
        return result

    def observe(self, phase):
        require(phase in ("before", "after") and self.work["baseline"][phase] is None,
                "One copied baseline observation per phase")
        row = dict(train_ids=None, constraint_ids=None, values=None, contract_copy=None,
                   finite_range_checked=False, error=None)
        self.work["baseline"][phase] = row
        try:
            require(type(self.ids) is np.ndarray and self.ids.dtype == np.dtype("<i8")
                    and self.ids.shape == (1078,) and type(self.constraint_ids) is np.ndarray
                    and self.constraint_ids.dtype == np.dtype("<i8")
                    and self.constraint_ids.shape == (512,), "Complete real context identities")
            for value in (self.value, self.contract._base):
                require(type(value) is torch.Tensor and value.device.type == "cpu"
                        and value.dtype == torch.float64 and tuple(value.shape) == (512, 4)
                        and value.is_contiguous() and not value.requires_grad and value.grad_fn is None,
                        "Detached C512 four-column baseline")
                require(bool(torch.isfinite(value).all()) and bool((value[:, 0] > 0).all())
                        and bool((value >= value.new_tensor([0, -1, 0, 0]) - 2e-13).all())
                        and bool((value <= value.new_tensor([2, 0, 1, 1]) + 2e-13).all()),
                        "Initial four-column baseline range")
            require(self.contract._ids == tuple(self.ids.tolist())
                    and self.contract._constraint_ids == tuple(self.constraint_ids.tolist()),
                    "Contract uses the same complete real ID mapping")
            row["train_ids"] = self._pin(self.ids)
            row["constraint_ids"] = self._pin(self.constraint_ids)
            row["values"] = self._pin(self.value.numpy())
            row["contract_copy"] = self._pin(self.contract._base.numpy())
            require(row["values"] == row["contract_copy"], "Contract baseline copied without changed bytes")
            row["finite_range_checked"] = True
            if phase == "after":
                require(row == self.work["baseline"]["before"], "Baseline first and last bytes unchanged")
        except BaseException as error:
            row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
            raise

    def initialize(self, scored, data, constraint_ids):
        require(self.contract is None and self.value is None and type(scored["metrics"]) is np.ndarray
                and scored["metrics"].dtype == np.dtype("<f8") and scored["metrics"].shape == (1078, 4)
                and np.array_equal(scored["id"], data["id"]), "One paid complete initial four-column score")
        self.ids = data["id"].copy(order="C"); self.constraint_ids = constraint_ids.copy(order="C")
        lookup = {int(value): index for index, value in enumerate(self.ids)}
        require(len(lookup) == 1078 and len(set(self.constraint_ids.tolist())) == 512
                and all(int(value) in lookup for value in self.constraint_ids), "Fixed C512 subset of P1078")
        indices = np.asarray([lookup[int(value)] for value in self.constraint_ids], dtype="<i8")
        self.value = torch.from_numpy(scored["metrics"][indices].copy(order="C")).detach()
        self.work["baseline_constraint_row_indices"] = indices.tolist()
        try:
            self.contract = sm.Contract(torch.from_numpy(self.ids), torch.from_numpy(self.constraint_ids),
                                        self.value, work=self.work["contract_work"])
        finally:
            fold_state(self.work["contract_work"], self.work)
        self.observe("before"); self.work["baseline_ready"] = True
        return self.contract

    def finish(self):
        if self.contract is not None:
            self.observe("after")
        else:
            self.work["baseline_after_scope"] = "contract_not_created_before_failure"
