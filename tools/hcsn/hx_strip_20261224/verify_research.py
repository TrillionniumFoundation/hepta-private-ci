"""Recheck stored experiments and reference numerics without remote jobs or raw media."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parent
LIGHT = "summarize review check_program check_holdout check_dictionary check_products check_quantized check_packets check_shd check_speech_write".split()
NUMERIC = (
    "check_dynamics check_cuda check_adjoint check_mnist check_patch check_factor check_time "
    "check_smooth check_retrieval check_intensity check_chart check_transfer check_grow check_span "
    "check_prefix check_fashion check_flow check_writer orientation check_choice check_selection "
    "check_moment_editor check_retention check_precision check_incremental check_rehearsal check_quadratic "
    "check_kana check_layers check_auditory check_listener check_score_edit check_score_route "
    "check_carriers check_analog check_pilots check_views check_match check_single check_group_hia check_compact check_roll check_roll_har check_roll_write check_roll_min check_roll_spatial check_roll_stream check_roll_cross check_roll_heads check_roll_audio check_roll_route check_roll_size check_rest_hia check_rest_speech check_roll_paired check_roll_extend check_curve_box check_roll_compact roll_phase_box check_roll_phase check_roll_memory roll_tail check_roll_switch check_roll_decision check_roll_fisher check_byte_mix check_roll_actors check_av_boundary check_roll_bits check_roll_channel check_av_bipolar check_roll_mass check_roll_dither check_roll_weak check_roll_fast_bits check_roll_krylov check_roll_rav check_roll_latent check_roll_moment_step check_roll_calibrate check_roll_objective check_nominal check_nominal_flow check_nominal_stress check_nominal_native check_nominal_audio check_nominal_edit check_nominal_pilot check_nominal_shift check_pilot_dot check_nominal_cov check_restart check_restart_wire check_restart_phase check_restart_precision restart_log_box check_restart_log restart_fit check_restart_native check_restart_trial check_restart_audio check_restart_pool check_restart_device check_restart_modal check_restart_solve check_restart_char check_restart_sparse check_restart_pair check_restart_information check_restart_probe check_rotation check_restart_rotation check_restart_online check_refresh check_cdf check_restart_grid check_restart_tail check_restart_compile check_restart_context check_restart_jet check_restart_jet_fit check_renewal check_renewal_correction check_renewal_audio check_renewal_hia check_renewal_gain check_renewal_guard"
).split()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--standard-library", action="store_true")
    p.add_argument("--native", action="store_true")
    p.add_argument("--verbose", action="store_true")
    args = p.parse_args()
    if args.native and args.standard_library:
        p.error("native comparison requires the numerical stack")
    env = os.environ.copy()
    env.pop("PYTHONOPTIMIZE", None)
    for k in (
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "PYTHONDONTWRITEBYTECODE",
    ):
        env[k] = "1"
    env["PYTHONPATH"] = os.pathsep.join([str(BASE), str(BASE.parent), env.get("PYTHONPATH", "")])
    checks = LIGHT if args.standard_library else LIGHT + NUMERIC
    failed = []
    for task in checks:
        command = [sys.executable, str(BASE / (task + ".py"))]
        if task == "orientation":
            command.append("--review")
        if (
            task in ("check_flow", "check_roll", "check_roll_min", "check_roll_stream", "check_roll_compact", "check_nominal_native", "check_restart_native", "check_restart_compile", "check_restart_jet")
            and args.native
        ):
            command.append("--native")
        run = subprocess.run(command, cwd=BASE, env=env, capture_output=True, text=True)
        if run.returncode or args.verbose:
            print(run.stdout, run.stderr, sep="", flush=True)
        if run.returncode:
            failed.append(task)
        print(task, "OK" if run.returncode == 0 else "FAIL", flush=True)
    if failed:
        raise SystemExit("Failed " + ", ".join(failed))
    if not args.standard_library:
        batches = "matched_cuda fast_cuda mnist_t4 patch_t4 centered_t4 penalty_t4 temporal_t4 smooth_t4 chart_t4 transfer_t4 grow_t4 span_t4 prefix_t4 fashion_t4 char_t4 pair_t4 tempo_t4".split()
        count = sum(len(json.loads((BASE / (b + ".json")).read_text())["results"]) for b in batches)
        for extra in ("pool_t4", "solve_t4", "probe_t4", "rotation_t4"):
            count += sum(len(row["rows"]) for row in json.loads((BASE / (extra + ".json")).read_text())["results"])
            batches.append(extra)
        print(len(batches), "T4 artifacts,", count, "records including replays")
    print("Passed", len(checks), "checks")


if __name__ == "__main__":
    main()
