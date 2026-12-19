"""Q2: one head0 edit at fixed actual Q1 feedback states.
No optimizer or soft-gradient proposal is called by this source.
"""
import array
import copy
import hashlib
import json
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


TEXT_MARGIN = 1 / 256
TEXT_EDIT_RADIUS = 8
TEXT_GENERATION_MARGIN = 1 / 128
TEXT_SWEEPS = 64
TEXT_SOLVER_CPU_SECONDS = 32
TEXT_SOLVER_WALL_SECONDS = 60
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


def text_probe(model, views, targets, check, save, prefix, information, expected=None):
    """All actual saved-state F32 words; target margins use exact integer units."""
    rows, all_passed, compared, group_raw = [], True, 0, []
    information[prefix] = rows
    for view_index, (packet_index, sigma, h, _private) in enumerate(views):
        check()
        target = targets[packet_index]
        information[prefix+"_head_calls"] += 1
        logits = model.head(h, 0, sigma)
        codec.need(tuple(logits.shape) == (64, 257) and logits.dtype == torch.float32
                   and bool(torch.isfinite(logits).all()), "whole finite F32 text head")
        raw = tensor_words(logits)
        group_raw.append(raw)
        words = struct.unpack("<16448I", raw)
        state, minimum = (0, 0, 0), None
        for position, token in enumerate((*target, 256)):
            allowed = codec.utf8_allowed(position, state)
            codec.need(token in allowed, "fixed training target has a legal prefix")
            own = f32_units(words[257*position+token])
            competitors = [f32_units(words[257*position+other]) for other in allowed if other != token]
            codec.need(competitors, "nontrivial target margin")
            gap = own-max(competitors)
            minimum = gap if minimum is None else min(minimum, gap)
            compared += len(competitors)
            if token != 256:
                state = codec.utf8_step(state, token)
        payload = codec.emit(0, codec.utf8_tokens(row.tolist() for row in logits))
        information[prefix+"_byte_decodes"] += 1
        decoded = codec.decode(0, payload)
        codec.need(codec.output_complete(0, decoded), "actual text is structurally complete")
        matched = payload == target
        row = [view_index, codec.digest(raw), payload.hex(), codec.digest(payload), str(minimum), matched]
        rows.append(row)
        if expected is not None:
            old = expected[view_index]
            codec.need(row[1] == old["head_f32_sha256"] and payload == old["raw"],
                       "full seed text head and actual codec byte identity")
            if view_index % 19 < 3:
                codec.need(matched, "three seed root text outputs already match target")
        all_passed = all_passed and minimum >= (1 << 141) and matched
        if view_index % 19 == 18:
            complete = b"".join(group_raw)
            codec.need(len(complete) == 1250048, "one full 19-view F32 logit block")
            save(f"logits/{prefix}_{packet_index:02d}.f32le", complete, 1250048)
            information[prefix+"_complete_logit_files"] += 1
            group_raw = []
        check()
    codec.need(compared == 418171 and len(rows) == 152 and not group_raw,
               "all 2337 target slots and 418171 legal rivals")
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


def sparse_text_candidate(original, views, targets, information, check, clock):
    """Wavefront across independent slots; persistent per-slot dual and box state."""
    cpu_start, wall_start = clock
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
    codec.need(len(groups) == 2337 and sum(len(x[3]) for x in groups) == 418171,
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
    gram = [[0.0]*152 for _ in range(152)]
    for first in range(152):
        reason = stop()
        if reason:
            return finish(reason)
        gram[first][first] = squared_features[first]
        for second in range(first+1, 152):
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
    for view in range(152):
        ids = [g for g, item in enumerate(groups) if item[1] == view]
        positions = [groups[g][0] for g in ids]
        codec.need(len(positions) == len(set(positions)) and len(ids) <= 25,
                   "one independent group per slot in a wavefront")
        gi = torch.tensor(ids, dtype=torch.int64)
        pi = torch.tensor(positions, dtype=torch.int64)
        ti = torch.tensor([groups[g][2] for g in ids], dtype=torch.int64)
        batches.append((view, ids, gi, pi, ti, allowed.index_select(0, gi)))
    codec.need(sum(len(x[1]) for x in batches) == 2337, "complete wavefront coverage")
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
               <= min(418171, 2*counts["dual_block_changes"]), "retained multiplier support")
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


@torch.no_grad()
def repair_fixed_feedback(seed, packets, records, bundles, save, check, information):
    """One train-only, head-only candidate. A finite rejected trial is preserved."""
    clock = time.process_time(), time.monotonic()
    word = lambda value: struct.pack(">d", float(value)).hex()
    information.update({
        "schema": "fixed-feedback-head152-hildreth-v1", "candidate_exists": False,
        "candidate_admissible": False, "applied": False, "generation_completed": False,
        "accepted_state_changed_by_this_function": False,
        "gamma": "1/256", "generation_margin": "1/128", "radius": "8",
        "radius_center": "rejected_Q1_seed", "views": 152, "anchors": 2337,
        "legal_competitors_per_probe": 418171, "generation_sweeps": 64,
        "solver_cpu_seconds": 32, "solver_wall_seconds": 60,
        "clock_includes_view_setup_before_solver_after": True,
        "solver_stop": None, "solver_stage": "before_observations",
        "dual_reconstruction_completed": False, "dual_lower_bound_certified": False,
        "actual_uniform_kernel_error_bound": None,
        "solver_time_fields_are_shared_repair_elapsed": True,
        "generation_ball_projection": False, "dense_multiplier_cells": 600609,
        "before_head_calls": 0, "after_head_calls": 0,
        "before_byte_decodes": 0, "after_byte_decodes": 0,
        "before_complete_logit_files": 0, "after_complete_logit_files": 0,
        "private_feature_views_constructed": 0, "private_feature_files": 0,
        "root_initial_calls": 0, "lstsq_calls": 0, "backprop_calls": 0,
        "before": [], "after": [], "rejection": None,
        "counter_scope": "completed operations; interrupted native work is not reconstructed"})
    def bounded():
        check()
        if time.process_time()-clock[0] >= TEXT_SOLVER_CPU_SECONDS:
            raise TimeoutError("repair_cpu_budget")
        if time.monotonic()-clock[1] >= TEXT_SOLVER_WALL_SECONDS:
            raise TimeoutError("repair_wall_budget")
    codec.need(len(packets) == len(records) == len(bundles) == 8
               and tuple(p["video_id"] for p in packets) == TRAIN_ROOT_IDS
               and all(p["split"] == "train" for p in packets),
               "fixed train-only seed views")
    targets = [bytes(p["targets"][0][1]) for p in packets]
    codec.need(tuple(map(len, targets)) == TRAIN_TEXT_LENGTHS
               and all(p["targets"][0][0] for p in packets)
               and all(all(v < 128 for v in t) for t in targets), "frozen valid ASCII target bytes")
    views, expected, mapping = [], [], []
    for packet_index, (record, bundle) in enumerate(zip(records, bundles)):
        bounded()
        nodes = record["policy_nodes"]
        codec.need(len(nodes) == 9, "nine actual public states")
        choices = [(0, sigma, payload) for sigma, payload in zip(TEXT_VIEW_ORDER, (0, 4, 13))]
        choices += [(b+1, sigma, 5+9*b+j) for b in range(8)
                    for j, sigma in enumerate((-1, 1))]
        private_words = []
        for node_index, sigma, payload_id in choices:
            public_raw = bytes.fromhex(nodes[node_index]["state_f32_hex"])
            codec.need(len(public_raw) == 64, "complete public F32 state")
            values = struct.unpack("<16f", public_raw)
            codec.need(all(math.isfinite(x) and abs(x) <= 1 for x in values), "finite saved state")
            h = torch.tensor(values, dtype=torch.float32, device="cpu")
            codec.need(tensor_words(h) == public_raw, "exact saved state reload")
            delta = h.new_tensor([(2*i-15)/240 for i in range(16)])
            private = h if sigma == 0 else torch.tanh(h+sigma*delta)
            private_raw = tensor_words(private)
            payload = record["payloads"][payload_id]
            offset = record["payload_storage"]["offsets"][payload_id]
            raw = bundle[offset:offset+payload["bytes"]]
            codec.need(payload["mode"] == "text" and codec.digest(raw) == payload["sha256"],
                       "saved actual text view, no invented feedback")
            views.append((packet_index, sigma, h, private))
            expected.append({"raw": raw, "head_f32_sha256": payload["head_f32_sha256"]})
            private_words.append(private_raw)
            mapping.append({"view": len(views)-1, "packet": packet_index,
                            "node": node_index, "sigma": sigma, "payload_id": payload_id,
                            "public_state_f32_hex": public_raw.hex(),
                            "private_f32_sha256": codec.digest(private_raw),
                            "seed_payload_sha256": payload["sha256"]})
            information["private_feature_views_constructed"] += 1
        body = b"".join(private_words)
        codec.need(len(body) == 1216, "19 complete private F32 rows")
        save(f"views/packet_{packet_index:02d}.private.f32le", body, 1216)
        information["private_feature_files"] += 1
    view_map = {"schema": "fixed-seed-public-and-private-view-map.v1", "views": mapping,
                "contexts": [{"packet": i, "video_id": p["video_id"],
                              "target_hex": targets[i].hex(), "target_sha256": codec.digest(targets[i])}
                             for i, p in enumerate(packets)],
                "bias_f32le_hex": "0000803f", "feature_dimension": 16,
                "private_features_are_not_inputs_to_head_again": True}
    save("views/view_map.json", (json.dumps(view_map, sort_keys=True,
         separators=(",", ":"), allow_nan=False)+"\n").encode(), 131072)
    before, _ = text_probe(seed, views, targets, bounded, save, "before", information, expected)
    information["all_before_head_sha_and_payloads_matched"] = True
    center = torch.cat((seed.weights["head0_w"].reshape(64, 257, 16),
                        seed.weights["head0_b"].reshape(64, 257, 1)), dim=2)
    proposed = sparse_text_candidate(center[:25], views, targets, information, check, clock)
    bounded()
    if proposed is None:
        information["rejection"] = information["solver_stop"]
        information["repair_cpu_seconds_f64_bits"] = word(time.process_time()-clock[0])
        information["repair_wall_seconds_f64_bits"] = word(time.monotonic()-clock[1])
        return None
    information["generation_completed"] = True
    cast = proposed.to(dtype=torch.float32)
    finite_box = bool(torch.isfinite(cast).all()) and float(cast.abs().max()) <= 4
    information["all_parameters_in_box"] = finite_box
    if not finite_box:
        information["rejection"] = "nonfinite_or_out_of_box_trial"
        return None
    trial = copy.deepcopy(seed)
    combined = center.clone()
    combined[:25] = cast
    trial.weights["head0_w"].copy_(combined[:, :, :16].reshape(16448, 16))
    trial.weights["head0_b"].copy_(combined[:, :, 16].reshape(16448))
    codec.need(tensor_words(combined[25:]) == tensor_words(center[25:]),
               "all 39 unedited text slots unchanged")
    unchanged = all(tensor_words(trial.weights[name]) == tensor_words(seed.weights[name])
                    for name, _shape in SHAPES if name not in ("head0_w", "head0_b"))
    codec.need(unchanged, "all non-head0 parameters including policy unchanged")
    old_words = struct.unpack("<109225I", tensor_words(center[:25]))
    new_words = struct.unpack("<109225I", tensor_words(combined[:25]))
    squared = 0
    for index, (old, new) in enumerate(zip(old_words, new_words)):
        if index % 4096 == 0:
            bounded()
        squared += (f32_units(new)-f32_units(old))**2
    information.update(candidate_exists=True, edited_words_compared=109225,
                       unchanged_tail_exact=True, nonhead_parameters_unchanged=True,
                       edit_squared_integer_units_2pow_minus298=str(squared),
                       radius_squared_integer_bound=str(64 << 298),
                       radius_passed_exact_f32=squared <= (64 << 298))
    after, certified = text_probe(trial, views, targets, bounded, save, "after", information)
    root_same = all(after[i][2] == before[i][2] for i in range(152) if i % 19 < 3)
    information.update(after_certified=certified, root_text_original_bytes_unchanged=root_same,
                       certificate_scope="saved seed states; fresh tree invariants still required")
    information["candidate_admissible"] = bool(certified and root_same and squared <= (64 << 298))
    information["applied"] = information["candidate_admissible"]
    if not information["applied"]:
        information["rejection"] = ("combined exact F32 head edit exceeds radius"
            if squared > (64 << 298) else "actual F32 margin, target bytes, or root identity")
    information["repair_cpu_seconds_f64_bits"] = word(time.process_time()-clock[0])
    information["repair_wall_seconds_f64_bits"] = word(time.monotonic()-clock[1])
    bounded()
    return trial
