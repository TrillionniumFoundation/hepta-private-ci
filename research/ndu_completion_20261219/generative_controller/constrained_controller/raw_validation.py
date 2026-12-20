"""Independent byte-table reconstruction and observed FSA/score replay, no labels."""
from .uncertainty_observation import need, step_statistics

EOS_IDS = (151643, 151645)
PRINTABLE = frozenset(range(32, 127)) - {95}
TOKENIZER_FILES = {
    "tokenizer.json": (11422654, "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"),
    "tokenizer_config.json": (9732, "d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101")}


def reconstruct_token_bytes(definition):
    """Derive the full eligible table independently from the pinned tokenizer JSON."""
    decoder = definition["decoder"]
    need(type(decoder) is dict and decoder.get("type") == "ByteLevel" and
         set(decoder) <= {"type", "add_prefix_space", "trim_offsets", "use_regex"}, "sole ByteLevel decoder")
    need(all(type(value) is bool for key, value in decoder.items() if key != "type"), "ByteLevel options")
    normalizer = definition.get("normalizer")
    need(normalizer is None or (type(normalizer) is dict and normalizer == {"type": "NFC"}), "identity or exact NFC ASCII-fixed-point normalizer")
    need(definition["model"]["type"] == "BPE", "fixed BPE model")
    added = definition["added_tokens"]
    added_ids = [row["id"] for row in added]
    need(all(type(value) is int and value >= 0 for value in added_ids) and len(set(added_ids)) == len(added_ids), "unique added token IDs")
    need(all(type(row["special"]) is bool and type(row["content"]) is str and row["content"] for row in added), "added token roles")
    special = {row["id"] for row in added if row["special"]}
    need(set(EOS_IDS) <= special, "registered terminal EOS")
    direct = set(range(33, 127)) | set(range(161, 173)) | set(range(174, 256))
    inverse, extra = {}, 256
    for byte in range(256):
        char = chr(byte) if byte in direct else chr(extra)
        extra += byte not in direct
        inverse[char] = byte
    need(len(inverse) == 256 and set(inverse.values()) == set(range(256)), "canonical byte alphabet bijection")
    vocabulary = definition["model"]["vocab"]
    need(type(vocabulary) is dict and vocabulary and all(type(token) is str and type(value) is int and value >= 0
         for token, value in vocabulary.items()), "base vocabulary")
    need(len(set(vocabulary.values())) == len(vocabulary), "unique base token IDs")
    excluded, table = set(added_ids), {}
    for spelling, token in vocabulary.items():
        if token in excluded or any(char not in inverse for char in spelling):
            continue
        payload = bytes(inverse[char] for char in spelling)
        if 1 <= len(payload) <= 63 and all(byte in PRINTABLE for byte in payload):
            table[token] = payload
    one_byte = {payload[0] for payload in table.values() if len(payload) == 1}
    need(one_byte == PRINTABLE, "complete printable one-byte coverage")
    need(not set(table).intersection(EOS_IDS), "terminal EOS excluded from ordinary table")
    return table


def mask_bytes(damaged):
    need(type(damaged) is str and damaged.isascii() and 4 <= len(damaged) <= 63, "cohort ASCII length")
    mask = damaged.encode("ascii")
    need(all(32 <= byte <= 126 for byte in mask) and mask[0] != 32 and mask[-1] != 32, "printable mask without outer spaces")
    need(all(byte != 95 if i % 2 == 0 else byte in (95, 32) for i, byte in enumerate(mask)), "frozen alternating mask convention")
    return mask


def matches(payload, mask, start):
    return (type(payload) is bytes and 1 <= len(payload) <= 63 and 0 <= start <= len(mask)
            and start + len(payload) <= len(mask) and all(
        (33 <= byte <= 126 and byte != 95) if expected == 95 else byte == expected
        for byte, expected in zip(payload, mask[start:start + len(payload)])))


def completing_singleton_witness(mask, table):
    """One-byte coverage supplies an independent backwards completion witness."""
    singletons = {payload[0]: token for token, payload in table.items() if len(payload) == 1}
    need(set(singletons) == PRINTABLE, "singleton coverage required before replay")
    viable, witness = [False] * (len(mask) + 1), [None] * len(mask)
    viable[-1] = True
    for position in range(len(mask) - 1, -1, -1):
        byte = 33 if mask[position] == 95 else mask[position]
        token = singletons.get(byte)
        need(token is not None and viable[position + 1], "missing completing singleton")
        witness[position] = token
        viable[position] = True
    return viable, witness


def replay_completed_output(damaged, row, table):
    """Recompute every offset/support/score statistic; never trust a passed flag."""
    mask = mask_bytes(damaged)
    viable, witness = completing_singleton_witness(mask, table)
    ids, observations = row["output_token_ids"], row["token_observations"]
    need(type(ids) is list and 2 <= len(ids) <= len(mask) + 1 and row["output_token_count"] == len(ids), "completed token count")
    need(all(type(token) is int and token >= 0 for token in ids), "committed token IDs")
    need(ids[-1] in EOS_IDS and all(token not in EOS_IDS for token in ids[:-1]), "terminal-only EOS")
    need(row["terminal_eos_id"] == ids[-1] and row["maximum_new_tokens"] == len(mask) + 1, "declared termination bound")
    need(len(observations) == len(ids), "complete final-score observations")
    position, pieces, steps = 0, [], []
    for index, (token, observation) in enumerate(zip(ids, observations)):
        terminal = token in EOS_IDS
        need(observation["step_index"] == index and observation["selected_token_id"] == token and observation["is_eos"] is terminal,
             "score/committed-token identity")
        stats = step_statistics(observation["support_token_ids"], observation["post_warper_scores"], token)
        need(all(observation[key] == value for key, value in stats.items()), "retained normalized-score values")
        for offered in observation["support_token_ids"]:
            if offered in EOS_IDS:
                need(position == len(mask), "score support offers premature EOS")
            else:
                need(offered in table and matches(table[offered], mask, position)
                     and viable[position + len(table[offered])], "score support offers non-completing token")
        if terminal:
            need(position == len(mask), "EOS before all bytes")
            steps.append([token, position, position])
        else:
            need(token in table and matches(table[token], mask, position), "selected token violates mask")
            end = position + len(table[token])
            need(viable[end], "selected token has no completing suffix")
            steps.append([token, position, end])
            pieces.append(table[token])
            position = end
    raw = b"".join(pieces)
    need(position == len(mask) and raw.decode("ascii") == row["raw_text"], "exact unmodified raw output")
    termination = row["termination_record"]
    need(termination["schema"] == "hepta.ndu.ascii-mask-termination.v1" and termination["steps"] == steps, "termination-record replay")
    need("cleaned" not in row and "known_projected" not in row, "no cleaned/projected substitutes")
    return {"ascii_bytes": len(raw), "non_eos_tokens": len(ids) - 1, "steps_replayed": len(steps),
            "complete_singleton_witness_states": sum(viable), "reference_targets_read": False}
