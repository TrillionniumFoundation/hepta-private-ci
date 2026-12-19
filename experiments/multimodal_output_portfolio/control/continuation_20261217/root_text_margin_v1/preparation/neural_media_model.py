"""Root-margin V1 proposal: original soft step, then bounded training-root text repair.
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
TEXT_RCOND = 2 ** -40
TEXT_DRIVER = "gelsd"
TRAIN_ROOT_IDS = ("P06_02", "P09_01", "P14_03", "P08_25",
                  "P15_11", "P16_02", "P12_05", "P22_105")
TRAIN_TEXT_LENGTHS = (10, 14, 13, 9, 24, 21, 13, 11)


def f32_units(word):
    """Exact finite F32 value in integer units of 2^-149."""
    exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
    codec.need(exponent != 255, "finite F32 unit conversion")
    value = mantissa if exponent == 0 else ((1 << 23) + mantissa) << (exponent - 1)
    return -value if word >> 31 else value


def text_probe(model, packets, features, targets, check):
    """Actual F32 root heads and target-free decoding; targets only check margins."""
    rows, all_passed, compared = [], True, 0
    for packet, h, target in zip(packets, features, targets):
        check()
        logits = model.head(h, 0)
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
        passed = minimum >= (1 << 141) and matched
        rows.append({"video_id": packet["video_id"], "target_sha256": codec.digest(target),
                     "root_h_f32_sha256": codec.digest(tensor_words(h)),
                     "head_f32_sha256": codec.digest(raw),
                     "payload_hex": payload.hex(), "payload_sha256": codec.digest(payload),
                     "target_equal": matched, "finite_entire_head": True,
                     "minimum_margin_integer_units_2pow_minus149": str(minimum),
                     "margin_at_least_1_over_256": minimum >= (1 << 141)})
        all_passed = all_passed and passed
    codec.need(compared == 22009 and len(rows) == 8, "fixed 123 anchors / 22009 competitors")
    return rows, all_passed


def repair_text_roots(candidate, packets, check):
    """One fixed post-soft proposal; no evaluation targets or actual-tree search."""
    codec.need(len(packets) == 8
               and tuple(p["video_id"] for p in packets) == TRAIN_ROOT_IDS
               and all(p["split"] == "train" for p in packets), "fixed training roots only")
    targets = [bytes(p["targets"][0][1]) for p in packets]
    codec.need(tuple(map(len, targets)) == TRAIN_TEXT_LENGTHS
               and all(p["targets"][0][0] for p in packets), "fixed target lengths")
    for target in targets:
        target.decode("utf-8", "strict")
    features = []
    for packet in packets:
        check()
        h = candidate.initial(packet["embedding"], packet["mask"]).detach()
        codec.need(tuple(h.shape) == (16,) and h.dtype == torch.float32
                   and bool(torch.isfinite(h).all()), "finite frozen post-soft root")
        features.append(h)
    word = lambda value: struct.pack(">d", float(value)).hex()
    before, before_passed = text_probe(candidate, packets, features, targets, check)
    information = {
        "schema": "post-soft-frozen-root-text-margin-v1",
        "driver": TEXT_DRIVER, "dtype": "torch.float64", "rcond": "1/1099511627776",
        "gamma": "1/256", "equality_target_logit": "1/128", "combined_edit_radius": "8",
        "radius_is_new_proposal_parameter": True, "old_step_applies_to_soft_part_only": True,
        "full_inequality_qp_minimum_claimed": False, "f32_edit_minimum_claimed": False,
        "root_scope": "eight train roots, innovation=0, post-soft features",
        "anchors": 123, "legal_competitors_per_probe": 22009, "slots": 25,
        "before": before, "before_certified": before_passed, "after": [],
        "lstsq_calls": 0, "root_initial_calls": 8, "root_head_calls": 8,
        "root_byte_decodes": 8, "solver_slots": [], "applied": False,
        "fallback": "unchanged soft candidate", "actual_tree_evaluations_added": 0,
        "evaluation_targets_used": False, "soft_checkpoint_saved": False,
        "external_radius_replay_from_final_checkpoint_alone": False,
    }
    combined = torch.cat((candidate.weights["head0_w"].reshape(64, 257, 16),
                          candidate.weights["head0_b"].reshape(64, 257, 1)), dim=2)
    codec.need(bool(torch.isfinite(combined).all()) and float(combined.abs().max()) <= 4,
               "bounded soft text parameters")
    tentative = combined.clone()
    information["parameter_word_layout"] = "64x257x17: 16 weights then bias"
    information["soft_text_parameter_sha256"] = codec.digest(tensor_words(combined))
    full_rank, finite_solution = True, True
    for position in range(25):
        check()
        active = [i for i, target in enumerate(targets) if position <= len(target)]
        z = torch.stack([torch.cat((features[i], features[i].new_ones(1)))
                         for i in active]).double()
        original = combined[position].double()
        desired = torch.zeros((len(active), 257), dtype=torch.float64, device="cpu")
        for row, i in enumerate(active):
            token = targets[i][position] if position < len(targets[i]) else 256
            desired[row, token] = 2 * TEXT_MARGIN
        rhs = desired - z @ original.T
        solver_cpu, solver_wall = time.process_time(), time.monotonic()
        solved = torch.linalg.lstsq(z, rhs, rcond=TEXT_RCOND, driver=TEXT_DRIVER)
        solver_cpu, solver_wall = time.process_time()-solver_cpu, time.monotonic()-solver_wall
        information["lstsq_calls"] += 1
        check()
        finite = bool(torch.isfinite(solved.solution).all()) and bool(torch.isfinite(solved.singular_values).all())
        rank = int(solved.rank.item())
        finite_solution = finite_solution and finite
        full_rank = full_rank and rank == len(active)
        slot = {"position": position, "active_roots": active, "rank": rank,
                "full_row_rank": rank == len(active), "finite_solution": finite,
                "solver_cpu_seconds_f64_bits": word(solver_cpu),
                "solver_wall_seconds_f64_bits": word(solver_wall),
                "singular_values_f64_bits": [word(x) for x in solved.singular_values.tolist()]}
        if finite:
            residual = z @ solved.solution - rhs
            codec.need(bool(torch.isfinite(residual).all()), "finite equality residual")
            slot["max_abs_equality_residual_f64_bits"] = word(residual.abs().max())
            tentative[position] = (original + solved.solution.T).to(torch.float32)
        information["solver_slots"].append(slot)
    information["all_slots_full_row_rank"] = full_rank
    information["all_solutions_finite"] = finite_solution
    if not full_rank or not finite_solution:
        information["rejection"] = "fixed rank or finite-solution requirement"
        return candidate, information
    bounded = bool(torch.isfinite(tentative).all()) and float(tentative.abs().max()) <= 4
    information["all_parameters_in_box"] = bounded
    if not bounded:
        information["rejection"] = "F32 parameter box; no clamp"
        return candidate, information
    codec.need(torch.equal(tentative[25:], combined[25:]), "unmodified text parameter tail")
    old_raw, new_raw = tensor_words(combined[:25]), tensor_words(tentative[:25])
    squared, count = 0, 0
    for old, new in zip(struct.iter_unpack("<I", old_raw), struct.iter_unpack("<I", new_raw)):
        if count % 4096 == 0:
            check()
        change = f32_units(new[0]) - f32_units(old[0])
        squared += change * change
        count += 1
    codec.need(count == 25 * 257 * 17, "all changed-slot F32 words checked")
    information["edit_squared_integer_units_2pow_minus298"] = str(squared)
    information["radius_squared_integer_bound"] = str((TEXT_EDIT_RADIUS ** 2) << 298)
    information["edited_words_compared"] = count
    information["unchanged_tail_exact"] = True
    information["radius_passed_exact_f32"] = squared <= ((TEXT_EDIT_RADIUS ** 2) << 298)
    information["trial_text_parameter_sha256"] = codec.digest(tensor_words(tentative))
    if not information["radius_passed_exact_f32"]:
        information["rejection"] = "combined exact F32 head edit exceeds new radius"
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
    after, passed = text_probe(trial, packets, features, targets, check)
    information["root_head_calls"] += 8
    information["root_byte_decodes"] += 8
    information["after"], information["after_certified"] = after, passed
    if not passed:
        information["rejection"] = "actual F32 legal margin or decoded target mismatch"
        return candidate, information
    information["applied"] = True
    information["fallback"] = None
    information["nontext_parameters_unchanged"] = True
    information["exact_root_target_paths_per_context"] = 43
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
    repair["cost_scope"] = "post-soft root probes, solves, exact F32 certificate and copy"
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

