"""One target-free path; its 10-bit law assumes uniform supplied entropy."""
import math
import struct

import torch

import neural_media_codecs as codec
import neural_media_model as model_api
import neural_media_tree as tree_api

FUSION = "typed-text-image-audio-video-4x768-to-4x4-v2"
EXTENSIONS = (".txt", ".png", ".wav", ".avi")


def restore_checkpoint(raw, layout):
    codec.need(type(raw) is bytes and len(raw) == 4 * model_api.PARAMETERS, "checkpoint bytes")
    codec.need(type(layout) is dict and set(layout) == {
        "layout", "parameters", "initial_fusion", "static_output_feedback", "sha256"},
        "exact checkpoint layout fields")
    codec.need(type(layout["parameters"]) is int and layout["parameters"] == 827123
               and model_api.PARAMETERS == 827123 and model_api.FUSION == FUSION
               and layout["initial_fusion"] == FUSION
               and type(layout["static_output_feedback"]) is bool
               and layout["sha256"] == codec.digest(raw), "checkpoint architecture / identity")
    model = model_api.NeuralMedia(static=layout["static_output_feedback"])
    expected, offset = [], 0
    with torch.no_grad():
        for name, shape in model_api.SHAPES:
            count = math.prod(shape)
            size = 4 * count
            expected.append({"name": name, "shape": list(shape), "offset": offset, "bytes": size})
            values = struct.unpack("<%df" % count, raw[offset:offset + size])
            codec.need(all(math.isfinite(v) and abs(v) <= 4 for v in values),
                       "finite bounded checkpoint words")
            model.weights[name].copy_(torch.tensor(values, dtype=torch.float32, device="cpu").reshape(shape))
            offset += size
    codec.need(offset == len(raw) and layout["layout"] == expected, "exact layout order / offsets")
    restored, restored_layout = model.checkpoint()
    codec.need(restored == raw and restored_layout == layout, "lossless checkpoint restoration")
    return model


class Tape:
    def __init__(self, entropy):
        codec.need(type(entropy) is bytes and len(entropy) == 2, "exact two entropy bytes")
        self.word = int.from_bytes(entropy, "big") & 1023
        self.used = 0

    def take(self, count):
        codec.need(type(count) is int and count in (1, 4) and self.used + count <= 10,
                   "bounded random-bit consumption")
        value = (self.word >> (10 - self.used - count)) & ((1 << count) - 1)
        self.used += count
        return value


def choose(counts, slot):
    codec.need(len(counts) == 5 and all(type(k) is int and k >= 1 for k in counts)
               and sum(counts) == 16 and type(slot) is int and 0 <= slot < 16, "integer action row")
    accumulated = 0
    for action, count in enumerate(counts):
        accumulated += count
        if slot < accumulated:
            return action
    raise ValueError("unreachable action interval")


@torch.no_grad()
def interpret(model, embedding, mask, entropy, output, report):
    codec.need(type(model) is model_api.NeuralMedia, "fixed model class")
    codec.need(embedding.dtype == mask.dtype == torch.float32
               and embedding.device.type == mask.device.type == "cpu"
               and tuple(embedding.shape) == (4, 768) and tuple(mask.shape) == (4,),
               "F32 CPU input shapes")
    codec.need(bool(torch.isfinite(embedding).all()) and bool(torch.isfinite(mask).all())
               and bool(torch.all((mask == 0) | (mask == 1))) and float(mask.sum()) > 0,
               "finite input / nonempty mask")
    tape = Tape(entropy)
    report.update({"scheme": "typed-neural-media-single-path-10bit-v1",
                   "entropy_bytes_hex": entropy.hex(), "ten_bit_word": tape.word,
                   "discarded_high_six_bits": int.from_bytes(entropy, "big") >> 10,
                   "uniform_entropy_is_external_assumption": True,
                   "entropy_distribution_established_from_receipt": False,
                   "initial_fusion": FUSION, "static_output_feedback": model.static,
                   "mask_f32_hex": model_api.tensor_words(mask).hex(),
                   "emissions": [], "nodes": [], "path": [], "buffer_history": [],
                   "final_outputs": None, "terminal_fee": None, "quality": None, "CE": None,
                   "target_was_an_argument": False, "completed_path": False})
    output.event({"event": "entropy_admitted", "raw_hex": entropy.hex(), "word": tape.word})
    h0 = model.initial(embedding, mask)
    codec.need(bool(torch.isfinite(h0).all()), "finite initial state")
    root_key = (model_api.tensor_words(h0), model_api.tensor_words(mask))
    report["root_state_f32_hex"] = root_key[0].hex()
    report["initial_public_sha256"] = tree_api.public_digest(root_key)

    def emission(h, mode, sigma):
        output.check()
        codec.need(len(report["emissions"]) < 6, "six actual emissions maximum")
        head = model.head(h, mode, sigma)
        codec.need(bool(torch.isfinite(head).all()), "finite actual head")
        head_sha = codec.digest(model_api.tensor_words(head))
        output.event({"event": "head_returned", "mode": mode, "head_f32_sha256": head_sha})
        values = head.argmax(-1).tolist() if mode == 0 else head.tolist()
        raw = codec.emit(mode, values)
        index = len(report["emissions"])
        name = "emissions/%02d_%s%s" % (index, codec.MODES[mode], EXTENSIONS[mode])
        item = {"mode": codec.MODES[mode], "head_f32_sha256": head_sha,
                "decoded_valid": None, "decode_status": None, "feedback_f64_hex": None}
        item["file"] = output.payload(name, raw)
        report["emissions"].append(item)
        output.event({"event": "payload_returned", "index": index, **item})
        decoded = codec.decode(mode, raw)
        observation = codec.feedback(mode, decoded)
        codec.need(len(observation) == 16 and all(math.isfinite(v) for v in observation),
                   "finite decoded feedback")
        item.update(decoded_valid=decoded[0], decode_status=decoded[2],
                    feedback_f64_hex=struct.pack("<16d", *observation).hex())
        output.event({"event": "payload_decoded", "index": index, **item})
        return index, raw, observation

    def node(h, remaining, key):
        output.check()
        p = model.policy(h, remaining, mask)
        counts, normalized = tree_api.integer_policy(p)
        before = tape.used
        slot = tape.take(4)
        action = choose(counts, slot)
        record = {"public_history_sha256": tree_api.public_digest(key),
                  "state_f32_hex": model_api.tensor_words(h).hex(),
                  "policy_f32_hex": model_api.tensor_words(p).hex(),
                  "normalized_represented_probabilities": normalized,
                  "integer_counts": counts, "remaining_refines": remaining,
                  "bit_offset": before, "slot": slot, "action": action}
        report["nodes"].append(record)
        output.event({"event": "action_selected", **record})
        return action, counts

    current = [emission(h0, m, 0)[0] for m in range(4)]
    report["buffer_history"].append(list(current))
    h, key, depth = h0, root_key, 0
    a, k = node(h, 2, key)
    if a == 4:
        report["path"].append("STOP")
        count, leaf_index = 64 * k[4], 0
        stop_kind = "root_STOP"
    else:
        sigma = 2 * tape.take(1) - 1
        report["path"].extend([a, sigma])
        output.event({"event": "private_innovation_selected", "used_bits": tape.used, "sigma": sigma})
        first, raw, observation = emission(h, a, sigma)
        current[a] = first
        depth = 1
        report["buffer_history"].append(list(current))
        h = model.advance(h, a, h.new_tensor(observation), 1, mask)
        key = root_key + (a, raw)
        b, ell = node(h, 1, key)
        branch = 2 * a + int(sigma == 1)
        if b == 4:
            report["path"].append("STOP")
            count, leaf_index = 2 * k[a] * ell[4], 1 + 9 * branch
            stop_kind = "after_one_STOP"
        else:
            tau = 2 * tape.take(1) - 1
            report["path"].extend([b, tau])
            output.event({"event": "private_innovation_selected", "used_bits": tape.used, "sigma": tau})
            last, _, _ = emission(h, b, tau)
            current[b] = last
            depth = 2
            report["buffer_history"].append(list(current))
            count, leaf_index = k[a] * ell[b], 2 + 9 * branch + 2 * b + int(tau == 1)
            stop_kind = "forced_finish_after_two"
    codec.need(tape.used == (4, 9, 10)[depth]
               and len(report["nodes"]) == (1 if depth == 0 else 2)
               and len(report["emissions"]) == 4 + depth, "exact path work count")
    fee = codec.fee(depth)
    fee_numerator = 8 + len(report["nodes"]) + 4 * depth + 1
    codec.need(fee == tree_api.F(fee_numerator, 64), "STOP / policy / refinement / completion fee")
    report.update({"completed_path": True, "depth": depth, "stop_kind": stop_kind,
                   "terminal_fee": tree_api.pair(fee),
                   "fee_ledger_over_64": {"initial": 8, "policy": len(report["nodes"]),
                                        "refinement": 4 * depth, "completion": 1},
                   "uniform_tape_leaf_count": count, "uniform_tape_denominator": 1024,
                   "training_tree_leaf_index": leaf_index, "used_random_bits": tape.used,
                   "unused_suffix_bits": 10 - tape.used,
                   "unused_suffix_value": tape.word & ((1 << (10 - tape.used)) - 1),
                   "final_outputs": [{"modality": codec.MODES[m], "emission_index": index,
                                      **report["emissions"][index]["file"]}
                                     for m, index in enumerate(current)]})
    output.event({"event": "path_completed", "path": report["path"], "depth": depth,
                  "leaf_index": leaf_index, "count": count, "fee": tree_api.pair(fee)})
    return report
