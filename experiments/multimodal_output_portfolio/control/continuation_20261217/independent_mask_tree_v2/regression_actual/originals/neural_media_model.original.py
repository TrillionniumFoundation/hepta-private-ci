"""Three-root inequality V1 proposal: soft step, then finite sparse text repair.
Actual serialized finite-law and four-modality acceptance remain separate.
"""
import array
import copy
import hashlib
import math
import struct
import sys
import time

import torch
from torch import nn
from torch.nn import functional as TF

import neural_media_codecs as codec

DIMENSIONS = (16448, 3072, 16000, 12288)
PARAMETERS = 827123
FUSION = "typed-text-image-audio-video-4x768-to-4x4-v2"
SEED = 3126701
STEP = 1 / 8
SHAPES = [("adapter_w", (4, 4, 768)), ("adapter_b", (4, 4)),
          ("flow1_w", (32, 44)), ("flow1_b", (32,)),
          ("flow2_w", (16, 32)), ("flow2_b", (16,)),
          ("policy_w", (5, 22)), ("policy_b", (5,))]
SHAPES += [(f"head{m}_{kind}", (d, 16) if kind == "w" else (d,))
           for m, d in enumerate(DIMENSIONS) for kind in ("w", "b")]


def tensor_words(value):
    codec.need(value.dtype == torch.float32 and value.device.type == "cpu", "F32 CPU words")
    a = array.array("f", value.detach().contiguous().view(-1).tolist())
    codec.need(a.itemsize == 4, "four-byte float")
    if sys.byteorder != "little":
        a.byteswap()
    return a.tobytes()


class NeuralMedia(nn.Module):
    def __init__(self, static=False):
        super().__init__()
        self.static = bool(static)
        self.weights = nn.ParameterDict({
            name: nn.Parameter(torch.zeros(shape, dtype=torch.float32, device="cpu"))
            for name, shape in SHAPES
        })

    def initialized(self):
        generator = torch.Generator(device="cpu")
        generator.manual_seed(SEED)
        before = bytes(generator.get_state().tolist())
        with torch.no_grad():
            for name, _ in SHAPES:
                if name.endswith("_w") and name != "policy_w":
                    # Keep the V1 draw shapes/order; discard its 64 mask coefficients.
                    shape = (16, 772) if name == "adapter_w" else self.weights[name].shape
                    sample = 0.02 * torch.randn(
                        shape, generator=generator, dtype=torch.float32, device="cpu")
                    if name == "adapter_w":
                        sample = sample[:, :768].reshape(4, 4, 768)
                    self.weights[name].copy_(sample)
                    del sample
            self.weights["flow1_w"][:, 21:37].zero_()
            self.weights["head0_b"].reshape(64, 257)[:, 256] = 0.5
        after = bytes(generator.get_state().tolist())
        codec.need(sum(p.numel() for p in self.parameters()) == PARAMETERS, "parameter count")
        return {"seed": SEED, "generator_before_hex": before.hex(),
                "generator_after_hex": after.hex(), "data_sampling": False,
                "initial_fusion": FUSION, "parameters": PARAMETERS,
                "initializer_draw_plan": "V1 shapes/order; adapter row blocks, omit mask columns"}

    def linear(self, prefix, x):
        return TF.linear(x, self.weights[prefix + "_w"], self.weights[prefix + "_b"])

    def initial(self, embedding, mask):
        codec.need(tuple(embedding.shape) == (4, 768) and tuple(mask.shape) == (4,), "input shape")
        codec.need(bool(torch.all((mask == 0) | (mask == 1))) and float(mask.sum()) > 0, "mask")
        blocks = [torch.tanh(TF.linear(embedding[m], self.weights["adapter_w"][m],
                                     self.weights["adapter_b"][m])) * mask[m]
                  for m in range(4)]
        return torch.cat(blocks)

    def policy(self, h, remaining, mask):
        extra = h.new_tensor([remaining / 2, (2 - remaining) / 2])
        return torch.softmax(1.5 * torch.tanh(
            self.linear("policy", torch.cat((h, extra, mask)))), dim=0)

    def head(self, h, mode, innovation=0):
        codec.need(mode in (0, 1, 2, 3) and innovation in (-1, 0, 1), "head choice")
        delta = h.new_tensor([(2*i - 15) / 240 for i in range(16)])
        private = h if innovation == 0 else torch.tanh(h + innovation * delta)
        raw = self.linear(f"head{mode}", private)
        return raw.reshape(64, 257) if mode == 0 else torch.tanh(raw)

    def advance(self, h, action, observation, remaining, mask):
        action_word = h.new_tensor([int(i == action) for i in range(5)])
        budget_word = h.new_tensor([int(i == remaining) for i in range(3)])
        public = torch.zeros_like(observation) if self.static else observation
        x = torch.cat((h, action_word, public, budget_word, mask))
        return torch.tanh(self.linear("flow2", torch.tanh(self.linear("flow1", x))))

    def checkpoint(self):
        words, layout, offset = [], [], 0
        for name, shape in SHAPES:
            value = self.weights[name]
            codec.need(bool(torch.isfinite(value).all()) and float(value.abs().max()) <= 4,
                       "finite bounded parameters")
            raw = tensor_words(value)
            layout.append({"name": name, "shape": list(shape), "offset": offset, "bytes": len(raw)})
            words.append(raw)
            offset += len(raw)
        blob = b"".join(words)
        codec.need(len(blob) == 4 * PARAMETERS, "checkpoint size")
        return blob, {"layout": layout, "parameters": PARAMETERS, "initial_fusion": FUSION,
                      "static_output_feedback": self.static, "sha256": codec.digest(blob)}


def soft_feedback(mode, raw):
    if mode == 0:
        words = raw.new_tensor([i / 127.5 - 1 for i in range(256)] + [0.0])
        values = torch.softmax(raw, dim=-1) @ words
    else:
        values = raw
    means = [values[len(values)*k//15:len(values)*(k+1)//15].mean() for k in range(15)]
    return torch.stack(means + [raw.new_tensor(1.0)])


def soft_quality(mode, raw, target):
    values = target[1]
    if mode == 0:
        tokens = torch.tensor(list(values) + [256], dtype=torch.int64, device="cpu")
        loss = TF.cross_entropy(raw[:len(tokens)], tokens)
        return 1 / (1 + loss)
    expected = raw.new_tensor(values)
    expected = expected / 32768 if mode == 2 else expected / 127.5 - 1
    return (1 - ((raw - expected) ** 2).mean() / 4).clamp(0, 1)


def soft_partition(model, packets, factorized=False):
    def terminal(qualities, depth):
        q = torch.stack(qualities)
        charge = float(codec.fee(depth))
        if factorized:
            return torch.exp(charge - q).mean()
        return torch.exp(charge - (q.mean() + q.min()) / 2)

    def visit(h, qualities, remaining, mask, targets):
        depth = 2 - remaining
        if remaining == 0:
            return terminal(qualities, depth)
        p = model.policy(h, remaining, mask)
        result = p[4] * terminal(qualities, depth)
        for action in range(4):
            for sigma in (-1, 1):
                output = model.head(h, action, sigma)
                changed = list(qualities)
                changed[action] = soft_quality(action, output, targets[action])
                if remaining == 1:
                    child = terminal(changed, 2)
                else:
                    next_h = model.advance(h, action, soft_feedback(action, output),
                                           remaining - 1, mask)
                    child = visit(next_h, changed, remaining - 1, mask, targets)
                result = result + p[action] * child / 2
        return result

    values = []
    for packet in packets:
        h = model.initial(packet["embedding"], packet["mask"])
        qualities = [soft_quality(m, model.head(h, m), packet["targets"][m]) for m in range(4)]
        values.append(visit(h, qualities, 2, packet["mask"], packet["targets"]))
    return torch.stack(values).mean()


TEXT_MARGIN = 1 / 256
TEXT_EDIT_RADIUS = 8
TEXT_GENERATION_MARGIN = 1 / 128
TEXT_GENERATION_RADIUS = 8191 / 1024
TEXT_SWEEPS = 64
TEXT_SOLVER_CPU_SECONDS = 4
TEXT_SOLVER_WALL_SECONDS = 8
TEXT_VIEW_ORDER = (0, -1, 1)
TRAIN_ROOT_IDS = ("P06_02", "P09_01", "P14_03", "P08_25",
                  "P15_11", "P16_02", "P12_05", "P22_105")
TRAIN_TEXT_LENGTHS = (10, 14, 13, 9, 24, 21, 13, 11)


def f32_units(word):
    """Exact finite F32 value in integer units of 2^-149."""
    exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
    codec.need(exponent != 255, "finite F32 unit conversion")
    value = mantissa if exponent == 0 else ((1 << 23) + mantissa) << (exponent - 1)
    return -value if word >> 31 else value


def text_probe(model, views, targets, check):
    """Actual three-view F32 heads; targets are used only by the certificate."""
    rows, all_passed, compared = [], True, 0
    for view_index, (packet_index, sigma, h, _private) in enumerate(views):
        check()
        target = targets[packet_index]
        logits = model.head(h, 0, sigma)
        codec.need(tuple(logits.shape) == (64, 257) and logits.dtype == torch.float32
                   and bool(torch.isfinite(logits).all()), "whole finite F32 text head")
        raw = tensor_words(logits)
        words = struct.unpack("<16448I", raw)
        state, minimum = (0, 0, 0), None
        for position, token in enumerate((*target, 256)):
            allowed = codec.utf8_allowed(position, state)
            codec.need(token in allowed, "fixed training target has a legal prefix")
            own = f32_units(words[257 * position + token])
            competitors = [f32_units(words[257 * position + other])
                           for other in allowed if other != token]
            codec.need(competitors, "nontrivial fixed target margin")
            gap = own - max(competitors)
            minimum = gap if minimum is None else min(minimum, gap)
            compared += len(competitors)
            if token != 256:
                state = codec.utf8_step(state, token)
        tokens = codec.utf8_tokens(row.tolist() for row in logits)
        payload = codec.emit(0, tokens)
        decoded = codec.decode(0, payload)
        codec.need(codec.output_complete(0, decoded), "actual root text is structurally complete")
        matched = payload == target
        rows.append([view_index, codec.digest(raw), payload.hex(), codec.digest(payload),
                     str(minimum), matched])
        all_passed = all_passed and minimum >= (1 << 141) and matched
    codec.need(compared == 66027 and len(rows) == 24, "fixed 369 anchors / 66027 competitors")
    return rows, all_passed


def sparse_text_candidate(original, views, targets, information, check):
    """Finite deterministic projections; neither QP optimality nor infeasibility proof."""
    cpu_start, wall_start = time.process_time(), time.monotonic()
    work = original.double().clone()
    center = original.double()
    slot_rows = [[p, 0, 0, 0, 0.0] for p in range(25)]
    groups, table = [], []
    for target in targets:
        state, entries = (0, 0, 0), []
        for position, token in enumerate((*target, 256)):
            allowed = codec.utf8_allowed(position, state)
            codec.need(token in allowed, "fixed target-prefix constraint")
            others = tuple(j for j in allowed if j != token)
            entries.append((token, others, torch.tensor(others, dtype=torch.int64)))
            if token != 256:
                state = codec.utf8_step(state, token)
        table.append(entries)
    features = [torch.cat((private, private.new_ones(1))).double()
                for _packet, _sigma, _h, private in views]
    for position in range(25):
        check()
        for view_index, (packet_index, _sigma, _h, _private) in enumerate(views):
            if position < len(table[packet_index]):
                token, others, indices = table[packet_index][position]
                z = features[view_index]
                squared = float(torch.dot(z, z))
                codec.need(math.isfinite(squared) and 1 <= squared <= 17,
                           "finite augmented feature norm")
                groups.append((position, token, others, indices, z, squared))
                slot_rows[position][1] += 1
    codec.need(len(groups) == 369 and sum(len(x[2]) for x in groups) == 66027,
               "fixed sparse constraint shape")
    counts = {"sweeps_completed": 0, "groups_visited": 0, "constraints_scanned": 0,
              "halfspace_updates": 0, "box_projection_calls": 0,
              "ball_checks": 0, "ball_rescales": 0}
    word = lambda x: struct.pack(">d", float(x)).hex()

    def stop():
        check()
        if time.process_time()-cpu_start >= TEXT_SOLVER_CPU_SECONDS:
            return "solver_cpu_budget"
        if time.monotonic()-wall_start >= TEXT_SOLVER_WALL_SECONDS:
            return "solver_wall_budget"
        return None

    def finish(reason):
        information.update(counts)
        information["solver_stop"] = reason
        information["solver_slots"] = [row[:4]+[word(row[4])] for row in slot_rows]
        information["solver_cpu_seconds_f64_bits"] = word(time.process_time()-cpu_start)
        information["solver_wall_seconds_f64_bits"] = word(time.monotonic()-wall_start)
        return work if reason == "completed_fixed_sweeps" else None

    for _sweep in range(TEXT_SWEEPS):
        for position, token, others, indices, z, squared in groups:
            reason = stop()
            if reason:
                return finish(reason)
            scores = torch.mv(work[position].index_select(0, indices), z).tolist()
            own = float(torch.dot(work[position, token], z))
            if not math.isfinite(own) or not all(math.isfinite(x) for x in scores):
                return finish("nonfinite_generation")
            highest, rival = max(zip(scores, others), key=lambda pair: (pair[0], -pair[1]))
            deficit = TEXT_GENERATION_MARGIN - (own-highest)
            counts["groups_visited"] += 1
            counts["constraints_scanned"] += len(others)
            row = slot_rows[position]
            row[2] += 1
            row[4] = max(row[4], max(0.0, deficit))
            if deficit > 0:
                direction = (deficit/(2*squared))*z
                work[position, token].add_(direction).clamp_(-4, 4)
                work[position, rival].sub_(direction).clamp_(-4, 4)
                counts["halfspace_updates"] += 1
                counts["box_projection_calls"] += 2
                row[3] += 1
        reason = stop()
        if reason:
            return finish(reason)
        difference = work-center
        norm_squared = float((difference*difference).sum())
        if not math.isfinite(norm_squared) or norm_squared < 0:
            return finish("nonfinite_generation")
        counts["ball_checks"] += 1
        if norm_squared > TEXT_GENERATION_RADIUS**2:
            work = (center + (TEXT_GENERATION_RADIUS/math.sqrt(norm_squared))*difference).clamp(-4, 4)
            counts["ball_rescales"] += 1
            counts["box_projection_calls"] += 1
        counts["sweeps_completed"] += 1
    reason = stop()
    if reason:
        return finish(reason)
    information["generation_edit_norm_f64_bits"] = word(torch.linalg.vector_norm(work-center))
    return finish("completed_fixed_sweeps")


def repair_text_roots(candidate, packets, check):
    """One train-only three-root-view candidate, then exact actual certification."""
    codec.need(len(packets) == 8
               and tuple(p["video_id"] for p in packets) == TRAIN_ROOT_IDS
               and all(p["split"] == "train" for p in packets), "fixed training roots only")
    targets = [bytes(p["targets"][0][1]) for p in packets]
    codec.need(tuple(map(len, targets)) == TRAIN_TEXT_LENGTHS
               and all(p["targets"][0][0] for p in packets)
               and all(all(v < 128 for v in target) for target in targets),
               "fixed ASCII training targets; output language remains full UTF-8")
    features, views, roots = [], [], []
    for packet, target in zip(packets, targets):
        check()
        h = candidate.initial(packet["embedding"], packet["mask"]).detach()
        codec.need(tuple(h.shape) == (16,) and h.dtype == torch.float32
                   and bool(torch.isfinite(h).all()), "finite frozen post-soft root")
        features.append(h)
        roots.append([packet["video_id"], codec.digest(tensor_words(h)),
                      codec.digest(target), len(target)])
        delta = h.new_tensor([(2*i-15)/240 for i in range(16)])
        for sigma in TEXT_VIEW_ORDER:
            private = h if sigma == 0 else torch.tanh(h+sigma*delta)
            views.append((len(features)-1, sigma, h, private.detach()))
    before, before_passed = text_probe(candidate, views, targets, check)
    information = {
        "schema": "post-soft-three-root-margin-inequality-v1",
        "method": "cyclic-most-violated-halfspace-box-ball-v1",
        "dtype": "torch.float64", "gamma": "1/256", "generation_margin": "1/128",
        "combined_edit_radius": "8", "generation_radius": "8191/1024",
        "radius_is_new_proposal_parameter": True, "old_step_applies_to_soft_part_only": True,
        "full_inequality_qp_minimum_claimed": False, "infeasibility_claimed": False,
        "f32_edit_minimum_claimed": False, "root_scope": "eight train roots x (0,-1,+1)",
        "anchors": 369, "legal_competitors_per_probe": 66027, "slots": 25,
        "view_order": list(TEXT_VIEW_ORDER),
        "root_columns": ["video_id", "base_h_f32_sha256", "target_sha256", "target_bytes"],
        "roots": roots,
        "view_columns": ["packet_index", "innovation", "private_feature_f32_sha256"],
        "views": [[i, sigma, codec.digest(tensor_words(private))]
                  for i, sigma, _h, private in views],
        "probe_columns": ["view_index", "head_f32_sha256", "payload_hex", "payload_sha256",
                          "minimum_margin_integer_units_2pow_minus149", "target_equal"],
        "before": before, "before_certified": before_passed, "after": [],
        "probe_whole_finite_head_required": True,
        "root_initial_calls": 8, "root_head_calls": 24, "root_byte_decodes": 24,
        "private_feature_views_constructed": 24, "lstsq_calls": 0,
        "sweep_cap": 64, "group_cap": 23616, "constraint_scan_cap": 4225728,
        "solver_cpu_cap_seconds": 4, "solver_wall_cap_seconds": 8,
        "solver_caps_are_cooperative_and_share_outer_deadline": True,
        "solver_order": "position, packet order, innovation (0,-1,+1)",
        "rival_tie_rule": "largest F64 logit, then smallest token ID",
        "solver_slot_columns": ["position", "active_views", "groups_visited",
                                "halfspace_updates", "maximum_projected_deficit_f64_bits"],
        "solver_slots": [], "applied": False, "fallback": "unchanged soft candidate",
        "actual_tree_evaluations_added": 0, "evaluation_targets_used": False,
        "soft_checkpoint_saved": False, "external_radius_replay_from_final_checkpoint_alone": False,
        "external_full_margin_replay_from_hashes_alone": False,
        "parameter_word_layout": "64x257x17: 16 weights then bias",
    }
    combined = torch.cat((candidate.weights["head0_w"].reshape(64, 257, 16),
                          candidate.weights["head0_b"].reshape(64, 257, 1)), dim=2)
    codec.need(bool(torch.isfinite(combined).all()) and float(combined.abs().max()) <= 4,
               "bounded soft text parameters")
    information["soft_text_parameter_sha256"] = codec.digest(tensor_words(combined))
    generated = sparse_text_candidate(combined[:25], views, targets, information, check)
    if generated is None:
        information["rejection"] = information["solver_stop"]
        return candidate, information
    tentative = combined.clone()
    tentative[:25] = generated.to(torch.float32)
    bounded = bool(torch.isfinite(tentative).all()) and float(tentative.abs().max()) <= 4
    information["all_parameters_in_box"] = bounded
    if not bounded:
        information["rejection"] = "F32 parameter box; no post-certificate clamp"
        return candidate, information
    codec.need(torch.equal(tentative[25:], combined[25:]), "unmodified text parameter tail")
    old_raw, new_raw = tensor_words(combined[:25]), tensor_words(tentative[:25])
    squared, count = 0, 0
    for old, new in zip(struct.iter_unpack("<I", old_raw), struct.iter_unpack("<I", new_raw)):
        if count % 4096 == 0:
            check()
        change = f32_units(new[0])-f32_units(old[0])
        squared += change*change
        count += 1
    codec.need(count == 25*257*17, "all changed-slot F32 words checked")
    information["edit_squared_integer_units_2pow_minus298"] = str(squared)
    information["radius_squared_integer_bound"] = str((TEXT_EDIT_RADIUS**2) << 298)
    information["edited_words_compared"] = count
    information["unchanged_tail_exact"] = True
    information["radius_passed_exact_f32"] = squared <= ((TEXT_EDIT_RADIUS**2) << 298)
    information["trial_text_parameter_sha256"] = codec.digest(tensor_words(tentative))
    if not information["radius_passed_exact_f32"]:
        information["rejection"] = "combined exact F32 head edit exceeds radius"
        return candidate, information
    check()
    trial = copy.deepcopy(candidate)
    trial.weights["head0_w"].copy_(tentative[:, :, :16].reshape(16448, 16))
    trial.weights["head0_b"].copy_(tentative[:, :, 16].reshape(16448))
    codec.need(all(torch.equal(trial.weights[name], candidate.weights[name])
                   for name, _ in SHAPES if name not in ("head0_w", "head0_b")),
               "all nontext parameters unchanged from soft candidate")
    for packet, frozen in zip(packets, features):
        check()
        fresh = trial.initial(packet["embedding"], packet["mask"])
        information["root_initial_calls"] += 1
        codec.need(torch.equal(fresh, frozen), "root features unchanged by head-only repair")
    after, passed = text_probe(trial, views, targets, check)
    information["root_head_calls"] += 24
    information["root_byte_decodes"] += 24
    information["after"], information["after_certified"] = after, passed
    if not passed:
        information["rejection"] = "actual F32 legal margin or decoded target mismatch"
        return candidate, information
    information["applied"] = True
    information["fallback"] = None
    information["nontext_parameters_unchanged"] = True
    information["certified_retained_text_paths_per_context"] = 57
    information["root_certificate_is_not_full_tree_acceptance"] = True
    return trial, information


def propose(model, training_packets, factorized=False, *, check):
    codec.need(len(training_packets) == 8, "eight fixed training packets")
    loss = soft_partition(model, training_packets, factorized)
    codec.need(bool(torch.isfinite(loss)), "finite surrogate")
    parameters = [model.weights[name] for name, _ in SHAPES]
    gradients = torch.autograd.grad(loss, parameters, create_graph=False)
    codec.need(all(bool(torch.isfinite(g).all()) for g in gradients), "finite full gradient")
    squared = sum(float((g.double() ** 2).sum()) for g in gradients)
    codec.need(math.isfinite(squared) and squared >= 0, "finite gradient norm")
    norm = math.sqrt(squared)
    scale = STEP / max(1.0, norm)
    candidate = copy.deepcopy(model)
    summary, accumulator = [], hashlib.sha256()
    with torch.no_grad():
        for (name, _), gradient in zip(SHAPES, gradients):
            raw = tensor_words(gradient)
            accumulator.update(name.encode("ascii") + b"\0" + raw)
            summary.append({"name": name, "gradient_sha256": codec.digest(raw),
                            "gradient_bytes": len(raw)})
            candidate.weights[name].sub_(scale * gradient).clamp_(-4, 4)
        if candidate.static:
            candidate.weights["flow1_w"][:, 21:37].zero_()
    check()
    repair_cpu, repair_wall = time.process_time(), time.monotonic()
    with torch.no_grad():
        candidate, repair = repair_text_roots(candidate, training_packets, check)
    repair_cpu, repair_wall = time.process_time()-repair_cpu, time.monotonic()-repair_wall
    check()
    word = lambda v: struct.pack(">d", float(v)).hex()
    repair["total_repair_cpu_seconds_f64_bits"] = word(repair_cpu)
    repair["total_repair_wall_seconds_f64_bits"] = word(repair_wall)
    repair["repair_cost_included_in_worker_total"] = True
    repair["cost_scope"] = "post-soft three-view probes, bounded sparse projections, exact F32 certificate and copy"
    return candidate, {
        "objective": "continuous-soft-policy-factorized" if factorized
                     else "continuous-soft-policy-joint",
        "surrogate_value_f64_bits": word(loss.detach()),
        "gradient_l2_f64_bits": word(norm), "scale_f64_bits": word(scale),
        "step": "1/8", "global_norm_cap": "1/1", "parameter_clip": ["-4", "4"],
        "gradient_commitment_sha256": accumulator.hexdigest(),
        "gradient_blocks": summary, "full_gradient_arrays_saved": False,
        "actual_serialized_objective_gradient_claimed": False,
        "self_normalized_ratio_gradient": False,
        "soft_step_metadata_scope": "pre-repair candidate only",
        "nominal_soft_step_and_new_edit_radius": ["1/8", "8"],
        "total_proposal_norm_certified": False,
        "root_text_repair": repair,
    }

