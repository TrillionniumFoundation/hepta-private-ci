"""Full recorded-oracle action-set alias census; no Bellman or model evaluation."""
from fractions import Fraction
import hashlib
import struct


FITS = (11, 23, 37, 53, 71)
MAX_ROWS = 20000


def need(condition, message):
    if not condition:
        raise ValueError(message)


def word(value):
    need(type(value) is float or (type(value) is int and abs(value) <= (1 << 53)),
         "finite binary64 scalar, not boolean")
    raw = struct.pack("<d", value)
    need((int.from_bytes(raw, "little") >> 52) & 2047 != 2047, "finite binary64 word")
    return raw


def dyadic(raw):
    """Integer decode: no floating-point subtraction or tolerance."""
    need(type(raw) is bytes and len(raw) == 8, "one full binary64 word")
    bits = int.from_bytes(raw, "little")
    exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    need(exponent != 2047, "finite binary64 word")
    power = exponent - 1075 if exponent else -1074
    mantissa += (1 << 52) if exponent else 0
    if bits >> 63:
        mantissa = -mantissa
    return Fraction(mantissa << power, 1) if power >= 0 else Fraction(mantissa, 1 << -power)


def pair(value):
    need(isinstance(value, Fraction), "exact rational result")
    need(max(value.numerator.bit_length(), value.denominator.bit_length()) <= 8192,
         "exact result bit bound")
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def actions(bits):
    return [a for a in range(6) if bits & (1 << a)]


def bounded_words(raw, count):
    need(type(raw) is bytes and len(raw) == 8 * count, "complete represented words")
    for start in range(0, len(raw), 8):
        magnitude = int.from_bytes(raw[start:start + 8], "little") & ((1 << 63) - 1)
        need(magnitude <= 0x3ff0000000000000, "finite hidden/terminal word in [-1,1]")


def statistics(groups):
    counts = [len(rows) if not isinstance(rows, int) else rows for rows in groups.values()]
    return dict(rows=sum(counts), distinct_groups=len(counts), repeated_groups=sum(n > 1 for n in counts),
        rows_in_repeated_groups=sum(n for n in counts if n > 1),
        collision_pairs=sum(n * (n - 1) // 2 for n in counts))


class Census:
    def __init__(self, fit):
        need(type(fit) is int and fit in FITS, "fixed parent family")
        self.fit, self.groups, self.hgroups, self.refs = fit, {}, {}, set()
        self.rows = 0

    def add(self, reference, hidden_words, terminal_words, legal_mask, qstar, optimal_value):
        need(type(reference) is tuple and len(reference) == 4
             and all(type(x) is int and x >= 0 for x in reference), "ordinal/world/row/hidden-row identity")
        need(reference not in self.refs, "duplicate row reference")
        need(self.rows < MAX_ROWS, "bounded full parent census")
        bounded_words(hidden_words, 49); bounded_words(terminal_words, 3)
        need(hidden_words[-8:] == struct.pack("<d", 1.0), "original bias word")
        need(type(legal_mask) is list and len(legal_mask) == 6
             and all(type(x) is bool for x in legal_mask) and any(legal_mask), "complete nonempty legal mask")
        need(type(qstar) is list and len(qstar) == 6, "six recorded oracle values")
        legal = sum((1 << a) for a, yes in enumerate(legal_mask) if yes)
        qwords = b"".join(word(x) for x in qstar)
        value_word = word(optimal_value); value = dyadic(value_word)
        exact_q = [dyadic(qwords[8 * a:8 * (a + 1)]) for a in range(6)]
        need(max(exact_q[a] for a in actions(legal)) == value, "stored V must equal stored legal Q maximum")
        best = sum(1 << a for a in actions(legal) if exact_q[a] == value)
        key = hidden_words + terminal_words + bytes([legal])
        need(len(key) == 417, "complete full417 key")
        self.groups.setdefault(key, []).append((reference, best, qwords, value_word))
        self.hgroups[hidden_words] = self.hgroups.get(hidden_words, 0) + 1
        self.refs.add(reference); self.rows += 1

    def finish(self, emit, budget=lambda: None):
        """Emit every repeated group, including groups with compatible tied optima."""
        conflicts = false_chosen_label_conflicts = repeated = 0
        positive = []
        group_keys = hashlib.sha256()
        for key, rows in self.groups.items():
            budget()
            if len(rows) < 2:
                continue
            repeated += 1; group_keys.update(key)
            legal = key[-1]; common = legal
            reduced, members = [], []
            for reference, best, qs, value_word in rows:
                after = common & best
                if not reduced or after != common:
                    reduced.append(dict(reference=list(reference), optimal_actions=actions(best)))
                common = after
                members.append(dict(reference=list(reference), optimal_actions=actions(best),
                    qstar_words_le=qs.hex(), optimal_value_word_le=value_word.hex()))
            worst = {}
            for action in actions(legal):
                regrets = [dyadic(v) - dyadic(q[8 * action:8 * (action + 1)]) for _, _, q, v in rows]
                need(all(r >= 0 for r in regrets), "nonnegative recorded action gaps")
                worst[action] = max(regrets)
            delta = min(worst.values())
            need((delta > 0) == (common == 0), "set intersection and exact finite minimax gap must agree")
            conflict = common == 0
            conflicts += int(conflict)
            chosen_disagree = len({actions(best)[0] for _, best, _, _ in rows}) > 1
            false_chosen_label_conflicts += int(chosen_disagree and not conflict)
            if conflict:
                positive.append(delta)
            emit(dict(fit=self.fit, repeated_group_ordinal=repeated - 1,
                full417_sha256=hashlib.sha256(key).hexdigest(), full_key_bytes=417,
                grouped_using_full_bytes=True, legal_actions=actions(legal), members=members,
                common_optimal_actions=actions(common), recorded_oracle_conflict=conflict,
                lowest_index_argmax_labels_disagree=chosen_disagree,
                exact_minimax_recorded_gap=pair(delta),
                minimax_common_actions=[a for a in actions(legal) if worst[a] == delta],
                action_worst_recorded_gaps={str(a):pair(v) for a, v in worst.items()},
                conflict_intersection_witness=reduced if conflict else None))
        return dict(fit=self.fit, status="RECORDED_ORACLE_ALIAS_OBSTRUCTION" if conflicts else "NO_RECORDED_ORACLE_ALIAS_OBSTRUCTION",
            H49=statistics(self.hgroups), full417=statistics(self.groups),
            complete_all_rows=True, repeated_groups_reported=repeated, conflicting_groups=conflicts,
            chosen_label_only_false_conflict_groups=false_chosen_label_conflicts,
            repeated_keys_in_input_order_sha256=group_keys.hexdigest(),
            smallest_positive_group_gap=None if not positive else pair(min(positive)),
            largest_positive_group_gap=None if not positive else pair(max(positive)),
            mathematical_scope="Exact algebra of recorded binary64 Qstar/V words; conditional all-state deterministic row-local action representation only",
            original_initial_utility_bound=False, exact_bellman_recomputed=False,
            fixed_B_restricted_oracle_recomputed=False, representation_completeness_proved=False,
            model_forwards=0, hidden_forwards=0, DP_calls=0, optimizers=0, parameter_edits=0, new_worlds=0)
