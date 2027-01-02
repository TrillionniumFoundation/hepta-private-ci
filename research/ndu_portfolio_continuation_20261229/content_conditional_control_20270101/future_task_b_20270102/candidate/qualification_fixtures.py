"""Declared synthetic captures and receipts; no real media or execution evidence."""
import hashlib
import struct
from fractions import Fraction

from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery
from shared_capture_conditional_selector_v1.return_contract import digest
from shared_future_portfolio_v1.future_bank import TRAIN_CAPTURES, SCORE_DIGEST
from shared_future_portfolio_v1.future_catalog import all_plans, FULL_LIMITS
from shared_future_portfolio_v1.future_pairing import pair_full_scores, assemble_training_bank

def identity(label):
    return hashlib.sha256(("synthetic-only:"+label).encode()).hexdigest()

MODEL = identity("model")
COLLECTOR, SCORER, CONTRACT = (identity(k) for k in ("collector", "scorer", "contract"))
SOURCE = identity("synthetic-task-source")

def features(index):
    cell = 0 if index == 0 else 1 if index < 8 else 2 if index < 15 else 3
    return dict(last_rgb_sum=393216+index if cell >= 2 else index,
                temporal_abs_sum=73728+index if cell % 2 else index, cell=cell)

def loss_numbers(index, mode):
    return ([((index+1) % 7+1)/16] + [((index+j) % 13)/16 for j in range(4)]
            if mode == "learned" else
            [((2*index+3) % 11)/16] + [((index+2*j+3) % 15)/16 for j in range(4)])

def make_pair(index, plans):
    capture = TRAIN_CAPTURES[index]
    meta = dict(capture_id=capture, split="train", window_start=0,
        past_rgb_sha256=identity(capture+":past"), future_rgb_sha256=identity(capture+":future"),
        features=features(index))
    scores, bindings = {}, {}
    for mode in ("learned", "persistence"):
        losses = loss_numbers(index, mode)
        terminal = -Fraction.from_float(losses[0])/2
        terminal -= sum((Fraction.from_float(x) for x in losses[1:]), Fraction())/8
        output = dict(bytes=52288, sha256=identity(capture+":"+mode+":output"))
        plan_digest = digest(plans[mode+"_"+mode+"_video4"])
        scores[mode] = dict(schema="hepta.paired-future-output-score.v1",
            score_rule_digest=SCORE_DIGEST, selected_plan_digest=plan_digest,
            future_identity=dict(bytes=12288, sha256=meta["future_rgb_sha256"]),
            output_identity=output, image_target_frame=4, video_target_frames=[4, 5, 6, 7],
            loss_bits=dict(image_mse=struct.pack(">d",losses[0]).hex(),
                video_frame_mse=[struct.pack(">d",x).hex() for x in losses[1:]]),
            terminal_before_any_integer_quantization=dict(numerator=str(terminal.numerator),
                                                         denominator=str(terminal.denominator)),
            neural_calls=0, inverse_roots=0, owner_adoption_authority=False,
            owner_commit_must_be_checked_by_caller=True, future_loss_is_not_assumed_zero=True)
        bindings[mode] = dict(schema="hepta.paired-future-full-execution-binding.v1",
            capture_id=capture, split="train", window_start=0, past_rgb_sha256=meta["past_rgb_sha256"],
            model_family_generation=MODEL, selected_plan_digest=plan_digest, output_identity=output,
            output_commit_receipt_sha256=identity(capture+":"+mode+":fake-receipt"),
            trace_sha256=identity(capture+":"+mode+":fake-trace"))
    return meta, scores, bindings

def make_bank(work):
    plans = {p["key"]:p for p in all_plans()}
    pairs = [make_pair(i, plans) for i in range(21)]
    rows = [pair_full_scores(meta, scores, bindings, MODEL, work) for meta,scores,bindings in pairs]
    bank = assemble_training_bank(rows, MODEL, COLLECTOR, SCORER, CONTRACT, work)
    return bank, pairs

def query(index=8, objective=None, external=False):
    capture = "synthetic-new-capture" if external else TRAIN_CAPTURES[index]
    return PaidQuery(run_id="synthetic-future-law-qualification", capture_id=capture,
        past_rgb_sha256=identity(capture+":past"), features=features(index),
        model_family_generation=MODEL, objective_digest=objective or identity("objective"),
        binding_set_digest=identity("bindings"), admitted_batch_digest=identity("admitted"),
        owner_anchor_digest=identity("owner"), remaining=FULL_LIMITS,
        used_operations_post_admit=3, maximum_operations=32, future_targets_exposed=False)

def native_descriptor():
    return dict(schema="hepta.future-native-binding.v1",
        binary=dict(bytes=1, sha256=identity("fake-binary")),
        build_freeze_sha256=identity("fake-build"), runner_source_generation=identity("fake-runner"),
        native_qualification_sha256=identity("fake-qualifier"),
        task_execution_profile_sha256=identity("fake-task-budget"), maximum_groups=6,
        maximum_group_seconds=45, maximum_group_output_bytes=8388608,
        protocol="HEPTA_STOCHASTIC_FINITE_NDU_V1",
        result_protocol="HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1", authority="DENY_ALL")
