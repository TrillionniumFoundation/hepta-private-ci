"""Indexed12 generation held from typed request admission through durable evidence."""
from contextlib import contextmanager
import threading
import time

from .errors import WeightError, canonical, digest, loads, need
from .providers import TorchProvider
from .pythia_indexed12_contract import (BUDGET_SCHEMA, RequestBudget, blob_identity, load_profile,
                                        package_snapshot, read_exact, merge_retained_budget)
from .pythia_indexed12_engine import HeadTransaction, raw_f32


class PythiaIndexed12Provider(TorchProvider):
    name = "pythia14m_indexed12_v1"
    task_kind = "autoregressive_last_token_logits"
    session_ops = ("inspect", "probe", "query", "close")

    def __init__(self, module, body, head, router, candidate, profile, identity, store,
                 token_count, source_before, asset_paths, head_table):
        super().__init__(module, identity, store, allowed_targets=[])
        # Do not expose mutable caller dictionaries as the generation contract.
        self.profile = loads(canonical(profile))
        self.generation = self.profile["generation"]
        self.binding_id = digest(identity)
        self.source_before = dict(source_before)
        self.asset_paths = dict(asset_paths)
        self.budget = RequestBudget(self.generation,
            self.profile["assets"]["tokenizer.json"]["sha256"], token_count, self.profile["budgets"])
        router.bind(self.binding_id)
        self.engine = HeadTransaction(module, body, head, router, candidate,
                                      self.profile["parent_state"], head_table, store)
        self.lock, self.owner_thread = threading.Lock(), None
        self.current = self.lease = None
        self.poisoned, self.closed = router.poisoned, False
        self.last_probe_metrics = {}
        self.admission = None

    def retained_budget(self):
        return {"schema": BUDGET_SCHEMA, "generation": self.generation,
                "binding_id": self.binding_id, "counts": dict(self.budget.counts),
                "poisoned": self.poisoned}

    def restore_budget(self, retained):
        checked = merge_retained_budget(None, retained)
        need(checked["generation"] == self.generation and checked["binding_id"] == self.binding_id,
             "FIELD_RETAINED_BUDGET", "Reloaded provider generation differs")
        need(self.budget.counts["attempted"] == 0 and not self.engine.router.records,
             "FIELD_RETAINED_BUDGET", "Budget recovery is only allowed before any probe")
        self.budget.counts = dict(checked["counts"])
        need(self.engine.router.attempted <= self.budget.counts["field_reserved"],
             "INDEX_RETAINED_QUERY_COUNT", "Native ledger exceeds retained field admissions")
        self.poisoned = (checked["poisoned"] or self.budget.counts["attempted"] > 152 or
                         self.engine.router.poisoned)

    def _owned(self):
        need(self.current is not None and self.owner_thread == threading.get_ident(),
             "FIELD_REQUEST_LEASE", "No current same-generation request lease")

    def compile_tensor(self, name, value):
        raise WeightError("FIELD_FIXED_PATCH", "This Provider accepts only its frozen field payload")

    @contextmanager
    def temporary_patch(self, replacements):
        self._owned()
        need(not replacements, "FIELD_FIXED_PATCH", "External temporary patches are forbidden")
        yield

    @contextmanager
    def request_context(self, params, intervention=False):
        need(self.lock.acquire(blocking=False), "FIELD_BUSY", "Generation already has a holder")
        primary, secondary, started = None, None, None
        lease = {"schema": "hepta.weight.pythia-indexed12-generation-request.v1",
                 "generation": self.generation, "binding_id": self.binding_id,
                 "model_id": self.model_id, "backend_id": self.backend_id,
                 "status": "entered", "receipt": None, "source_io": {},
                 "whole_process_cpu_seconds": None, "whole_process_rss_bytes": None,
                 "production_activation": False, "cross_host_CAS": False}
        self.owner_thread, self.lease = threading.get_ident(), lease
        self.last_probe_metrics = {}
        try:
            started = time.monotonic()
            need(not self.poisoned and not self.closed, "FIELD_CLOSED", "Provider is closed or poisoned")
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
                 self.last_probe_metrics.get("all_76_restored") is True,
                 "FIELD_FINAL_STATE", "A successful response requires completed restoration")
            lease["status"] = "completed"
        except BaseException as error:
            primary = error
            lease["status"] = ("UNKNOWN" if getattr(error, "code", None) ==
                               "INDEXED_NATIVE_UNKNOWN" else "failed")
            lease["error"] = {"type": type(error).__name__, "code": getattr(error, "code", None)}
            # An execution/IO failure is terminal for this live generation.
            # Simple early input rejection consumes its attempt but need not load a model again.
            if ((self.engine is not None and self.engine.active) or self.last_probe_metrics.get("invocation_attempted") or
                    getattr(error, "code", None) == "FIELD_REQUEST_CAP"):
                self.poisoned = True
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
                lease["receipt"] = self.store.put_json(body, "pythia-generation-request")
            except BaseException as error:
                if secondary is None:
                    secondary = error
                self.poisoned = True
            finally:
                self.current = self.lease = None
                self.owner_thread = None
                self.lock.release()
            if primary is None and secondary is not None:
                raise secondary

    def prepare_inputs(self, inputs):
        import torch
        self._owned()
        need(canonical(inputs) == canonical(self.current["input_spec"]),
             "FIELD_INPUT_CHANGED", "Input changed after generation admission")
        ids = torch.tensor([self.current["ids"]], dtype=torch.long, device="cpu")
        mask = torch.ones_like(ids)
        return (), {"input_ids": ids, "attention_mask": mask}, {
            "examples": 1, "tokens": self.current["positions"],
            "input_id": self.current["input_sha256"], "generation": self.generation,
            "binding_id": self.binding_id, "output_scope": "last_prefix_full_50304_logits",
            "tokenizer_sha256": self.budget.tokenizer_sha256,
            "model_input_ids": list(self.current["ids"])}

    @contextmanager
    def probe_context(self, replacements, captures, interventions, force_uncached=False):
        self._owned()
        need(not replacements and not captures and not interventions and force_uncached is False,
             "FIELD_PROBE_SCOPE", "No generic patch/capture/intervention/cache override is admitted")
        primary = None
        try:
            self.engine.begin(self.last_probe_metrics, self.current["positions"],
                              self.current["role"], self.current["deadline"])
            yield
        except BaseException as error:
            primary = error
            raise
        finally:
            errors = self.engine.finish()
            if errors:
                self.poisoned = True
                if primary is None:
                    raise WeightError("FIELD_CLEANUP", "Restoration failed", {"errors": errors})

    def forward(self, args, kwargs):
        import torch
        self._owned()
        need(self.engine.active and args == (), "FIELD_FORWARD_CONTEXT", "Use Session.probe")
        rec = self.last_probe_metrics
        need(time.monotonic() < self.current["deadline"],
             "INDEX_REQUEST_LATE", "Request budget expired before model invocation")
        rec["invocation_attempted"] = True
        self.budget.event("invoked", self.current)
        out = self.module(**kwargs, use_cache=False, return_dict=True)
        rec["returned"] = True
        self.budget.event("returned", self.current)
        need(rec["body_invocations"] == rec["head_invocations"] == rec["head_returns"] == 1 and
             tuple(out.logits.shape) == (1, self.current["positions"], 50304) and
             out.logits.dtype == torch.float32 and
             raw_f32(out.logits[0, -1]) == raw_f32(self.engine.last_logits),
             "FIELD_OUTPUT_LINK", "Output is not the single original full-head result")
        hidden, logits = self.engine.hidden.clone(), self.engine.last_logits.clone()
        metadata = {"schema": "hepta.weight.raw-f32le.v1", "dtype": "float32",
            "byte_order": "little", "layout": "C", "finite": True,
            "generation": self.generation, "binding_id": self.binding_id,
            "model_id": self.model_id, "backend_id": self.backend_id,
            "input_id": self.current["input_sha256"], "route": rec["selected_route"],
            "role": self.current["role"], "native_route": self.current["role"] == "field",
            "output_scope": "last_prefix", "normalized_probabilities": False}
        need(bool(torch.isfinite(hidden).all()) and bool(torch.isfinite(logits).all()),
             "FIELD_NONFINITE_OUTPUT", "Raw output must be finite")
        rec["raw_logits"] = self.store.put_bytes(raw_f32(logits), "pythia-full-vocabulary-f32le",
                                               {**metadata, "shape": [1, 50304]}, ".f32le")
        rec["raw_hidden"] = self.store.put_bytes(raw_f32(hidden), "pythia-last-hidden-f32le",
                                               {**metadata, "shape": [1, 128]}, ".f32le")
        need(time.monotonic() < self.current["deadline"],
             "INDEX_REQUEST_LATE", "A late model result is retained but not accepted")
        rec["validated"] = True
        self.budget.event("validated", self.current)
        return {"next_token_logits": logits.reshape(1, 50304), "last_hidden": hidden.reshape(1, 128)}

    def get_tensor(self, name):
        need(self.lock.acquire(blocking=False), "FIELD_BUSY", "Inspection cannot race a generation request")
        try:
            need(not self.poisoned and not self.closed, "FIELD_CLOSED", "Provider is unavailable")
            return super().get_tensor(name)
        finally:
            self.lock.release()

    def describe(self):
        result = super().describe()
        result.update(capabilities=["inspect", "probe", "query"],
            immutable_generation=self.generation, binding_id=self.binding_id,
            admission_receipt=self.admission,
            provider_budgets=self.profile["budgets"], raw_output_dtype="F32_LE",
            q24_compatibility=False, route_scope=self.profile["output_scope"],
            limitations=["No production adoption or distributed CAS",
                         "Only explicit token-id prefixes; no sampling or implicit tokenization",
                         "Software/source pin is not a native kernel micrograph proof",
                          "HIA parsed results and stream SHA do not supply original native streams",
                          "No Rust owner adoption or cross-process generation authority"])
        return result

    def close(self):
        need(self.lock.acquire(blocking=False), "FIELD_BUSY", "Cannot close an active generation")
        try:
            if self.closed:
                return
            io = {}
            need(package_snapshot(io) == self.source_before and load_profile(io) == self.profile,
                 "FIELD_SOURCE_CHANGED", "Source/profile differs at close")
            for name, path in self.asset_paths.items():
                read_exact(path, self.profile["assets"][name], io)
            self.engine.router.closure.check()
            need(self.engine.observe("close_parent") == self.profile["parent_state"],
                 "FIELD_CLOSE_STATE", "Parent state differs at close")
            self.store.put_json({"schema": "hepta.weight.pythia-indexed12-close.v1",
                "generation": self.generation, "binding_id": self.binding_id,
                "all_76_parent_fields_match": True, "input_recheck_io": io,
                "budget": self.budget.counts, "poisoned_before_close": self.poisoned},
                "pythia-generation-close")
        finally:
            self.closed = True
            if self.engine is not None:
                self.engine.backup.clear()
                self.engine = None
            super().close()
            self.lock.release()
