"""Private owner implementation. No actor callbacks or borrowed Tensor models."""
from fractions import Fraction
import hashlib
import json
import threading
from owned_epoch_inputs import input_copy, decode_parents, canonical
from owned_epoch_parameters import _ParameterVault
from owned_epoch_program import load_program, snapshot, stem_types
from owned_epoch_support import Meter, need, issue, freeze, Reply, PRICE, MAX_PUBLIC_CALLS


class _Epoch:
    def __init__(self, repo, inputs, binding, reference=False, fault=None):
        self._thread = threading.get_ident()
        self._busy, self._phase, self._calls = False, "OPENING", 0
        self._repo, self._program, self._torch = None, None, None
        self._models, self._heads, self._streams = {}, {}, {}
        self._vault, self._episode, self._outputs = None, None, None
        self._closing, self._closed, self._publication = False, False, None
        self._reference, self._fault = reference, fault
        self._meter = Meter()
        self._retained = dict(schema="hepta.owned-checkpoint.epoch.v1", status="OPENING",
            first_error=None, secondary_errors=[], public_calls=[], restore={},
            construction=[], stream_evidence={}, publication_effect="NOT_ATTEMPTED",
            original8_replayed=False, target_calls=0, H_calls=0, risk_calls=0,
            training_calls=0, reference_full_guard=reference, qualification_fault=fault)
        try:
            need(type(repo) is str and type(reference) is bool and
                 fault in (None, "END_PARAMETER", "PUBLISH_PARTIAL", "GENERATION_PARTIAL"),
                 "bounded trusted construction identity")
            self._meter.perform("OPENING", "owner-open", {"owner_open_calls": 1}, lambda: None)
            owned, declaration = input_copy(inputs, binding, self._meter, self._retained)
            self._repo, self._program = load_program(repo, self._meter, self._retained)
            import torch
            self._torch = torch
            need(torch.get_num_threads() == torch.get_num_interop_threads() == 1 and
                 not torch.is_inference_mode_enabled(), "single-thread CPU Torch admission")
            self._retained["runtime"] = dict(torch_version=str(torch.__version__),
                intra_threads=1, interop_threads=1, prior_runtime_qualification_inherited=False)
            parents, parent_binding = decode_parents(owned, self._retained, self._meter)
            self._construct_and_restore(owned, binding, declaration)
            self._admit_streams(parents, parent_binding)
            self._phase = "ACTIVE"
            self._retained["status"] = "ACTIVE"
        except BaseException as error:
            self._error("open", error)
            self._finish(False)

    def _error(self, stage, error):
        record = dict(stage=stage, error=issue(error))
        if self._retained["first_error"] is None:
            self._retained["first_error"] = record
        else:
            self._retained["secondary_errors"].append(record)

    def _construct_and_restore(self, inputs, binding, declaration):
        p, torch = self._program, self._torch
        types = stem_types(self._repo, p)
        with torch.no_grad(), torch.random.fork_rng(devices=[]):
            torch.manual_seed(57383)
            for kind, seed in (("image", 3301), ("speech", 3302)):
                row = dict(kind=kind, model="STARTED", head="NOT_STARTED")
                self._retained["construction"].append(row)
                module = p[kind+"_models"]
                self._models[kind] = self._meter.perform("OPENING", "construct-"+kind,
                    {"model_construct_calls": 1},
                    lambda module=module: module.make_model("hcsn_state", types).double().eval())
                row["model"], row["head"] = "RETURNED", "STARTED"
                self._heads[kind] = self._meter.perform("OPENING", "construct-head-"+kind,
                    {"head_construct_calls": 1},
                    lambda kind=kind, seed=seed: p["context_stream"].ContextHead(kind, seed).eval())
                row["head"] = "RETURNED"
        self._vault = _ParameterVault(torch, self._models, self._heads,
                                     declaration, self._meter, self._retained)
        from owned_epoch_restore import _restore_owned
        self._phase = "RESTORING"
        restore_error = None
        try:
            with torch.no_grad():
                self._admissions = self._meter.perform("RESTORING", "complete48-restore",
                    {"restore_calls": 1}, lambda: _restore_owned(
                        inputs["CURRENT.context_ndu.pt"], binding, self._models, self._heads,
                        {k: inputs[k+".config.json"] for k in ("image", "speech")},
                        self._retained["restore"], self._vault.restore_identity))
        except BaseException as error:
            restore_error = error
            self._error("restore", error)
            raise
        finally:
            try:
                self._vault.observe_restore_copies(self._retained["restore"])
            except BaseException as error:
                self._error("retain-restore-prefix", error)
                if restore_error is None:
                    raise
        self._vault.restore_complete()

    def _admit_streams(self, parents, binding):
        from owned_epoch_streams import _OwnedStream, _OwnedEpisode
        p = self._program
        invoice = parents["image"]["report"]["tariff"]["prepaid_shared_model_invoice_sha256"]
        need(invoice == parents["speech"]["report"]["tariff"]["prepaid_shared_model_invoice_sha256"],
             "single historical model invoice")
        tariffs = p["context_input_bank"].InputBankTariff(
            tuple((key, PRICE) for key in p["context_input_bank"].WORK_KEYS), Fraction(0), invoice)
        setup = dict(schema="hepta.owned-checkpoint.selector-invoice.v1",
            setup=["1", "64"], extra_masks=[["1", "128"], ["1", "64"], ["1", "64"], ["1", "32"]],
            parent_invoice=invoice, new_owner_work_separately_charged=True,
            actual_payment_verified=False)
        self._retained["selector_invoice"] = setup
        selector = hashlib.sha256(canonical(setup)).hexdigest()
        context = hashlib.sha256(canonical(dict(
            image=binding["parent_contents"]["image"]["handoff_sha256"],
            speech=binding["parent_contents"]["speech"]["handoff_sha256"],
            natural_paired_semantics_established=False))).hexdigest()
        self._phase = "HANDOFF"
        with self._torch.no_grad():
            for kind in ("image", "speech"):
                args = dict(model=self._models[kind], head=self._heads[kind], kind=kind,
                    **self._admissions[kind],
                    parent_read_budget=parents[kind]["report"]["read_budget"],
                    expected_handoff_sha256=binding["parent_contents"][kind]["handoff_sha256"],
                    generation_budget=2, tariff=tariffs)
                stream = (p["raw32_generation_handoff"].MemoryGenerationStream(**args)
                          if self._reference else _OwnedStream(self, **args))
                self._streams[kind] = stream
                self._meter.perform("HANDOFF", "admit-parent-"+kind,
                    {"parent_validation_calls": 1},
                    lambda stream=stream, kind=kind: stream.admit_handoff(parents[kind]))
            constructor = (p["memory_generation_live"].MemoryGenerationEpisode
                           if self._reference else _OwnedEpisode)
            args = (self._streams, context, Fraction(1, 64), selector,
                    (Fraction(1, 128), Fraction(1, 64), Fraction(1, 64), Fraction(1, 32)))
            self._episode = constructor(*args) if self._reference else constructor(*args, self)

    def _metadata_guard(self, stream):
        need(threading.get_ident() == self._thread and
             self._phase in ("HANDOFF", "ACTIVE", "STOPPING", "CLOSING") and
             self._streams.get(stream.kind) is stream and stream._epoch is self,
             "one owner, original thread, private stream and active code path")
        self._vault.guard(stream, self._phase)

    def _serialize(self, value, depth=0):
        need(depth <= 80, "bounded complete private receipt")
        if self._torch is not None and type(value) in (self._torch.Tensor, self._torch.nn.Parameter):
            need(value.device.type == "cpu" and value.dtype == self._torch.float64,
                 "saved returned CPU binary64 tensor")
            size = value.numel()*8
            units = {"evidence_tensor_copy_bytes": size}
            if not value.is_contiguous():
                units["evidence_contiguous_bytes"] = size
            raw = self._meter.perform(self._phase, "actual-returned-tensor-copy", units,
                lambda: value.detach().contiguous().reshape(-1).view(self._torch.uint8).numpy().tobytes())
            row = dict(__actual_tensor__=True, shape=list(value.shape), stride=list(value.stride()),
                dtype=str(value.dtype), device=str(value.device), object_id=str(id(value)),
                version=value._version, raw=raw)
            self._retained.setdefault("capture_prefix", []).append(row)
            row["sha256"] = self._meter.perform(self._phase, "actual-returned-tensor-hash",
                {"evidence_tensor_hash_bytes": len(raw)}, lambda: hashlib.sha256(raw).hexdigest())
            return row
        if self._program is not None:
            live = self._program["memory_generation_live"]
            if type(value) is live.GenerationState:
                return dict(image_addresses=value.image_addresses, speech_addresses=value.speech_addresses,
                            budget=value.budget, ticks_left=value.ticks_left)
            if type(value) is live.ReadMask:
                return dict(image_address=value.image_address, speech_address=value.speech_address)
        if type(value) is dict:
            if all(type(k) is str for k in value):
                return {k: self._serialize(v, depth+1) for k, v in value.items()}
            return {"__mapping__": tuple((self._serialize(k, depth+1), self._serialize(v, depth+1))
                                        for k, v in value.items())}
        if type(value) in (list, tuple):
            return tuple(self._serialize(v, depth+1) for v in value)
        need(value is None or type(value) in (bool, int, str, float, bytes, Fraction),
             "no arbitrary object in private receipt")
        return value

    def _bill(self):
        stream_fee, extra = Fraction(0), Fraction(0)
        reports = {}
        for kind, stream in self._streams.items():
            report = stream.report()
            reports[kind] = report
            pair = report["completed_operation_fee"]
            stream_fee += Fraction(int(pair[0]), int(pair[1]))
        if self._episode is not None:
            extra = sum((row.get("extra_mask_fee", Fraction(0))
                         for row in self._episode.journal["ticks"]), Fraction(0))
        setup = Fraction(1, 64) if self._episode is not None else Fraction(0)
        return dict(owner_known_fee=self._meter.subtotal(), stream_known_fee=stream_fee,
            selector_setup_fee=setup, completed_extra_mask_fee=extra,
            known_completed_fee=self._meter.subtotal()+stream_fee+setup+extra,
            old_parent_cost_recharged=False, final_check_at_actual_close=True,
            prices_are_declared_not_measured=True,
            complete_fee_claimed=self._retained["first_error"] is None and
                not self._meter.extra_failed_work_unknown and
                not any(r["additional_failed_work_unquantified"] for r in reports.values()),
            reports=reports)

    def _economic_view(self):
        bill = self._bill()
        return dict(known_completed_new_fee=bill["known_completed_fee"],
            owner_work_completed=dict(self._meter.completed),
            stream_work_completed={k: v["work_completed"] for k, v in bill["reports"].items()},
            owner_price_per_declared_unit=PRICE,
            closing_full48_work=dict(copy_bytes=3583104, hash_bytes=3583104,
                                     comparison_bytes=7166208),
            closing_parameter_work_is_future_unpaid=True,
            metadata_items_per_guard=48,
            metadata_module_items_per_guard=len(self._vault.baseline[1]),
            configuration_bytes_per_guard={k: len(v._configuration) for k, v in self._streams.items()},
            source_bytes_per_boundary=131635,
            state_and_returned_tensor_retention_still_charged_separately=True,
            known_fee_is_not_a_measured_hardware_bill=True)

    def _finish(self, intended_success):
        if self._closing or self._closed:
            return
        self._closing, self._phase = True, "CLOSING"
        try:
            self._meter.perform("CLOSING", "owner-close", {"owner_close_calls": 1}, lambda: None)
        except BaseException as error:
            self._error("close-entry", error)
        for kind, stream in self._streams.items():
            try:
                self._retained["stream_evidence"][kind] = self._serialize(stream.retained_evidence_bytes())
            except BaseException as error:
                self._error("retain-stream-"+kind, error)
        if self._episode is not None:
            try:
                need(all(self._episode._streams[k] is self._streams[k] for k in ("image", "speech")),
                     "episode evidence refers to the same actual owned streams")
                self._retained["episode"] = self._serialize(dict(
                    journal=self._episode.journal, actual_joint_state=self._episode._state,
                    frozen_contract_sha256=hashlib.sha256(self._episode._contract).hexdigest(),
                    stream_evidence_refs=("image", "speech")))
            except BaseException as error:
                self._error("retain-episode", error)
        if self._fault == "END_PARAMETER" and self._vault is not None:
            try:
                def mutate():
                    with self._torch.no_grad():
                        self._vault.items[0][1].detach().reshape(-1).view(self._torch.uint8)[0:1].bitwise_xor_(1)
                self._meter.perform("CLOSING", "qualification-only-parameter-write",
                    {"qualification_fault_calls": 1}, mutate)
            except BaseException as error:
                self._error("qualification-fault", error)
        final_ok = False
        if self._vault is not None:
            try:
                final_ok = self._vault.finish()
                need(final_ok, "closing full48 check failed")
            except BaseException as error:
                self._error("final-parameters", error)
        if self._repo is not None:
            try:
                snapshot(self._repo, self._meter, self._retained, "CLOSING")
                need(self._retained["source_OPENING"] == self._retained["source_CLOSING"],
                     "same full original dependency identity after owned work")
            except BaseException as error:
                self._error("final-source", error)
        try:
            self._retained["final_bill"] = self._bill()
            self._retained["meter"] = self._meter.report()
        except BaseException as error:
            self._error("retain-bill", error)
        ok = intended_success and final_ok and self._retained["first_error"] is None
        try:
            if ok:
                self._retained["publication_effect"] = "STARTED_OUTCOME_UNKNOWN"
                candidate = dict(schema="hepta.owned-generation.terminal.v1",
                    outputs=self._outputs, fee=self._retained["final_bill"]["known_completed_fee"],
                    closing_check=self._retained["final_parameter_check"]["status"])
                self._publication = freeze(candidate)
                if self._fault == "PUBLISH_PARTIAL":
                    self._meter.perform("CLOSING", "qualification-publication-fault",
                        {"qualification_fault_calls": 1},
                        lambda: (_ for _ in ()).throw(MemoryError("fixed publication partial fault")))
        except BaseException as error:
            self._error("publication", error)
            ok = False
        self._retained["partial_publication_present"] = self._publication is not None
        if not ok:
            self._publication = None
        try:
            self._retained["final_bill"] = self._bill()
        except BaseException as error:
            self._error("final-failure-bill", error)
            ok = False
        # The successful reply is constructed only after all mutable handles end.
        self._retained["release_effect"] = "STARTED_OUTCOME_UNKNOWN"
        try:
            self._streams.clear()
            self._episode = None
            if self._vault is not None:
                self._vault.discard()
            self._models.clear(); self._heads.clear()
            self._retained["mutable_model_handles_released"] = True
            self._retained["release_effect"] = "COMPLETED"
        except BaseException as error:
            self._error("release", error)
            self._retained["mutable_model_handles_released"] = False
            ok = False
        if not ok:
            self._publication = None
        else:
            self._retained["publication_effect"] = "COMPLETED"
        self._phase, self._closed = ("CLOSED" if ok else "FAILED"), True
        self._retained["status"] = self._phase
        self._retained["meter"] = self._meter.report()

    def dispatch(self, operation, arguments=()):
        # A rejected foreign-thread caller cannot mutate an active owner's ledger.
        if threading.get_ident() != self._thread:
            return Reply("REFUSED", None, freeze(dict(reason="original owner thread required")))
        if (self._busy or self._closed or self._phase != "ACTIVE" or
                self._calls >= MAX_PUBLIC_CALLS and operation != "close"):
            return Reply("REFUSED", None, freeze(dict(reason="one active bounded nonreentrant owner")))
        self._calls += 1
        summary = (tuple(v if v is None or type(v) in (int, bool, str) else
                         dict(refused_argument_type=type(v).__name__) for v in arguments)
                   if type(arguments) is tuple else dict(refused_container_type=type(arguments).__name__))
        row = dict(index=self._calls, operation=operation, status="STARTED", arguments=summary)
        self._retained["public_calls"].append(row)
        self._busy = True
        try:
            if operation == "replace_checkpoint":
                raise ValueError("training or WSP requires a closed episode and new admitted checkpoint")
            if operation == "observe":
                need(arguments == (), "zero observation arguments")
                row["status"] = "ADMITTED"
                self._meter.perform("ACTIVE", "actor-view", {"public_view_calls": 1}, lambda: None)
                observation = self._serialize(self._episode.observation())
                observation["owned_economic_state"] = self._economic_view()
                observation["closing_full48_required"] = True
                row["status"] = "RETURNED"
                return Reply("ACTIVE", freeze(observation))
            if operation == "tick":
                need(type(arguments) is tuple and len(arguments) == 2, "two explicit addresses")
                action = self._program["memory_generation_live"].ReadMask(*arguments)
                self._episode._check()
                self._episode._state.child(action, self._episode._required_reads)
                row["status"] = "ADMITTED"
                if self._fault == "GENERATION_PARTIAL":
                    from owned_epoch_support import _AppendFault
                    def install_fault():
                        self._streams["image"]._generation_history = _AppendFault(
                            self._streams["image"]._generation_history)
                    self._meter.perform("ACTIVE", "qualification-partial-commit-fault",
                        {"qualification_fault_calls": 1}, install_fault)
                with self._torch.no_grad():
                    observation = self._episode.tick_fixed(action)
                row["status"] = "RETURNED"
                observation["owned_economic_state"] = self._economic_view()
                return Reply("ACTIVE", freeze(self._serialize(observation)))
            need(operation == "close" and arguments == (), "known operation")
            row["status"] = "ADMITTED"
            self._phase = "STOPPING"
            with self._torch.no_grad():
                self._outputs = self._episode.stop_outputs()
            self._finish(True)
            row["status"] = "RETURNED" if self._phase == "CLOSED" else "FAILED"
            return Reply(self._phase, self._publication,
                         freeze(self._retained["first_error"]))
        except BaseException as error:
            row["error"] = issue(error)
            if row["status"] == "STARTED":
                row["status"] = "REFUSED_BEFORE_WORK"
                return Reply("REFUSED", None, freeze(row["error"]))
            row["status"] = "FAILED"
            self._error(operation, error)
            self._finish(False)
            return Reply("FAILED", None, freeze(self._retained["first_error"]))
        finally:
            self._busy = False

    def audit(self):
        need(threading.get_ident() == self._thread and self._closed,
             "private audit available only after owner closes")
        return freeze(self._retained)
