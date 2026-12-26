"""Encoder-specific tensor adapter over the single shared group-commit Store."""
import time
from fresh_tensor_words import tensor_words, tensor_byte_count
from erp_words import need

ROLES = ("processor", "model_forward", "pooling")
CAPS = {"processor": 16*1024**2, "model_forward": 4*1024**2, "pooling": 65536}

class RecoveryCalls:
    """Logical IDs continue the old dataset; local actual counters always start at zero."""
    def __init__(self, store, check, torch, np):
        self.store, self.check, self.torch, self.np = store, check, torch, np
        self.sequence = 89
        self.local_sequence = 0
        self.counts = {role: {"attempted": 0, "returned": 0, "recorded": 0, "durable": 0}
                       for role in ROLES}
        self.return_tensor_bytes = {role: 0 for role in ROLES}
        self.rows = {}
        self.open_call = None
        self.logging_errors = []
        self.timing = {}

    def measure(self, label, function, *args):
        row = self.timing.setdefault(label, {"attempted": 0, "returned": 0, "failed": 0,
                                             "wall_seconds": 0.0, "process_cpu_seconds": 0.0})
        row["attempted"] += 1
        wall, cpu = time.monotonic(), time.process_time()
        try:
            result = function(*args)
        except BaseException:
            row["failed"] += 1
            raise
        else:
            row["returned"] += 1
            return result
        finally:
            row["wall_seconds"] += time.monotonic()-wall
            row["process_cpu_seconds"] += time.process_time()-cpu

    def refresh(self):
        for role in ROLES:
            self.counts[role]["recorded"] = self.counts[role]["durable"] = 0
        for row in self.rows.values():
            descriptor = self.store.capture_descriptor(row["capture"])
            row["recorded"] = descriptor is not None
            row["durable"] = descriptor is not None and descriptor["durable"] is True
            row["frame"] = None if descriptor is None else descriptor["receipt"]
            if row["recorded"]:
                self.counts[row["role"]]["recorded"] += 1
            if row["durable"]:
                self.counts[row["role"]]["durable"] += 1

    def report(self):
        self.refresh()
        return {"schema": "natural400.encoder-recovery-call-ledger.v1",
            "logical_last_id": self.sequence, "local_requested_calls": self.local_sequence,
            "requested_not_attempted_calls": self.local_sequence-sum(v["attempted"] for v in self.counts.values()),
            "attempted_without_return": sum(v["attempted"]-v["returned"] for v in self.counts.values()),
            "counts": {role: dict(row) for role, row in self.counts.items()},
            "returned_tensor_bytes": dict(self.return_tensor_bytes),
            "completed_returns": {str(k): dict(v) for k, v in sorted(self.rows.items())},
            "open_call": self.open_call, "logging_errors": list(self.logging_errors),
            "timing": {k: dict(v) for k, v in self.timing.items()},
            "old_completed_calls_added_to_local_counters": False,
            "recorded_is_not_durable": True,
            "abrupt_loss_actual_call_counts": "Unknown beyond the last actually retained ledger evidence"}

    def call(self, role, request, invoke):
        need(role in ROLES and self.local_sequence < 103
             and role == ROLES[self.sequence % 3], "Fixed remaining stage order")
        self.check()
        self.sequence += 1
        self.local_sequence += 1
        number, local = self.sequence, self.local_sequence
        request_name = "encoder_request_%06d" % number
        self.store.capture(request_name, {"logical_id": number, "local_id": local,
                           "role": role, "request": request})
        self.store.event("encoder_call_intent", {"id": number, "local_id": local, "role": role,
            "request_capture": request_name, "pure_profile": self.store.pure_profile,
            "durable_before_pure_call_required": False})
        self.check()
        self.counts[role]["attempted"] += 1
        self.open_call = {"logical_id": number, "local_id": local, "role": role}
        try:
            value = self.measure("invoke_" + role, invoke)
        except BaseException as exc:
            try:
                self.store.capture("encoder_exception_%06d" % number, {
                    "logical_id": number, "local_id": local, "role": role,
                    "type": type(exc).__name__, "message": str(exc), "actual": self.report()})
            except BaseException as logging:
                self.logging_errors.append({"stage": "exception_capture",
                    "type": type(logging).__name__, "message": str(logging)})
            raise
        else:
            # Actual return is charged before conversion, append, flush or assertions.
            self.counts[role]["returned"] += 1
            name = "encoder_return_%06d_%s" % (number, role)
            row = {"logical_id": number, "local_id": local, "role": role,
                   "capture": name, "recorded": False, "durable": False, "frame": None}
            self.rows[number] = row
            try:
                words = self.measure("tensor_words_" + role, tensor_words, value, self.torch, self.np)
                self.store.capture(name, {"id": number, "local_id": local, "role": role, "value": words},
                    completed_call={"logical_id": number, "local_id": local, "role": role,
                        "actual_returned": True, "new_operation": True,
                        "durability_requires_group_flush": True})
            except BaseException as logging:
                self.logging_errors.append({"stage": "returned_value",
                    "logical_id": number, "type": type(logging).__name__, "message": str(logging)})
                raise
            finally:
                self.refresh()
            nbytes = tensor_byte_count(words)
            self.return_tensor_bytes[role] += nbytes
            need(nbytes <= CAPS[role], "Completed return recorded before the original tensor-size gate")
            return value
        finally:
            self.open_call = None

    def flush_pair(self, logical_forward_index):
        name = "encoder_f32_return_%03d" % logical_forward_index
        self.measure("explicit_pair_flush", self.store.flush,
                     "completed_encoder_pair_%03d" % logical_forward_index)
        self.refresh()
        descriptor = self.store.capture_descriptor(name)
        need(descriptor is not None and descriptor["durable"] is True,
             "This exact F32 pair is within the actual durable frontier")
        need(all(row["durable"] for row in self.rows.values()),
             "All earlier local returned stages are durable before the next modality")
        return descriptor

    def finish(self):
        self.refresh()
        expected = {"processor": 34, "model_forward": 34, "pooling": 35}
        need(self.sequence == 192 and self.local_sequence == 103 and self.open_call is None
             and not self.logging_errors and set(self.rows) == set(range(90,193)),
             "Exactly the remaining actual calls, no replay")
        for role, count in expected.items():
            need(self.counts[role] == {k: count for k in ("attempted", "returned", "recorded", "durable")},
                 "All remaining stage returns are durably acknowledged")
        return self.report()
