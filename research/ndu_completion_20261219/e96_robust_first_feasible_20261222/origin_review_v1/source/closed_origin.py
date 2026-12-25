"""All hits from one explicitly external, fully closed origin; no forward fallback."""
import json
from pathlib import Path
from types import SimpleNamespace
import time
from baseline_reuse import BaselineReuse
from baseline_blocks import array_pins, row as array_row, registry
from baseline_io import trace_line
from baseline_state import row_key, encoded, pin
from closed_history import OLD, OLD_FROZEN, SEEDS
from closed_origin_bytes import OriginAudit, check_row
from closed_origin_state import CrossRunState, source_closure
from forward_ledger import need


class ClosedOrigin(BaselineReuse):
    def __init__(self, frozen, output, before, arrays, models, originals, ids, checkpoint, history):
        proxy = SimpleNamespace(root=OLD/"science", errors=output.errors)
        super().__init__(frozen, proxy, before, arrays, models, originals, ids, checkpoint)
        self.actual_output, self.history, self.reads = output, history, history.reads
        self.audit = self.bridge = None
        self.dependencies = None

    def admit(self, public, targets, labels):
        need(self.key is None and self.failure is None and len(self.history.retained) == 10,
             "one_closed_history_origin_admission")
        self.dependencies = source_closure(self.frozen, OLD_FROZEN,
            self.history.plan["deterministic_dependencies"], self.reads)
        old = self.history.child["baseline_reuse"]
        self.state = CrossRunState(self.models, self.originals, old["key_fields"]["semantic_state"],
                                   self.dependencies)
        self.key_fields, self.key = old["key_fields"], old["cache_key"]
        need(self.key_fields["original_inputs"] == self.before
             and self.key_fields["loaded_arrays"] == self.loaded_arrays
             and self.key_fields["original_model_roles"] == {str(s): self.originals[s] for s in SEEDS},
             "same_all_inputs_teachers_twenty_one_roles")
        self.source_pin = self.history.new_freeze_pin
        self.audit = OriginAudit(self.history, self.ids, self.checkpoint)
        self.audit.run(lambda seed, index: row_key(seed, index, self.ids[index], public[index],
                                                   targets[index], int(labels[index])))
        self.origins = self.audit.origins
        self.bridge = dict(schema="hepta.e96.closed-origin.bridge.v1",
            old_source=self.history.plan["old_freeze"], current_source=self.source_pin,
            original_key=self.key, state_equivalence=self.state.report(),
            runtime_equivalence=pin(encoded(self.history.environment)),
            admission=self.audit.report(), old_rng_history_replaced=False,
            old_origin_is_not_current_forward=True, recomputation_fallback=False)
        self.bridge_pin = pin(encoded(self.bridge))
        need(self.audit.complete and set(self.origins) == set(SEEDS), "ready_after_three_full_origins")
        self.actual_output.json("CLOSED_ORIGIN_ADMISSION.json", self.bridge)

    def begin(self, seed, k):
        need(self.audit is not None and self.audit.complete and seed in self.origins
             and (seed, k) not in self.history.retained and len(self.closed) < 14,
             "only_never_run_original_slots_and_external_ready_origin")
        value = super().begin(seed, k)
        need(value["kind"] == "hit" and value["origin_k"] == 0, "no_new_origin_branch")
        return value

    def attempt(self, model, inputs, spec, edit, checkpoint, record, arrays, target, label):
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        a, volume = self.active, self.volume
        record.update(spec=dict(spec), complete=False, baseline_restored=None,
            cached_reference_nodes=dict(attempted=0, returned=0),
            baseline_evaluation=dict(kind="hit", physical_forward_executed=False,
                node_compilation_executed=False, role_copy_executed=False, baseline_status="not_validated"))
        try:
            need(self.audit.complete and a is not None and a["kind"] == "hit" and volume is not None
                 and spec["seed"] == a["seed"] and spec["weight_role"] == "baseline"
                 and spec["input_index"] == a["rows"] and spec["identifier"] == self.ids[a["rows"]]
                 and volume["rows"] < 32, "external_baseline_only_same_row")
            current = self.state.check(a["seed"], model)
            old_state = self.state.origin_pin(a["seed"])
            evidence = volume["trace_evidence"]
            old_pair = json.loads(trace_line(volume["stream"], evidence))
            volume["raw_bytes"] = evidence["bytes_read"]
            old = check_row(old_pair, a["seed"], a["rows"], self.ids, self.key,
                            old_state, self.originals[a["seed"]])
            e = old["baseline_evaluation"]
            need(e["row_key"] == row_key(a["seed"], a["rows"], self.ids[a["rows"]], inputs, target, label),
                 "same_current_public_and_scoring_inputs")
            arrays.update(array_row(volume["arrays"], volume["rows"]))
            need(array_pins(arrays) == e["physical_arrays"], "all_external_physical_row_bits")
            record.update(role="posthoc_weight_endpoint", nodes=old["nodes"],
                model_identity=self.originals[a["seed"]], baseline_restored=True,
                baseline_evaluation=dict(e, kind="hit", trace_name=volume["trace_name"],
                    trace=volume["trace"], array_name=volume["array_name"], array=volume["array"],
                    source_trial=self.origins[a["seed"]]["trial_result"],
                    physical_forward_executed=False, node_compilation_executed=False,
                    role_copy_executed=False, baseline_status="already_original_no_restore_required"),
                external_origin=dict(schema="hepta.e96.closed-origin.row.v1", bridge=self.bridge_pin,
                    state_records_scope="baseline_evaluation state pins describe the historical origin",
                    current_state_before=current, current_state_after=None, original_state=old_state,
                    original_RNG_history_preserved=True, complete=False))
            result = registry(record, arrays)
            after = self.state.check(a["seed"], model)
            need(after == current, "external_read_preserves_entire_current_state_including_RNG")
            record["external_origin"].update(current_state_after=after, complete=True)
            record.update(complete=True, wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu)
            a["rows"] += 1
            volume["rows"] += 1
            self.checkpoint()
            return result
        finally:
            self.wall_ns += time.perf_counter_ns()-wall
            self.cpu_ns += time.process_time_ns()-cpu

    def finish(self):
        need(self.active is None and self.volume is None and self.failure is None
             and not self.cleanup_failures and self.audit.complete
             and set(self.origins) == set(SEEDS) and self.started == {v["seed"] for v in self.closed}
             and len(self.closed) <= 14 and all(v["kind"] == "hit" for v in self.closed),
             "all_started_new_trials_closed_without_new_origin")
        need(source_closure(self.frozen, OLD_FROZEN, self.dependencies, self.reads) == self.dependencies,
             "complete_dependency_bytes_still_equal")
        for seed in SEEDS:
            self.state.check(seed, self.models[seed])
        self.history.finish()
        self.reads.require_closed()
        self.finished = True

    def report(self):
        value = super().report()
        value.update(schema="hepta.e96.closed-origin.actual-started.v1",
            original_forward_cost_is_counted_once=False,
            historical_forward_cost_preserved_separately=True,
            historical_forward_cost_in_current_totals=False,
            bridge=self.bridge, bridge_pin=None if self.bridge is None else self.bridge_pin,
            historical_origin_admission=None if self.audit is None else self.audit.report(),
            history=self.history.report(), shared_history_and_reuse_read_budget=True,
            all_new_trials_are_hits=True, current_physical_origins=0, external_closed_origins=3)
        return value
