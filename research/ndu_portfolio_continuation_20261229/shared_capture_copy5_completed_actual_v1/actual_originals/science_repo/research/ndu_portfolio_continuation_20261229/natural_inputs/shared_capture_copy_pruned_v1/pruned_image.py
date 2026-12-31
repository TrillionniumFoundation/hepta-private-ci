"""Original image branches under the new persisted pruned-plan admission."""
from dataclasses import asdict, replace
import time
import torch
from real_adapters import NeuralAdapter
from state_codec import clone_tree, tree_digest
from durable_state_v1.budget_types import action_set_digest
from shared_capture_conditional_selector_v1.known_image_copy import KnownImageCopyAdapter
from shared_capture_conditional_selector_v1.return_contract import digest
from shared_capture_copy_catalog_v1.copy_catalog import AXES, action_cost
from .pruned_admission import authorize, committed_value

class ImageChoiceAdapter:
    kind = "image"
    allowed_actions = ("initialize", "readout", "stop")

    def __init__(self, model, binding, raw_input_digest, raw_provider):
        self.binding = asdict(binding)
        if binding.legal_actions_digest != action_set_digest(self.allowed_actions):
            raise ValueError("registered union actions are explicit")
        copy_binding = replace(binding,
            legal_actions_digest=action_set_digest(KnownImageCopyAdapter.allowed_actions),
            support_digest=digest(dict(parent_support=binding.support_digest,
                internal_delegate="known-frame3-copy", registered_as_separate_member=False)))
        self.learned = NeuralAdapter("image", model, binding, raw_input_digest)
        self.copy = KnownImageCopyAdapter(copy_binding, raw_input_digest)
        self.raw_input_digest, self.raw_provider = raw_input_digest, raw_provider
        self.identity = digest(dict(schema="hepta.copy-choice-adapter.v1", binding=self.binding,
            learned_delegate=self.learned.identity, copy_delegate=self.copy.identity,
            raw_input_digest=raw_input_digest, deferred_input=True))
        self.joint, self.raw_attempts, self.raw_returns = None, 0, 0
        self.host_history = []

    @property
    def physical_calls(self):
        return self.learned.physical_calls + self.copy.physical_calls

    def attach(self, joint):
        if self.joint is not None or joint.members["image"].adapter is not self:
            raise ValueError("one registered image branch attachment")
        self.joint = joint

    def initial_payload(self):
        return dict(schema="hepta.copy-choice-state.v1", kind="image",
            adapter_digest=self.identity, phase="NEW", action_index=0, branch=None,
            plan_digest=None, inner=None, history=[])

    def validate(self, payload):
        if (type(payload) is not dict or set(payload) != set(self.initial_payload())
                or payload["schema"] != "hepta.copy-choice-state.v1"
                or payload["kind"] != self.kind or payload["adapter_digest"] != self.identity
                or type(payload["action_index"]) is not int or type(payload["history"]) is not list):
            raise ValueError("exact bound image choice payload")
        mode = payload["branch"]
        if mode is None:
            if (payload["phase"], payload["action_index"], payload["inner"],
                    payload["plan_digest"], payload["history"]) != ("NEW", 0, None, None, []):
                raise ValueError("one neutral state before branch execution")
        else:
            pin = payload["plan_digest"]
            if type(pin) is not str or len(pin) != 64 or any(c not in "0123456789abcdef" for c in pin):
                raise ValueError("persistent selected-plan identity")
            if mode == "absent":
                if (payload["phase"], payload["action_index"], payload["inner"], payload["history"]) != (
                        "TERMINAL", 1, None, []):
                    raise ValueError("absent branch only stops at cleanup")
            elif mode in ("learned", "copy"):
                delegate = self.learned if mode == "learned" else self.copy
                delegate.validate(payload["inner"])
                if (payload["phase"] != payload["inner"]["phase"]
                        or payload["action_index"] != payload["inner"]["action_index"]
                        or tree_digest(payload["history"]) != tree_digest(payload["inner"]["history"])):
                    raise ValueError("outer state equals the executed original delegate")
                if mode == "copy" and payload["history"]:
                    if tree_digest(payload["history"][0]) != self.raw_input_digest:
                        raise ValueError("restored copy still equals its bound known-past view")
            else:
                raise ValueError("fixed branch set")
        clone_tree(payload)
        return tree_digest(payload)

    def validate_raw_input(self, raw):
        if raw is not None:
            raise ValueError("deferred initializer accepts no caller-supplied tensor or future")
        if self.raw_provider is None:
            raise ValueError("fresh completed restore has no raw initializer capability")

    def quote(self, action, payload):
        self.validate(payload)
        if action not in self.allowed_actions or payload["phase"] == "TERMINAL":
            raise ValueError("available image branch action")
        value = committed_value(self.joint)
        mode = value["selected_plan"]["image_mode"]
        if payload["branch"] is not None and (payload["branch"] != mode or
                payload["plan_digest"] != digest(value["selected_plan"])):
            raise ValueError("the image branch cannot change within a request")
        if mode == "absent":
            if action != "stop" or payload["phase"] != "NEW":
                raise ValueError("absent image is only cleaned up")
            cost = dict.fromkeys(AXES, 0)
        else:
            delegate = self.learned if mode == "learned" else self.copy
            inner = delegate.initial_payload() if payload["inner"] is None else payload["inner"]
            cost = delegate.quote(action, inner)
            wanted = dict.fromkeys(AXES, 0) if action == "stop" else dict(zip(AXES,
                action_cost(mode, "image", action)))
            if cost != wanted: raise ValueError("original actual quote changed")
        authorize(self.joint, self, action, cost, require_pending=False)
        return cost

    def execute_admitted(self, action, payload, raw_input=None):
        cost = self.quote(action, payload)
        value = authorize(self.joint, self, action, cost, require_pending=True)
        if raw_input is not None: raise ValueError("only deferred bound past input")
        mode = value["selected_plan"]["image_mode"]
        start = time.perf_counter()
        record = dict(action=action, branch=mode, completed=False, raw_read=False)
        self.host_history.append(record)
        try:
            if mode == "absent":
                out = self.initial_payload()
                out.update(phase="TERMINAL", action_index=1, branch="absent",
                    plan_digest=digest(value["selected_plan"]))
                emission = None
            else:
                delegate = self.learned if mode == "learned" else self.copy
                inner = delegate.initial_payload() if payload["inner"] is None else payload["inner"]
                raw = None
                if action == "initialize":
                    self.validate_raw_input(None)
                    self.raw_attempts += 1
                    if self.raw_attempts != 1: raise ValueError("single paid raw-input attempt")
                    raw = self.raw_provider()
                    delegate.validate_raw_input(raw)
                    self.raw_returns += 1
                    record["raw_read"] = True
                result = delegate.execute_admitted(action, inner, raw)
                if result["observed_cost"] != cost: raise ValueError("delegate actual cost")
                out = dict(schema="hepta.copy-choice-state.v1", kind="image",
                    adapter_digest=self.identity, branch=mode, plan_digest=digest(value["selected_plan"]),
                    phase=result["payload"]["phase"], action_index=result["payload"]["action_index"],
                    inner=result["payload"], history=result["payload"]["history"])
                emission = result["emission"]
            self.validate(out)
            record.update(completed=True, logical_output_bytes=cost["output_bytes"],
                explicit_copy_delegate_history=list(self.copy.host_history) if mode == "copy" else [])
            return dict(payload=out, emission=emission, observed_cost=cost,
                elapsed_seconds=time.perf_counter()-start, state_digest=tree_digest(out))
        except BaseException as error:
            record.update(error_type=type(error).__name__, error=str(error)[:1024],
                          physical_total_unknown=True, automatic_retry=False)
            raise
        finally:
            record["wall_seconds"] = time.perf_counter()-start
