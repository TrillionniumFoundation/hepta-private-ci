"""Parent independently opens all external origins and refolds every current hit."""
from baseline_saved import Checker as OriginalChecker, PHYSICAL, encoded, pin
from closed_history import History, OLD_FROZEN, SEEDS
from closed_origin_bytes import OriginAudit, PHYSICAL as ORIGIN_PHYSICAL
from closed_saved_io import check as check_IO

RNG = {"python_rng", "numpy_rng", "torch_cpu_rng"}
FIELDS = RNG | {"model", "numpy_error_mode", "torch_default_dtype", "torch_grad_enabled",
    "inference_mode", "threads", "interop_threads", "deterministic_algorithms",
    "deterministic_warn_only", "cpu_autocast", "linear_instance_override"}


def source_pass(history):
    result = {}
    for name, expected in sorted(history.plan["deterministic_dependencies"].items()):
        old, a = history.reads.read(OLD_FROZEN/name, expected, 1 << 20)
        new, b = history.reads.read(history.frozen/name, expected, 1 << 20)
        history.reads.checkpoint()
        if old != new or a != b or b != expected:
            raise ValueError("parent_complete_identical_endpoint_dependency")
        result[name] = expected
    return result


class Checker(OriginalChecker):
    def __init__(self, boot, root, inner, result, files, ids):
        self.boot, self.root, self.inner, self.result, self.ids = boot, root, inner, result, ids
        self.current_files, self.rows, self.ready, self.active = files, {}, set(), None
        self.origin_count = self.hit_count = self.complete_trials = 0
        self.finished, self.history = False, None

    def admit(self, driver, candidates):
        boot, root, result, files, ids = self.boot, self.root, self.result, self.current_files, self.ids
        self.history = History.__new__(History)
        History.__init__(self.history, root, boot.checkpoint, driver["identity_before"])
        self.retained = self.history.admit({int(s): v for s, v in candidates.items()},
                                          result["input_before"], result["array_before"], ids)
        dependencies = source_pass(self.history)
        self.audit = OriginAudit(self.history, ids, boot.checkpoint)
        self.audit.run()
        boot.need(PHYSICAL == ORIGIN_PHYSICAL, "original_parent_and_external_physical_layout_identical")
        self.prefix = list(self.history.reads.events)
        self.cache = result["baseline_reuse"]
        cache, bridge = self.cache, self.cache["bridge"]
        self.key = self.audit.key
        self.models = self.audit.fields["original_model_roles"]
        self.states = self.audit.fields["semantic_state"]
        self.rows = self.audit.rows
        self.ready, self.active, self.member_sizes, self.member_maximum = set(SEEDS), None, {}, {}
        self.origin_count = self.hit_count = self.complete_trials = 0
        self.started = {t["seed"] for t in result["trials"]}
        self.finished = False
        merged = {n: p for o in self.audit.origins.values() for n, p in o["files"].items()}
        boot.need(not (set(merged) & set(files)), "external_origins_not_materialized_as_current_outputs")
        self.files = dict(merged, **files)
        boot.need(cache["schema"] == "hepta.e96.closed-origin.actual-started.v1"
            and cache["complete"] is True and cache["failure"] is None and cache["active"] is None
            and cache["cleanup_failures"] == [] and cache["started_seeds"] == sorted(self.started)
            and cache["CE_cache_enabled"] is cache["fallback_recomputation_allowed"] is False
            and cache["original_forward_cost_is_counted_once"] is False
            and cache["historical_forward_cost_preserved_separately"] is True
            and cache["historical_forward_cost_in_current_totals"] is False
            and cache["current_physical_origins"] == 0 and cache["external_closed_origins"] == 3
            and cache["shared_history_and_reuse_read_budget"] is cache["all_new_trials_are_hits"] is True
            and cache["cache_key"] == self.key and cache["key_fields"] == self.audit.fields
            and cache["origins"] == {str(s): v for s, v in self.audit.origins.items()},
            "explicit_closed_origin_scope_not_a_new_first_origin")
        boot.need(bridge["schema"] == "hepta.e96.closed-origin.bridge.v1"
            and bridge["old_source"] == self.history.plan["old_freeze"]
            and bridge["current_source"] == self.history.new_freeze_pin
            and bridge["original_key"] == self.key and bridge["admission"] == self.audit.report()
            and bridge["runtime_equivalence"] == pin(encoded(self.history.environment))
            and bridge["old_rng_history_replaced"] is bridge["recomputation_fallback"] is False
            and bridge["old_origin_is_not_current_forward"] is True
            and cache["bridge_pin"] == pin(encoded(bridge)),
            "complete_historical_and_current_bridge_identity")
        eq = bridge["state_equivalence"]
        boot.need(eq["schema"] == "hepta.e96.closed-origin.state-equivalence.v1"
            and eq["dependencies"] == dependencies and eq["historical"] == self.states
            and set(eq["current"]) == {str(s) for s in SEEDS}
            and eq["differing_fields_permitted"] == sorted(RNG)
            and eq["old_RNG_reconstructed"] is eq["current_RNG_reseeded"] is False
            and eq["current_full_state_checked_before_and_after_every_reuse"] is True
            and eq["historical_full_state_fields_preserved"] is True, "RNG_noninterference_source_scope")
        self.current_states = eq["current"]
        for seed in SEEDS:
            old, now = self.states[str(seed)], self.current_states[str(seed)]
            boot.need(set(old) == set(now) == FIELDS
                and {k: v for k, v in old.items() if k not in RNG}
                    == {k: v for k, v in now.items() if k not in RNG}
                and now["model"] == self.models[str(seed)]
                and now["threads"] == now["interop_threads"] == 1
                and now["torch_grad_enabled"] is True and now["inference_mode"] is False
                and now["cpu_autocast"] is now["linear_instance_override"] is False,
                "full_fixed_state_projection_and_current_runtime_conditions")

    def endpoint(self, row, endpoint):
        seed = self.active["seed"]
        extra = endpoint["external_origin"]
        current = pin(encoded(self.current_states[str(seed)]))
        self.boot.need(extra == dict(schema="hepta.e96.closed-origin.row.v1", bridge=self.cache["bridge_pin"],
            state_records_scope="baseline_evaluation state pins describe the historical origin",
            current_state_before=current, current_state_after=current,
            original_state=pin(encoded(self.states[str(seed)])), original_RNG_history_preserved=True,
            complete=True), "historical_state_is_not_forged_as_current_state")
        return super().endpoint(row, endpoint)

    def finish(self):
        need, count = self.boot.need, len(self.result["trials"])
        need(self.active is None and self.ready == set(SEEDS) and self.started <= self.ready
            and self.origin_count == 0 and self.hit_count == 512*count
            and self.complete_trials == count <= 14, "all_new_trials_are_closed_external_hits")
        before = len(self.history.reads.events)
        source_pass(self.history)
        self.history.finish()
        suffix = self.history.reads.events[before:]
        wanted = check_IO(self.boot, self.cache, self.result["trials"], self.prefix, suffix, self.audit)
        closed = [dict(seed=t["seed"], k=t["k"], kind="hit", origin_k=0,
                       rows=512, volumes=16, complete=True) for t in self.result["trials"]]
        need(self.cache["closed_trials"] == closed
            and self.cache["history"] == self.result["history"]
            and self.result["history"]["actual_history_IO"] == self.cache["IO"]
            and {k: v for k, v in self.history.report().items() if k != "actual_history_IO"}
                == {k: v for k, v in self.result["history"].items() if k != "actual_history_IO"},
            "independent_history_source_and_current_child_cost_join")
        self.finished = True
        return dict(schema="hepta.e96.closed-origin.parent-closure.v1", complete=True,
            started_seeds=sorted(self.started), origin_rows=0, hit_rows=self.hit_count, trials=count,
            external_origin_rows=1536, external_closed_origins=3, cache_key=self.key,
            actual_child_cache_IO=wanted, actual_parent_history_IO=self.history.reads.report(),
            new_parent_model_calls=0, new_parent_exp_log_calls=0,
            historical_forward_is_not_new_work=True)

    def report(self):
        return dict(schema="hepta.e96.closed-origin.parent-progress.v1", complete=self.finished,
            origin_rows=0, hit_rows=self.hit_count, external_origin_rows=len(self.rows),
            closed_trials=self.complete_trials, ready_seeds=sorted(self.ready),
            active=None if self.active is None else dict(self.active),
            new_parent_model_calls=0, new_parent_exp_log_calls=0,
            partial_origin_admission=None if not hasattr(self, "audit") else self.audit.report(),
            actual_parent_history_IO=(None if self.history is None or not hasattr(self.history, "reads")
                                      else self.history.reads.report()))
