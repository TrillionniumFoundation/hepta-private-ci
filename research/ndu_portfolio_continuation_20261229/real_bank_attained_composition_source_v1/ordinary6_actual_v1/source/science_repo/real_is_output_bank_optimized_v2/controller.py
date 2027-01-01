"""Four original atomic batches on one original owner; no replay or refund."""
from dataclasses import asdict

from joint_state_v1.joint_owner import JointOwner
from joint_real_forward_v1.joint_bridge import JointForward
from real_adapters import NeuralAdapter

from .common import Meter, canonical, digest
from .contract import (need, BankRequest, VERSION, MEMBERS, KINDS, BATCHES, AXES,
    QUOTES, OPERATIONS, RETAINED, MODEL_SNAPSHOT_CAP, EMISSION_CAP, limits)
from .registry import Registry
from .sources import sources, middle_sources
from .owner_query import transact
from .owner_readback import readout_view, closed_view
from .evidence import make_bank, safe_records


class ObservedAdapter:
    """Delegate the real kernel once; retain its return before any later failure."""
    def __init__(self, name, adapter, m):
        need(type(adapter) is NeuralAdapter and name in MEMBERS, "ORIGINAL_REAL_ADAPTER")
        self.name, self.original, self.m = name, adapter, m

    @property
    def kind(self):
        return self.original.kind

    @property
    def binding(self):
        return self.original.binding

    @property
    def physical_calls(self):
        return self.original.physical_calls

    @property
    def allowed_actions(self):
        return self.original.allowed_actions

    def initial_payload(self):
        return self.original.initial_payload()

    def validate(self, value):
        return self.original.validate(value)

    def validate_raw_input(self, value):
        return self.original.validate_raw_input(value)

    def quote(self, action, value):
        return self.original.quote(action, value)

    def execute_admitted(self, action, payload, raw=None):
        m = self.m
        need(action in ("initialize", "readout"), "FIXED_BANK_MODEL_ACTION")
        record = dict(member=self.name, action=action, invoked=False, returned=False,
                      physical_calls_before=self.physical_calls,
                      physical_calls_after=None, result=None)
        m.trace["actual_results"].append(record)
        def execute():
            m.trace["model_attempts"] += 1
            record["invoked"] = True
            primary = None
            try:
                result = self.original.execute_admitted(action, payload, raw)
                record["result"], record["returned"] = result, True
                m.trace["model_returns"] += 1
                need(result["observed_cost"] == dict(zip(AXES, QUOTES[self.kind, action])),
                     "ACTUAL_MODEL_QUOTE")
                return result
            except BaseException as error:
                primary = error
                m.fail(error)
                raise
            finally:
                try:
                    record["physical_calls_after"] = self.physical_calls
                except BaseException as error:
                    m.fail(error)
                    if primary is None:
                        raise
        return m.step("actual_model", QUOTES[self.kind, action][0] + 65536, execute)


def _initial(registry):
    return dict(schema="hepta.joint-controller-state.v1", phase="NEW",
        bank_schema=VERSION, bank_stage="NEW", objective_digest=registry.objective,
        model_generation=registry.generation,
        source_generation=registry.request.expected_source_generation,
        steps=[], member_states={}, bank_json=None, edit_json=None, bank_sha256=None)


def _advance(stage, registry, bank_raw=None):
    def update(old, successors, records):
        need(old["bank_schema"] == VERSION and old["objective_digest"] == registry.objective
             and len(old["steps"]) == {"SETUP": 0, "INITIALIZE": 1, "READOUT": 2,
                                      "CLOSE_PAYLOAD": 3}[stage], "EXACT_BANK_LIFECYCLE")
        need(set(successors) == set(MEMBERS), "ALL_FOUR_SUCCESSOR_STATES")
        for row in records:
            need(row["state_bytes"] <= MODEL_SNAPSHOT_CAP
                 and row["emission_bytes"] <= EMISSION_CAP, "NEW_BANK_SERIALIZATION_CAP")
        next_value = dict(old, phase="TERMINAL" if stage == "CLOSE_PAYLOAD" else "READY",
                          bank_stage=stage, member_states=dict(successors))
        next_value["steps"] = old["steps"] + [
            dict(stage=stage, records=safe_records(records))]
        if stage == "CLOSE_PAYLOAD":
            need(bank_raw is not None, "ACTUAL_PRECLOSE_BANK")
            next_value.update(bank_json=bank_raw.decode("ascii"),
                              edit_json=registry.edit_raw.decode("ascii"),
                              bank_sha256=digest(bank_raw))
        return next_value
    return update


def acquire_bank(owner, request, *, work, trace):
    m = Meter(work, trace, (owner, request))
    bridge = None
    try:
        def admit():
            need(type(owner) is JointOwner and type(request) is BankRequest,
                 "EXACT_OWNER_AND_REQUEST")
            request.validate()
            trace["owner_byte_limits"] = dict(preclose=request.pre_owner_bytes_cap,
                                              postclose=request.post_owner_bytes_cap)
        m.step("request", 4096, admit)
        sources(request.expected_source_generation, m)
        transact(owner, request.run_id, m, None, fresh=True)
        trace["phase"] = "PREPARE_MODELS"
        registry = Registry(request, m)
        trace["registry"] = registry
        source = middle_sources(request.expected_source_generation, m)
        trace["objective_digest"] = registry.objective
        trace["owner_state"] = "CREATE_ATTEMPT"
        m.step("create_run", 65536, lambda: owner.create_run(request.run_id, limits(),
            registry.objective, maximum_operations=OPERATIONS,
            maximum_retained_bytes=RETAINED))
        trace["owner_state"] = "RUN_CREATED"
        def register():
            originals = registry.adapters()
            adapters = {name: (ObservedAdapter(name, originals[name][0], m), originals[name][1])
                        for name in MEMBERS}
            return JointForward.register(owner, request.run_id, registry.bindings["controller"],
                                         _initial(registry), adapters)
        bridge = m.step("register", 262144, register)
        trace["bridge"], trace["owner_state"] = bridge, "REGISTERED"
        trace["initial_frontiers"] = dict(controller=asdict(bridge.frontier),
            **{n: asdict(bridge.members[n].frontier) for n in MEMBERS})
        trace["phase"] = "SETUP"
        m.step("setup", 262144, lambda: bridge.execute(BATCHES[0], "setup", (),
                                                      _advance("SETUP", registry)))
        registry.check_no_forward("setup")
        trace["phase"] = "INITIALIZE"
        initial = tuple((name, "initialize", registry.private.values[kind])
                        for name, kind in zip(MEMBERS, KINDS))
        m.step("initialize", 1048576, lambda: bridge.execute(BATCHES[1], "dispatch", initial,
                                                           _advance("INITIALIZE", registry)))
        registry.check()
        trace["phase"] = "READOUT"
        actions = tuple((name, "readout", None) for name in MEMBERS)
        m.step("readout", 1048576, lambda: bridge.execute(BATCHES[2], "dispatch", actions,
                                                        _advance("READOUT", registry)))
        trace["owner_state"] = "READOUT_COMMITTED"
        registry.check()
        observed = readout_view(owner, registry, m)
        bank_raw = make_bank(registry, observed, bridge, source, m)
        trace["bank_raw_before_close"] = bank_raw
        trace["phase"], trace["owner_state"] = "CLOSE", "CLOSE_ATTEMPT"
        m.step("close", 1048576, lambda: bridge.execute(BATCHES[3], "close", (),
            _advance("CLOSE_PAYLOAD", registry, bank_raw)))
        trace["owner_state"] = "CLOSE_RETURNED"
        registry.check_no_forward("close")
        sources(request.expected_source_generation, m, require_models=True)
        value = closed_view(owner, request.run_id, registry.objective,
                            request.expected_source_generation, m)
        need(value.bank_raw == bank_raw and value.edit_raw == registry.edit_raw,
             "ACTUAL_CLOSE_RETAINED_ORIGINAL_BYTES")
        trace["owner_state"], trace["phase"] = "OBSERVED_CLOSED", "FINAL_CHECK"
        return m.finish(value)
    except BaseException as error:
        m.fail(error)
        if bridge is not None:
            try:
                trace["bridge"] = bridge
                trace["bridge_failed"], trace["bridge_pending"] = bridge.failed, bridge.pending
            except BaseException as secondary:
                m.fail(secondary)
        raise
