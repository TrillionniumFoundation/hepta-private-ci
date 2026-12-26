"""Actual byte reward and separate smooth objective, with complete path fees."""
from fractions import Fraction as F
import mpmath as mp
import torch
import neural_media_codecs as codec
import memory_soft
from memory_rollout import ACTUAL, SOFT

ETA = 4
INITIAL = F(1, 8)
TRANSITION = F(1, 32)
EMISSION = (F(1, 64), F(1, 32), F(1, 32), F(1, 16))
STOP = F(1, 256)
MEMORY_SETUP = F(1, 1024)
COPY_UNIT = F(1, 1 << 24)


def path_fee(leaf, memories, decoder):
    actions = () if leaf.depth == 0 else leaf.path[:1] if leaf.depth == 1 else leaf.path[::2]
    if (leaf.depth not in (0, 1, 2) or any(a not in range(4) for a in actions)
            or decoder not in ("legacy", "memory")):
        raise ValueError("Declared completed path and price profile")
    base = INITIAL + sum((EMISSION[a] for a in actions), F(0))
    base += TRANSITION if leaf.depth else 0
    base += STOP if leaf.depth < 2 else 0
    if decoder == "legacy":
        return base
    copied = sum(m.visible_count for m in memories)
    copied += sum(memories[a].visible_count for a in actions)
    return base + MEMORY_SETUP + COPY_UNIT*copied


def copy_only_fee(memories):
    # Direct observed-payload delivery has no stem/head/actor/physical step.
    # Its input admission and full raw-byte copy are explicitly priced.
    return MEMORY_SETUP + COPY_UNIT*sum(len(m.raw) for m in memories) + STOP


def fraction_record(value):
    return [str(value.numerator), str(value.denominator)]


def mp_fraction(value):
    return mp.mpf(value.numerator)/value.denominator


def actual_score(tree, targets):
    if tree.representation != ACTUAL:
        raise ValueError("Actual codec tree required for acceptance")
    qualities = tuple(codec.quality(o.mode, o.decoded, targets[o.mode]) for o in tree.outputs)
    terms, rewards, charges, modal_means = [], [], [], [F(0)]*4
    expected_fee, expected_depth, nonempty, valid = F(0), F(0), F(0), F(0)
    with mp.workdps(80):
        for leaf in tree.leaves:
            q = tuple(qualities[i] for i in leaf.cache)
            charge = path_fee(leaf, tree.memories, tree.decoder)
            reward = codec.joint_quality(q)-charge
            terms.append(mp_fraction(leaf.probability)*mp.exp(-ETA*mp_fraction(reward)))
            rewards.append(reward)
            charges.append(charge)
            expected_fee += leaf.probability*charge
            expected_depth += leaf.probability*leaf.depth
            for mode in range(4):
                modal_means[mode] += leaf.probability*q[mode]
            text = tree.outputs[leaf.cache[0]].decoded
            nonempty += leaf.probability*int(text[0] and bool(text[1]))
            valid += leaf.probability*int(all(tree.outputs[i].decoded[0] for i in leaf.cache))
        logmoment = mp.log(mp.fsum(terms))
        logword, ceword = mp.nstr(logmoment, 75), mp.nstr(-logmoment/ETA, 75)
    return {
        "logmoment_decimal": logword, "ce_decimal": ceword, "ce": float(ceword),
        "modal_quality": [float(q) for q in modal_means],
        "modal_quality_exact": [fraction_record(q) for q in modal_means],
        "expected_fee": float(expected_fee), "expected_fee_exact": fraction_record(expected_fee),
        "expected_depth": float(expected_depth), "nonempty_text_probability": float(nonempty),
        "valid_four_output_probability": float(valid),
        "leaf_rewards_exact": [fraction_record(x) for x in rewards],
        "leaf_fees_exact": [fraction_record(x) for x in charges],
        "payload_qualities_exact": [fraction_record(x) for x in qualities],
        "actual_mass_exact": fraction_record(sum(x.probability for x in tree.leaves)),
        "all_four_payloads_per_leaf": True,
    }


def actual_panel(records):
    if len(records) != 8:
        raise ValueError("Exactly eight complete development contexts")
    with mp.workdps(80):
        moments = [mp.exp(mp.mpf(r["logmoment_decimal"])) for r in records]
        pooled = -mp.log(mp.fsum(moments)/8)/ETA
        conditional = mp.fsum(mp.mpf(r["ce_decimal"]) for r in records)/8
        return {
            "pooled_ce": float(pooled), "pooled_ce_decimal": mp.nstr(pooled, 75),
            "mean_conditional_ce": float(conditional),
            "mean_conditional_ce_decimal": mp.nstr(conditional, 75),
            "modal_quality": [sum(r["modal_quality"][m] for r in records)/8 for m in range(4)],
            "nonempty_text_probability": sum(r["nonempty_text_probability"] for r in records)/8,
            "valid_four_output_probability": sum(r["valid_four_output_probability"] for r in records)/8,
            "expected_fee": sum(r["expected_fee"] for r in records)/8,
            "contexts": records,
        }


def copy_only_score(memories, targets):
    qualities = tuple(codec.quality(m.mode, codec.decode(m.mode, m.raw), targets[m.mode]) for m in memories)
    fee = copy_only_fee(memories)
    reward = codec.joint_quality(qualities)-fee
    with mp.workdps(80):
        return {"ce": float(reward), "ce_decimal": mp.nstr(mp_fraction(reward), 75),
            "logmoment_decimal": mp.nstr(-ETA*mp_fraction(reward), 75),
            "modal_quality": [float(q) for q in qualities],
            "expected_fee": float(fee), "expected_fee_exact": fraction_record(fee),
            "nonempty_text_probability": float(bool(memories[0].values)),
            "valid_four_output_probability": 1., "payloads": 4, "actors": 0, "carry_calls": 0}


def soft_logmoment(tree, targets):
    if tree.representation != SOFT or tree.decoder != "memory":
        raise ValueError("Separate target-free soft memory tree required")
    qualities = tuple(memory_soft.quality(o.decoded, targets[o.mode]) for o in tree.outputs)
    terms = []
    for leaf in tree.leaves:
        q = torch.stack([qualities[i] for i in leaf.cache])
        if not bool(torch.isfinite(q).all()) or bool((q < -1e-12).any()) or bool((q > 1+1e-12).any()):
            raise ValueError("Soft reward range")
        utility = q.sum()/8 + q.min()/2
        reward = utility-float(path_fee(leaf, tree.memories, tree.decoder))
        terms.append(torch.log(leaf.probability)-ETA*reward)
    return torch.logsumexp(torch.stack(terms), dim=0)
