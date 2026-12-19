"""Three-root Hildreth V1: soft step, persistent paired duals and box residual.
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


def nonnegative_two_block(g11, g12, g22, r1, r2, old1, old2):
    """Finite SPD NNQP candidates. None is numerical degeneracy, not infeasibility."""
    if not all(math.isfinite(v) for v in (g11, g12, g22, r1, r2, old1, old2)):
        return None
    if min(g11, g22) <= 0 or min(old1, old2) < 0:
        return None
    d1, d2 = math.sqrt(g11), math.sqrt(g22)
    rho = g12 / (d1*d2)
    determinant = (1-rho)*(1+rho)
    if not math.isfinite(determinant) or determinant <= 2**-40:
        return None
    candidates = [(old1, old2, "unchanged"), (0.0, 0.0, "origin"),
                  (max(0.0, r1/g11), 0.0, "first_edge"),
                  (0.0, max(0.0, r2/g22), "second_edge")]
    q1, q2 = r1/d1, r2/d2
    a1 = (q1-rho*q2)/(determinant*d1)
    a2 = (q2-rho*q1)/(determinant*d2)
    if min(a1, a2) >= 0 and math.isfinite(a1) and math.isfinite(a2):
        candidates.append((a1, a2, "interior"))
    scored = []
    for order, (a1, a2, label) in enumerate(candidates):
        terms = (0.5*g11*a1*a1, g12*a1*a2, 0.5*g22*a2*a2, -r1*a1, -r2*a2)
        if not all(math.isfinite(v) for v in terms):
            continue
        try:
            score = math.fsum(terms)
        except (OverflowError, ValueError):
            continue
        if math.isfinite(score):
            scored.append((score, order, a1, a2, label))
    if not scored:
        return None
    _score, _order, a1, a2, label = min(scored)
    return a1, a2, label, len(scored)


def sparse_text_candidate(original, views, targets, information, check):
    """Persistent dual blocks and box residual; finite generation only."""
    cpu_start, wall_start = time.process_time(), time.monotonic()
    center = original.double()
    work, residual = center.clone(), torch.zeros_like(center)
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
                groups.append((position, view_index, token, others, indices, z, squared))
                slot_rows[position][1] += 1
    codec.need(len(groups) == 369 and sum(len(x[3]) for x in groups) == 66027,
               "fixed complete rival shape")
    multipliers = [{} for _ in groups]
    counts = {"sweeps_completed": 0, "groups_visited": 0, "constraints_scanned": 0,
              "dual_block_visits": 0, "dual_block_changes": 0, "paired_block_solves": 0,
              "single_block_solves": 0, "degenerate_pair_fallbacks": 0,
              "box_projection_calls": 0, "nnqp_candidates_compared": 0,
              "active_multiplier_peak": 0, "active_multipliers": 0,
              "reconstruction_groups_completed": 0, "reconstruction_support_entries": 0}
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
        return work if reason in ("completed_fixed_sweeps", "stationary_complete_sweep") else None

    def set_multiplier(group, token, value):
        existed = token in multipliers[group]
        if value > 0:
            multipliers[group][token] = value
        else:
            multipliers[group].pop(token, None)
        counts["active_multipliers"] += int(value > 0)-int(existed)
        counts["active_multiplier_peak"] = max(counts["active_multiplier_peak"],
                                                counts["active_multipliers"])

    feature_words = [z.tolist() for z in features]
    distances = [[math.fsum((a-b)**2 for a, b in zip(zi, zj))
                  for zj in feature_words] for zi in feature_words]
    indexed = {}
    for index, (position, _view, token, _others, _indices, _z, _sq) in enumerate(groups):
        indexed.setdefault((position, token), []).append(index)
    partners = []
    for index, (position, view, token, others, _indices, _z, _sq) in enumerate(groups):
        reason = stop()
        if reason:
            return finish(reason)
        row = {}
        for rival in others:
            available = [j for j in indexed.get((position, rival), ())
                         if token in groups[j][3]]
            if available:
                row[rival] = min(available, key=lambda j: (distances[view][groups[j][1]], j))
        partners.append(row)
    completed_reason = "completed_fixed_sweeps"
    for _sweep in range(TEXT_SWEEPS):
        changed_before, pass_deficit = counts["dual_block_changes"], 0.0
        for group, (position, view, token, others, indices, z, squared) in enumerate(groups):
            reason = stop()
            if reason:
                return finish(reason)
            scores = torch.mv(work[position].index_select(0, indices), z).tolist()
            own = float(torch.dot(work[position, token], z))
            if not math.isfinite(own) or not all(math.isfinite(x) for x in scores):
                return finish("nonfinite_generation")
            deficits = [TEXT_GENERATION_MARGIN-own+score for score in scores]
            priorities = [(abs(g) if multipliers[group].get(r, 0.0) > 0 else max(g, 0.0),
                           -r, r, g) for r, g in zip(others, deficits)]
            priority, _tie, rival, deficit = max(priorities)
            counts["groups_visited"] += 1
            counts["constraints_scanned"] += len(others)
            row = slot_rows[position]
            row[2] += 1
            row[4] = max(row[4], max(0.0, max(deficits)))
            pass_deficit = max(pass_deficit, max(deficits))
            if priority == 0:
                continue
            counts["dual_block_visits"] += 1
            old1 = multipliers[group].get(rival, 0.0)
            partner = partners[group].get(rival)
            solved, old2, new2, z2 = None, 0.0, 0.0, None
            if partner is not None:
                _p, _v, _t, _o, _i, z2, squared2 = groups[partner]
                old2 = multipliers[partner].get(token, 0.0)
                other_gap = float(torch.dot(work[position, rival]-work[position, token], z2))
                g11, g22, g12 = 2*squared, 2*squared2, -2*float(torch.dot(z, z2))
                rhs1 = deficit+g11*old1+g12*old2
                rhs2 = TEXT_GENERATION_MARGIN-other_gap+g12*old1+g22*old2
                solved = nonnegative_two_block(g11, g12, g22, rhs1, rhs2, old1, old2)
            if solved is None:
                if partner is not None:
                    counts["degenerate_pair_fallbacks"] += 1
                partner, z2 = None, None
                new1 = max(0.0, old1+deficit/(2*squared))
                counts["single_block_solves"] += 1
            else:
                new1, new2, _branch, comparisons = solved
                counts["paired_block_solves"] += 1
                counts["nnqp_candidates_compared"] += comparisons
            if not math.isfinite(new1) or not math.isfinite(new2):
                return finish("nonfinite_generation")
            change = (new1-old1)*z
            if partner is not None:
                change = change-(new2-old2)*z2
            if new1 == old1 and (partner is None or new2 == old2):
                continue
            first_y = work[position, token]+residual[position, token]+change
            second_y = work[position, rival]+residual[position, rival]-change
            first, second = first_y.clamp(-4, 4), second_y.clamp(-4, 4)
            if not bool(torch.isfinite(first_y).all() and torch.isfinite(second_y).all()):
                return finish("nonfinite_generation")
            set_multiplier(group, rival, new1)
            if partner is not None:
                set_multiplier(partner, token, new2)
            work[position, token], work[position, rival] = first, second
            residual[position, token] = first_y-first
            residual[position, rival] = second_y-second
            counts["dual_block_changes"] += 1
            counts["box_projection_calls"] += 2
            row[3] += 1
        counts["sweeps_completed"] += 1
        if counts["dual_block_changes"] == changed_before and pass_deficit <= 0:
            completed_reason = "stationary_complete_sweep"
            break
    rebuilt = torch.zeros_like(center)
    commitment, c_terms = hashlib.sha256(), []
    for group, (position, view, token, _others, _indices, z, _squared) in enumerate(groups):
        reason = stop()
        if reason:
            return finish(reason)
        records = sorted(multipliers[group].items())
        if records:
            indices = torch.tensor([r for r, _v in records], dtype=torch.int64)
            coefficients = torch.tensor([v for _r, v in records], dtype=torch.float64)
            changes = coefficients[:, None]*z[None, :]
            rebuilt[position, token].add_(changes.sum(dim=0))
            rebuilt[position].index_add_(0, indices, -changes)
            own = float(torch.dot(center[position, token], z))
            others = torch.mv(center[position].index_select(0, indices), z).tolist()
            c_terms.extend(value*(TEXT_GENERATION_MARGIN-own+other)
                           for (_rival, value), other in zip(records, others))
            for rival, value in records:
                commitment.update(struct.pack("<HHHd", position, view, rival, value))
        counts["reconstruction_support_entries"] += len(records)
        counts["reconstruction_groups_completed"] += 1
    reason = stop()
    if reason:
        return finish(reason)
    if not bool(torch.isfinite(rebuilt).all()) or not all(math.isfinite(v) for v in c_terms):
        return finish("nonfinite_generation")
    drift = float((work-center+residual-rebuilt).abs().max())
    tolerance = 2**-32*(1+float(rebuilt.abs().max()))
    information["dual_reconstruction_max_abs_f64_bits"] = word(drift)
    information["dual_reconstruction_tolerance_f64_bits"] = word(tolerance)
    information["multiplier_support_sha256"] = commitment.hexdigest()
    codec.need(counts["reconstruction_support_entries"] == counts["active_multipliers"]
               <= min(66027, 2*counts["dual_block_changes"]), "retained multiplier support")
    if not math.isfinite(drift) or drift > tolerance:
        return finish("dual_reconstruction_drift")
    work = (center+rebuilt).clamp(-4, 4)
    edit = work-center
    squared = float((edit*edit).sum())
    dual_point = math.fsum(c_terms)+0.5*squared-float((rebuilt*edit).sum())
    if not math.isfinite(squared) or squared < 0 or not math.isfinite(dual_point):
        return finish("nonfinite_generation")
    information["generation_edit_norm_f64_bits"] = word(math.sqrt(squared))
    information["boxed_dual_f64_point_bits"] = word(dual_point)
    information["dual_reconstruction_completed"] = True
    information["dual_lower_bound_certified"] = False
    reason = stop()
    return finish(reason if reason else completed_reason)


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
        "schema": "post-soft-three-root-hildreth-v1",
        "method": "persistent-nnqp2-box-dykstra-v1",
        "dtype": "torch.float64", "gamma": "1/256", "generation_margin": "1/128",
        "combined_edit_radius": "8", "generation_ball_projection": False,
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
        "rival_tie_rule": "largest projected KKT residual, then smallest token ID",
        "partner_rule": "nearest F64 feature distance, then group index",
        "normalized_gram_determinant_floor": "1/1099511627776",
        "dual_reconstruction_relative_tolerance": "1/4294967296",
        "persistent_shared_multipliers": True, "persistent_box_residual": True,
        "active_multiplier_cap": 47232, "dual_reconstruction_group_cap": 369,
        "dual_reconstruction_support_cap": 47232, "dual_reconstruction_completed": False,
        "multiplier_values_saved": False, "dual_lower_bound_certified": False,
        "exact_floating_dual_invariant_claimed": False, "ball_projection_calls": 0,
        "solver_slot_columns": ["position", "active_views", "groups_visited",
                                "dual_block_changes", "maximum_observed_deficit_f64_bits"],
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
    repair["cost_scope"] = "post-soft probes, paired dual/box updates, reconstruction, exact F32 certificate and copy"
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

