"""Fresh training ray baseline; each saved row binds an actual current forward."""
from baseline_saved import PHYSICAL

SELECTED = ((7103, 0), (8207, 0), (9301, 0))
FRESH = dict(kind="fresh_training_ray_forward", historical_cache_consumed=False,
             physical_forward_requested=True)


class Checker:
    def __init__(self, boot, result, ids, bindings):
        self.boot, self.result, self.ids, self.bindings = boot, result, ids, bindings
        self.active, self.closed, self.rows, self.complete = None, [], 0, False
        boot.need(len(ids) == len(set(ids)) == 512
            and all(v["input_ids"] == ids for v in bindings.values())
            and [(t["seed"], t["k"]) for t in result["trials"]] == list(SELECTED)
            and set(bindings) == {str(s) for s, _ in SELECTED}, "three_frozen_training_ray_pairs")

    def begin_trial(self, trial, roles):
        need, seed, k = self.boot.need, trial["seed"], trial["k"]
        binding = self.bindings[str(seed)]
        need(self.active is None and len(self.closed) < 3
            and (seed, k) == SELECTED[len(self.closed)]
            and roles["original_identity"] == binding["baseline_model_identity"]
            and roles["candidate_identity"] == binding["candidate_model_identity"]
            and trial["baseline_reuse_kind"] == "fresh_training_ray_forward"
            and trial["baseline_origin_k"] is None
            and trial["fresh_baseline"] == dict(attempts=512, returned=512, volumes=16,
                active_start=None, failed=False, cache_hits=0,
                historical_forward_in_new_totals=False, physical_origin_artifact_reused=False)
            and trial["input_identity_after"] == binding["input_identity"]
            and trial["new_AD_calls"] == 0 and type(trial["new_AD_calls"]) is int
            and trial["new_direction_or_parameter_search"] is False
            and trial["reference_Armijo_status"] ==
                trial["decision"]["check_evaluation"]["actual_reference_Armijo_quarter"],
            "fresh_physical_baseline_not_a_cached_origin")
        self.active = dict(seed=seed, k=k, rows=0, volumes=0)
        return False

    def volume_members(self, seed, k, start, members):
        a = self.active
        self.boot.need(a is not None and (seed, k) == (a["seed"], a["k"])
            and start == a["rows"] == 32 * a["volumes"] < 512
            and all("baseline_" + name + ".npy" in members for name in PHYSICAL),
            "fresh_baseline_all_26_physical_members")
        a["volumes"] += 1

    def endpoint(self, row, endpoint):
        a = self.active
        index = a["rows"]
        binding = self.bindings[str(a["seed"])]
        self.boot.need(row["input_index"] == index < 512 and row["seed"] == a["seed"]
            and row["identifier"] == self.ids[index]
            and a["volumes"] == index // 32 + 1
            and endpoint["baseline_evaluation"] == FRESH
            and endpoint["complete"] is endpoint["baseline_restored"] is True
            and endpoint["model_identity"] == binding["baseline_model_identity"]
            and "cached_reference_nodes" not in endpoint
            and endpoint["dense"]["calls"][0]["input_sha256"] ==
                binding["row_public_sha256"][index],
            "fresh_returned_forward_and_exact_public_row")
        a["rows"] += 1
        self.rows += 1
        return False

    def close_trial(self):
        a = self.active
        self.boot.need(a is not None and a["rows"] == 512 and a["volumes"] == 16,
                       "all_fresh_training_ray_baseline_rows_and_volumes")
        self.closed.append(dict(a))
        self.active = None

    def finish(self):
        self.boot.need(self.active is None and self.rows == 1536 and len(self.closed) == 3
            and [(v["seed"], v["k"]) for v in self.closed] == list(SELECTED),
            "three_complete_fresh_training_ray_baselines")
        self.complete = True
        return self.report()

    def report(self):
        return dict(schema="ndu.training_ray-fresh-baseline.parent.v1", complete=self.complete,
            physical_baseline_rows=self.rows, origin_rows=0, hit_rows=0,
            closed_trials=list(self.closed), active=None if self.active is None else dict(self.active),
            new_parent_model_calls=0, new_parent_exp_log_calls=0,
            scope="Current returned forwards and saved arrays; no historical-cache identity.")
