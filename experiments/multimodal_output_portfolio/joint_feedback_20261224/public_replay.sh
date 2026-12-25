#!/usr/bin/env bash
# Run on an exported directory. The only regenerated public price tables
# are written in the private temporary copy.
set -euo pipefail
umask 077
: "${AV_CACHE:?Set AV_CACHE to the dependency directory described in REPRODUCE.md}"
export AV_CACHE="$(cd "$AV_CACHE" && pwd -P)"
here="$(cd "$(dirname "$0")" && pwd -P)"
stage="$(mktemp -d)"
trap 'rm -rf -- "$stage"' EXIT
copy="$stage/experiments/multimodal_output_portfolio/joint_feedback_20261224"
mkdir -p "$copy"
cp -a "$here"/. "$copy/"
cd "$copy"
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m py_compile *.py
for f in verify_public verify_extension verify_transitions verify_studies verify_join verify_resource test_resource downside test_switch test_interruption test_hits test_semantic test_windows reliability confidence decision_value dominance envelope action_metrics successor_metrics test_coupling recourse_price risk_curve clarify_control noise_control test_delivery test_allocation test_lazy test_risk test_visible test_grid verify_short test_forward test_guard test_balance test_ties test_fill test_av verify_forward verify_balance verify_endo verify_av verify_novel test_dates verify_dates test_clock verify_clock verify_hint test_noisy verify_noisy verify_joint_dates verify_condition test_bank verify_bank test_reserve verify_reserve test_cross_mix verify_cross test_after verify_roll verify_conditional verify_audience verify_joint_votes test_audience_transport verify_quarter test_exit verify_exit test_stable verify_stable test_nested test_band verify_nested test_clock_game verify_clock_game verify_bilateral test_rav_metric test_level verify_level test_signal verify_signal verify_rav verify_rebalance verify_bounded verify_ewt verify_fallback verify_spoken_rate verify_spoken verify_syntax verify_pooled verify_filtered verify_shield verify_pooled_feedback verify_timing_value verify_exchange verify_vintage verify_switching verify_boundary verify_cushion verify_cone verify_nine verify_tree verify_native_prefix
do echo "$f"
python3 "$f.py" > /dev/null
done
export PYTHONPATH="$AV_CACHE"/cpu:"$AV_CACHE"/hx
export PYTHONPATH="$AV_CACHE"/rollsrc:$PYTHONPATH
python3 test_after_paths.py
python3 verify_after.py
python3 test_roll_bank.py
python3 test_conditional_roll.py
python3 test_audience.py
python3 test_joint_votes.py
python3 test_bilateral.py
python3 test_joint_dates.py
python3 test_condition.py
python3 test_rebalance.py
python3 test_bounded.py
python3 test_ewt.py
python3 test_fallback.py
python3 test_spoken.py
python3 test_spoken_rate.py
python3 test_syntax.py
python3 test_filtered.py
python3 test_shield.py
python3 test_exchange.py
python3 test_exchange_book.py
python3 test_switching.py
export PYTHONPATH="$AV_CACHE"/restartsrc:$PYTHONPATH
python3 test_boundary.py
python3 test_cushion.py
python3 test_cone.py
python3 test_tree_risk.py
python3 test_tree_policy.py
python3 test_tree_safe.py
python3 verify_nine.py test
python3 -c 'import verify_filtered,verify_shield;verify_filtered.verify("test");verify_shield.verify("test")'
for m in verify_exchange verify_switching verify_boundary verify_cushion
do echo "test $m"
python3 "$m.py" test > /dev/null
done
python3 verify_tower.py
python3 tower_attribution.py
python3 verify_tree_ledger.py
python3 test_tree_exit.py
python3 verify_tree_exit.py
python3 verify_paid.py
python3 verify_fluid.py
python3 test_fluid.py
python3 verify_separation.py
python3 test_fluid_interval.py
python3 test_two_pair.py
python3 verify_word.py
python3 verify_word_native.py split
python3 verify_directions.py
python3 verify_anchor.py
python3 verify_offer.py
python3 test_offer.py
python3 verify_two.py
python3 verify_oracle.py
python3 test_oracle_offers.py
python3 test_mixture.py
python3 verify_mixture.py
python3 verify_mixture_shift.py
python3 verify_motion.py
python3 verify_provider.py
python3 verify_refine.py
python3 test_optional.py
python3 verify_optional.py
python3 test_demand.py
python3 verify_demand.py
python3 verify_sense.py
python3 test_tariff.py
python3 verify_tariff.py
python3 test_blend.py
python3 verify_blend.py
python3 test_ticks.py
python3 verify_ticks.py
python3 test_filtration.py
python3 verify_filtration.py
python3 verify_splice.py
python3 verify_dispatch.py
python3 verify_dispatch_cost.py
python3 verify_memo.py
python3 verify_index.py
python3 verify_closure.py
sha256sum signal-exact.json signal-quadratic.json > checks.signal
python3 signal_exact.py
python3 signal_quadratic.py
sha256sum --check checks.signal

python3 verify_elicit.py
python3 test_terminal_math.py
python3 verify_terminal_edit.py
python3 test_sure.py
python3 verify_sure.py
python3 verify_exposure.py
python3 test_interval.py
python3 verify_interval.py
python3 verify_late.py
python3 -c "from test_lombard import labels; labels()"
python3 verify_lombard.py
python3 verify_blocks.py
python3 verify_origin.py
python3 verify_conditional_origin.py
python3 verify_origin_gate.py
python3 test_request_host.py
python3 verify_request.py
python3 verify_request_native.py
python3 verify_owner_learn.py
python3 verify_matched.py
python3 verify_session.py
python3 test_innovation_fee.py
python3 verify_innovation.py
python3 verify_heads.py
python3 verify_qvi.py
python3 verify_qvi_bias.py
echo "Public replay passed"
