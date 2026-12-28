"""Durable finite caller for the feedback kernel controls; no Cell owner."""
from dataclasses import asdict
from pathlib import Path
import time
import traceback

from . import fixtures, gain
from ..authority import AuthorityRegistry
from ..builder import MemoryBuilder
from ..compiled_build import load_compiled_build
from ..epoch_control_journal import ControlJournal
from ..io_bound import MAX_BINARY, publish_json, read_bounded, sync_directory, write_new
from ..model_observation import origin_view, tally_builds
from ..records import decoded, digest, encoded, identity, require
from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import HybridContract


class Control:
    def __init__(self, directory, plan, compiled_receipt):
        self.root = Path(directory)
        self.root.mkdir(mode=0o700)
        sync_directory(self.root.parent)
        self.plan, self.specifications = plan, plan["fixtures"]
        self.journal = ControlJournal(self.root/"EVENTS.jsonl")
        self.failed = self.journal_failed = self.finished = False
        self.factory_entries = self.factory_returns = self.factory_raised = 0
        self.pending_factory = None
        self.issued_origins, self.checked_origins = [], []
        self.used_labels, self.started_cases = [], []
        self.active_case = None
        self.case_starts = {}
        self.original_registry_append = None
        compiled = load_compiled_build(compiled_receipt)
        keys = []
        for name in ("U", "H", "N"):
            model = fixtures.function(self.specifications, name)
            endpoint, _ = fixtures.endpoint(name, model.artifact, (gain.Q//2,)*8)
            keys.append(endpoint.authority_key(compiled.identity))
        self.registry = AuthorityRegistry(identity(dict(
            schema="hepta.memory-feedback.fixture-registry.v1",
            directory=str(self.root), build=compiled.identity)), tuple(sorted(set(keys))))
        self.original_registry_append = self.registry._append
        self.registry._append = self._authority_event
        self.builder = MemoryBuilder(self.registry, compiled_receipt, self.root/"builder")
        require(HybridContract("serial").base.coefficients == gain.LOCAL_COEFFICIENTS,
                "retained_actual_local_words")
        self.event("prepared", dict(protocol=fixtures.PROTOCOL_SHA256,
            source_keys=tuple(asdict(key) for key in keys), build=self.builder.build_identity,
            source_authority_scope="declared local fixtures only",
            mathematical_controls=8, maximum_raw_predictions=8,
            new_cell_or_hia_calls=0, risk_reservations=0))

    def event(self, name, data):
        require(not self.journal_failed and not self.finished, "feedback_journal_unavailable")
        try:
            self.journal.event(name, data)
        except BaseException:
            self.journal_failed = self.failed = True
            raise

    def _authority_event(self, event, data):
        try:
            self.original_registry_append(event, data)
            raw = self.registry._events[-1]
            self.event("original_model_authority", dict(original=decoded(raw),
                                                       original_sha256=digest(raw)))
        except BaseException:
            self.registry._failed = True
            self.failed = True
            raise

    def begin(self, case):
        require(not self.failed and not self.finished and self.active_case is None,
                "feedback_control_not_available")
        name = case["id"]
        require(len(self.started_cases) < len(fixtures.CASE_NAMES)
                and name == fixtures.CASE_NAMES[len(self.started_cases)], "fixed_control_order")
        self.active_case = name
        self.started_cases.append(name)
        self.case_starts[name] = dict(wall_ns=time.monotonic_ns(),
            cpu_ns=time.process_time_ns(), factory_entries=self.factory_entries,
            factory_returns=self.factory_returns, factory_raised=self.factory_raised,
            checked_origins=len(self.checked_origins))
        self.event("case_started", dict(case=name, registered_predictions=case["predict_q12_calls"]))

    def check(self, condition, label):
        require(type(condition) is bool and self.active_case is not None,
                "active_boolean_check")
        self.event("check", dict(case=self.active_case, label=label, passed=condition))
        require(condition, label)

    def expect_value_error(self, name, operation, reason):
        self.event("pure_guard_request", dict(case=self.active_case, name=name))
        try:
            operation()
        except ValueError as error:
            self.event("pure_guard_return", dict(case=self.active_case, name=name,
                error_type=type(error).__name__, reason=str(error)))
            require(str(error) == reason, "unexpected_guard_refusal:"+name)
            return dict(name=name, reason=reason)
        raise AssertionError("missing_registered_refusal:"+name)


    def readouts(self, case, name, model):
        require(not self.failed and self.active_case == case["id"]
                and case["id"] in ("F01", "F03", "F05"), "registered_readout_control")
        require(name == case["fixture"] and model == fixtures.function(self.specifications, name),
                "exact_registered_readout_artifact")
        require(len(case["states"]) == len(case["expected_raw_logits"])
                == case["predict_q12_calls"], "literal_readout_count")
        require(gain.bound(model).admitted == (case["id"] != "F03"),
                "admission_or_explicit_high_gain_diagnostic")
        observed = []
        for index, values in enumerate(case["states"]):
            label = case["id"]+"."+str(index).zfill(2)
            require(label not in self.used_labels and self.factory_entries < 8,
                    "no_repeat_or_extra_model_readout")
            state = tuple(values)
            endpoint, outer = fixtures.endpoint(name, model.artifact, state)
            material = dict(outer, case=case["id"], label=label,
                function_identity=model.identity, coupling=str(model.coupling),
                cell_dispatch_authorized=False,
                diagnostic_rejected_feedback=(case["id"] == "F03"))
            publish_json(self.root/(label+".INPUT.json"), material)
            self.event("memory_factory_request", dict(label=label, endpoint=endpoint.identity,
                input_material_sha256=digest(encoded(material)+b"\n"),
                model_source=asdict(endpoint.authority_key(self.builder.build_identity))))
            self.used_labels.append(label)
            self.factory_entries += 1
            started, cpu = time.monotonic_ns(), time.process_time_ns()
            pending = dict(label=label, started_ns=started, started_cpu_ns=cpu)
            self.pending_factory = pending
            try:
                origin = self.builder.initial(endpoint, scheduler="serial", label=label)
            except BaseException as error:
                self.factory_raised += 1
                pending.update(outcome="raised", wall_ns=time.monotonic_ns()-started,
                    parent_cpu_ns=time.process_time_ns()-cpu,
                    error_type=type(error).__name__, error=str(error)[:2048])
                self.failed = True
                raise
            self.factory_returns += 1
            self.issued_origins.append(origin)
            pending.update(outcome="returned", wall_ns=time.monotonic_ns()-started,
                           parent_cpu_ns=time.process_time_ns()-cpu)
            self.event("memory_factory_returned", dict(label=label,
                observation=origin_view(origin), factory_cost=pending))
            require(self.builder.owns_origin(origin) and origin.endpoint is endpoint,
                    "actual_owned_origin")
            expected = tuple(case["expected_raw_logits"][index])
            require(origin.raw_logits_q24 == expected and len(expected) == 4,
                    "literal_real_rust_logits")
            require(origin.drive_q24 == tuple(max(-gain.Q, min(gain.Q, word)) for word in expected),
                    "actual_clipped_projection")
            body_path = self.root/(label+".RUST_ORIGIN.raw")
            write_new(body_path, origin.rust_body_json)
            self.checked_origins.append(origin)
            self.event("readout_checked", dict(label=label, origin=origin.identity,
                raw_body_path=str(body_path), raw_body_sha256=digest(origin.rust_body_json),
                actual_raw_logits=origin.raw_logits_q24, actual_drive=origin.drive_q24,
                original_projection_rewritten=False, new_cell_calls=0))
            self.pending_factory = None
            observed.append(origin)
        return tuple(observed)

    def end(self, case, result, failure):
        name = case["id"]
        start = self.case_starts[name]
        observation = dict(case=name, passed=failure is None, result=result, failure=failure,
            work_wall_ns=time.monotonic_ns()-start["wall_ns"],
            work_parent_cpu_ns=time.process_time_ns()-start["cpu_ns"],
            factory_entries=self.factory_entries-start["factory_entries"],
            factory_returns=self.factory_returns-start["factory_returns"],
            factory_raised=self.factory_raised-start["factory_raised"],
            checked_origins=len(self.checked_origins)-start["checked_origins"],
            cost_scope="case start through verdict; full qualification includes record publication",
            pending_factory=self.pending_factory, live_feedback_owner_present=False)
        if failure is not None:
            self.failed = True
        publish_json(self.root/(name+".json"), observation)
        if not self.journal_failed:
            self.event("case_finished", dict(case=name, passed=observation["passed"],
                case_record_sha256=digest(encoded(observation)+b"\n")))
        self.active_case = None
        return observation


    def finish(self):
        require(not self.finished, "feedback_control_already_finished")
        failures, accounting, registry_state, retained, stream = [], None, None, None, None

        def failed(phase, error):
            failures.append(dict(phase=phase, type=type(error).__name__, error=str(error),
                traceback="".join(traceback.format_exception(type(error), error, error.__traceback__))))
            self.failed = True

        try:
            directory = self.root/"original-readback"
            directory.mkdir(mode=0o700)
            sync_directory(self.root)
            accounting = tally_builds(self.builder, directory)
        except BaseException as error:
            failed("actual_build_accounting", error)
        try:
            events = self.registry.events()
            registry_state = self.registry.status()
            raw = b"".join(event+b"\n" for event in events)
            write_new(self.root/"REGISTRY_ORIGINAL.jsonl", raw, MAX_BINARY)
            retained = dict(path=str(self.root/"REGISTRY_ORIGINAL.jsonl"),
                            records=len(events), bytes=len(raw), sha256=digest(raw))
        except BaseException as error:
            failed("authority_originals", error)
        try:
            if not self.journal_failed:
                self.event("caller_finished", dict(factory_entries=self.factory_entries,
                    factory_returns=self.factory_returns, factory_raised=self.factory_raised,
                    issued_origins=len(self.issued_origins), checked_origins=len(self.checked_origins),
                    registry_state=registry_state, qualification_failed=self.failed))
            stream = self.journal.seal()
        except BaseException as error:
            failed("control_stream_seal", error)
        self.finished = True
        if retained is not None and stream is not None:
            try:
                original = read_bounded(self.root/"REGISTRY_ORIGINAL.jsonl", MAX_BINARY)
                events = read_bounded(self.root/"EVENTS.jsonl", MAX_BINARY)
                seen = []
                for line in events.splitlines(keepends=True):
                    record = decoded(line, 65536)
                    if record["event"] == "original_model_authority":
                        body = encoded(record["data"]["original"])
                        require(digest(body) == record["data"]["original_sha256"],
                                "authority_original_digest")
                        seen.append(body+b"\n")
                require(b"".join(seen) == original, "all_authority_events_retained")
            except BaseException as error:
                failed("authority_stream_pairing", error)
        summary = dict(factory_entries=self.factory_entries, factory_returns=self.factory_returns,
            factory_raised=self.factory_raised, locally_returned_origins=len(self.issued_origins),
            numerically_checked_origins=len(self.checked_origins), used_labels=self.used_labels,
            pending_factory=self.pending_factory,
            pending_factory_scope="factory call through later qualifier checks; outcome may already be returned",
            actual_build_accounting=accounting, registry_state=registry_state,
            authority_original=retained, control_stream=stream, retention_failures=failures,
            journal_failed=self.journal_failed, failed=self.failed,
            new_cell_calls=0, new_hia_calls=0, live_feedback_owner_present=False,
            circuit_state_or_artifact_publications=0, risk_reservations=0)
        publish_json(self.root/"CALLER_FINISH.json", summary)
        return summary
