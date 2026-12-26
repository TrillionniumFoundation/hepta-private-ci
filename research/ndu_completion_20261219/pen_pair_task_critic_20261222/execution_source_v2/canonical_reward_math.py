"""Exact saved-word reward definition; no Torch, model, file or host exp/log call."""
import hashlib
import math
import struct
import time
import interval_math as im

PROFILE = "hepta.canonical-reward.exact-dyadic-linear-mac-eta5.v1"
S = 1 << 1074
D = 1 << 208
FEE_NUMERATOR = 5902958103587057
FEE_DENOMINATOR = 1 << 70
COMMON_MAC = 6080
ROUTE_MAC = dict(STOP=6080, T=9568, TI=14496, I=11296, IT=14496)
NETWORK_CAPS = dict(linear_mac=14496, linear_bias_add=266, tanh=112, sigmoid=128,
    softmax=26, add=74, sub=194, div=192, sort=20, gather=2, copy=1024,
    predicates=20000, float_export=218, scalar_flags=4, q52_calls=4,
    q52_ratio_reserved=26, q52_div_reserved=26)
CAPS = dict(blocks=1500, record_units=65536, word_decodes=20544,
    pixel_terms=20480, integer_expression_units_reserved=6000000,
    reward_moment_exp_reserved=320, input_hash_bytes=520)
EXP_COUNTS = dict(ratio_calls=1, exp_interval_calls=1, integer_divide_calls=49,
    interval_multiply_calls=58, interval_add_calls=49,
    exp_nonconstant_terms=48, exp_squarings=10)


def need(ok, name):
    if not ok:
        raise ValueError(name)


def new_work():
    return dict(schema="hepta.canonical-reward.work.v1", started=False, completed=False,
        attempted={k: 0 for k in CAPS}, returned={k: 0 for k in CAPS}, active=None,
        positive_leaves=0, reward_moment_exp_started=0, reward_moment_exp_returned=0,
        interval_observed={}, last_exp_delta=None, first_error=None,
        max_integer_bits=0, new_model_forwards=0, new_reverse_calls=0,
        new_host_exp_log_calls=0, new_CE_log_calls=0,
        inherited_network_nonlinear_cost="separate saved operation counts; not zero",
        physical_cost=None, decoder_cost=None)


class Account:
    """Named bounded-expression reservations are not CPU instructions or elapsed time."""
    def __init__(self, work, deadline):
        need(type(work) is dict and work == new_work(), "fresh_reward_work")
        need(type(deadline) in (int, float) and math.isfinite(deadline)
             and time.monotonic() < deadline, "reward_deadline")
        self.work, self.deadline = work, deadline
        work["started"] = True

    def block(self, name, charges, function):
        need(time.monotonic() < self.deadline, "reward_deadline")
        charges = dict(charges)
        charges["blocks"] = charges.get("blocks", 0) + 1
        need(all(k in CAPS and type(v) is int and v >= 0 for k, v in charges.items()),
             "reward_charge_layout")
        need(all(self.work["attempted"][k] + v <= CAPS[k] for k, v in charges.items()),
             "reward_work_cap")
        self.work["active"] = dict(name=name, charges=charges)
        for k, v in charges.items():
            self.work["attempted"][k] += v
        answer = function()
        for k, v in charges.items():
            self.work["returned"][k] += v
        self.work["active"] = None
        need(time.monotonic() < self.deadline, "reward_deadline")
        return answer

    def integer(self, value):
        need(type(value) is int and value.bit_length() <= 8192, "reward_integer_bits")
        self.work["max_integer_bits"] = max(self.work["max_integer_bits"], value.bit_length())
        return value

    def exponential(self, numerator, denominator):
        def calculate():
            self.integer(numerator << 160)
            need(type(denominator) is int and 0 < denominator < (1 << 3584),
                 "reward_argument_denominator")
            need(-5 * denominator <= numerator <= denominator, "reward_argument_range")
            before = dict(im.COUNTS)
            self.work["reward_moment_exp_started"] += 1
            try:
                answer = im.exp(im.Interval.ratio(numerator, denominator))
            finally:
                keys = set(before) | set(im.COUNTS)
                delta = {k: im.COUNTS.get(k, 0) - before.get(k, 0) for k in keys
                         if im.COUNTS.get(k, 0) != before.get(k, 0)}
                self.work["last_exp_delta"] = delta
                for k, v in delta.items():
                    self.work["interval_observed"][k] = (
                        self.work["interval_observed"].get(k, 0) + v)
            need(delta == EXP_COUNTS, "exclusive_fixed_interval_counter_graph")
            need(0 < answer.lo <= answer.hi < (1 << 164), "reward_exp_enclosure")
            self.work["reward_moment_exp_returned"] += 1
            return answer
        return self.block("certified_reward_moment_exp",
            dict(reward_moment_exp_reserved=1, integer_expression_units_reserved=2048),
            calculate)


def unit_word(word):
    need(type(word) is str and 0 < len(word) <= 32, "bounded_binary64_word")
    value = float.fromhex(word)
    need(math.isfinite(value) and 0.0 <= value <= 1.0 and value.hex() == word,
         "canonical_unit_binary64_word")
    n, d = value.as_integer_ratio()
    need(S % d == 0, "binary64_dyadic_scale")
    return n * (S // d), struct.pack("<d", value)


def target_record(words, label, binding, group, account):
    need(type(words) in (tuple, list) and len(words) == 64
         and type(label) is int and 0 <= label < 10, "fixed_target_label")
    keys = ("law_sha256", "canonical_freeze_sha256", "input_archive_sha256",
            "public_sha256", "target_sha256", "label_sha256", "index", "identity")
    need(type(binding) is dict and set(binding) == set(keys), "reward_binding_keys")
    for name in keys[:6]:
        value = binding[name]
        need(type(value) is str and len(value) == 64
             and all(c in "0123456789abcdef" for c in value), "reward_binding_sha256")
    need(type(binding["index"]) is int and type(binding["identity"]) is int
         and 0 <= binding["index"] < 1078 and 0 <= binding["identity"] < (1 << 63)
         and binding["index"] == group["index"] and binding["identity"] == group["identity"],
         "reward_context_identity")
    decoded = tuple(unit_word(word) for word in words)
    target = tuple(row[0] for row in decoded)
    raw = b"".join(row[1] for row in decoded)
    need(hashlib.sha256(raw).hexdigest() == binding["target_sha256"]
         and hashlib.sha256(struct.pack("<q", label)).hexdigest() == binding["label_sha256"],
         "reward_target_label_words")
    weights = tuple(S + 3 * value for value in target)
    denominator = account.integer(S * S * sum(weights))
    need(64 * S**3 <= denominator <= 256 * S**3, "positive_pixel_normalizer")
    return target, weights, denominator


def pixel_numerator(image_words, target, weights, denominator, account):
    need(type(image_words) in (tuple, list) and len(image_words) == 64, "image_64_words")
    total = 0
    for word, clean, weight in zip(image_words, target, weights):
        value, _ = unit_word(word)
        difference = value - clean
        total = account.integer(total + difference * difference * weight)
    need(0 <= total <= denominator, "exact_pixel_unit_range")
    return total


def ratio_record(numerator, denominator):
    need(type(numerator) is int and type(denominator) is int and denominator > 0
         and max(numerator.bit_length(), denominator.bit_length()) <= 3584,
         "reward_exact_ratio_bits")
    return dict(numerator_hex=hex(numerator), denominator_hex=hex(denominator),
                reduction_required=False)


def interval_record(lo, hi):
    need(type(lo) is int and type(hi) is int and lo <= hi, "reward_interval")
    return dict(lo=str(lo), hi=str(hi), denominator_power=160)


def ceil_div(n, d):
    need(type(n) is int and type(d) is int and d > 0, "reward_division")
    return -((-n) // d)
