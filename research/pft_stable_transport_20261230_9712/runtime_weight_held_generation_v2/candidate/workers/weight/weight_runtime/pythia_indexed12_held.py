"""Concrete indexed12 held provider. Old per-call profiles remain distinct."""
from contextlib import contextmanager
import threading
import time

from .errors import WeightError, canonical, loads, need
from .providers import TorchProvider
from .pythia_indexed12 import PythiaIndexed12Provider
from .pythia_indexed12_contract import (BUDGET_SCHEMA as OLD_BUDGET_SCHEMA,
    merge_retained_budget, package_snapshot, load_profile, read_exact)
from .pythia_held_contract import PROFILE, BUDGET_SCHEMA
from .pythia_held_delivery import HeldDeliveryFence


def merge_held_budget(previous, current):
    need(type(current) is dict and set(current) == {"schema", "generation", "binding_id",
         "counts", "poisoned", "held_state", "helper_launch_attempted", "generation_finalized"} and
         current["schema"] == BUDGET_SCHEMA and
         current["held_state"] in ("bound", "starting", "live", "finishing",
                                  "helper_finalized", "seal_prepared", "sealed", "aborted") and
         type(current["helper_launch_attempted"]) is bool and
         type(current["generation_finalized"]) is bool,
         "HELD_RETAINED_BUDGET", "Held lifecycle record is malformed")
    normalized = {k: current[k] for k in ("generation", "binding_id", "counts", "poisoned")}
    normalized["schema"] = OLD_BUDGET_SCHEMA
    merge_retained_budget(None, normalized)
    need(current["generation_finalized"] == (current["held_state"] == "sealed") and
         (current["held_state"] != "aborted" or current["poisoned"]) and
         (current["held_state"] not in ("starting", "live", "finishing", "helper_finalized",
             "seal_prepared", "sealed") or current["helper_launch_attempted"]) and
         (current["held_state"] != "sealed" or current["counts"]["validated"] > 0),
         "HELD_RETAINED_BUDGET", "Finalized/aborted fence differs")
    if previous is None:
        return loads(canonical(current))
    old = merge_held_budget(None, previous)
    need(old["generation"] == current["generation"] and
         old["binding_id"] == current["binding_id"],
         "HELD_RETAINED_BUDGET", "Different held generations cannot merge")
    old_n = {k: old[k] for k in ("generation", "binding_id", "counts", "poisoned")}
    old_n["schema"] = OLD_BUDGET_SCHEMA
    merged = merge_retained_budget(old_n, normalized)
    rank = {"bound": 0, "starting": 1, "live": 2, "finishing": 3,
            "helper_finalized": 4, "seal_prepared": 5, "sealed": 6, "aborted": 6}
    if old["held_state"] in ("sealed", "aborted") and current["held_state"] in ("sealed", "aborted"):
        need(old["held_state"] == current["held_state"],
             "HELD_RETAINED_FENCE_CONFLICT", "Conflicting terminal generation records")
    selected = old if rank[old["held_state"]] > rank[current["held_state"]] else current
    return {**selected, "counts": merged["counts"], "poisoned": merged["poisoned"],
            "helper_launch_attempted": old["helper_launch_attempted"] or current["helper_launch_attempted"]}


class PythiaIndexed12HeldProvider(PythiaIndexed12Provider):
    name = PROFILE
    session_ops = ("inspect", "probe", "seal", "query", "close")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.held_router = self.engine.router
        self.probe_receipts = []
        self.final_seal = None
        self.delivery_fence = HeldDeliveryFence(self)

    def retained_budget(self):
        original = super().retained_budget()
        return {**original, "schema": BUDGET_SCHEMA, "held_state": self.held_router.state,
                "helper_launch_attempted": self.held_router.process_record["start_attempted"],
                "generation_finalized": self.held_router.accepted}

    def restore_budget(self, retained):
        checked = merge_held_budget(None, retained)
        # The live helper/local lock cannot be reconstructed from completed JSON.
        # The original ledger remains available through existing owner file reads.
        need(checked["counts"]["attempted"] == 0 and
             not checked["helper_launch_attempted"] and checked["held_state"] == "bound",
             "HELD_RECOVERY_ONLY", "Do not resume or replay a consumed held generation")
        super().restore_budget({k: v for k, v in checked.items()
            if k not in ("held_state", "helper_launch_attempted", "generation_finalized", "schema")} |
            {"schema": OLD_BUDGET_SCHEMA})

    @contextmanager
    def request_context(self, params, intervention=False):
        self.delivery_fence.require_probe()
        need(not self.held_router.accepted, "FIELD_CLOSED", "A sealed generation cannot compute")
        need(self.lock.acquire(blocking=False), "FIELD_BUSY", "Generation already has a holder")
        primary, secondary, started = None, None, None
        lease = {"schema": "hepta.weight.indexed12-held-probe.v1",
                 "generation": self.generation, "binding_id": self.binding_id,
                 "model_id": self.model_id, "backend_id": self.backend_id,
                 "status": "entered", "receipt": None, "source_io": {},
                 "whole_process_cpu_seconds": None, "whole_process_rss_bytes": None,
                 "production_activation": False, "cross_host_CAS": False,
                 "external_runtime_generation_authority": False, "provisional": True,
                 "generation_finalized": False, "termination_confirmed": False,
                 "local_lock_scope": "same worker plus owned output directory"}
        self.owner_thread, self.lease = threading.get_ident(), lease
        self.last_probe_metrics = {}
        try:
            started = time.monotonic()
            need(not self.poisoned and not self.closed and not self.held_router.accepted,
                 "FIELD_CLOSED", "Provider is closed, sealed or poisoned")
            self.held_router._within("HELD_GENERATION_EXPIRED")
            self.current = self.budget.begin(params, intervention)
            self.current["input_spec"] = loads(canonical(params["inputs"]))
            self.current["deadline"] = started + self.current["timeout_ms"] / 1000
            lease["request"] = {k: v for k, v in self.current.items() if k != "input_spec"}
            need(package_snapshot(lease["source_io"]) == self.source_before and
                 load_profile(lease["source_io"]) == self.profile,
                 "FIELD_SOURCE_CHANGED", "Admitted source/profile changed before request")
            lease["source_before_matches"] = True
            self.last_probe_metrics = {"schema": "hepta.weight.pythia-indexed12-probe.v1",
                "role": self.current["role"],
                "generation": self.generation, "binding_id": self.binding_id,
                "feature_cache_enabled": False, "tokenizer_calls": 0,
                "optimizer_calls": 0, "backprop_calls": 0,
                "last_prefix_only": True, "native_kernel_micrograph_verified": False}
            yield lease
            need(self.last_probe_metrics.get("validated") is True and
                 self.last_probe_metrics.get("all_76_restored") is True and
                 type(lease.get("session_evidence")) is dict,
                 "FIELD_FINAL_STATE", "A successful response requires completed restoration")
            lease["status"] = "provisional_restored"
            lease["helper_state"] = self.held_router.state
        except BaseException as error:
            primary = error
            lease["status"] = ("UNKNOWN" if getattr(error, "code", None) ==
                               "HELD_NATIVE_UNKNOWN" else "failed")
            lease["error"] = {"type": type(error).__name__, "code": getattr(error, "code", None)}
            self.poisoned = True
            try:
                self.held_router.abort("provider_request_failed", error)
            except BaseException as abort_error:
                lease["abort_error"] = {"type": type(abort_error).__name__,
                                        "code": getattr(abort_error, "code", None)}
            raise
        finally:
            try:
                if self.engine is not None and self.engine.active:
                    errors = self.engine.finish()
                    need(not errors, "FIELD_CLEANUP", "Owned cleanup failed", errors=errors)
                if self.current is not None:
                    need(package_snapshot(lease["source_io"]) == self.source_before and
                         load_profile(lease["source_io"]) == self.profile,
                         "FIELD_SOURCE_CHANGED", "Source/profile changed before request release")
                    lease["source_after_matches"] = True
            except BaseException as error:
                secondary = error
                self.poisoned = True
                lease["status"] = "failed"
                lease["cleanup_error"] = {"type": type(error).__name__, "code": getattr(error, "code", None)}
                try:
                    self.held_router.abort("provider_final_state_failed", error)
                except BaseException as abort_error:
                    lease["abort_error"] = {"type": type(abort_error).__name__}
            lease["computation"] = dict(self.last_probe_metrics)
            lease["budget"] = dict(self.budget.counts)
            lease["provider_poisoned"] = self.poisoned
            try:
                lease["elapsed_seconds_before_final_receipt"] = (
                    time.monotonic() - started if started is not None else None)
            except Exception as error:
                lease["elapsed_seconds_before_final_receipt"] = None
                lease["timing_error"] = {"type": type(error).__name__}
            try:
                # Commit while still holding the same generation; receipt includes
                # the original Session evidence id set by the Session bridge.
                body = {k: v for k, v in lease.items() if k != "receipt"}
                lease["receipt"] = self.store.put_json(body, "held-generation-provisional-probe")
                self.probe_receipts.append(lease["receipt"])
            except BaseException as error:
                if secondary is None:
                    secondary = error
                self.poisoned = True
                try:
                    self.held_router.abort("provider_receipt_failed", error)
                except BaseException:
                    pass  # Original receipt failure remains raised; generation stays consumed.
            finally:
                self.current = self.lease = None
                self.owner_thread = None
                self.lock.release()
            if primary is None and secondary is not None:
                raise secondary


    def forward(self, args, kwargs):
        self.last_probe_metrics.update(provisional=True, generation_finalized=False,
            helper_termination_confirmed=False, external_runtime_generation_authority=False,
            acceptance_scope="same-request finite output and parent restoration only")
        return super().forward(args, kwargs)

    def response_acceptance(self):
        return {"provisional": True, "generation_finalized": False,
                "helper_termination_confirmed": False,
                "external_runtime_generation_authority": False,
                "generation_binding": self.binding_id,
                "required_final_operation": "seal"}

    def seal_session(self, params):
        need(not self.held_router.accepted, "FIELD_CLOSED", "Seal is replayed only from its done record")
        need(type(params) is dict and set(params) in (
            {"generation", "binding_id", "expected_probe_count", "expected_query_count"},
            {"generation", "binding_id", "expected_probe_count", "expected_query_count", "timeout_ms"}),
            "HELD_SEAL_SCHEMA", "Explicit held-generation seal fields are required")
        need(self.lock.acquire(blocking=False), "FIELD_BUSY", "Cannot seal an active probe")
        try:
            need(not self.poisoned and not self.closed and self.final_seal is None and
                 params["generation"] == self.generation and params["binding_id"] == self.binding_id and
                 type(params["expected_probe_count"]) is int and
                 params["expected_probe_count"] == self.budget.counts["validated"] and
                 type(params["expected_query_count"]) is int and
                 params["expected_query_count"] == self.held_router.attempted >= 1,
                 "HELD_SEAL_BINDING", "Generation/counts differ or generation is unavailable")
            timeout = params.get("timeout_ms", 120000)
            need(type(timeout) is int and 1000 <= timeout <= 120000,
                 "HELD_SEAL_TIMEOUT", "Seal timeout must remain within the original request gate")
            seal_deadline = time.monotonic() + timeout / 1000
            custody = self.delivery_fence.verify_probe_custody(dict(self.budget.counts))
            self.held_router.finish()
            io = {}
            need(package_snapshot(io) == self.source_before and load_profile(io) == self.profile,
                 "HELD_SEAL_SOURCE", "Source/profile changed at final model seal")
            for name, path in self.asset_paths.items():
                read_exact(path, self.profile["assets"][name], io)
            need(not self.engine.active and
                 self.engine.observe("held_generation_final_parent") == self.profile["parent_state"],
                 "HELD_SEAL_PARENT", "Final complete parent state differs")
            self.engine.check_clean()
            need(time.monotonic() < seal_deadline,
                 "HELD_SEAL_LATE", "Late final state verification cannot be accepted")
            candidate = self.held_router.prepare_acceptance(
                list(self.probe_receipts), dict(self.budget.counts), custody)
            return {"generation_finalized": False, "provisional": True,
                "status": "eligible_pending_request_done", "accepted_queries": 0,
                "eligible_queries": self.held_router.attempted, "seal": candidate,
                "complete_probe_count": custody["probes"], "probe_roles": custody["roles"],
                "all_76_parent_fields_restored": True, "termination_confirmed": True,
                "model_id": self.model_id, "backend_id": self.backend_id,
                "external_runtime_generation_authority": False,
                "production_activation": False, "input_recheck_io": io}
        except BaseException as error:
            self.poisoned = True
            try:
                self.held_router.abort("model_seal_failed", error)
            except BaseException:
                pass
            raise
        finally:
            self.lock.release()

    def describe(self):
        result = super().describe()
        result.update(capabilities=list(self.session_ops), held_generation=True,
            generation_finalized=self.held_router.accepted,
            helper_state=self.held_router.state,
            external_runtime_generation_authority=False,
            close_semantics="abort unsealed generation; never synthesize acceptance")
        result["limitations"] = [x for x in result["limitations"] if x !=
            "HIA parsed results and stream SHA do not supply original native streams"]
        result["limitations"].append("Held raw streams require final custody; per-query CPU/RSS are unavailable")
        result["limitations"].append("A provisional probe is not final helper or model-generation acceptance")
        return result

    def close(self):
        need(self.lock.acquire(blocking=False), "FIELD_BUSY", "Cannot close an active probe")
        try:
            if self.closed:
                return
            primary = None
            try:
                if not self.held_router.accepted:
                    self.held_router.abort("close_without_seal")
                    self.poisoned = True
                if self.engine is not None:
                    errors = self.engine.finish()
                    need(not errors and self.engine.observe("held_close_parent") ==
                         self.profile["parent_state"], "HELD_CLOSE_PARENT",
                         "Close restoration or complete parent identity failed")
            except BaseException as error:
                primary = error
            finally:
                self.closed = True
                if self.engine is not None:
                    self.engine.backup.clear()
                    self.engine = None
                try:
                    TorchProvider.close(self)
                finally:
                    self.held_router._release_lock()
            if primary is not None:
                raise primary
        finally:
            self.lock.release()
