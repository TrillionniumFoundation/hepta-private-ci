"""Deterministic normalized-score statistics, not GPU sampling probabilities."""
import math
import struct

ARITHMETIC = "exact binary32 final scores as binary64; ascending token IDs; max shift; math.exp/log/fsum; bounded features"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def step_statistics(support_token_ids, post_warper_scores, selected_token_id):
    """Normalize actual post-temperature/top-k/top-p scores in binary64."""
    ids = list(support_token_ids)
    scores = [float(value) for value in post_warper_scores]
    need(ids and len(ids) == len(scores), "nonempty score support")
    need(all(type(token) is int and token >= 0 for token in ids) and ids == sorted(set(ids)), "ordered unique support IDs")
    need(type(selected_token_id) is int and selected_token_id in ids, "selected token must have finite final score")
    need(all(type(value) in (int, float) and math.isfinite(value) for value in post_warper_scores), "finite post-warper scores")
    for value in scores:
        need(abs(value) <= 3.4028234663852886e38 and struct.unpack("!f", struct.pack("!f", value))[0] == value,
             "post-warper scores must retain exact binary32 values")
    anchor = max(scores)
    shifted = [score - anchor for score in scores]
    log_partition = math.log(math.fsum(math.exp(value) for value in shifted))
    log_probabilities = [value - log_partition for value in shifted]
    chosen = log_probabilities[ids.index(selected_token_id)]
    entropy = -math.fsum(math.exp(value) * value for value in log_probabilities)
    count = len(ids)
    normalized = 0.0 if count == 1 else max(0.0, min(1.0, entropy / math.log(count)))
    return {"finite_support_count": count, "selected_normalized_score_log_probability": chosen,
            "selected_normalized_score_nll": -chosen, "normalized_score_entropy_nats": entropy,
            "normalized_score_entropy": normalized}


def initial_confidence_features(steps, output_token_ids, eos_token_ids):
    """Use only this initial call's non-EOS steps; no reference or future API."""
    ids, eos = list(output_token_ids), set(eos_token_ids)
    need(ids and len(steps) == len(ids) and ids[-1] in eos and all(token not in eos for token in ids[:-1]),
         "complete initial sequence with terminal-only EOS")
    need(len(ids) >= 2, "nonempty caption requires a non-EOS initial token")
    nonterminal = []
    for index, (step, token) in enumerate(zip(steps, ids)):
        need(step["step_index"] == index and step["selected_token_id"] == token, "score/committed token alignment")
        stats = step_statistics(step["support_token_ids"], step["post_warper_scores"], token)
        need(all(step[key] == value for key, value in stats.items()), "normalized-score statistic recomputation")
        if token not in eos:
            nonterminal.append(stats)
    nll = [step["selected_normalized_score_nll"] for step in nonterminal]
    mean_nll = math.fsum(nll) / len(nll)
    max_nll = max(nll)
    mean_entropy = math.fsum(step["normalized_score_entropy"] for step in nonterminal) / len(nonterminal)
    return [max(0.0, min(1.0, mean_nll / 16)), max(0.0, min(1.0, max_nll / 16)),
            max(0.0, min(1.0, mean_entropy))]
