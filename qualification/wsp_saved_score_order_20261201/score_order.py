"""DRAFT: exact ordering of two already-saved finite binary64 score tables.

This module imports no NumPy and computes no scores, model, exponentials or DP.
The caller owns retention, budgets and execution authorization. No CLI exists.
"""
from __future__ import annotations

import ast
import hashlib
import io
import struct
import zipfile

ROWS = 306
ACTIONS = 6
PAIR_COUNT = ROWS * ACTIONS * (ACTIONS - 1) // 2
SIGN = 1 << 63
MASK = (1 << 64) - 1
EXPONENT = 0x7FF0000000000000
FRACTION = 0x000FFFFFFFFFFFFF
SCORE_BYTES = ROWS * ACTIONS * 8
MAX_HEADER = 4096
MAX_SCORE_MEMBER = SCORE_BYTES + MAX_HEADER + 12
EXPECTED_MEMBERS = {"scores.npy", "belief.npy", "logits.npy"}
INPUT_PINS = {
    "old": (17405, "b117c70888ff0154dd09775a3c110d22758e1fb9a0f12cfbbb6953791fd3399d"),
    "new": (17401, "c438eb3605f7ae8ead15c327ca631211a98ee34df6c24eb878335fa6d8ee5e04"),
    "prior": (9903, "04c07ff650f81ee0ed5fa7cca56f52f6864c7521416cb2fe7e2651d9eda18057"),
}


class OrderRefusal(ValueError):
    pass


def finite_key(word: int) -> int:
    """Integer key for numeric ordering, with both signed zeros equivalent."""
    if type(word) is not int or not 0 <= word <= MASK:
        raise OrderRefusal("WORD_NOT_U64")
    if word & EXPONENT == EXPONENT:
        raise OrderRefusal("NONFINITE_SCORE")
    if word & ~SIGN == 0:
        return SIGN
    return (~word & MASK) if word & SIGN else (word | SIGN)


def _pin(data: bytes) -> dict:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _authenticate(role: str, data: bytes) -> dict:
    if type(data) is not bytes:
        raise OrderRefusal("INPUT_MUST_BE_BYTES")
    observed = _pin(data)
    expected_bytes, expected_sha = INPUT_PINS[role]
    if observed != {"bytes": expected_bytes, "sha256": expected_sha}:
        raise OrderRefusal("WHOLE_INPUT_PIN_MISMATCH:" + role)
    return observed


def _scores_npy(archive: bytes) -> bytes:
    # Whole container authentication occurs before this function. Only scores
    # is decompressed. Other member content/CRC is not claimed checked.
    with zipfile.ZipFile(io.BytesIO(archive), "r") as z:
        infos = z.infolist()
        if len(infos) != 3 or {x.filename for x in infos} != EXPECTED_MEMBERS:
            raise OrderRefusal("NPZ_MEMBER_SET")
        for info in infos:
            if info.flag_bits & 1:
                raise OrderRefusal("ENCRYPTED_MEMBER")
            if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise OrderRefusal("UNSUPPORTED_COMPRESSION")
            if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                raise OrderRefusal("SYMLINK_MEMBER")
        info = z.getinfo("scores.npy")
        if not 0 < info.file_size <= MAX_SCORE_MEMBER:
            raise OrderRefusal("SCORE_MEMBER_SIZE")
        with z.open(info, "r") as f:
            data = f.read(MAX_SCORE_MEMBER + 1)
        if len(data) != info.file_size or len(data) > MAX_SCORE_MEMBER:
            raise OrderRefusal("SCORE_MEMBER_LENGTH")
        # ZipExtFile validates this member's CRC while consuming the full entry.
        return data


def _decode_scores(data: bytes, work: dict, budget) -> tuple[list[int], list[int]]:
    if len(data) < 10 or data[:6] != b"\x93NUMPY":
        raise OrderRefusal("NPY_MAGIC")
    version = tuple(data[6:8])
    if version == (1, 0):
        start = 10
        size = int.from_bytes(data[8:10], "little")
        encoding = "latin1"
    elif version in ((2, 0), (3, 0)):
        if len(data) < 12:
            raise OrderRefusal("NPY_SHORT_HEADER")
        start = 12
        size = int.from_bytes(data[8:12], "little")
        encoding = "utf8" if version == (3, 0) else "latin1"
    else:
        raise OrderRefusal("NPY_VERSION")
    if not 0 < size <= MAX_HEADER or start + size > len(data):
        raise OrderRefusal("NPY_HEADER_SIZE")
    header = data[start:start + size]
    if not header.endswith(b"\n"):
        raise OrderRefusal("NPY_HEADER_NEWLINE")
    tree = ast.parse(header.decode(encoding).strip(), mode="eval")
    if not isinstance(tree.body, ast.Dict):
        raise OrderRefusal("NPY_HEADER_NOT_DICT")
    keys = [ast.literal_eval(k) for k in tree.body.keys]
    if len(keys) != 3 or set(keys) != {"descr", "fortran_order", "shape"}:
        raise OrderRefusal("NPY_HEADER_KEYS")
    value = ast.literal_eval(tree)
    if value["descr"] != "<f8" or value["fortran_order"] is not False:
        raise OrderRefusal("NPY_DTYPE_OR_ORDER")
    shape = value["shape"]
    if type(shape) is not tuple or any(type(v) is not int for v in shape) or shape != (ROWS, ACTIONS):
        raise OrderRefusal("NPY_SHAPE")
    payload = data[start + size:]
    if len(payload) != SCORE_BYTES:
        raise OrderRefusal("NPY_PAYLOAD_LENGTH")
    words, keys = [], []
    for item in struct.iter_unpack("<Q", payload):
        word = item[0]
        words.append(word)
        work["score_words_returned"] += 1
        work["last_word_hex"] = format(word, "016x")
        work["finite_word_checks_attempted"] += 1
        key = finite_key(word)
        keys.append(key)
        work["finite_words_validated"] += 1
        if len(words) % 32 == 0:
            budget()
    return words, keys


def _relation(a: int, b: int) -> int:
    return (a > b) - (a < b)


def compare_saved(old: bytes, new: bytes, prior: bytes, emit, budget, work: dict) -> dict:
    """One fixed-family body; caller must persist prefix/exception externally.

    emit(record) must durably retain each record before returning. budget() is a
    cooperative checkpoint, not a hard process/CPU owner. work is caller-owned
    and remains available after refusal. Input hashes and dimensions are fixed.
    No retries, threshold selection, oracle labels or additional rows exist.
    """
    if work:
        raise OrderRefusal("WORK_MUST_START_EMPTY")
    work.update(schema="hepta-saved-score-order-work-v1",
                authenticated_inputs=0, score_members_returned=0,
                score_tables_decoded=0, score_words_returned=0,
                finite_word_checks_attempted=0, finite_words_validated=0,
                current_role=None, last_word_hex=None,
                pairs_attempted=0, pairs_returned=0, pair_records_emitted=0,
                weak_relations_changed=0, pair_winners_changed=0,
                rows_completed=0, completed=False)
    budget()
    authenticated = {}
    for role, data in (("old", old), ("new", new), ("prior", prior)):
        authenticated[role] = _authenticate(role, data)
        work["authenticated_inputs"] += 1
        emit({"kind": "authenticated_input", "role": role, "pin": authenticated[role]})
        budget()
    tables = []
    for role, data in (("old", old), ("new", new)):
        npy = _scores_npy(data)
        work["score_members_returned"] += 1
        emit({"kind": "score_member_returned", "role": role, "pin": _pin(npy)})
        budget()
        work["current_role"] = role
        words, keys = _decode_scores(npy, work, budget)
        work["score_tables_decoded"] += 1
        tables.append((words, keys))
        emit({"kind": "score_table_admitted", "role": role,
              "shape": [ROWS, ACTIONS], "dtype": "<f8", "c_contiguous": True,
              "words": len(words)})
        budget()
    (old_words, old_keys), (new_words, new_keys) = tables
    first_relation = None
    first_winner = None
    for row in range(ROWS):
        offset = row * ACTIONS
        for i in range(ACTIONS):
            for j in range(i + 1, ACTIONS):
                work["pairs_attempted"] += 1
                a, b = offset + i, offset + j
                ro = _relation(old_keys[a], old_keys[b])
                rn = _relation(new_keys[a], new_keys[b])
                wo = i if ro >= 0 else j
                wn = i if rn >= 0 else j
                relation_changed = ro != rn
                winner_changed = wo != wn
                record = {
                    "kind": "score_pair", "ordinal": work["pairs_attempted"] - 1,
                    "row": row, "actions": [i, j],
                    "old_words_hex": [format(old_words[a], "016x"), format(old_words[b], "016x")],
                    "new_words_hex": [format(new_words[a], "016x"), format(new_words[b], "016x")],
                    "old_relation": ro, "new_relation": rn,
                    "old_pair_winner": wo, "new_pair_winner": wn,
                    "relation_changed": relation_changed, "winner_changed": winner_changed,
                }
                work["pairs_returned"] += 1
                if relation_changed:
                    work["weak_relations_changed"] += 1
                    if first_relation is None:
                        first_relation = [row, i, j]
                if winner_changed:
                    work["pair_winners_changed"] += 1
                    if first_winner is None:
                        first_winner = [row, i, j]
                emit(record)
                work["pair_records_emitted"] += 1
                budget()
        work["rows_completed"] += 1
    if work["pair_records_emitted"] != PAIR_COUNT or work["rows_completed"] != ROWS:
        raise OrderRefusal("INCOMPLETE_FAMILY")
    result = {
        "schema": "hepta-saved-score-order-result-v1",
        "status": "BODY_COMPLETE",
        "inputs": authenticated,
        "rows": ROWS, "actions": ACTIONS, "pairs": PAIR_COUNT,
        "all_weak_relations_equal": work["weak_relations_changed"] == 0,
        "all_pair_winners_equal": work["pair_winners_changed"] == 0,
        "all_common_nonempty_masks_same_lowest_id_argmax": work["pair_winners_changed"] == 0,
        "first_changed_relation": first_relation,
        "first_changed_pair_winner": first_winner,
        "original_exact_word_gate_modified": False,
        "actual_graph_mask_family_examined": False,
        "any_model_or_dp_or_score_recomputation": False,
        "owner_qualification": False,
        "quality_authority": False,
    }
    emit({"kind": "body_result", "result": result, "work_before_final_gate": dict(work)})
    budget()
    work["completed"] = True
    return result
