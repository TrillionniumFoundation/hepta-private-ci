"""One admitted plan persists the actual five-plan value and the complete storage proof."""
from dataclasses import asdict
from fractions import Fraction
import hashlib
import math
import struct
import time

from state_codec import clone_tree, tree_digest
from shared_capture_copy_catalog_v1.copy_catalog import AXES, PaidQuery, PRICE_SPEC, catalog
from shared_capture_conditional_selector_v1.conditional_law import SCALE
from shared_capture_conditional_selector_v1.conditional_values import bits, fraction, outward
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, features_from_past, sha
from shared_capture_copy_retained_v1.storage_bindings import BindingScope
from shared_capture_copy_retained_v1.scope_readback import ProofScope
from shared_capture_copy_retained_v1.retained_contract import canonical as storage_canonical
from .pruned_contract import VALUE_SCHEMA, strict_object, source_generation, witness_law
from .pruned_cover import validate_saved_cover
from .pruned_graph import encode_group
from .pruned_selector import PrunedConditionalSelector, execution_generation

VALUE_FIELDS = frozenset({
    "schema", "authority", "selected_key", "selected_plan",
    "selected_generation_interval_f64_bits", "native_completed_work",
    "native_successful_calls", "setup_fee_ticks", "pre_common_outer_h_argument_interval_f64_bits",
    "full_setup_ndu_value", "outer_h_is_strictly_increasing", "true_conditional_model_error_bound",
    "statistical_or_natural_global_optimality_claim", "native_evidence", "query", "query_sha256",
    "law", "objective_digest", "execution_generation", "full_feasible_catalog_keys",
    "evaluated_catalog_keys", "evaluated_generation_intervals_f64_bits",
    "estimated_full_catalog_regret_upper_f64_bits", "dominance_cover_record",
    "dominance_cover_sha256", "storage_scope_sha256", "storage_proof_sha256",
    "catalog_pruned_for_dominance", "maximum_native_groups", "coverage_meaning",
    "copy_mse_is_known_zero_on_observed_target", "selection_stage_wall_seconds",
    "stage_wall_includes_native_subprocess_wait", "proof_and_validation_host_work_priced_by_original_tariff",
    "no_intermediate_external_observation", "planned_future_native_calls",
    "original_model_calls_by_selector", "current_request_raw_future_pixels_read_by_selector",
    "original_train_label_bank_is_read", "query_capture_excluded_from_value_estimation",
})


def strict_json(text):
    return strict_object(text, 65536)


def _word(word):
    if type(word) is not str or len(word) != 16 or any(c not in "0123456789abcdef" for c in word):
        raise ValueError("one exact persisted F64 endpoint word")
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    if not math.isfinite(value):
        raise ValueError("finite persisted F64 endpoint")
    return value


def _validate_intervals(value, plans, work):
    rows = value["evaluated_generation_intervals_f64_bits"]
    if type(rows) is not dict or set(rows) != {p["key"] for p in plans}:
        raise ValueError("exactly five actually evaluated interval keys")
    intervals = {}
    for key, row in rows.items():
        if type(row) is not list or len(row) != 2:
            raise ValueError("one persisted lower/upper pair")
        lo, hi = map(_word, row)
        if not -4 <= lo <= hi <= 0:
            raise ValueError("ordered original native interval domain")
        intervals[key] = (lo, hi)
    selected = max(plans, key=lambda p: intervals[p["key"]][0])
    lo, hi = intervals[selected["key"]]
    gap = max(Fraction(0), max(fraction(x[1]) for x in intervals.values()) - fraction(lo))
    gap += Fraction(1, SCALE)
    fee_ticks = PRICE_SPEC["selector_fixed_ticks"] + work * PRICE_SPEC["native_tick_price"]
    fee_ticks += (PRICE_SPEC["selector_reservations"] + PRICE_SPEC["setup_coordinator_operations"]) * PRICE_SPEC["owner_operation_ticks"]
    generation = (fraction(lo), fraction(hi) + Fraction(1, SCALE))
    argument = tuple(x - Fraction(fee_ticks, SCALE) for x in generation)
    if (value["selected_key"] != selected["key"]
            or value["selected_generation_interval_f64_bits"] !=
                [bits(outward(generation[0], False)), bits(outward(generation[1], True))]
            or gap > fraction(1e-8)
            or value["estimated_full_catalog_regret_upper_f64_bits"] != bits(outward(gap, True))
            or value["setup_fee_ticks"] != fee_ticks
            or value["pre_common_outer_h_argument_interval_f64_bits"] !=
                [bits(outward(argument[0], False)), bits(outward(argument[1], True))]):
        raise ValueError("original lower-bound choice, quantization and common setup tariff")


class PrunedPaidDecisionAdapter:
    kind = "decision"
    allowed_actions = ("plan", "stop")

    def __init__(self, binding, capture_id, past_sha256, model_family_generation,
                 selector_source_generation, selector_factory, past_provider, storage_binding):
        from .pruned_factory import FrozenPrunedSelectorFactory
        self.binding = asdict(binding)
        for value in (*self.binding.values(), past_sha256, model_family_generation, selector_source_generation):
            sha(value, "new paid decision scientific binding")
        if (type(storage_binding) is not BindingScope or storage_binding.bound()["decision"] != binding
                or selector_source_generation != source_generation()
                or selector_factory is not None and type(selector_factory) is not FrozenPrunedSelectorFactory):
            raise ValueError("actual complete new source and original nominal storage binding")
        self.capture_id, self.past_sha256 = capture_id, past_sha256
        self.model_family_generation = model_family_generation
        self.source_generation, self.storage_binding = selector_source_generation, storage_binding
        self.selector_factory, self.past_provider = selector_factory, past_provider
        self.execution_generation = execution_generation(model_family_generation, selector_source_generation)
        if self.binding["model_generation"] != self.execution_generation:
            raise ValueError("new execution identity retains the original decoder family")
        self.identity = digest({"schema": "hepta.pruned-paid-decision-adapter.v1",
            "kind": self.kind, "binding": self.binding, "capture_id": capture_id,
            "past_sha256": past_sha256, "model_family": model_family_generation,
            "source_generation": selector_source_generation, "storage_binding": storage_binding.identity()})
        self.joint, self._completion = None, None
        self.physical_calls, self.attempts = 0, 0
        self.poisoned, self.history = False, []

    def attach(self, joint):
        if self.joint is not None or joint.members["decision"].adapter is not self:
            raise ValueError("one actual typed joint worker attachment")
        self.joint = joint

    def initial_payload(self):
        return {"schema": "hepta.paid-pruned-copy-decision-state.v1", "phase": "NEW",
                "adapter_digest": self.identity, "action_index": 0, "value_json": None,
                "value_digest": None, "storage_proof_json": None}

    def validate(self, payload):
        if (type(payload) is not dict or set(payload) != set(self.initial_payload())
                or payload["schema"] != "hepta.paid-pruned-copy-decision-state.v1"
                or payload["adapter_digest"] != self.identity or type(payload["action_index"]) is not int):
            raise ValueError("exact new bounded paid-decision schema and identity")
        phase, count, text, proof_text = (payload[k] for k in
            ("phase", "action_index", "value_json", "storage_proof_json"))
        if text is None:
            if (payload["value_digest"] is not None or proof_text is not None
                    or (phase, count) not in (("NEW", 0), ("TERMINAL", 1))):
                raise ValueError("unplanned state has neither value nor historical proof")
        else:
            if (type(text) is not str or len(text.encode("utf-8")) > 65536
                    or type(proof_text) is not str or len(proof_text.encode("utf-8")) > 16384
                    or (phase, count) not in (("READY", 1), ("TERMINAL", 2))):
                raise ValueError("one bounded persisted value and separate proof")
            value, proof = strict_json(text), strict_object(proof_text, 16384)
            if (type(value) is not dict or set(value) != VALUE_FIELDS
                    or canonical(value).decode("utf-8") != text or digest(value) != payload["value_digest"]
                    or value["authority"] != "DENY_ALL" or value["schema"] != VALUE_SCHEMA
                    or value["execution_generation"] != self.execution_generation):
                raise ValueError("exact canonical persisted value and execution identity")
            query_row = dict(value["query"])
            query_row["remaining"] = tuple(query_row["remaining"])
            query = PaidQuery(**query_row)
            if (query.identity() != value["query_sha256"] or query.capture_id != self.capture_id
                    or query.past_rgb_sha256 != self.past_sha256
                    or query.model_family_generation != self.model_family_generation
                    or query.objective_digest != self.binding["objective_digest"]
                    or value["objective_digest"] != query.objective_digest):
                raise ValueError("saved request/value scientific bindings")
            cover = validate_saved_cover(value["dominance_cover_record"], query, proof_text,
                                         self.source_generation)
            record, scope = cover.record(), proof["scope"]
            law = witness_law(record["law_witness"], query)
            old_batch = dict(run_id=scope["run_id"], batch_id=scope["batch_id"],
                             outcome="pending", tickets=scope["tickets"])
            if (digest(old_batch) != query.admitted_batch_digest
                    or scope["binding_scope"] != self.storage_binding.as_record()
                    or value["dominance_cover_sha256"] != cover.identity()
                    or value["storage_scope_sha256"] != record["storage_scope_sha256"]
                    or value["storage_proof_sha256"] != record["storage_proof_sha256"]
                    or canonical(value["law"]) != canonical(law.report())):
                raise ValueError("complete original historical batch, law witness and stored proof")
            plans = catalog(query)
            evaluated = [p for p in plans if p["image_mode"] == "copy"]
            selected = next((p for p in evaluated if p["key"] == value["selected_key"]), None)
            if (len(plans) != 15 or len(evaluated) != 5 or selected is None
                    or canonical(selected) != canonical(value["selected_plan"])
                    or value["full_feasible_catalog_keys"] != [p["key"] for p in plans]
                    or value["evaluated_catalog_keys"] != [p["key"] for p in evaluated]):
                raise ValueError("the same fifteen-plan problem with exactly five evaluated plans")
            evidence = value["native_evidence"]
            if (type(evidence) is not list or len(evidence) != 1 or type(evidence[0]) is not dict
                    or set(evidence[0]) != {"input_sha256", "output_sha256", "work"}
                    or type(evidence[0]["work"]) is not int or not 0 < evidence[0]["work"] <= 10_000_000
                    or type(value["native_completed_work"]) is not int
                    or evidence[0]["work"] != value["native_completed_work"]):
                raise ValueError("one actual retained native input/output and bounded completed work")
            for key in ("input_sha256", "output_sha256"):
                sha(evidence[0][key], "original native evidence")
            # Reconstitute only the historical input; no bank, owner admission or native call.
            group = encode_group(query, law, ProofScope(storage_canonical(scope)), proof_text,
                                 self.source_generation, cover)
            if evidence[0]["input_sha256"] != group.input_sha256:
                raise ValueError("native evidence names this exact historical five-plan graph")
            if (type(value["native_successful_calls"]) is not int or value["native_successful_calls"] != 1
                    or type(value["maximum_native_groups"]) is not int or value["maximum_native_groups"] != 1
                    or type(value["setup_fee_ticks"]) is not int
                    or any(value[k] is not True for k in ("outer_h_is_strictly_increasing",
                        "catalog_pruned_for_dominance", "copy_mse_is_known_zero_on_observed_target",
                        "stage_wall_includes_native_subprocess_wait", "no_intermediate_external_observation",
                        "original_train_label_bank_is_read", "query_capture_excluded_from_value_estimation"))
                    or any(value[k] is not False for k in ("statistical_or_natural_global_optimality_claim",
                        "proof_and_validation_host_work_priced_by_original_tariff"))
                    or any(value[k] is not None for k in ("full_setup_ndu_value", "true_conditional_model_error_bound"))
                    or any(type(value[k]) is not int or value[k] != 0 for k in
                        ("planned_future_native_calls", "original_model_calls_by_selector",
                         "current_request_raw_future_pixels_read_by_selector"))
                    or value["coverage_meaning"] != "five real native intervals and ten exact analytic dominance relations"
                    or type(value["selection_stage_wall_seconds"]) is not float
                    or not math.isfinite(value["selection_stage_wall_seconds"])
                    or value["selection_stage_wall_seconds"] < 0):
                raise ValueError("original scope, tariff, no-retry and claim limits")
            _validate_intervals(value, evaluated, evidence[0]["work"])
        clone_tree(payload)
        return tree_digest(payload)

    def quote(self, action, payload):
        self.validate(payload)
        if (action not in self.allowed_actions or payload["phase"] == "TERMINAL" or self.poisoned
                or action == "plan" and (payload["phase"] != "NEW" or self.attempts != 0)):
            raise ValueError("single-use planning, including every failed attempt")
        if action == "stop" and (self.joint is None or self.joint.control["phase"] != "READY"
                or self.joint.control.get("conditional_slot") != 8 or payload["phase"] != "READY"):
            raise ValueError("decision cleanup only after all eight charged slots")
        quoted = dict.fromkeys(AXES, 0)
        if action == "stop":
            from .pruned_admission import authorize
            authorize(self.joint, self, action, quoted, require_pending=False)
        return quoted

    def validate_raw_input(self, raw):
        raise ValueError("planner has no caller-fed raw initializer")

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


    def completed_proof_digest(self, state_digest):
        if self.poisoned or self._completion is None or self._completion[0] != state_digest:
            raise ValueError("proof digest comes only from this exact completed decision result")
        return self._completion[1]

    def execute_admitted(self, action, payload, raw_input=None):
        from .pruned_storage import metrics
        quote = self.quote(action, payload)
        if action == "stop":
            from .pruned_admission import authorize
            authorize(self.joint, self, action, quote, require_pending=True)
        if raw_input is not None:
            raise ValueError("planner cannot receive external future information")
        start, before = time.perf_counter(), metrics()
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
                if type(selector) is not PrunedConditionalSelector:
                    raise ValueError("the single nominal pruned selector implementation")
                selected = selector.select(query, self.joint)
                if type(selected) is not dict or set(selected) != {"value", "storage_proof_json"}:
                    raise ValueError("one value and separate retained proof")
                value = selected["value"]
                output.update(phase="READY", value_json=canonical(value).decode("utf-8"),
                    value_digest=digest(value), storage_proof_json=selected["storage_proof_json"])
                record["native_work_total"] = value["native_completed_work"]
            else:
                output["phase"] = "TERMINAL"
            output["action_index"] += 1
            state = self.validate(output)
            if action == "plan":
                self._completion = (state, hashlib.sha256(output["storage_proof_json"].encode("utf-8")).hexdigest())
            record["completed"] = True
            return {"payload": output, "emission": None, "observed_cost": quote,
                    "elapsed_seconds": time.perf_counter()-start, "state_digest": state}
        except BaseException as error:
            self.poisoned = True
            record.update(error_type=type(error).__name__, error=str(error)[:1024],
                          automatic_retry=False, failed_total_work_or_value_unknown=True)
            raise
        finally:
            record["wall_seconds"] = time.perf_counter()-start
            record["storage_observation"] = {k: value-before[k] for k, value in metrics().items()}
            if self.selector_factory is not None:
                record["factory_history"] = self.selector_factory.history
            if selector is not None:
                record["native_records"] = selector.runner.records
                record["selector_trace"] = selector.trace
