"""Ten bounded fault controls for actual Session/Dispatcher publication hooks.

The filesystem and journal are real. Model/engine/helper objects are explicitly
synthetic doubles; no Torch import, process launch, native or model call occurs.
"""
from contextlib import nullcontext
import errno
import hashlib
import os
from pathlib import Path
import threading
import types


def delivery_controls(output, run):
    from weight_runtime import transport as t
    from weight_runtime.artifacts import ArtifactStore, atomic_create
    from weight_runtime.errors import WeightError, canonical, digest, need
    from weight_runtime.session import Session
    from weight_runtime.pythia_held_delivery import HeldDeliveryFence
    from weight_runtime.pythia_held_contract import BUDGET_SCHEMA, PROFILE
    from weight_runtime.pythia_indexed12_contract import COUNTER_KEYS
    from weight_runtime import pythia_indexed12_held as held_module

    root = output / "delivery_files"
    root.mkdir(mode=0o700, exist_ok=False)
    details = {"schema": "hepta.weight.held-delivery-controls.v1", "records": [],
        "helper_calls": 0, "model_calls": 0, "native_calls": 0,
        "fixture_kind": "real journal/filesystem with explicit small interface doubles",
        "assertions": 0}

    def check(condition, label):
        details["assertions"] += 1
        if not condition:
            raise AssertionError(label)

    class RouterDouble:
        def __init__(self):
            self.accepted = self.poisoned = False
            self.state, self.attempted = "bound", 0
            self.abort_calls = self.commit_calls = 0

        def _within(self, code):
            return None

        def abort(self, reason, error=None):
            self.abort_calls += 1
            self.poisoned = True
            self.state = "aborted"
            return {"accepted_queries": 0, "double": True}

        def mark_done_committed(self, identity):
            need(self.state == "seal_prepared", "DOUBLE_STATE", "Not prepared")
            self.commit_calls += 1
            self.accepted, self.state = True, "sealed"

    class ProviderDouble:
        name = PROFILE

        def __init__(self, store):
            self.store, self.held_router = store, RouterDouble()
            self.poisoned = False
            self.final_seal = None
            self.counts = {k: 0 for k in COUNTER_KEYS}
            self.delivery_fence = HeldDeliveryFence(self)

        def retained_budget(self):
            return {"schema": BUDGET_SCHEMA, "generation": "2", "binding_id": "3" * 64,
                "counts": dict(self.counts), "poisoned": self.poisoned,
                "held_state": self.held_router.state,
                "helper_launch_attempted": self.held_router.attempted > 0,
                "generation_finalized": self.held_router.accepted}

    class SessionDouble:
        def __init__(self, path):
            self.session_id = "held-control"
            self.store = ArtifactStore(path, 1 << 20, 4 << 20)
            self.provider = ProviderDouble(self.store)
            self.forward_examples = self.patch_candidates = self.calls = 0
            self.closed, self.retained_provider_budget = False, None

        def dispatch(self, op, params):
            if op == "probe":
                self.calls += 1
                self.forward_examples += 1
                role = params.get("role", "field")
                c = self.provider.counts
                for key in ("attempted", "admitted", "invoked", "returned", "validated",
                            "positions_reserved", "positions_invoked", "positions_returned", "positions_validated"):
                    c[key] += 1
                c[role + "_reserved"] += 1
                c[role + "_positions"] += 1
                if role == "field":
                    self.provider.held_router.attempted += 1
                    self.provider.held_router.state = "live"
                raw = self.store.put_bytes(b"\x00\x00\x00\x00", "synthetic-four-byte-output", {})
                evidence = self.store.put_json({"outputs": raw,
                    "computation": {"role": role, "all_76_restored": True}}, "synthetic-evidence")
                receipt = self.store.put_json({"session_evidence": evidence,
                    "status": "provisional_restored", "provider_poisoned": False,
                    "computation": {"all_76_restored": True}}, "synthetic-probe-receipt")
                result = {"evidence": evidence, "outputs": raw, "generation_receipt": receipt,
                    "generation_acceptance": {"provisional": True, "generation_finalized": False}}
                if params.get("invalid_encoding"):
                    result["deliberately_not_JSON"] = object()
                return result
            if op == "seal":
                custody = self.provider.delivery_fence.verify_probe_custody(self.provider.counts)
                self.provider.held_router.state = "seal_prepared"
                return {"status": "eligible_pending_request_done", "generation_finalized": False,
                    "provisional": True, "accepted_queries": 0, "termination_confirmed": True,
                    "complete_probe_count": custody["probes"], "probe_roles": custody["roles"],
                    "synthetic_helper_terminal": True}
            raise WeightError("DOUBLE_OPERATION", "Only fixed synthetic probe/seal controls")

    def fixture(name):
        path = root / name
        path.mkdir(mode=0o700, exist_ok=False)
        dispatcher = t.Dispatcher("held-control")
        dispatcher.session = SessionDouble(path)
        dispatcher.ledger = path / "requests"
        dispatcher.ledger.mkdir(mode=0o700)
        return dispatcher

    def request(identity, op="probe", **params):
        return {"id": identity, "session_id": "held-control", "op": op, "params": params}

    def atomic_failure(name, suffix, after_publish):
        d = fixture(name)
        row = {"case": name, "fault": suffix, "after_publish": after_publish}
        details["records"].append(row)
        original, fault_calls = t.atomic_create, []

        def injected(path, raw):
            if str(path).endswith(suffix) and not fault_calls:
                fault_calls.append(str(path))
                if after_publish:
                    original(path, raw)
                raise OSError(errno.EIO if after_publish else errno.ENOSPC,
                              "fixed injected publication failure", str(path))
            return original(path, raw)

        t.atomic_create = injected
        try:
            row["first"] = d.handle(request("first"))
        finally:
            t.atomic_create = original
        row["same_id"] = d.handle(request("first"))
        row["different_id"] = d.handle(request("different"))
        row["synthetic_dispatches"] = d.session.calls
        row["unknown_pending"] = list(d.unknown_pending)
        row["fault_calls"] = fault_calls
        expected_calls = 0 if suffix == ".pending.json" else 1
        check(len(fault_calls) == 1 and d.session.calls == expected_calls, name + ":no replay")
        check(not row["first"]["ok"] and not row["same_id"]["ok"] and
              row["different_id"]["error"]["code"] == "UNKNOWN_OPERATION_STATE", name + ":fence")
        check(d.session.provider.poisoned and not d.session.provider.held_router.accepted,
              name + ":no acceptance")
        return True

    try:
        for name, suffix, after in (
            ("pending_before_publish", ".pending.json", False),
            ("pending_after_publish", ".pending.json", True),
            ("done_before_publish", ".done.json", False),
            ("done_after_publish", ".done.json", True)):
            run(name, lambda n=name, s=suffix, a=after: atomic_failure(n, s, a), True)

        def encoding_failure():
            d = fixture("response_encoding")
            first = request("encoding", invalid_encoding=True)
            row = {"case": "response_encoding", "first": d.handle(first)}
            row["same_id"] = d.handle(first)
            row["different_id"] = d.handle(request("another"))
            row["synthetic_dispatches"] = d.session.calls
            details["records"].append(row)
            check(not row["first"]["ok"] and row["same_id"] == row["first"], "encoding:durable error")
            check(not row["different_id"]["ok"] and d.session.calls == 1 and d.session.provider.poisoned,
                  "encoding:no new compute")
            return True
        run("response_encoding_poison", encoding_failure, True)

        def evidence_failure():
            path = root / "session_evidence"
            path.mkdir(mode=0o700, exist_ok=False)

            class EvidenceStore(ArtifactStore):
                def put_json(self, value, kind="evidence"):
                    if kind == "probe":
                        raise OSError(errno.ENOSPC, "fixed Session evidence failure")
                    return super().put_json(value, kind)

            class BudgetDouble:
                def __init__(self):
                    self.counts = {k: 0 for k in COUNTER_KEYS}

                def begin(self, params, intervention):
                    return {"timeout_ms": 1000, "role": "field", "positions": 1}

            p = object.__new__(held_module.PythiaIndexed12HeldProvider)
            p.generation, p.binding_id, p.model_id, p.backend_id = "2", "3" * 64, "m", "b"
            p.lock, p.store, p.held_router = threading.Lock(), EvidenceStore(path), RouterDouble()
            p.poisoned = p.closed = False
            p.engine = p.current = None
            p.budget, p.source_before, p.profile, p.probe_receipts = BudgetDouble(), {}, {}, []
            p.delivery_fence = HeldDeliveryFence(p)
            p.delivery_fence.begin(request("evidence"), "4" * 64, path / "p", path / "d")
            session = Session("held-control")
            session.provider, session.store = p, p.store

            def no_model_probe(this, params, intervention=False):
                with nullcontext():
                    p.last_probe_metrics.update(validated=True, all_76_restored=True)
                # Exactly the real Session evidence method after probe_context exit.
                return {"evidence": this._evidence("probe", {"synthetic": True})}

            session._probe = types.MethodType(no_model_probe, session)
            old_snapshot, old_profile = held_module.package_snapshot, held_module.load_profile
            held_module.package_snapshot = lambda io: {}
            held_module.load_profile = lambda io: {}
            caught = None
            try:
                session.probe({"inputs": {}})
            except OSError as error:
                caught = {"type": type(error).__name__, "errno": error.errno, "message": str(error)}
            finally:
                held_module.package_snapshot, held_module.load_profile = old_snapshot, old_profile
            details["records"].append({"case": "session_evidence", "error": caught,
                "poisoned": p.poisoned, "router_state": p.held_router.state,
                "generation_receipts": p.probe_receipts})
            check(caught is not None and p.poisoned and p.held_router.state == "aborted",
                  "Session evidence failure poisons real held request_context")
            check(not p.lock.locked(), "Session evidence failure releases per-probe lock")
            return True
        run("session_evidence_after_probe_context_failure", evidence_failure, True)

        def eligible_only():
            d = fixture("eligible_without_done")
            p = d.session.provider
            first = d.handle(request("probe"))
            need(first["ok"], "CONTROL_SETUP", "Synthetic probe failed")
            p.delivery_fence.begin(request("seal", "seal"), "5" * 64,
                d.ledger / "s.pending.json", d.ledger / "s.done.json")
            result = d.session.dispatch("seal", {})
            details["records"].append({"case": "eligible_without_done", "result": result})
            check(not result["generation_finalized"] and result["accepted_queries"] == 0 and
                  not p.held_router.accepted, "eligibility alone is not acceptance")
            return True
        run("eligible_does_not_commit_without_done", eligible_only, True)

        def committed_send_failure():
            d = fixture("committed_send_failure")
            probe = d.handle(request("probe"))
            sealed = d.handle(request("seal", "seal"))
            check(probe["ok"] and sealed["ok"] and sealed["result"]["generation_finalized"],
                  "committed setup")
            d._held_failure(None, "transport_send", BrokenPipeError(errno.EPIPE, "fixed lost response"))
            replay = d.handle(request("seal", "seal"))
            another = d.handle(request("new-probe"))
            details["records"].append({"case": "committed_send_failure", "seal": sealed,
                "same_id": replay, "different_id": another, "synthetic_dispatches": d.session.calls})
            check(replay == sealed and not another["ok"] and d.session.calls == 1,
                  "lost seal response permits only original durable replay")
            return True
        run("seal_send_failure_never_recomputes", committed_send_failure, True)

        def omitted_parent():
            d = fixture("omitted_parent")
            check(d.handle(request("probe"))["ok"], "parent omission setup")
            p = d.session.provider
            for k in ("attempted", "admitted", "invoked", "returned", "validated"):
                p.counts[k] += 1
            p.delivery_fence.begin(request("seal", "seal"), "6" * 64,
                d.ledger / "s.pending.json", d.ledger / "s.done.json")
            try:
                p.delivery_fence.verify_probe_custody(p.counts)
            except WeightError as error:
                details["records"].append({"case": "omitted_parent", "error": error.as_dict()})
                check(error.code == "HELD_PROBE_PREFIX", "missing parent done is rejected")
                return True
            raise AssertionError("Missing parent completion was accepted")
        run("all_probes_need_durable_done_including_parent", omitted_parent, True)

        def missing_raw():
            d = fixture("missing_raw")
            result = d.handle(request("probe"))
            check(result["ok"], "missing raw setup")
            path = Path(result["result"]["outputs"]["path"])
            original = path.read_bytes()
            atomic_create(path.parent / "REMOVED_OUTPUT_ORIGINAL.bin", original)
            path.unlink()
            p = d.session.provider
            p.delivery_fence.begin(request("seal", "seal"), "7" * 64,
                d.ledger / "s.pending.json", d.ledger / "s.done.json")
            try:
                p.delivery_fence.verify_probe_custody(p.counts)
            except WeightError as error:
                details["records"].append({"case": "missing_raw", "error": error.as_dict(),
                    "removed_original_sha256": hashlib.sha256(original).hexdigest()})
                check(error.code == "IDENTITY_MISMATCH", "missing full raw rejects seal")
                return True
            raise AssertionError("Missing raw output was accepted")
        run("full_output_bytes_required_for_seal", missing_raw, True)
    finally:
        raw = canonical(details) + b"\n"
        if len(raw) > 1 << 20:
            raise ValueError("DELIVERY_DETAIL_CAP")
        atomic_create(output / "DELIVERY_DETAILS.json", raw)
