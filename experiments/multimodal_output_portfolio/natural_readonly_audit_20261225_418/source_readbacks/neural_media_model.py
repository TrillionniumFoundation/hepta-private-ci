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

