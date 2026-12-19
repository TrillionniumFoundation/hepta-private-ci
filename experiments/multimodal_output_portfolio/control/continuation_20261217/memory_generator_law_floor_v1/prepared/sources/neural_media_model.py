"""Policy-fixed generator continuation V1 over the reviewed Hildreth V2 kernel.
The legacy initializer/propose default remain defined; this successor loads full bytes.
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
POLICY_NAMES = ("policy_w", "policy_b")
GENERATOR_SHAPES = tuple((name, shape) for name, shape in SHAPES if name not in POLICY_NAMES)
GENERATOR_PARAMETERS = 827008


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


def policy_words(model):
    return b"".join(tensor_words(model.weights[name]) for name in POLICY_NAMES)


def from_checkpoint(raw, layout):
    """Exact finite F32 words; no pickle, initializer, sampling, or optimizer state."""
    codec.need(type(raw) is bytes and len(raw) == 4*PARAMETERS and type(layout) is dict,
               "complete F32 checkpoint and explicit layout")
    rows, offset = [], 0
    for name, shape in SHAPES:
        size = 4*math.prod(shape)
        rows.append({"name": name, "shape": list(shape), "offset": offset, "bytes": size})
        offset += size
    codec.need(layout == {"layout": rows, "parameters": PARAMETERS, "initial_fusion": FUSION,
                         "static_output_feedback": False, "sha256": codec.digest(raw)},
               "exact nonstatic selected checkpoint layout")
    model = NeuralMedia(static=False)
    with torch.no_grad():
        for row in rows:
            values = array.array("f")
            values.frombytes(raw[row["offset"]:row["offset"]+row["bytes"]])
            codec.need(values.itemsize == 4, "F32 host array")
            if sys.byteorder != "little":
                values.byteswap()
            codec.need(all(math.isfinite(x) and abs(x) <= 4 for x in values),
                       "finite bounded loaded parameter words")
            model.weights[row["name"]].copy_(torch.tensor(
                values.tolist(), dtype=torch.float32, device="cpu").reshape(tuple(row["shape"])))
    for name in POLICY_NAMES:
        model.weights[name].requires_grad_(False)
    rebuilt, rebuilt_layout = model.checkpoint()
    codec.need(rebuilt == raw and rebuilt_layout == layout and len(policy_words(model)) == 460
               and sum(model.weights[name].numel() for name, _ in GENERATOR_SHAPES)
                   == GENERATOR_PARAMETERS, "full byte roundtrip and frozen policy partition")
    return model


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


def soft_partition(model, packets, factorized=False, *, text_route="current-h-v1"):
    codec.need(type(text_route) is str and text_route in
               ("current-h-v1", "text-initial-memory-v1"), "explicit surrogate text route")
    def terminal(qualities, depth):
        q = torch.stack(qualities)
        charge = float(codec.fee(depth))
        if factorized:
            return torch.exp(charge - q).mean()
        return torch.exp(charge - (q.mean() + q.min()) / 2)

    def visit(h, c, qualities, remaining, mask, targets):
        depth = 2 - remaining
        if remaining == 0:
            return terminal(qualities, depth)
        p = model.policy(h, remaining, mask)
        result = p[4] * terminal(qualities, depth)
        for action in range(4):
            for sigma in (-1, 1):
                decoder_state = c if action == 0 and text_route == "text-initial-memory-v1" else h
                output = model.head(decoder_state, action, sigma)
                changed = list(qualities)
                changed[action] = soft_quality(action, output, targets[action])
                if remaining == 1:
                    child = terminal(changed, 2)
                else:
                    next_h = model.advance(h, action, soft_feedback(action, output),
                                           remaining - 1, mask)
                    child = visit(next_h, c, changed, remaining - 1, mask, targets)
                result = result + p[action] * child / 2
        return result

    values = []
    for packet in packets:
        h = model.initial(packet["embedding"], packet["mask"])
        c = h  # Preserve the initial-state autograd graph; no detach or copied payload.
        qualities = [soft_quality(m, model.head(h, m), packet["targets"][m]) for m in range(4)]
        values.append(visit(h, c, qualities, 2, packet["mask"], packet["targets"]))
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
    """Wavefront across independent slots; persistent per-slot dual and box state."""
    cpu_start, wall_start = time.process_time(), time.monotonic()
    center = original.double()
    work, residual = center.clone(), torch.zeros_like(center)
    slot_rows = [[p, 0, 0, 0, 0.0] for p in range(25)]
    groups, table = [], []
    counts = {"sweeps_completed": 0, "groups_visited": 0, "constraints_scanned": 0,
              "dual_block_visits": 0, "dual_block_changes": 0, "paired_block_solves": 0,
              "single_block_solves": 0, "degenerate_pair_fallbacks": 0,
              "box_projection_calls": 0, "nnqp_candidates_compared": 0,
              "active_multiplier_peak": 0, "active_multipliers": 0,
              "reconstruction_groups_completed": 0, "reconstruction_support_entries": 0,
              "slot_batch_calls": 0, "slot_batches_scored": 0, "batched_score_words": 0,
              "max_batch_size": 0, "geometry_dot_calls": 0}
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

    def count_multiplier(old, new):
        counts["active_multipliers"] += int(new > 0)-int(old > 0)
        counts["active_multiplier_peak"] = max(counts["active_multiplier_peak"],
                                                counts["active_multipliers"])

    information["solver_stage"] = "setup"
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
    squared_features = []
    for z in features:
        value = float(torch.dot(z, z))
        counts["geometry_dot_calls"] += 1
        codec.need(math.isfinite(value) and 1 <= value <= 17,
                   "finite augmented feature norm")
        squared_features.append(value)
    for position in range(25):
        check()
        for view_index, (packet_index, _sigma, _h, _private) in enumerate(views):
            if position < len(table[packet_index]):
                token, others, indices = table[packet_index][position]
                groups.append((position, view_index, token, others, indices,
                               features[view_index], squared_features[view_index]))
                slot_rows[position][1] += 1
    codec.need(len(groups) == 369 and sum(len(x[3]) for x in groups) == 66027,
               "fixed complete rival shape")
    multipliers = torch.zeros((len(groups), 257), dtype=torch.float64)
    legal_cache, legal_sets = {}, []
    for _position, _view, _token, others, _indices, _z, _sq in groups:
        if others not in legal_cache:
            legal_cache[others] = frozenset(others)
        legal_sets.append(legal_cache[others])
    allowed = torch.tensor([[r in legal for r in range(257)] for legal in legal_sets],
                           dtype=torch.bool)
    feature_words = [z.tolist() for z in features]
    distances = [[math.fsum((a-b)**2 for a, b in zip(zi, zj))
                  for zj in feature_words] for zi in feature_words]
    gram = [[0.0]*24 for _ in range(24)]
    for first in range(24):
        reason = stop()
        if reason:
            return finish(reason)
        gram[first][first] = squared_features[first]
        for second in range(first+1, 24):
            value = float(torch.dot(features[first], features[second]))
            counts["geometry_dot_calls"] += 1
            if not math.isfinite(value):
                return finish("nonfinite_generation")
            gram[first][second] = gram[second][first] = value
    indexed = {}
    for index, (position, _view, token, _others, _indices, _z, _sq) in enumerate(groups):
        indexed.setdefault(position, {}).setdefault(token, []).append(index)
    partners = []
    for index, (position, view, token, _others, _indices, _z, _sq) in enumerate(groups):
        reason = stop()
        if reason:
            return finish(reason)
        row = {}
        for rival, candidates in indexed[position].items():
            if rival not in legal_sets[index]:
                continue
            available = [j for j in candidates if token in legal_sets[j]]
            if available:
                row[rival] = min(available, key=lambda j: (distances[view][groups[j][1]], j))
        partners.append(row)
    feature_matrix = torch.stack(features)
    token_axis = torch.arange(257, dtype=torch.int64)
    batches = []
    for view in range(24):
        ids = [g for g, item in enumerate(groups) if item[1] == view]
        positions = [groups[g][0] for g in ids]
        codec.need(len(positions) == len(set(positions)) and len(ids) <= 25,
                   "one independent group per slot in a wavefront")
        gi = torch.tensor(ids, dtype=torch.int64)
        pi = torch.tensor(positions, dtype=torch.int64)
        ti = torch.tensor([groups[g][2] for g in ids], dtype=torch.int64)
        batches.append((view, ids, gi, pi, ti, allowed.index_select(0, gi)))
    codec.need(sum(len(x[1]) for x in batches) == 369, "complete wavefront coverage")
    information["setup_cpu_seconds_f64_bits"] = word(time.process_time()-cpu_start)
    information["setup_wall_seconds_f64_bits"] = word(time.monotonic()-wall_start)
    information["solver_stage"] = "sweeps"
    completed_reason = "completed_fixed_sweeps"
    for _sweep in range(TEXT_SWEEPS):
        changed_before, pass_deficit = counts["dual_block_changes"], 0.0
        for view, ids, gi, pi, ti, valid in batches:
            reason = stop()
            if reason:
                return finish(reason)
            count = len(ids)
            counts["slot_batch_calls"] += 1
            counts["max_batch_size"] = max(counts["max_batch_size"], count)
            counts["batched_score_words"] += count*257
            z_batch = features[view].expand(count, 17)
            scores = torch.bmm(work.index_select(0, pi), z_batch.unsqueeze(2)).squeeze(2)
            own = scores.gather(1, ti[:, None]).squeeze(1)
            if not bool(torch.isfinite(scores).all()):
                return finish("nonfinite_generation")
            deficits = TEXT_GENERATION_MARGIN-own[:, None]+scores
            selected_lambdas = multipliers.index_select(0, gi)
            priorities = torch.where(selected_lambdas > 0, deficits.abs(), deficits.clamp_min(0))
            priorities = priorities.masked_fill(~valid, -1.0)
            maximum = priorities.max(dim=1).values
            rivals = torch.where(priorities == maximum[:, None], token_axis[None, :],
                                 257).min(dim=1).values
            selected_deficits = deficits.gather(1, rivals[:, None]).squeeze(1)
            old_first = selected_lambdas.gather(1, rivals[:, None]).squeeze(1)
            greatest_deficits = deficits.masked_fill(~valid, -math.inf).max(dim=1).values
            values = torch.stack((maximum, rivals.double(), selected_deficits,
                                  old_first, greatest_deficits), dim=1).tolist()
            counts["slot_batches_scored"] += 1
            active = []
            for local, (priority, rival_value, deficit, old1, greatest) in enumerate(values):
                group, position = ids[local], groups[ids[local]][0]
                counts["groups_visited"] += 1
                counts["constraints_scanned"] += len(groups[group][3])
                slot_rows[position][2] += 1
                slot_rows[position][4] = max(slot_rows[position][4], max(0.0, greatest))
                pass_deficit = max(pass_deficit, greatest)
                if priority > 0:
                    active.append((local, group, position, int(rival_value), deficit, old1))
            if not active:
                continue
            ai = torch.tensor([x[0] for x in active], dtype=torch.int64)
            ap, at = pi.index_select(0, ai), ti.index_select(0, ai)
            ar = torch.tensor([x[3] for x in active], dtype=torch.int64)
            partner_ids = [partners[x[1]].get(x[3]) for x in active]
            safe_ids = torch.tensor([0 if j is None else j for j in partner_ids],
                                    dtype=torch.int64)
            second_views = [0 if j is None else groups[j][1] for j in partner_ids]
            z_second = feature_matrix.index_select(0, torch.tensor(second_views, dtype=torch.int64))
            old_second = multipliers[safe_ids, at].tolist()
            other_gaps = ((work[ap, ar]-work[ap, at])*z_second).sum(dim=1).tolist()
            updates = []
            for order, (_local, group, position, rival, deficit, old1) in enumerate(active):
                counts["dual_block_visits"] += 1
                token = groups[group][2]
                partner, old2, new2, solved = partner_ids[order], 0.0, 0.0, None
                if partner is not None:
                    old2 = old_second[order]
                    view2 = groups[partner][1]
                    g11, g22 = 2*squared_features[view], 2*squared_features[view2]
                    g12 = -2*gram[view][view2]
                    rhs1 = deficit+g11*old1+g12*old2
                    rhs2 = TEXT_GENERATION_MARGIN-other_gaps[order]+g12*old1+g22*old2
                    solved = nonnegative_two_block(g11, g12, g22, rhs1, rhs2, old1, old2)
                if solved is None:
                    if partner is not None:
                        counts["degenerate_pair_fallbacks"] += 1
                    partner = None
                    new1 = max(0.0, old1+deficit/(2*squared_features[view]))
                    counts["single_block_solves"] += 1
                else:
                    new1, new2, _branch, comparisons = solved
                    counts["paired_block_solves"] += 1
                    counts["nnqp_candidates_compared"] += comparisons
                if not math.isfinite(new1) or not math.isfinite(new2):
                    return finish("nonfinite_generation")
                if new1 != old1 or (partner is not None and new2 != old2):
                    updates.append((group, position, token, rival, old1, new1,
                                    partner, old2, new2))
            if not updates:
                continue
            up = torch.tensor([x[1] for x in updates], dtype=torch.int64)
            ut = torch.tensor([x[2] for x in updates], dtype=torch.int64)
            ur = torch.tensor([x[3] for x in updates], dtype=torch.int64)
            d1 = torch.tensor([x[5]-x[4] for x in updates], dtype=torch.float64)
            d2 = torch.tensor([0.0 if x[6] is None else x[8]-x[7] for x in updates],
                              dtype=torch.float64)
            zv = torch.tensor([0 if x[6] is None else groups[x[6]][1] for x in updates],
                              dtype=torch.int64)
            change = d1[:, None]*features[view]-d2[:, None]*feature_matrix.index_select(0, zv)
            first_y = work[up, ut]+residual[up, ut]+change
            second_y = work[up, ur]+residual[up, ur]-change
            if not bool(torch.isfinite(first_y).all() and torch.isfinite(second_y).all()):
                return finish("nonfinite_generation")
            first, second = first_y.clamp(-4, 4), second_y.clamp(-4, 4)
            first_groups = torch.tensor([x[0] for x in updates], dtype=torch.int64)
            multipliers[first_groups, ur] = torch.tensor([x[5] for x in updates], dtype=torch.float64)
            paired = [x for x in updates if x[6] is not None]
            if paired:
                pg = torch.tensor([x[6] for x in paired], dtype=torch.int64)
                pt = torch.tensor([x[2] for x in paired], dtype=torch.int64)
                multipliers[pg, pt] = torch.tensor([x[8] for x in paired], dtype=torch.float64)
            work[up, ut], work[up, ur] = first, second
            residual[up, ut], residual[up, ur] = first_y-first, second_y-second
            for _group, position, _token, _rival, old1, new1, partner, old2, new2 in updates:
                count_multiplier(old1, new1)
                if partner is not None:
                    count_multiplier(old2, new2)
                counts["dual_block_changes"] += 1
                counts["box_projection_calls"] += 2
                slot_rows[position][3] += 1
        counts["sweeps_completed"] += 1
        if counts["dual_block_changes"] == changed_before and pass_deficit <= 0:
            completed_reason = "stationary_complete_sweep"
            break
    information["solver_stage"] = "reconstruction"
    codec.need(bool(torch.isfinite(multipliers).all() and (multipliers >= 0).all()),
               "finite nonnegative dense multiplier storage")
    multiplier_rows = multipliers.tolist()
    rebuilt = torch.zeros_like(center)
    commitment, c_terms = hashlib.sha256(), []
    for group, (position, view, token, _others, _indices, z, _squared) in enumerate(groups):
        reason = stop()
        if reason:
            return finish(reason)
        records = [(r, value) for r, value in enumerate(multiplier_rows[group]) if value > 0]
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
    information["solver_stage"] = "completed_reconstruction"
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
        "schema": "post-soft-three-root-hildreth-slot-batch-v2",
        "method": "persistent-nnqp2-slot-batch-v2",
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
        "solver_order": "view wavefront; ascending position; same per-slot view order",
        "slot_batch_cap": 1536, "full_score_word_cap": 6069312,
        "batch_size_cap": 25, "dense_multiplier_cells": 94833,
        "geometry_dot_cap": 300,
        "setup_cpu_seconds_f64_bits": None, "setup_wall_seconds_f64_bits": None,
        "per_slot_order_unchanged": True, "cross_slot_F64_bitidentical_claimed": False,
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


def propose(model, training_packets, factorized=False, *, check, generator_only=False,
            text_route="current-h-v1"):
    codec.need(len(training_packets) == 8, "eight fixed training packets")
    frozen_policy = policy_words(model) if generator_only else None
    active_shapes = GENERATOR_SHAPES if generator_only else SHAPES
    if generator_only:
        codec.need(not factorized and not model.static
                   and all(not model.weights[n].requires_grad for n in POLICY_NAMES)
                   and all(model.weights[n].requires_grad for n, _ in GENERATOR_SHAPES),
                   "joint generator-only gradient with fixed policy; h is not detached")
    loss = soft_partition(model, training_packets, factorized, text_route=text_route)
    codec.need(bool(torch.isfinite(loss)), "finite surrogate")
    parameters = [model.weights[name] for name, _ in active_shapes]
    gradients = torch.autograd.grad(loss, parameters, create_graph=False)
    codec.need(all(bool(torch.isfinite(g).all()) for g in gradients), "finite active gradient")
    squared = sum(float((g.double() ** 2).sum()) for g in gradients)
    codec.need(math.isfinite(squared) and squared >= 0, "finite gradient norm")
    norm = math.sqrt(squared)
    scale = STEP / max(1.0, norm)
    candidate = copy.deepcopy(model)
    summary, accumulator = [], hashlib.sha256()
    with torch.no_grad():
        for (name, _), gradient in zip(active_shapes, gradients):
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
    if generator_only:
        codec.need(policy_words(model) == frozen_policy == policy_words(candidate),
                   "all 460 frozen policy bytes survive soft step and head repair")
    word = lambda v: struct.pack(">d", float(v)).hex()
    repair["total_repair_cpu_seconds_f64_bits"] = word(repair_cpu)
    repair["total_repair_wall_seconds_f64_bits"] = word(repair_wall)
    repair["repair_cost_included_in_worker_total"] = True
    repair["cost_scope"] = "post-soft probes, slot-batched dual/box updates, reconstruction, exact F32 certificate and copy"
    information = {
        "objective": "continuous-soft-policy-factorized" if factorized
                     else "continuous-soft-policy-joint",
        "surrogate_value_f64_bits": word(loss.detach()),
        "gradient_l2_f64_bits": word(norm), "scale_f64_bits": word(scale),
        "step": "1/8", "global_norm_cap": "1/1", "parameter_clip": ["-4", "4"],
        "gradient_commitment_sha256": accumulator.hexdigest(),
        "gradient_blocks": summary, "full_gradient_arrays_saved": False,
        "actual_serialized_objective_gradient_claimed": False,
        "surrogate_text_route": text_route,
        "surrogate_initial_memory_detached": False,
        "self_normalized_ratio_gradient": False,
        "soft_step_metadata_scope": "pre-repair candidate only",
        "nominal_soft_step_and_new_edit_radius": ["1/8", "8"],
        "total_proposal_norm_certified": False,
        "root_text_repair": repair,
    }
    if generator_only:
        information.update({"generator_step_schema": "fixed-policy-generator-soft-step.v1",
            "gradient_scope": "14 generator blocks; fixed policy derivatives through h retained",
            "generator_parameters": GENERATOR_PARAMETERS, "frozen_policy_parameters": 115,
            "gradient_block_count": len(active_shapes), "policy_bytes_unchanged": True,
            "frozen_policy_sha256": codec.digest(frozen_policy),
            "policy_probabilities_and_count_law_frozen": False})
    return candidate, information

