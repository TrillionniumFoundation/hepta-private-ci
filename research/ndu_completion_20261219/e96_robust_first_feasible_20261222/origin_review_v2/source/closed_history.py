"""Read the two fixed closed runs; retain old decisions and costs without replay."""
import json
from pathlib import Path
from bounded_npz import identity as pin
from baseline_io import Reads
from exact_cost import need
from robust_decision import combine

OLD = Path("/home/qian-qi/.cache/ndu-e96-pure-interior-endpoint-runtime-282018167c22-v1/science_run_v1")
OLD_FROZEN = OLD.parent / "frozen_v1"
DIAG = Path("/home/qian-qi/.cache/ndu-e96-pure-interior-saved-error-diagnostic-result-282018167c22-v1/result_v1")
SEEDS = (7103, 8207, 9301)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def h_closed(value, job, digest):
    need(value["job_id"] == job and value["request_digest"] == digest
         and type(value["exit_code"]) is int and value["exit_code"] == 0
         and all(value[name] is True for name in ("complete", "durable", "terminal_confirmed",
             "stdout_eof", "stderr_eof")) and value["timed_out"] is False
         and value["cancelled"] is False, "actual_closed_prior_H_not_a_candidate_claim")


def member_tables(plan):
    """Keep complete manifests intact and expose their different member formats."""
    old, wrapper = plan["old_files"], plan["diagnostic_files"]
    need(type(old) is dict and "RESULT.json" in old,
         "original_complete_manifest_is_flat")
    need(type(wrapper) is dict and set(wrapper) == {"schema", "files"}
         and wrapper["schema"] == "hepta.e96.saved-error.outputs.v1"
         and type(wrapper["files"]) is dict and "RESULT.json" in wrapper["files"],
         "diagnostic_complete_manifest_schema")
    return dict(old=old, diagnostic=wrapper["files"])


class History:
    def __init__(self, frozen, checkpoint, environment):
        self.frozen, self.reads = Path(frozen), Reads(checkpoint)
        self.seen, self.retained, self.complete = {}, {}, False
        self.source_pin = None
        raw, self.source_pin = self.reads.read(self.frozen / "HISTORY_INPUTS.json", limit=1 << 20)
        self.plan = json.loads(raw)
        need(self.plan["schema"] == "hepta.e96.robust-first-feasible.closed-history.v1"
             and self.plan["old_root"] == str(OLD) and self.plan["diagnostic_root"] == str(DIAG)
             and self.plan["old_frozen_root"] == str(OLD_FROZEN)
             and self.plan["maximum_new_trials"] == 14
             and self.plan["epsilon"] == [1, 512] and self.plan["eta"] == 5
             and self.plan["context_count"] == 512 and self.plan["parameter_dimension"] == 96,
             "fixed_previous_run_and_new_finite_scope")
        self.members = member_tables(self.plan)
        h_closed(self.plan["original_H"], "1a2aa6f7b4c-d253-2154c",
                 "d5cf86d33ed6ebd058cdf4d0da01006ac7daece261d513e2098adb0e54eca0ea")
        h_closed(self.plan["diagnostic_H"], "1a2aa90ca0e-d253-219c8",
                 "bacff72e78475ed371dca25121df56caa4b967873d474c1b2f0ca72085476144")
        for root, key in ((OLD, "old"), (DIAG, "diagnostic")):
            raw, _ = self.whole(root / "MANIFEST.json", self.plan[key + "_manifest"])
            need(json.loads(raw) == self.plan[key + "_files"], "full_prior_manifest_not_a_subset")
        self.parent = self.saved("old", "RESULT.json")
        self.child = self.saved("old", "science/RESULT.json")
        self.diagnostic = self.saved("diagnostic", "RESULT.json")
        self.baseline_parent = self.saved("old", "PARENT_BASELINE_RESULT.json")
        raw, _ = self.whole(OLD_FROZEN / "SOURCE_FREEZE.json", self.plan["old_freeze"])
        self.old_freeze = json.loads(raw)
        p, c, d = self.parent, self.child, self.diagnostic
        need(p["passed"] is True and p["phase"] == "science"
             and type(p["actual_child_exit"]) is int and p["actual_child_exit"] == 0
             and p["output_complete"] is True and p["timed_out"] is False
             and p["first_error"] is None and p["errors"] == p["io_errors"] == []
             and p["descendant_cleanup"]["complete"] is True
             and p["descendant_cleanup"]["final_waitid"] == "ECHILD"
             and p["descendant_cleanup"]["observed"] == []
             and p["identity_before"] == p["identity_after"], "original_parent_and_owner_closed")
        need(c["passed"] is True and c["failure"] is None
             and c["input_before"] == c["input_after"] and c["array_before"] == c["array_after"]
             and c["baseline_reuse"]["complete"] is True
             and c["baseline_reuse"]["failure"] is None
             and c["baseline_reuse"]["cleanup_failures"] == []
             and self.baseline_parent["closure"]["complete"] is True
             and self.baseline_parent["progress"]["complete"] is True
             and self.baseline_parent["parent_first_error"] is None
             and self.baseline_parent["cleanup_failures"] == [],
             "closed_original_models_inputs_and_baseline_origins")
        need(d["complete"] is True and d["status"] == "saved_diagnostics_complete"
             and d["first_failure"] is None and d["cleanup_failures"] == []
             and d["runtime_first_last_files_equal"] is True and d["source_before"] == d["source_after"]
             and d["diagnosis"]["complete"] is d["diagnosis"]["analysis_admitted"] is True
             and d["diagnosis"]["old_selection_or_five_gates_changed"] is False,
             "complete_fixed_epsilon_saved_diagnostic")
        need({n[8:]: value for n, value in self.plan["old_files"].items() if n.startswith("science/")}
             == p["science"]["files"], "full_parent_inner_member_join")

        old_runtime = {k: v for k, v in p["identity_before"]["runtime"].items() if k != "registered_gate_IO"}
        current_runtime = {k: v for k, v in environment["runtime"].items() if k != "registered_gate_IO"}
        need(current_runtime == old_runtime
             and environment["extra"]["files"] == p["identity_before"]["extra"]["files"]
             and environment["extra"]["startup_sys_path"] == p["identity_before"]["extra"]["startup_sys_path"]
             and environment["directions"] == p["identity_before"]["directions"],
             "same_complete_physical_runtime_epoch_extra_sources_and_word_inputs")
        self.environment = dict(runtime=current_runtime, extra_files=environment["extra"]["files"],
                                startup_sys_path=environment["extra"]["startup_sys_path"])
        self.new_freeze_pin = environment["source"]["files"]["SOURCE_FREEZE.json"]
        raw, _ = self.whole(self.frozen / "SOURCE_FREEZE.json", self.new_freeze_pin)
        self.new_freeze = json.loads(raw)
        need(self.new_freeze["files"]["HISTORY_INPUTS.json"] == self.source_pin,
             "whole_history_plan_in_current_source_freeze")
        for name, expected in self.plan["deterministic_dependencies"].items():
            need(self.old_freeze["files"][name] == self.new_freeze["files"][name] == expected,
                 "reviewed_identical_dependency_in_both_complete_freezes")
        need(self.old_freeze["files"]["execution/run_once.py"] == self.plan["old_worker"],
             "historical_worker_setup_and_rng_scope_bound")


    def whole(self, path, expected):
        raw, observed = self.reads.read(path, expected, 1 << 27)
        self.seen[str(path)] = observed
        return raw, observed

    def saved(self, which, name):
        root = OLD if which == "old" else DIAG
        need(which in ("old", "diagnostic") and name in self.members[which],
             "fixed_history_member_only")
        raw, _ = self.whole(root / name, self.members[which][name])
        need(len(raw) <= 16 << 20, "bounded_history_JSON")
        return json.loads(raw)

    def admit(self, tables, before, arrays, ids):
        c, d = self.child, self.diagnostic["diagnosis"]
        need(c["input_before"] == before and c["array_before"] == arrays
             and len(ids) == len(set(ids)) == 512, "same_retained_inputs_teachers_and_order")
        trials = c["trials"]
        order = [[v["seed"], v["k"]] for v in trials]
        need(len(trials) == 10 and order == self.plan["retained_slots"]
             == d["selection"]["trial_order"] and c["search"]["complete"] is True
             and c["search"]["failed"] is c["search"]["active"] is None
             and c["search"]["physical_attempts"] == c["search"]["completed_trials"] == 10,
             "all_ten_old_slots_and_actual_order")
        for trial, item in zip(trials, d["trials"], strict=True):
            seed, k = trial["seed"], trial["k"]
            prefix = "science/" + str(seed) + "/k" + str(k) + "/"
            name = "S" + str(seed) + "_k" + str(k) + "_DIAGNOSTIC.json"
            diagnostic = self.saved("diagnostic", name)
            proposal = self.saved("old", prefix + "PROPOSAL.json")
            need(proposal == tables[seed][k] and proposal["input_ids"] == list(ids)
                 and item["diagnostic"] == self.members["diagnostic"][name]
                 and (item["seed"], item["k"]) == (seed, k)
                 and diagnostic["seed"] == seed and diagnostic["k"] == k
                 and diagnostic["rows"] == 512 and diagnostic["original_decision"] == trial["decision"]
                 and diagnostic["original_accepted"] is trial["decision"]["accepted"]
                 and diagnostic["original_decision_pin"] == self.plan["old_files"][prefix + "DECISION.json"]
                 and diagnostic["original_summary_pin"] == self.plan["old_files"][prefix + "SUMMARY.json"]
                 and diagnostic["original_proposal_pin"] == self.plan["old_files"][prefix + "PROPOSAL.json"],
                 "actual_old_trial_word_decision_and_diagnostic_identity")
            need(all(trial[n] is True for n in ("complete", "restored", "observer_restored",
                     "gradients_clean", "evidence_closed")) and trial["failure"] is None
                 and trial["cleanup_errors"] == [], "historical_trial_closed_before_reuse")
            certificate = diagnostic["fixed_epsilon_diagnostic"]
            joined = combine(trial["decision"], certificate)
            need(joined["accepted"] is False and joined["disposition"] == "rejected",
                 "all_historical_slots_rejected_by_new_fixed_nine_gate_rule")
            self.retained[(seed, k)] = dict(seed=seed, k=k, proposal=proposal,
                decision=trial["decision"], certificate=certificate,
                complete=True, restored=True, evidence_closed=True,
                source=dict(original_trial=self.plan["old_files"][prefix + "TRIAL_RESULT.json"],
                    diagnostic=self.members["diagnostic"][name],
                    original_H=self.plan["original_H"], diagnostic_H=self.plan["diagnostic_H"]))
        need(len(self.retained) == 10 and set(c["baseline_reuse"]["origins"]) == {str(s) for s in SEEDS},
             "complete_retained_table_and_three_closed_origins")
        return self.retained

    def finish(self):
        for path, expected in tuple(self.seen.items()):
            self.reads.read(Path(path), expected)
        self.reads.read(self.frozen / "HISTORY_INPUTS.json", self.source_pin, 1 << 20)
        self.reads.require_closed()
        self.complete = True

    def report(self):
        return dict(schema="hepta.e96.robust-first-feasible.history-read.v1",
            complete=self.complete, old_H=self.plan["original_H"], diagnostic_H=self.plan["diagnostic_H"],
            original_physical_cost=self.child["actual_work"],
            original_five_gate_selection=self.child["search"],
            historical_member_identities=dict(self.seen), actual_history_IO=self.reads.report(),
            runtime_equivalence=pin(encoded(self.environment)), new_source_freeze=self.new_freeze_pin,
            original_forward_work_in_current_totals=False, original_CE_recomputed=False,
            original_results_modified=False)
