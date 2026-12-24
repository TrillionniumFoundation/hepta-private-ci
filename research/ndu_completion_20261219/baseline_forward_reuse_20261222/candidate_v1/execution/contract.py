"""One fixed S3 phase; preparation and finite boundary qualification have separate actual receipts."""
import json
from pathlib import Path
from bootstrap import need

ENTRY={"science":"backtrack_prototype"}


def plans(root):
    science=json.loads((root/"WORK_PLAN.proposed.json").read_bytes())
    need(science["schema"]=="hepta.root-law-bias.finite-backtrack-work.v1"
         and science["seeds"]==[7103,8207,9301] and science["inputs_per_seed"]==512
         and science["steps_k"]==list(range(8)) and science["maximum_complete_trials"]==24
         and science["profile"]=="normalized_four_reference_maxmin_strict"
         and science["old_cost_increasing_reference_mixing"] is False
         and science["observed"] is None and len(science["acceptance_per_seed"])==5
         and science["skip_after_first_accept"]=="not_run_after_first_accept"
         and science["CE_staging"]==dict(cheap_gates=["mean_quality_nondecrease",
             "mean_pixel_error_nonincrease","mean_path_MAC_nonincrease"],full_rows_before_gate=512,
             skipped_CE_value=None,skipped_CE_status="not_evaluated",physical_baseline_cache=True,
             staged_payload_bytes_per_trial=13107200)
         and science["historical_comparison"]==dict(trials=16,rows=8192,whole_input_reads=612,
             read_bytes_cap=4294967296,old_models_replayed=0,new_parent_exp_log=0),
         "fixed_hard_MAC_S3_plan")
    need(science["baseline_forward_reuse"]==dict(maximum_origin_seeds=3,rows_per_origin=512,
         new_candidate_rows_per_trial=512,maximum_hit_trials=21,first_complete_origin_only=True,
         fallback_recomputation=False,CE_cache=False,
         child_cache_IO=dict(whole_file_reads=900,read_bytes=8589934592,
             NPZ_opens=336,selected_NPY_members=9408,uncompressed_NPY_bytes=3221225472)),
         "fixed_baseline_forward_reuse_scope")
    return dict(science=science)


def limits(phase,plan):
    need(phase=="science","only_new_S3_scientific_phase")
    value=dict(plan["limits_proposed"])
    value.update(leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30)
    need(value==dict(child_cooperative_seconds=2400,owner_wait_seconds=2640,
         final_return_seconds=2990,outer_supervisor_seconds=3000,cpu_percent=200,
         memory_limit_bytes=2147483648,output_limit_bytes=4294967296,
         start_free_bytes=6442450944,keep_free_bytes=268435456,
         leader_wait_seconds=5,adopted_wait_seconds=5,prelaunch_seconds=30),
         "unchanged_preregistered_S3_caps")
    return value


def select(frozen,phase):
    need(phase in ENTRY and set(frozen["plan"])==set(ENTRY) and set(frozen["limits"])==set(ENTRY)
         and frozen["limits"][phase]==limits(phase,frozen["plan"][phase]),"frozen_phase_contract")
    locations=frozen["locations"][phase]
    need(set(locations)=={"outer_output","outer_cache","child_cache"}
         and all(Path(v).is_absolute() for v in locations.values())
         and len(set(locations.values()))==3,"separate_S3_locations")
    return frozen["plan"][phase],frozen["limits"][phase],locations
