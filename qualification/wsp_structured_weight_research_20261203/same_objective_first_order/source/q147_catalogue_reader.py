"""Independent integer-RN verifier for the fixed 144-axis circuit catalogue.

SOURCE ONLY until a separately reviewed owner freezes and calls this module.
No proposer/producer implementation is imported.  Every binary64 operation is
derived with signed integer mantissas, powers of two and quotient/remainder
ties-to-even, with gradual underflow and explicit zero signs.  No float, DP,
model artifact, policy-value evaluation, solver, or I/O occurs in this module.
"""

from array import array
import hashlib


SIGN = 1 << 63
MASK64 = (1 << 64) - 1
FRAC = (1 << 52) - 1
POS_ONE = 0x3FF0000000000000
BOUND_Q = (1023 + 16) << 52
BOUND_AXIS = (1023 + 20) << 52
N = 8688
AXES = 144
INPUT_BYTES = 3898520
OUTPUT_BYTES = 11473104
HEADER_BYTES = 120
HEAD_BYTES = 196 * 8
AXIS_BYTES = 32
STATE_BYTES = 448
AXIS_BLOCK_BYTES = 78224
MODEL_SHA256 = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
FORWARD_SHA256 = "52465ef1e28abd1ce5f316586fb2cf1b186223eb39e79e1c62f4893a6ffb971c"
CONTEXT_SHA256 = "359d2b369ec56f980d0754ed4a62d5d6aec87dd7b4f186eb3aba9303690cfcc2"
THEORY_SHA256 = "507fc318602c8480a7cb5d96f539335cce0321aa17b532aea2879a43d350d4e1"
COUNTER_NAMES = (
    "baseline_rows", "baseline_muls", "baseline_adds", "baseline_word_checks",
    "paths_compiled", "score_calls", "path_muls", "path_adds", "anchor_calls",
    "endpoint_calls", "search_calls", "boundary_calls", "axes_completed",
    "states_classified", "legal_pairs", "illegal_pairs", "positive_pairs",
    "negative_pairs", "zero_pairs", "constant_pairs", "events",
    "increasing_events", "decreasing_events", "binary_steps", "original_anchor_path_checks",
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def _word(value):
    need(type(value) is int and 0 <= value <= MASK64, "word must be a builtin u64, never bool")
    need((value >> 52) & 0x7FF != 0x7FF, "finite binary64 word required")
    return value


def word_from_hex(text):
    need(type(text) is str and len(text) == 16
         and all(c in "0123456789abcdef" for c in text), "canonical sixteen lowerhex word")
    return _word(int(text, 16))


def word_hex(word):
    return format(_word(word), "016x")


def word_parts(word):
    """Return (negative: bool, unsigned integer mantissa, integer exponent).

    The exact number is (-1)^negative * mantissa * 2^exponent.  Both zero
    encodings retain their sign in the returned boolean.  No normalization
    assumption is imposed on a subnormal mantissa.
    """
    word = _word(word)
    exponent_field = (word >> 52) & 0x7FF
    fraction = word & FRAC
    if exponent_field == 0:
        return bool(word & SIGN), fraction, -1074
    return bool(word & SIGN), (1 << 52) | fraction, exponent_field - 1075


def integer_1074(word):
    """Exact signed I such that finite value(word) == I * 2^-1074."""
    negative, mantissa, exponent = word_parts(word)
    result = mantissa << (exponent + 1074)
    return -result if negative else result


def ordered_key(word):
    word = _word(word)
    return MASK64 ^ word if word & SIGN else word ^ SIGN


def word_from_key(key):
    need(type(key) is int and 0 <= key <= MASK64, "ordered storage key is builtin u64")
    return _word(key ^ SIGN if key & SIGN else MASK64 ^ key)


def numeric_compare(left, right):
    """Finite numerical compare, identifying the two signed zero encodings."""
    left, right = _word(left), _word(right)
    if left == right or ((left & ~SIGN) == 0 and (right & ~SIGN) == 0):
        return 0
    a, b = ordered_key(left), ordered_key(right)
    return -1 if a < b else 1


def _round_positive(negative, numerator, exponent):
    """Round exact nonzero numerator*2^exponent with quotient/remainder RN-even.

    The quantum is 2^max(top_bit-52,-1074).  An underflowed zero keeps the
    exact result sign.  A carry into the infinity encoding is refused, never
    admitted as a false predicate.  Internal domains follow from finite words.
    """
    need(type(negative) is bool and type(numerator) is int and numerator > 0
         and type(exponent) is int, "nonzero exact dyadic rounding input")
    top_bit = numerator.bit_length() - 1 + exponent
    quantum = max(top_bit - 52, -1074)
    shift = quantum - exponent
    if shift <= 0:
        rounded = numerator << -shift
    else:
        quotient, remainder = divmod(numerator, 1 << shift)
        half_compare = remainder << 1
        denominator = 1 << shift
        rounded = quotient + int(half_compare > denominator
                                 or (half_compare == denominator and (quotient & 1) != 0))
    sign = SIGN if negative else 0
    if rounded == 0:
        return sign
    if rounded >= 1 << 53:
        need(rounded == 1 << 53, "single rounding carry")
        rounded >>= 1
        quantum += 1
    if quantum == -1074 and rounded < 1 << 52:
        return sign | rounded
    exponent_field = quantum + 1075
    need(1 <= exponent_field < 0x7FF and 1 << 52 <= rounded < 1 << 53,
         "rounded operation must remain finite binary64")
    return sign | (exponent_field << 52) | (rounded - (1 << 52))


def exact_mul(left, right):
    """One finite binary64 RN-even product; sign-XOR includes signed zeros."""
    ls, lm, le = word_parts(left)
    rs, rm, re = word_parts(right)
    negative = ls != rs
    if lm == 0 or rm == 0:
        return SIGN if negative else 0
    return _round_positive(negative, lm * rm, le + re)


def exact_add(left, right):
    """One finite RN-even addition; -0+-0 is -0, exact cancellation is +0."""
    ls, lm, le = word_parts(left)
    rs, rm, re = word_parts(right)
    exponent = min(le, re)
    first = lm << (le - exponent)
    second = rm << (re - exponent)
    total = (-first if ls else first) + (-second if rs else second)
    if total == 0:
        return SIGN if left == SIGN and right == SIGN else 0
    return _round_positive(total < 0, abs(total), exponent)


def _bump(work, name, amount=1):
    if work is None:
        return
    need(type(work) is dict, "optional work is a builtin dict")
    previous = work.get(name, 0)
    need(type(previous) is int and previous >= 0, "typed nonnegative work counter")
    work[name] = previous + amount


def _mul(left, right, work):
    _bump(work, "exact_mul_calls")
    return exact_mul(left, right)


def _add(left, right, work):
    _bump(work, "exact_add_calls")
    return exact_add(left, right)


def _row_circuit(coeff49_words, h49_words, work):
    need(type(coeff49_words) in (tuple, list, array) and len(coeff49_words) == 49,
         "complete 49-word source coefficient row")
    need(type(h49_words) in (tuple, list, array) and len(h49_words) == 49,
         "complete 49-word hidden row")
    products = [_mul(a, b, work) for a, b in zip(coeff49_words, h49_words)]
    prefixes, lanes = [], []
    for lane in range(8):
        running = products[lane]
        prefixes.append(running)
        for depth in range(1, 6):
            running = _add(running, products[lane + 8 * depth], work)
            prefixes.append(running)
        lanes.append(running)
    pairs = [_add(lanes[k], lanes[k + 1], work) for k in (0, 2, 4, 6)]
    halves = [_add(pairs[0], pairs[1], work), _add(pairs[2], pairs[3], work)]
    joined = _add(halves[0], halves[1], work)
    biased = _add(joined, products[48], work)
    score = _add(0, biased, work)
    _bump(work, "full_rows_completed")
    return products, prefixes, pairs, halves, score


def full_row_score(coeff49_words, h49_words, work=None):
    """Public original-source oracle: 49 separate products and 49 additions.

    Generic finite helper, not an admission of a manufactured row as the real
    8688-state study.  If supplied, work records exact_mul_calls/add_calls
    before each attempted RN operation and full_rows_completed after success.
    A successful isolated call contributes 49,49,1 respectively.
    """
    return _row_circuit(coeff49_words, h49_words, work)[4]


def first_index_argmax(scores6_words, mask):
    need(type(scores6_words) in (tuple, list, array) and len(scores6_words) == 6,
         "complete six-score argmax")
    need(type(mask) is int and 0 < mask < 64 and mask & 1, "legal mask requires STOP0")
    for word in scores6_words:
        _word(word)
    best = 0
    for action in range(1, 6):
        if mask & (1 << action) and numeric_compare(scores6_words[action], scores6_words[best]) > 0:
            best = action
    return best


def _competitor(scores, mask, action):
    best = 0
    for other in range(1, 6):
        if other != action and mask & (1 << other) and numeric_compare(scores[other], scores[best]) > 0:
            best = other
    return best


def _wins(score, competitor_score, action, competitor):
    relation = numeric_compare(score, competitor_score)
    return relation > 0 or (relation == 0 and action < competitor)


class Cursor:
    def __init__(self, raw, label):
        self.raw, self.pos, self.label = raw, 0, label

    def take(self, count):
        need(type(count) is int and count >= 0 and self.pos + count <= len(self.raw),
             self.label + ": truncated binary field")
        result = self.raw[self.pos:self.pos + count]
        self.pos += count
        return result

    def number(self, count):
        return int.from_bytes(self.take(count), "little")

    def word(self):
        return _word(self.number(8))

    def end(self):
        need(self.pos == len(self.raw), self.label + ": unexpected trailing bytes")


class Progress:
    def __init__(self, checkpoint):
        need(callable(checkpoint), "outer bounded-owner callback required")
        self.callback = checkpoint
        self.calls = 0

    def check(self):
        self.calls += 1
        self.callback()


def _header(cursor, magic):
    need(cursor.take(8) == magic, "exact input/output catalogue magic")
    need((cursor.number(4), cursor.number(4), cursor.number(4), cursor.number(4)) == (1, N, AXES, 0),
         "fixed version/counts/reserved header")
    for expected in (MODEL_SHA256, FORWARD_SHA256, CONTEXT_SHA256):
        need(cursor.take(32) == bytes.fromhex(expected), "literal identity header mismatch")
    need(cursor.pos == HEADER_BYTES, "complete header extent")


def _axis_descriptors(cursor, head, norm_sum, progress):
    descriptors = []
    radius_checks = 0
    for row in range(3):
        for column in range(48):
            progress.check()
            start = cursor.pos
            coordinate, reserved = cursor.number(4), cursor.number(4)
            anchor, low, high = cursor.word(), cursor.word(), cursor.word()
            need(coordinate == 49 * row + column and reserved == 0, "complete row-major nonbias axes")
            need(anchor == head[coordinate], "original coordinate anchor storage word")
            need((low & ~SIGN) < BOUND_AXIS and (high & ~SIGN) < BOUND_AXIS,
                 "finite endpoints strictly inside +/-2^20 envelope")
            ak, lk, hk = ordered_key(anchor), ordered_key(low), ordered_key(high)
            need(lk <= ak <= hk, "closed ordered-word domain contains literal anchor")
            ai = integer_1074(anchor)
            for candidate in (low, high):
                delta = integer_1074(candidate) - ai
                need(4 * delta * delta <= norm_sum, "exact original half-Q-norm radius endpoint")
                radius_checks += 1
            for neighbor_key in (lk - 1, hk + 1):
                neighbor = word_from_key(neighbor_key)
                delta = integer_1074(neighbor) - ai
                need(4 * delta * delta > norm_sum, "outward adjacent word is strictly outside original ball")
                radius_checks += 1
            need(cursor.pos - start == AXIS_BYTES, "complete fixed descriptor extent")
            descriptors.append((coordinate, anchor, low, high, cursor.raw[start:cursor.pos]))
    return descriptors, radius_checks


class RowCache:
    """Compact original-only source subtrees; no rounded subtraction."""
    def __init__(self):
        self.products = array("Q")
        self.prefixes = array("Q")
        self.pairs = array("Q")
        self.halves = array("Q")
        need(self.products.itemsize == self.prefixes.itemsize == self.pairs.itemsize
             == self.halves.itemsize == 8, "8-byte unsigned internal cache")

    def append(self, row):
        products, prefixes, pairs, halves, _score = row
        self.products.extend(products)
        self.prefixes.extend(prefixes)
        self.pairs.extend(pairs)
        self.halves.extend(halves)

    def path(self, state, row, column):
        index = state * 3 + row
        p, f, a, b = index * 49, index * 48, index * 4, index * 2
        lane, depth = column % 8, column // 8
        steps = []
        if depth > 0:
            steps.append((True, self.prefixes[f + lane * 6 + depth - 1]))
        for later in range(depth + 1, 6):
            steps.append((False, self.products[p + lane + 8 * later]))
        steps.append((bool(lane & 1), self.prefixes[f + (lane ^ 1) * 6 + 5]))
        pair_index = lane // 2
        steps.append((bool(pair_index & 1), self.pairs[a + (pair_index ^ 1)]))
        half_index = lane // 4
        steps.append((bool(half_index), self.halves[b + (half_index ^ 1)]))
        steps.append((False, self.products[p + 48]))
        steps.append((True, 0))
        need(len(steps) == (10, 10, 9, 8, 7, 6)[depth], "literal unique dependency path extent")
        return steps

    def byte_size(self):
        return sum(len(values) * values.itemsize for values in
                   (self.products, self.prefixes, self.pairs, self.halves))


def _path_score(weight, feature, steps, work):
    score = _mul(weight, feature, work)
    for left_constant, constant in steps:
        score = _add(constant, score, work) if left_constant else _add(score, constant, work)
    _bump(work, "path_scores_completed")
    return score


def _binary_steps(low_key, high_key, event_key):
    """Reconstruct only the integer search itinerary, not score evaluations."""
    left, right, steps = low_key + 1, high_key, 0
    need(left <= event_key <= right, "certified first event lies in search domain")
    while left < right:
        midpoint = left + (right - left) // 2
        if midpoint >= event_key:
            right = midpoint
        else:
            left = midpoint + 1
        steps += 1
        need(steps <= 64, "bounded original binary itinerary")
    need(left == event_key, "integer search ends at independently certified event")
    return steps


def verify_catalogue(input_bytes, output_bytes, checkpoint):
    """Verify the complete fixed-domain binary output and all 25 work fields.

    Outer identity/whole-file authentication and original exit/cost belong to
    the owner.  Header equality here is consistency, not proof of source origin.
    No actual policy values or edited model are constructed.
    """
    need(type(input_bytes) is bytes and len(input_bytes) == INPUT_BYTES, "exact full input extent")
    need(type(output_bytes) is bytes and len(output_bytes) == OUTPUT_BYTES, "exact full output extent")
    progress = Progress(checkpoint)
    progress.check()
    inp, out = Cursor(input_bytes, "input"), Cursor(output_bytes, "output")
    _header(inp, b"HPCSWI01")
    _header(out, b"HPCSWO01")
    head = tuple(inp.word() for _ in range(196))
    need(all((word & ~SIGN) <= BOUND_Q for word in head[:147]), "all original Q147 bounded by 65536")
    original_integers = tuple(integer_1074(word) for word in head[:147])
    norm_sum = sum(word * word for word in original_integers)
    descriptors, radius_checks = _axis_descriptors(inp, head, norm_sum, progress)
    need(inp.pos == HEADER_BYTES + HEAD_BYTES + AXES * AXIS_BYTES, "fixed start of complete state payload")
    state_offset = inp.pos
    hidden, scores = array("Q"), array("Q")
    masks, keep = bytearray(), bytearray()
    cache = RowCache()
    actual_work = {"exact_mul_calls": 0, "exact_add_calls": 0,
                   "full_rows_completed": 0, "path_scores_completed": 0}
    expected_work = {name: 0 for name in COUNTER_NAMES}
    input_winner_checks = 0
    for state in range(N):
        if state % 32 == 0:
            progress.check()
        row_start = inp.pos
        h = tuple(inp.word() for _ in range(49))
        need(all((word & ~SIGN) <= POS_ONE for word in h) and h[48] == POS_ONE,
             "bounded complete hidden row and literal +1 bias feature")
        s = tuple(inp.word() for _ in range(6))
        need(s[0] == 0 and (s[4] & ~SIGN) <= POS_ONE and (s[5] & ~SIGN) <= POS_ONE,
             "original STOP +0 and bounded fixed terminal scores")
        mask, winner = inp.number(1), inp.number(1)
        need(mask < 64 and mask & 0x31 == 0x31 and inp.take(6) == bytes(6),
             "original full legal mask and reserved zeros")
        need(winner == first_index_argmax(s, mask), "original complete first-index KEEP winner")
        input_winner_checks += 1
        hidden.extend(h); scores.extend(s); masks.append(mask); keep.append(winner)
        for row in range(3):
            full = _row_circuit(head[row * 49:(row + 1) * 49], h, actual_work)
            native_word = out.word()
            need(full[4] == s[row + 1] == native_word, "full original Q word reconstruction, including illegal actions")
            cache.append(full)
            expected_work["baseline_rows"] += 1
            expected_work["baseline_muls"] += 49
            expected_work["baseline_adds"] += 49
            expected_work["baseline_word_checks"] += 1
        need(inp.pos - row_start == STATE_BYTES, "exact 448-byte state record")
    inp.end()
    need(out.pos == HEADER_BYTES + N * 3 * 8, "complete original-Q output block")
    baseline_actual = dict(actual_work)
    need(baseline_actual["exact_mul_calls"] == baseline_actual["exact_add_calls"] == 1277136
         and baseline_actual["full_rows_completed"] == 26064, "actual independent baseline operation counts")
    axis_reports = []
    own_anchor_calls = own_endpoint_calls = own_boundary_calls = 0
    integer_search_steps = 0
    for axis_number, (coordinate, anchor, low, high, raw_descriptor) in enumerate(descriptors):
        progress.check()
        axis_start = out.pos
        need(out.take(AXIS_BYTES) == raw_descriptor, "literal corresponding axis descriptor copied unchanged")
        row, column = divmod(coordinate, 49)
        action = row + 1
        low_key, high_key = ordered_key(low), ordered_key(high)
        path_length = (10, 10, 9, 8, 7, 6)[column // 8]
        axis_counts = {name: 0 for name in (
            "legal", "illegal", "positive", "negative", "zero", "constant", "events",
            "increasing_events", "decreasing_events", "search_steps", "score_calls", "path_adds")}
        for state in range(N):
            if state % 64 == 0:
                progress.check()
            flags, event = out.number(1), out.number(8)
            feature = hidden[state * 49 + column]
            if (feature & ~SIGN) == 0:
                direction_flag, direction_name = 32, "zero"
            elif feature & SIGN:
                direction_flag, direction_name = 16, "negative"
            else:
                direction_flag, direction_name = 8, "positive"
            expected_work["states_classified"] += 1
            if not masks[state] & (1 << action):
                need(flags == direction_flag and event == 0, "illegal axis record has only exact direction and no event")
                expected_work["illegal_pairs"] += 1
                axis_counts["illegal"] += 1
                continue
            expected_work["legal_pairs"] += 1
            expected_work[direction_name + "_pairs"] += 1
            expected_work["paths_compiled"] += 1
            expected_work["anchor_calls"] += 1
            expected_work["endpoint_calls"] += 2
            axis_counts["legal"] += 1
            axis_counts[direction_name] += 1
            fixed_scores = tuple(scores[state * 6:(state + 1) * 6])
            competitor = _competitor(fixed_scores, masks[state], action)
            competitor_score = fixed_scores[competitor]
            steps = cache.path(state, row, column)
            anchor_score = _path_score(anchor, feature, steps, actual_work)
            anchor_wins = _wins(anchor_score, competitor_score, action, competitor)
            need(anchor_score == fixed_scores[action]
                 and (action if anchor_wins else competitor) == keep[state],
                 "compiled original anchor score AND complete original KEEP winner")
            own_anchor_calls += 1
            expected_work["original_anchor_path_checks"] += 1
            low_score = _path_score(low, feature, steps, actual_work)
            high_score = _path_score(high, feature, steps, actual_work)
            own_endpoint_calls += 2
            low_wins = _wins(low_score, competitor_score, action, competitor)
            high_wins = _wins(high_score, competitor_score, action, competitor)
            if direction_name == "zero":
                need(anchor_score == low_score == high_score and low_wins == high_wins,
                     "either signed-zero feature gives a word-constant final score")
            elif direction_name == "positive":
                need(not low_wins or high_wins, "positive source-path winner monotonic endpoint orientation")
            else:
                need(not high_wins or low_wins, "negative source-path winner monotonic endpoint orientation")
            expected_flags = direction_flag | 1 | (2 if low_wins else 0)
            search_steps, event_count = 0, 0
            if low_wins == high_wins:
                need(event == 0, "legal constant-policy record has canonical zero event field")
                expected_work["constant_pairs"] += 1
                axis_counts["constant"] += 1
            else:
                expected_flags |= 4
                event_word = _word(event)
                event_key = ordered_key(event_word)
                need(low_key < event_key <= high_key, "transition is strictly after low and inside domain")
                previous_word = word_from_key(event_key - 1)
                need(not (previous_word == SIGN and event_word == 0), "no event between the two zero encodings")
                boundary_score = _path_score(event_word, feature, steps, actual_work)
                previous_score = _path_score(previous_word, feature, steps, actual_work)
                own_boundary_calls += 2
                need(_wins(boundary_score, competitor_score, action, competitor) == high_wins
                     and _wins(previous_score, competitor_score, action, competitor) == low_wins,
                     "exact adjacent RN witnesses prove the first changed winner")
                event_count = 1
                search_steps = _binary_steps(low_key, high_key, event_key)
                integer_search_steps += search_steps
                expected_work["events"] += 1
                expected_work["boundary_calls"] += 2
                expected_work["search_calls"] += search_steps
                expected_work["binary_steps"] += search_steps
                event_name = "increasing_events" if direction_name == "positive" else "decreasing_events"
                need(direction_name != "zero", "no signed-zero-feature transition")
                expected_work[event_name] += 1
                axis_counts[event_name] += 1
                axis_counts["events"] += 1
            need(flags == expected_flags, "all eight record flag bits exactly reconstructed")
            calls = 3 + search_steps + 2 * event_count
            expected_work["score_calls"] += calls
            expected_work["path_muls"] += calls
            expected_work["path_adds"] += path_length * calls
            axis_counts["search_steps"] += search_steps
            axis_counts["score_calls"] += calls
            axis_counts["path_adds"] += path_length * calls
        need(out.pos - axis_start == AXIS_BLOCK_BYTES, "complete 8688-record fixed axis block")
        need(axis_counts["legal"] + axis_counts["illegal"] == N
             and axis_counts["positive"] + axis_counts["negative"] + axis_counts["zero"] == axis_counts["legal"]
             and axis_counts["constant"] + axis_counts["events"] == axis_counts["legal"],
             "complete per-axis classification")
        expected_work["axes_completed"] += 1
        axis_reports.append({"axis_index": axis_number, "coordinate": coordinate, "row": row,
            "column": column, "action": action, "anchor_word": word_hex(anchor),
            "low_word": word_hex(low), "high_word": word_hex(high),
            "source_path_additions": path_length, "counts": axis_counts,
            "complete_axis_block_sha256": hashlib.sha256(output_bytes[axis_start:out.pos]).hexdigest()})
    need(out.take(8) == b"HPCSWC01" and out.number(4) == 25 and out.number(4) == 0,
         "exact complete 25-field footer header")
    actual_counters = {name: out.number(8) for name in COUNTER_NAMES}
    out.end()
    need(actual_counters == expected_work, "all 25 declared native work fields equal independent complete reconstruction")
    need(expected_work["axes_completed"] == 144 and expected_work["states_classified"] == 1251072
         and expected_work["baseline_rows"] == expected_work["baseline_word_checks"] == 26064,
         "complete fixed-domain structural coverage")
    need(expected_work["legal_pairs"] + expected_work["illegal_pairs"] == 1251072
         and expected_work["paths_compiled"] == expected_work["original_anchor_path_checks"]
         == expected_work["anchor_calls"] == expected_work["legal_pairs"], "exact legal-path coverage")
    need(expected_work["positive_pairs"] + expected_work["negative_pairs"] + expected_work["zero_pairs"]
         == expected_work["constant_pairs"] + expected_work["events"] == expected_work["legal_pairs"],
         "complete direction and event partitions")
    need(expected_work["endpoint_calls"] == 2 * expected_work["legal_pairs"]
         and expected_work["boundary_calls"] == 2 * expected_work["events"]
         and expected_work["increasing_events"] + expected_work["decreasing_events"] == expected_work["events"],
         "exact fixed endpoint and boundary coverage")
    need(expected_work["score_calls"] == expected_work["anchor_calls"] + expected_work["endpoint_calls"]
         + expected_work["search_calls"] + expected_work["boundary_calls"]
         and expected_work["search_calls"] == expected_work["binary_steps"] == integer_search_steps
         and expected_work["path_muls"] == expected_work["score_calls"], "native complete arithmetic ledger")
    own_paths = own_anchor_calls + own_endpoint_calls + own_boundary_calls
    need(actual_work["path_scores_completed"] == own_paths
         and actual_work["exact_mul_calls"] - baseline_actual["exact_mul_calls"] == own_paths,
         "independent reader actual path calls, excluding reconstructed search itinerary")
    progress.check()
    input_sha, output_sha = hashlib.sha256(input_bytes).hexdigest(), hashlib.sha256(output_bytes).hexdigest()
    return {
        "schema": "hepta.original-q147.coordinate-catalogue-independent.v1",
        "status": "PASS_INDEPENDENT_COMPLETE_144_COORDINATE_CATALOGUE",
        "input": {"bytes": len(input_bytes), "sha256": input_sha},
        "output": {"bytes": len(output_bytes), "sha256": output_sha},
        "literal_header_identities": {"model": MODEL_SHA256, "forward": FORWARD_SHA256, "context": CONTEXT_SHA256},
        "theory_sha256": THEORY_SHA256,
        "original_head_words_sha256": hashlib.sha256(input_bytes[HEADER_BYTES:HEADER_BYTES + HEAD_BYTES]).hexdigest(),
        "original_state_records_sha256": hashlib.sha256(input_bytes[state_offset:]).hexdigest(),
        "states": N, "axes": AXES, "all_196_head_words_parsed": True,
        "original_Q_radius_squared": {"coefficient_hex": format(norm_sum, "x"), "exponent": -2150},
        "axes_verified": axis_reports, "native_counters_reconstructed": expected_work,
        "independent_work": {
            **actual_work, "baseline": baseline_actual, "input_KEEP_winner_checks": input_winner_checks,
            "original_Q_radius_words": 147, "radius_endpoint_and_outward_neighbor_checks": radius_checks,
            "anchor_score_calls": own_anchor_calls, "endpoint_score_calls": own_endpoint_calls,
            "boundary_score_calls": own_boundary_calls, "adaptive_RN_search_calls": 0,
            "integer_search_midpoint_steps": integer_search_steps,
            "compiled_original_only_paths": expected_work["legal_pairs"],
            "constant_subtree_RN_recomputation_after_baseline": 0,
            "state_axis_records_checked": expected_work["states_classified"],
            "source_constant_cache_bytes": cache.byte_size(),
            "hidden_and_score_cache_bytes": (len(hidden) + len(scores)) * 8,
            "checkpoint_calls_before_return": progress.calls,
            "policy_DP": 0, "occupancy": 0, "backbone_forward_calls": 0,
            "gradient_updates": 0, "model_artifact_materializations": 0,
            "value_or_quality_selection": 0,
            "work_scope": "new exact source/path RN arithmetic plus integer/byte checks; not all Python instructions",
        },
        "scope": {
            "complete_144_nonbias_axes_under_declared_literal_RN_circuit": True,
            "previous_three_bias_axes_reexecuted": False,
            "all_147_axis_value_optimality_proved_here": False,
            "all_Q147_simultaneous_optimality_claim": False,
            "policy_values_or_quality_verified_here": False,
            "header_echo_authenticates_source_files": False,
            "full_original_artifact_and_capture_authority_verified_here": False,
            "compiler_or_native_execution_completion_verified_here": False,
            "B_terminal_arithmetic_recomputed_here": False,
            "current_Q24_or_financial_generalization_claim": False,
            "production_write": False,
        },
    }
