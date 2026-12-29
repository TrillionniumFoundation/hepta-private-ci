"""Finite synthetic hard-codec execution: no C0, bank or physical model."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
import math
from pathlib import Path
import numpy as np
import memory_codec as memory
import neural_media_codecs as codec
import natural400_media as media
import video_residual as video
from natural400_common import owned
from n4_retention import write_complete
import synthetic_fixture as fixture
from image_horizontal_repair import complete_horizontal_repair


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def checksum(payloads):
    h = sha256()
    for m, raw in enumerate(payloads):
        h.update(bytes((m,)) + len(raw).to_bytes(8, "little") + raw)
    return h.hexdigest()


def run(meter, output_root):
    root = Path(output_root)
    evidence, outputs, packets, geometries = [], {}, {}, {}
    generation_sealed = False

    def checked(name, okay, data):
        row = {"name": name, "passed": bool(okay), "evidence": data}
        meter.snapshot("check_" + name, row)
        evidence.append(row)
        require(okay, name)

    def save_payload(relative, mode, raw, observation_memory):
        path = root / "payloads" / relative
        write_complete(path, raw)
        recovered = path.read_bytes()
        decoded = codec.decode(mode, recovered)
        memory.assert_visible(observation_memory, decoded)
        return {"relative_path": str(Path("payloads") / relative),
                "bytes": len(recovered), "sha256": sha256(recovered).hexdigest(),
                "raw": recovered, "decoded": decoded,
                "exact_input_bytes": recovered == raw}

    def image_work(observation_memory, current_values, anchor_image):
        def raw_return(record):
            meter.snapshot("image_complete_return", record)
        answer = complete_horizontal_repair(
            observation_memory.values, current_values, retain=raw_return)
        positions = np.asarray(observation_memory.missing, dtype=np.int64)
        new = np.array(anchor_image, dtype="<f8", order="C", copy=True)
        codes = np.asarray(answer["values"], dtype=np.uint8)
        new[positions] = codes[positions].astype("<f8") / 127.5 - 1.0
        return {"head": owned(new), "codes": bytes(codes),
                "missing_writes": answer["integer_output_assignments"]}

    def pooled(nets):
        require(type(nets) is tuple and len(nets) == 2, "two exact nets")
        terms = tuple(meter.call("exp", math.exp, -4.0 * float(v)) for v in nets)
        total = meter.call("fsum", math.fsum, terms)
        moment = total / 2.0
        log_value = meter.call("log", math.log, moment)
        ce = -log_value / 4.0
        return {"net": nets, "terms": terms, "moment": moment, "CE": ce,
                "NDU_single_leaf": ce,
                "scope": "F64 display; exact ordering is separately proved"}

    meter.phase = "setup"
    owner = meter.call("anchor", fixture.anchor)
    for context in fixture.CONTEXTS:
        meter.case = context
        raw = meter.call("observed_fixture", fixture.observed, context)
        packets[context] = media.admit_packet(raw)
        geometries[context] = video.geometry(packets[context])
    registry = {"profile": "synthetic_modal_allocation_v1",
                "owner_identity": owner["identity"], "owner_scope": owner["scope"],
                "work": {"image": 2, "video": 9, "none": 0},
                "repair_budget": 9, "paid_controller": 1,
                "base_plus_emit": 120, "price": fixture.NU,
                "generations_before_targets": 10}
    meter.snapshot("frozen_registry", registry)
    refused = meter.call("budget", fixture.budget, "both", 1)
    checked("both_refused", not refused["admitted"] and
            refused["repair_units"] == 11, refused)

    meter.phase = "generate"
    for arm in fixture.ARMS:
        for context in fixture.CONTEXTS:
            meter.case = arm + "_" + context
            packet = packets[context]
            if arm == "allocator":
                action = meter.call("allocator", fixture.allocator, packet)["action"]
                paid = 1
            elif arm == "direct_allocator":
                action = meter.call("direct_allocator", fixture.direct_allocator, packet)["action"]
                paid = 1
            else:
                action, paid = arm, 0
            paid_budget = meter.call("budget", fixture.budget, action, paid)
            require(paid_budget["admitted"], "budget before work")
            heads, steps, image_expected = owner["heads"], None, None
            if action == "image":
                base = outputs[("none", context)]["emitted"]["decoded"][1][1]
                change = meter.call("image_work", image_work, packet.memories[1],
                                    base, heads[1])
                heads = (heads[0], change["head"], heads[2], heads[3])
                image_expected = change["codes"]
            elif action == "video":
                trace, previous = [], heads[3]
                for index in range(16):
                    step = video.repair_block(geometries[context], previous, index)
                    trace.append(step)
                    previous = step.video
                steps = tuple(trace)
                video.validate_completed(geometries[context], heads[3], steps, previous)
                heads = (heads[0], heads[1], heads[2], previous)
            emitted = media.compose(packet, heads)
            readbacks = tuple(meter.call(
                "payload_write_read", save_payload,
                arm + "_" + context + "_m" + str(mode) + ".bin",
                mode, raw, packet.memories[mode])
                for mode, raw in enumerate(emitted["payloads"]))
            require(all(r["exact_input_bytes"] for r in readbacks), "hard byte readback")
            require(tuple(r["decoded"] for r in readbacks) == emitted["decoded"],
                    "readback decode equals original compose")
            if steps is not None:
                video.verify_hard_video(geometries[context], steps, emitted)
            if image_expected is not None:
                require(bytes(emitted["decoded"][1][1]) == image_expected,
                        "image codes survived F64 conversion and codec")
            if arm != "none":
                baseline = outputs[("none", context)]["emitted"]["payloads"]
                untouched = (0, 2, 3) if action == "image" else (
                    (0, 1, 2) if action == "video" else (0, 1, 2, 3))
                require(all(emitted["payloads"][m] == baseline[m] for m in untouched),
                        "untouched modality payload differs")
            row = {"arm": arm, "context": context, "action": action,
                   "budget": paid_budget, "emitted": emitted, "readbacks": readbacks,
                   "owner_identity": owner["identity"],
                   "generation_identity": checksum(emitted["payloads"]),
                   "target_accesses": 0}
            outputs[(arm, context)] = row
            meter.snapshot("generation_complete_" + arm + "_" + context, row)
    generation_sealed = len(outputs) == 10
    seals = tuple((arm, c, outputs[(arm, c)]["generation_identity"])
                  for arm in fixture.ARMS for c in fixture.CONTEXTS)
    meter.snapshot("all_generations_before_targets", seals)
    require(generation_sealed, "all generations precede targets")

    def release(context, generation_manifest):
        require(generation_sealed and generation_manifest == seals,
                "synthetic target release before complete generation")
        values = meter.call("target_values", fixture.target_values, context)
        decoded, raw_targets = [], []
        for mode, words in enumerate(values):
            raw = memory.serialize_integers(mode, words)
            path = root / "targets" / (context + "_m" + str(mode) + ".bin")
            write_complete(path, raw)
            recovered = path.read_bytes()
            require(recovered == raw, "synthetic target byte readback")
            raw_targets.append(recovered)
            decoded.append(codec.decode(mode, recovered))
        return {"context": context, "targets": tuple(decoded),
                "raw_targets": tuple(raw_targets), "generation_manifest": generation_manifest,
                "scope": "public manufactured fixture, no bank/natural/heldout targets"}

    meter.phase = "score"
    targets = {c: meter.call("synthetic_target_release", release, c, seals)
               for c in fixture.CONTEXTS}
    scores = {}
    for arm in fixture.ARMS:
        for context in fixture.CONTEXTS:
            meter.case = arm + "_" + context
            generated = outputs[(arm, context)]
            result = media.exact_reward(packets[context], generated["emitted"],
                                        targets[context]["targets"])
            expected = fixture.expected_quality(context, generated["action"])
            visible = sum(item.visible_count for item in packets[context].memories)
            common = Fraction(1, 1024) + Fraction(visible, 1 << 24)
            fee = common + fixture.NU * generated["budget"]["path_units"]
            row = {"arm": arm, "context": context, "action": generated["action"],
                   "quality": result, "expected_independent": expected,
                   "visible_samples": visible, "common_fee": common,
                   "fee": fee, "net": result["joint"] - fee,
                   "generation_identity": generated["generation_identity"]}
            meter.snapshot("actual_scored_" + arm + "_" + context, row)
            checked("quality_" + arm + "_" + context,
                    result["per_modality"] == expected["qualities"] and
                    result["joint"] == expected["gross"] and visible == 16449, row)
            scores[(arm, context)] = row
    for context in fixture.CONTEXTS:
        left, right = outputs[("allocator", context)], outputs[("direct_allocator", context)]
        checked("direct_equivalence_" + context,
                left["emitted"]["payloads"] == right["emitted"]["payloads"] and
                left["budget"] == right["budget"] and
                scores[("allocator", context)]["net"] ==
                scores[("direct_allocator", context)]["net"],
                {"allocator": left["generation_identity"],
                 "direct": right["generation_identity"],
                 "cost": left["budget"]})

    meter.phase = "pool"
    summaries = {}
    for arm in fixture.ARMS:
        nets = tuple(scores[(arm, c)]["net"] for c in fixture.CONTEXTS)
        summary = meter.call("pooled_ce", pooled, nets)
        meter.snapshot("pool_" + arm, summary)
        require(math.isfinite(summary["CE"]) and
                float(min(nets)) - 1e-12 <= summary["CE"] <=
                float(max(nets)) + 1e-12, "ordinary CE display domain")
        summaries[arm] = summary

    meter.phase = "finite_table"
    table, row_optima = [], {}
    for context in fixture.CONTEXTS:
        candidates = []
        for action in fixture.ACTIONS:
            paid_budget = meter.call("budget", fixture.budget, action, 1)
            actual = scores[(action, context)]
            net = actual["quality"]["joint"] - actual["common_fee"] - fixture.NU * paid_budget["path_units"]
            candidates.append((action, net, paid_budget))
        row_optima[context] = max(candidates, key=lambda item: (item[1], -fixture.ACTIONS.index(item[0])))
        meter.snapshot("available_action_rows_" + context, tuple(candidates))
    for policy_id, actions in enumerate(product(fixture.ACTIONS, repeat=2)):
        rows = []
        for context, action in zip(fixture.CONTEXTS, actions):
            actual = scores[(action, context)]
            paid = meter.call("budget", fixture.budget, action, 1)
            net = actual["quality"]["joint"] - actual["common_fee"] - fixture.NU * paid["path_units"]
            rows.append({"context": context, "action": action, "net": net,
                         "actual_generation": actual["generation_identity"],
                         "gap_to_row_optimal": row_optima[context][1] - net})
        numerical = meter.call("pooled_ce", pooled, tuple(row["net"] for row in rows))
        row = {"policy_id": policy_id, "actions": actions, "rows": tuple(rows),
               "numerical_display": numerical,
               "counterfactual_scope": "reuses actually rendered complete action table; no new codec/model"}
        meter.snapshot("policy_" + str(policy_id), row)
        require(all(part["gap_to_row_optimal"] >= 0 for part in rows),
                "finite rowwise optimal dominance")
        table.append(row)
    best_actions = tuple(row_optima[c][0] for c in fixture.CONTEXTS)
    chosen = next(row for row in table if row["actions"] == best_actions)
    checked("finite_optimal_actions", best_actions == ("image", "video"),
            {"actions": best_actions, "policy_id": chosen["policy_id"],
             "all_nine_rows": tuple(table)})

    def analytic_bounds(actual_nets):
        lower = min(actual_nets["allocator"])
        means = {arm: sum(actual_nets[arm], Fraction(0)) / 2
                 for arm in ("none", "image", "video")}
        return {"allocator_real_CE_lower": lower, "fixed_real_CE_uppers": means,
                "gap_lower": lower - max(means.values()),
                "argument": "min<=CE<=mean for any eta>0; exact actual hard nets",
                "selected_arm": "allocator", "equal_cost_direct_tie": "direct_allocator"}

    nets = {arm: tuple(scores[(arm, c)]["net"] for c in fixture.CONTEXTS)
            for arm in fixture.ARMS}
    exact_order = meter.call("analytic_bounds", analytic_bounds, nets)
    checked("strict_global_order",
            exact_order["gap_lower"] == Fraction(1249, 16000) and
            nets["allocator"] == nets["direct_allocator"], exact_order)

    def owner_recheck(heads):
        from natural400_common import seal
        return seal("synthetic.image-video.constant-output.v1",
                    tuple(("modality" + str(m), row) for m, row in enumerate(heads)))
    current_owner = meter.call("owner_recheck", owner_recheck, owner["heads"])
    checked("anchor_unchanged", current_owner == owner["identity"],
            {"before": owner["identity"], "after": current_owner})
    return {
        "schema": "ndu.synthetic.modal-allocation.result.v1",
        "status": "complete_scientific_return_pending_external_success_gate",
        "owner_identity": owner["identity"], "registry": registry,
        "generation_manifest": seals,
        "actual_rows": tuple(scores[(arm, c)] for arm in fixture.ARMS for c in fixture.CONTEXTS),
        "five_actual_arm_summaries": summaries,
        "finite_paid_policy_table": tuple(table),
        "finite_optimal_actions": best_actions,
        "finite_optimal_policy_id": chosen["policy_id"],
        "exact_global_order": exact_order,
        "selected_arm": "allocator",
        "checks": tuple(evidence),
        "actual_generations": 10, "hard_payloads_read_back": 40,
        "actual_image_blocks": 4, "actual_video_blocks": 64,
        "physical_model_calls": 0, "C0_calls": 0, "bank_reads": 0, "eval_reads": 0,
        "scope": "only manufactured two-context output owner and fixed action table; no global network/Hepta/HIA/natural-generalization result",
    }
