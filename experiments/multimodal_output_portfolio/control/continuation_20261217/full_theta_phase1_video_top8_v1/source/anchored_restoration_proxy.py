"""Fresh complete F64 quality VJPs at the fixed rejected full93 proposal origin.

The unchanged joint bundle supplies F32 primal words and F64 continuous-lift
adjoints. This module only captures the eight quality graphs and their six VJPs.
It does not run objective arms, change parameters, decode candidates, or confer
feasibility. The ROOT-owned driver enforces the original hard endpoint gates.
"""
import hashlib
import math
from fractions import Fraction
import torch
import neural_media_model as media
import shared_ndu_step as oldstep
import joint_ndu_bundle as joint
import fixed_cell_quality as cellquality

MODALITIES = (1, 2, 3)
FAMILIES = ("continuous_q", "legacy_fixed_cell")
ORIGINAL_SHA256 = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
PROTECTED = ((0, 12288, "adapter_w"), (12288, 12304, "adapter_b"),
             (14387, 277555, "head0_w"), (277555, 294003, "head0_b"))
PARAMETERS = 827123
FORWARD_BYTES = 3647856
FORWARD_SEGMENTS = 212


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def collect_native_gradients(model, packets, anchors, anchor_quality_pairs,
                             original_checkpoint_raw, write_gradient, write_forward,
                             round_identity, first_views, check, progress):
    oldstep.admit_training_packets(packets)
    anchor_sha = round_identity["anchor_checkpoint_sha256"]
    need(round_identity["original_theta0_sha256"] == ORIGINAL_SHA256
         and anchor_sha == "acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6"
         and round_identity["filter_reference_checkpoint_sha256"]
         == "129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38",
         "same admitted current RoundContext and original radius origin")
    need(len(anchors) == len(anchor_quality_pairs) == 8
         and len({a["root"] for a in anchors}) == 8, "eight distinct received public roots")
    classes = ((0, 1), (2,), (3,), (4,), (5,), (6,), (7,))
    need(all(a["classes"] == classes and a["context"] == i
             and a["seed_sha"] == anchor_sha for i, a in enumerate(anchors)),
         "current complete archive proves the supported canonical classes")
    before, layout = model.checkpoint()
    need(type(original_checkpoint_raw) is bytes and len(original_checkpoint_raw) == 3308492
         and sha(original_checkpoint_raw) == ORIGINAL_SHA256
         and oldstep.BASELINE_SHA256 == ORIGINAL_SHA256,
         "complete original theta0 remains the radius and protected reference")
    need(len(before) == 3308492 and sha(before) == anchor_sha,
         "one fixed cold-verified full93 proposal origin, not the retained filter")
    protected_receipts = []
    for left, right, name in PROTECTED:
        current = before[4*left:4*right]
        need(current == original_checkpoint_raw[4*left:4*right],
             "protected anchor words including signed zero equal original")
        protected_receipts.append(dict(name=name, offset_words=left, words=right-left,
                                       sha256=sha(current), bitwise_equal_original=True))
    records, contexts = [], []
    total = dict(initial=0, advance=0, policy=0, head=0, captured_linear=0,
                 initial_adapter_linear=0, VJP_entered=0, VJP_returned=0,
                 forward_segments=0, forward_bytes=0, native_bytes=0)
    progress["gradient_records"] = records
    progress["proxy_contexts"] = contexts
    progress["proxy_totals"] = total
    for context, (packet, anchor, quality_pairs) in enumerate(zip(packets, anchors, anchor_quality_pairs)):
        check()
        need(len(quality_pairs) == 6
             and tuple(Fraction(*p) for p in quality_pairs) == anchor["exact_quality"],
             "six original exact expectation anchors, not soft acceptance values")
        progress.update(stage="joint_quality_capture", context=context)
        container = bytearray()
        segment_names = set()
        container_name = f"proxy_forward/quality/context_{context:02d}/FORWARD.bin"

        def append_forward(name, raw):
            check()
            need(type(raw) is bytes and name not in segment_names,
                 "unique complete forward segment")
            need(len(container) + len(raw) <= FORWARD_BYTES, "fixed forward container bytes")
            offset = len(container)
            container.extend(raw)
            segment_names.add(name)
            return dict(container=container_name, offset=offset, bytes=len(raw), sha256=sha(raw))

        bundle, references = joint.build_quality_and_capture(
            model, packet, anchor, check, append_forward)
        bundle = cellquality.replace_quality_outputs(bundle, references, anchor, check)
        first_views.capture(bundle, anchor)
        reference_body = references.body()
        references.validate(anchor)
        actual_forward = bytes(container)
        need(len(segment_names) == len(bundle.report["forward_blobs"]) == FORWARD_SEGMENTS
             and len(actual_forward) == FORWARD_BYTES,
             "all new intermediate primal words saved; current archive commitments checked by joint API")
        forward_pin = write_forward(context, actual_forward)
        need(forward_pin["bytes"] == FORWARD_BYTES and forward_pin["sha256"] == sha(actual_forward),
             "writer preserves the complete forward container")
        expected_counts = dict(initial=1, head=76, advance=8, policy=9, captured_linear=101,
                               initial_adapter_linear=4, payload_commitments=76,
                               state_policy_commitments=9)
        need(bundle.report["counters"] == expected_counts
             and bundle.report["canonical_actor_and_state_tensor_reuse"] is True
             and bundle.report["extra_reference_model_forwards"] == 0,
             "same 76-head common-parameter graph with canonical public aliases")
        need(len(bundle.parameters) == 16 and sum(p.numel() for p in bundle.parameters) == PARAMETERS
             and all(p.dtype == torch.float64 and p.device.type == "cpu"
                     and p.requires_grad and p.is_leaf for p in bundle.parameters),
             "six reverse passes share all sixteen F64 parameter leaves")
        for key in ("initial", "advance", "policy", "head", "captured_linear", "initial_adapter_linear"):
            total[key] += expected_counts[key]
        total["forward_segments"] += FORWARD_SEGMENTS
        total["forward_bytes"] += FORWARD_BYTES
        context_record = dict(context=context, video_id=packet["video_id"],
                              joint_forward_report=bundle.report,
                              soft_references=reference_body,
                              soft_references_sha256=references.content_sha256,
                              captured_in_charged_quality_forward=True,
                              cold_verified_proposal_archive=dict(anchor["archive_pin"]),
                              round_identity=dict(round_identity),
                              forward_file=forward_pin, forward_bitwise_equal_prior_v2=False,
                              historical_full_container_comparison_performed=False,
                              current_archive_head_state_policy_commitments_checked=True,
                              intermediate_words_independently_reconstructed=False,
                              native_receipts=[])
        contexts.append(context_record)
        del container, actual_forward
        for local, (mode, family) in enumerate((m, f) for m in MODALITIES for f in FAMILIES):
            check()
            ordinal = len(records)
            need(ordinal == context*6 + local and ordinal < 48, "fixed context/mode/family row order")
            progress.update(stage="native_F64_quality_VJP", gradient_row=ordinal,
                            modality=mode, family=family)
            total["VJP_entered"] += 1
            actual, native_receipt = joint.quality_vjp(bundle, local, local != 5, check)
            total["VJP_returned"] += 1
            native_receipt["fixed_cell_quality"] = cellquality.check_fixed_mass_native_receipt(
                local, actual, native_receipt)
            need(len(actual) == len(native_receipt["blocks"]) == 16
                 and native_receipt["raw_native_dtype"] == "f64_continuous_lift"
                 and native_receipt["global_averaging_applied"] is False
                 and native_receipt["protected_projection_applied"] is False,
                 "complete native unaveraged F64 VJP before the fixed update mask")
            pieces, blocks, offset = [], [], 0
            for (name, shape), gradient, receipt in zip(media.SHAPES, actual, native_receipt["blocks"]):
                need(gradient.dtype == torch.float64 and gradient.device.type == "cpu"
                     and tuple(gradient.shape) == tuple(shape) and bool(torch.isfinite(gradient).all()),
                     "native F64 VJP shape, device and finite words")
                raw = joint.words(gradient)
                need(len(raw) == 8*math.prod(shape) and receipt["name"] == name
                     and receipt["shape"] == list(shape) and receipt["sha256"] == sha(raw)
                     and receipt["source"] in ("returned_tensor", "structurally_unused_zero"),
                     "complete block identity, no F64-to-F32 intermediate")
                if receipt["source"] == "structurally_unused_zero":
                    need(raw == bytes(len(raw)), "explicit complete unused zero block")
                blocks.append(dict(name=name, shape=list(shape), offset=offset, bytes=len(raw),
                                   sha256=sha(raw), source=receipt["source"]))
                pieces.append(raw)
                offset += len(raw)
            raw = b"".join(pieces)
            need(len(raw) == 6616984, "complete 827123-word native F64 row")
            item = dict(ordinal=ordinal, context=context, video_id=packet["video_id"],
                        modality=mode, family=family, dtype="f64le", parameter_words=PARAMETERS,
                        blocks=blocks, native_F64_saved_without_cast=True,
                        create_graph=False, allow_unused=True, global_averaging_applied=False,
                        source_graph="same_joint_quality_graph_for_all_six_rows")
            item["file"] = write_gradient(ordinal, raw)
            need(item["file"]["bytes"] == len(raw) and item["file"]["sha256"] == sha(raw),
                 "complete native F64 file preservation")
            records.append(item)
            context_record["native_receipts"].append(native_receipt)
            total["native_bytes"] += len(raw)
            del actual, pieces, raw, gradient
        feedback_records = bundle.report["feedback_records"]
        need(len(feedback_records) == 6
             and all(r["forward_entered"] == r["forward_returned"] == 1
                     and r["backward_entered"] == r["backward_returned"] == 6
                     for r in feedback_records),
             "all six nontext feedback chains receive all six quality reverse passes")
        need(bundle.vjp_calls == 6 and bundle.actor_vjp_calls == 0,
             "six full parameter VJPs, no objective or extra actor VJP")
        need(model.checkpoint() == (before, layout), "every context leaves primal checkpoint unchanged")
        del bundle, references
    need(total == dict(initial=8, advance=64, policy=72, head=608, captured_linear=808,
                       initial_adapter_linear=32, VJP_entered=48, VJP_returned=48,
                       forward_segments=1696, forward_bytes=29182848, native_bytes=317615232),
         "complete fixed fresh-F64 quality menu")
    need(model.checkpoint() == (before, layout), "all VJPs leave the full93 proposal bytes unchanged")
    return dict(schema="joint-f64-video-null-native-quality.v1",
                records=records, contexts=contexts, totals=total,
                feedback_forward_calls=48, feedback_backward_calls=288,
                original_checkpoint_sha256=ORIGINAL_SHA256,
                proposal_origin_checkpoint_sha256=anchor_sha, round_identity=dict(round_identity),
                protected_original_receipts=protected_receipts,
                full_theta_shared=True, foundation_encoder_calls=0,
                original_theta0_radius_still_required=True, objective_graphs=0,
                prior_native_gradient_reused=False,
                legacy_proxy="fixed-anchor-Hamilton-leaf-mass; full media-feedback derivative",
                 new_quality_scalar_products=1752, charged_first_view_capture_contexts=8,
                actual_science_acceptance_here=False)
