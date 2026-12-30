"""A real JointForward member for paid conditional planning; not a coordinator shortcut."""
from dataclasses import asdict
import hashlib
import json
import time

from state_codec import clone_tree, tree_digest

from .copy_selector import CopyConditionalSelector, execution_generation
from .copy_catalog import AXES, PaidQuery, PRICE_SPEC, catalog
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, features_from_past, sha


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate saved value key")
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("finite saved JSON")))


class CopyPaidDecisionAdapter:
    kind = "decision"
    allowed_actions = ("plan", "stop")

    def __init__(self, binding, capture_id, past_sha256, model_family_generation,
                 selector_source_generation, selector_factory, past_provider):
        self.binding = asdict(binding)
        for value in (*self.binding.values(), past_sha256, model_family_generation, selector_source_generation):
            sha(value, "paid decision scientific binding")
        self.capture_id, self.past_sha256 = capture_id, past_sha256
        self.model_family_generation = model_family_generation
        self.selector_factory, self.past_provider = selector_factory, past_provider
        self.execution_generation = execution_generation(model_family_generation, selector_source_generation)
        if self.binding["model_generation"] != self.execution_generation:
            raise ValueError("new owner execution identity with unchanged decoder-family evidence")
        self.identity = digest({"kind": self.kind, "binding": self.binding,
            "capture_id": capture_id, "past_sha256": past_sha256, "model_family": model_family_generation,
            "selector_source_generation": selector_source_generation})
        self.joint = None
        self.physical_calls = 0  # No original neural kernel is executed by this adapter.
        self.attempts = 0
        self.poisoned = False
        self.history = []

    def attach(self, joint):
        if self.joint is not None or joint.members["decision"].adapter is not self:
            raise ValueError("one actual joint worker attachment")
        self.joint = joint

    def initial_payload(self):
        return {"schema": "hepta.paid-copy-decision-state.v1", "phase": "NEW",
                "adapter_digest": self.identity, "action_index": 0, "value_json": None,
                "value_digest": None}

    def validate(self, payload):
        if type(payload) is not dict or set(payload) != set(self.initial_payload()):
            raise ValueError("exact paid decision payload")
        if payload["schema"] != "hepta.paid-copy-decision-state.v1" or payload["adapter_digest"] != self.identity:
            raise ValueError("decision generation changed")
        phase, count, text = payload["phase"], payload["action_index"], payload["value_json"]
        if type(count) is not int:
            raise ValueError("decision operation counter")
        if text is None:
            if payload["value_digest"] is not None or (phase, count) not in (("NEW", 0), ("TERMINAL", 1)):
                raise ValueError("unplanned or stopped decision state")
        else:
            if type(text) is not str or len(text.encode()) > 65536 or (phase, count) not in (
                    ("READY", 1), ("TERMINAL", 2)):
                raise ValueError("one bounded persisted plan only")
            value = strict_json(text)
            if (digest(value) != payload["value_digest"] or value.get("authority") != "DENY_ALL"
                    or value.get("schema") != "hepta.copy-catalog-value.v1"
                    or value.get("execution_generation") != self.execution_generation):
                raise ValueError("persisted value identity/authority")
            query_row = dict(value["query"])
            query_row["remaining"] = tuple(query_row["remaining"])
            query = PaidQuery(**query_row)
            if (query.identity() != value["query_sha256"] or query.capture_id != self.capture_id
                    or query.past_rgb_sha256 != self.past_sha256
                    or query.model_family_generation != self.model_family_generation
                    or query.objective_digest != self.binding["objective_digest"]
                    or value["objective_digest"] != query.objective_digest):
                raise ValueError("saved request/value bindings")
            plans = catalog(query)
            plan = next((p for p in plans if p["key"] == value["selected_key"]), None)
            if (plan is None or canonical(plan) != canonical(value["selected_plan"])
                    or value["feasible_catalog_keys"] != [p["key"] for p in plans]):
                raise ValueError("saved plan differs from actual executable catalog")
            work = sum(row["work"] for row in value["native_evidence"])
            if (len(value["native_evidence"]) != (len(plans)+4)//5 or not 1 <= len(value["native_evidence"]) <= 3
                    or any(type(r["work"]) is not int or not 0 < r["work"] <= 10_000_000
                           for r in value["native_evidence"])
                    or work != value["native_completed_work"]):
                raise ValueError("persisted native work accounting")
            for row in value["native_evidence"]:
                sha(row["input_sha256"], "native input")
                sha(row["output_sha256"], "native output")
            expected_fee = PRICE_SPEC["selector_fixed_ticks"] + work + 3 * PRICE_SPEC["owner_operation_ticks"]
            if value["setup_fee_ticks"] != expected_fee:
                raise ValueError("persisted common setup fee")
        clone_tree(payload)
        return tree_digest(payload)

    def quote(self, action, payload):
        self.validate(payload)
        if (action not in self.allowed_actions or payload["phase"] == "TERMINAL"
                or (action == "plan" and payload["phase"] != "NEW") or self.poisoned):
            raise ValueError("planning is single-use; no free retry")
        if action == "stop" and (self.joint is None or self.joint.control["phase"] != "READY"
                or self.joint.control.get("conditional_slot") != 8 or payload["phase"] != "READY"):
            raise ValueError("decision cleanup only after the eight charged slots")
        quoted = dict(zip(AXES, (0, 0, 0, 0)))
        if action == "stop":
            from .copy_admission import authorize
            authorize(self.joint, self, action, quoted, require_pending=False)
        return quoted

    def validate_raw_input(self, raw):
        raise ValueError("planner has no caller-fed raw initialize action")

    def _paid_query(self):
        joint = self.joint
        if (joint is None or joint.pending is None or joint.control["phase"] != "READY"
                or "conditional_slot" in joint.control
                or set(joint.members) != {"image", "video", "decision"}):
            raise ValueError("real four-member owner admission required")
        batch_id, tickets = joint.pending
        if (len(tickets) != 2 or tickets[0].frontier.process_id != "controller"
                or tickets[0].action != "dispatch" or tickets[1].frontier.process_id != "decision"
                or tickets[1].action != "plan"
                or any(any(asdict(t.cost).values()) for t in tickets)):
            raise ValueError("coordinator plus decision tickets")
        run_id = joint.frontier.run_id
        actual = joint.owner.inspect_batch(run_id, batch_id)
        if actual["outcome"] != "pending" or actual["tickets"] != [asdict(t) for t in tickets]:
            raise ValueError("actual pending owner batch differs")
        view = joint.owner.inspect(run_id)
        processes = {r["process_id"]: r for r in view["processes"]}
        if set(processes) != {"controller", "decision", "image", "video"}:
            raise ValueError("complete registered member set")
        expected = {"controller": (tickets[0].frontier, joint.binding, "pending"),
                    "decision": (tickets[1].frontier, joint.members["decision"].binding, "pending")}
        for kind in ("image", "video"):
            member = joint.members[kind]
            member.adapter.validate(member.payload)
            if tree_digest(member.payload) != member.frontier.state_digest:
                raise ValueError("actual model payload differs from current owner frontier")
            if member.payload["phase"] != "NEW" or member.payload["action_index"] != 0 or member.payload["history"]:
                raise ValueError("first version selects once before any generation")
            expected[kind] = (member.frontier, member.binding, "active")
        for kind, (frontier, binding, status) in expected.items():
            row = processes[kind]
            if (row["epoch"], row["revision"], row["state_digest"], row["status"], row["binding"]) != (
                    frontier.epoch, frontier.revision, frontier.state_digest, status, asdict(binding)):
                raise ValueError("complete scientific and versioned owner anchor")
        raw = self.past_provider()
        if type(raw) is not bytes or hashlib.sha256(raw).hexdigest() != self.past_sha256:
            raise ValueError("only bound past bytes after actual admission")
        features = features_from_past(raw)
        run = view["run"]
        if run["objective"] != self.binding["objective_digest"]:
            raise ValueError("active frozen objective owner")
        return PaidQuery(run_id, self.capture_id, self.past_sha256, features,
            self.model_family_generation, self.binding["objective_digest"],
            digest({k: asdict(b) for k, (_, b, _) in expected.items()}),
            digest(actual), digest({k: asdict(f) for k, (f, _, _) in expected.items()}),
            tuple(run["remaining"][axis] for axis in AXES), run["used_operations"],
            run["maximum_operations"], False)

    def execute_admitted(self, action, payload, raw_input=None):
        quote = self.quote(action, payload)
        if action == "stop":
            from .copy_admission import authorize
            authorize(self.joint, self, action, quote, require_pending=True)
        if raw_input is not None:
            raise ValueError("planner cannot receive external future information")
        start = time.perf_counter()
        output = clone_tree(payload)
        record = {"action": action, "completed": False, "native_work_total": None}
        self.history.append(record)
        selector = None
        try:
            if action == "plan":
                self.attempts += 1
                record["planning_attempt"] = self.attempts
                query = self._paid_query()
                record["actual_admitted_batch_digest"] = query.admitted_batch_digest
                selector = self.selector_factory()
                if type(selector) is not CopyConditionalSelector:
                    raise ValueError("single nominal selector implementation")
                value = selector.select(query)
                output.update(phase="READY", value_json=canonical(value).decode(),
                              value_digest=digest(value))
                record["native_work_total"] = value["native_completed_work"]
            else:
                output["phase"] = "TERMINAL"
            output["action_index"] += 1
            self.validate(output)
            record["completed"] = True
            return {"payload": output, "emission": None, "observed_cost": quote,
                    "elapsed_seconds": time.perf_counter()-start, "state_digest": tree_digest(output)}
        except BaseException as error:
            self.poisoned = True
            record.update(error_type=type(error).__name__, error=str(error)[:1024],
                          automatic_retry=False, failed_total_work_or_value_unknown=True)
            raise
        finally:
            record["wall_seconds"] = time.perf_counter()-start
            if self.selector_factory is not None:
                record["factory_history"] = getattr(self.selector_factory, "history", [])
            if selector is not None:
                record["native_records"] = selector.runner.records
                record["selector_trace"] = selector.trace
