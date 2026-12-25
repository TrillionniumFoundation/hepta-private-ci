"""Typed-initial V2 neural parameters; continuous objective is proposal-only.
Actual dyadic probabilities, serialized media and interval acceptance are separate.
"""
import array
import copy
import hashlib
import math
import struct
import sys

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


def propose(model, training_packets, factorized=False):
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
    word = lambda v: struct.pack(">d", float(v)).hex()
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
    }



SUPERVISED_HEAD_STEPS = 32
SUPERVISED_PROTOCOL = "ndu-supervised-candidate-s32-v2"


@torch.no_grad()
def _supervised_head_cache(model, observed_inputs, check, progress):
    """Build public states from actual codec feedback; no targets are inputs."""
    rows, emission_hash = [], hashlib.sha256()
    delta = torch.tensor([(2*i-15)/240 for i in range(16)], dtype=torch.float32)
    emissions = 0
    for embedding, mask in observed_inputs:
        check()
        h = model.initial(embedding, mask)
        progress("supervised_local_initial_calls", 1)
        local = [h, torch.tanh(h-delta), torch.tanh(h+delta)]
        for mode in range(4):
            for sign in (-1, 1):
                check()
                head = model.head(h, mode, sign)
                progress("cache_actual_head_emissions", 1)
                codec.need(bool(torch.isfinite(head).all()), "finite cached public emission")
                values = (codec.utf8_tokens((head[i].tolist() for i in range(64)))
                          if mode == 0 else head.tolist())
                raw = codec.emit(mode, values)
                decoded = codec.decode(mode, raw)
                progress("cache_actual_byte_decodes", 1)
                codec.need(decoded[0], "valid cached public feedback")
                observation = h.new_tensor(codec.feedback(mode, decoded))
                h1 = model.advance(h, mode, observation, 1, mask)
                progress("supervised_local_flow_advances", 1)
                local.extend((torch.tanh(h1-delta), torch.tanh(h1+delta)))
                emission_hash.update(bytes((mode, sign+1)))
                emission_hash.update(len(raw).to_bytes(8, "little"))
                emission_hash.update(raw)
                emissions += 1
        codec.need(len(local) == 19, "complete fixed-mu head locations")
        rows.extend(local)
    features = torch.stack(rows).detach()
    codec.need(tuple(features.shape) == (152, 16), "eight-context cached head features")
    return features, {
        "features_f32_sha256": codec.digest(tensor_words(features)),
        "actual_emissions_sha256": emission_hash.hexdigest(),
        "actual_head_emissions": emissions, "actual_byte_decodes": emissions,
        "local_initial_calls": len(observed_inputs), "local_flow_advances": emissions,
        "targets_used_to_construct_states": False,
        "state_cache_fixed_for_inner_steps": True,
        "head_location_multiplicities": [43, 7, 7] + [1]*16,
        "paths_per_context": 73, "contexts": 8,
    }


def propose_supervised(model, training_packets, factorized, check, progress):
    """Train a candidate copy; acceptance remains the caller's responsibility."""
    codec.need(len(training_packets) == 8
               and all(p["split"] == "train" for p in training_packets),
               "eight training-only packets")
    working = copy.deepcopy(model)
    features, cache = _supervised_head_cache(
        working, [(p["embedding"], p["mask"]) for p in training_packets], check, progress)
    path_weights = features.new_tensor([43, 7, 7] + [1]*16) / 73
    token_lists = [list(p["targets"][0][1]) + [256] for p in training_packets]
    maximum_length = max(map(len, token_lists))
    codec.need(1 <= maximum_length <= 64, "bounded supervised text prefix")
    tokens = torch.full((8, maximum_length), 256, dtype=torch.int64)
    masks = features.new_zeros((8, maximum_length))
    for i, words in enumerate(token_lists):
        tokens[i, :len(words)] = torch.tensor(words, dtype=torch.int64)
        masks[i, :len(words)] = 1 / len(words)
    token_labels = tokens[:, None, :].expand(8, 19, maximum_length).reshape(-1)
    token_weights = masks[:, None, :] * path_weights[None, :, None] / 8
    numeric_targets, coordinate_weights = [], []
    for mode in (1, 2, 3):
        values = features.new_tensor([list(p["targets"][mode][1]) for p in training_packets])
        values = values / 32768 if mode == 2 else values / 127.5 - 1
        numeric_targets.append(values)
        coordinate_weights.append(features.new_full((DIMENSIONS[mode],),
                                                    1 / (12 * DIMENSIONS[mode])))
    numeric_targets = torch.cat(numeric_targets, dim=1)[:, None, :]
    coordinate_weights = torch.cat(coordinate_weights)
    head_names = [name for name, _ in SHAPES if name.startswith("head")]
    parameters = [working.weights[name] for name in head_names]
    codec.need(len(parameters) == 8, "four weight/bias head pairs")
    word = lambda v: struct.pack(">d", float(v)).hex()
    trace = []
    for step in range(SUPERVISED_HEAD_STEPS):
        check()
        prefix = maximum_length * 257
        text = TF.linear(features, working.weights["head0_w"][:prefix],
                         working.weights["head0_b"][:prefix])
        progress("supervised_head_example_predictions", 152)
        ce = TF.cross_entropy(text.reshape(-1, 257), token_labels,
                              reduction="none").reshape(8, 19, maximum_length)
        text_loss = (ce * token_weights).sum()
        numeric_w = torch.cat([working.weights[f"head{m}_w"] for m in (1, 2, 3)])
        numeric_b = torch.cat([working.weights[f"head{m}_b"] for m in (1, 2, 3)])
        numeric = torch.tanh(TF.linear(features, numeric_w, numeric_b)).reshape(8, 19, -1)
        progress("supervised_head_example_predictions", 456)
        errors = (((numeric - numeric_targets) ** 2) * coordinate_weights).sum(dim=-1)
        loss = text_loss + (errors * path_weights[None, :]).sum() / 8
        progress("supervised_head_loss_graphs", 1)
        codec.need(bool(torch.isfinite(loss)), "finite supervised loss")
        gradients = torch.autograd.grad(loss, parameters, create_graph=False)
        codec.need(all(bool(torch.isfinite(g).all()) for g in gradients),
                   "finite supervised head gradient")
        squared = sum(float((g.double() ** 2).sum()) for g in gradients)
        codec.need(math.isfinite(squared) and squared >= 0, "finite supervised norm")
        norm = math.sqrt(squared)
        scale = STEP / max(1.0, norm)
        trace.append({"step": step+1, "loss_f64_bits": word(loss.detach()),
                      "gradient_l2_f64_bits": word(norm), "scale_f64_bits": word(scale)})
        with torch.no_grad():
            for parameter, gradient in zip(parameters, gradients):
                parameter.sub_(scale * gradient).clamp_(-4, 4)
        progress("supervised_head_updates", 1)
        del gradients, loss, text_loss, ce, text, numeric, numeric_w, numeric_b, errors
    check()
    intermediate_bytes, intermediate_layout = working.checkpoint()
    intermediate_sha256 = intermediate_layout["sha256"]
    progress("supervised_intermediate_checkpoint_bytes_hashed", len(intermediate_bytes))
    del intermediate_bytes, intermediate_layout
    candidate, proposal = propose(working, training_packets, factorized)
    progress("original_ndu_steps_completed", 1)
    proposal["proposal_protocol"] = SUPERVISED_PROTOCOL
    proposal["ndu_gradient_source_checkpoint_sha256"] = intermediate_sha256
    proposal["ndu_gradient_source_checkpoint_separately_saved"] = False
    proposal["supervised_heads"] = {
        "steps": SUPERVISED_HEAD_STEPS, "loss": "text-CE-plus-mean-three-normalized-MSE-over-4",
        "step": "1/8", "global_head_norm_cap": "1/1", "parameter_clip": ["-4", "4"],
        "trainable_blocks": head_names, "cache": cache, "trace": trace,
        "text_maximum_supervised_length": maximum_length,
        "head_example_predictions": SUPERVISED_HEAD_STEPS*152*4,
        "foundation_encoder_forward_calls": 0, "head_gradient_arrays_saved": False,
        "evaluation_used": False, "cached_surrogate_is_actual_byte_gradient": False,
        "additional_original_ndu_steps": 1,
    }
    return candidate, proposal
