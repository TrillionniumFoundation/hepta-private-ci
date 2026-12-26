"""Six saved rows: finite binary64 comparison by integer words only."""
TARGETS = ((66, 'exposed128_iid_17', 251, 1, 4),
           (75, 'exposed128_iid_26', 117, 3, 5),
           (80, 'exposed128_iid_31', 20, 2, 1),
           (90, 'exposed128_iid_41', 8, 1, 2),
           (104, 'exposed128_iid_55', 116, 2, 1),
           (112, 'exposed128_iid_63', 30, 2, 1))
TERMINAL = (0, 4, 5)
MASK64 = (1 << 64)-1


def need(ok, text):
    if not ok:
        raise ValueError(text)


def numeric_key(word):
    need(type(word) is int and 0 <= word <= MASK64
         and ((word >> 52) & 2047) != 2047, 'finite binary64 word')
    if word & ((1 << 63)-1) == 0:
        return 1 << 63
    return (~word & MASK64) if word >> 63 else (word | (1 << 63))


def describe(word):
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52)-1)
    sign = -1 if word >> 63 else 1
    significand = fraction if exponent == 0 else (1 << 52) | fraction
    power = -1074 if exponent == 0 else exponent-1075
    return {'raw_word_hex': f'{word:016x}',
            'raw_word_little_endian_hex': word.to_bytes(8, 'little').hex(),
            'exact_significand': str(sign*significand),
            'exact_power_of_two': power,
            'signed_zero': bool(significand == 0 and word >> 63)}


def inspect_saved_row(identity, raw_q6, mask, saved_e6, saved_r3, counts):
    """No float, Fraction, H, dot, branch search or model evaluation."""
    need(identity in TARGETS and type(raw_q6) is bytes and len(raw_q6) == 48,
         'one of the six fixed rows and complete q6 words')
    ordinal, case_id, state, expected_e6, target = identity
    need(type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask),
         'original six legal flags')
    need(saved_e6 == expected_e6 and saved_r3 == target and mask[target] and mask[saved_e6],
         'original saved two-parent actions and legal fixed target')
    words, keys = [], []
    for j in range(6):
        word = int.from_bytes(raw_q6[8*j:8*j+8], 'little')
        words.append(word)
        counts['saved_F64_word_reads'] += 1
        counts['finite_word_checks'] += 1
        keys.append(numeric_key(word))
    need(words[0] == 0, 'original positive-zero STOP word')
    legal = [a for a in range(6) if mask[a]]
    need(bool(legal), 'nonempty original legal mask')
    chosen = legal[0]
    for a in legal[1:]:
        counts['saved_first_legal_comparisons'] += 1
        if keys[a] > keys[chosen]:
            chosen = a
    counts['saved_first_legal_calls'] += 1
    need(chosen == saved_e6, 'saved q6 agrees with same-call E6 action')
    checks = []
    if target in TERMINAL:
        counts['terminal_target_states'] += 1
        for opponent in TERMINAL:
            if opponent == target or not mask[opponent]:
                continue
            strict = target > opponent
            passed = keys[target] > keys[opponent] if strict else keys[target] >= keys[opponent]
            counts['fixed_terminal_target_comparisons'] += 1
            checks.append({'target': target, 'opponent': opponent,
                           'strict_due_to_first_legal': strict, 'passed': passed,
                           'target_word_hex': f'{words[target]:016x}',
                           'opponent_word_hex': f'{words[opponent]:016x}'})
    else:
        counts['continuation_target_states_not_decided_by_this_gate'] += 1
    counts['saved_score_descriptions'] += 6
    return {'ordinal': ordinal, 'case_id': case_id, 'state': state,
            'mask': mask, 'saved_e6_action': saved_e6, 'saved_r3_target': target,
            'q6_words': [describe(w) for w in words],
            'saved_first_legal_action': chosen,
            'fixed_terminal_checks': checks,
            'constant_rows_passed': all(x['passed'] for x in checks),
            'scope': ('fixed terminal necessary condition only' if target in TERMINAL
                      else 'variable continuation target; not decided by this gate')}
