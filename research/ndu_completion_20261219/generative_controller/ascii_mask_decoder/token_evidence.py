"""Replayable ASCII token-table and observed termination records; no model calls."""
import hashlib

from mask_fsa import Cursor, require


def token_table_document(admission, model_revision):
    """Retain the entire admitted table and the identities needed for independent replay."""
    admission.verify_binding(admission._tokenizer)
    return {"schema": "hepta.ndu.accepted-ascii-token-table.v1", "model_revision": model_revision,
            "tokenizer_contract_sha256": admission._contract_sha256,
            "tokenizer_files": admission.receipt["files"],
            "live_special_token_ids": sorted(admission._tokenizer.all_special_ids),
            "excluded_added_or_special_ids": admission.receipt["definition"]["excluded_added_ids"],
            "eos_token_ids": list(admission.eos_ids),
            "ordinary_entries": [[token, raw.decode("ascii")]
                                 for token, raw in sorted(admission.table.payloads.items())]}


def termination_record(machine, token_ids, raw_text, token_table_sha256):
    """Construct offsets from the committed IDs, never from a caller's success flag."""
    require(machine.complete(token_ids) == raw_text, "raw text differs from actual token bytes")
    require(type(token_table_sha256) is str and len(token_table_sha256) == 64
            and all(char in "0123456789abcdef" for char in token_table_sha256), "invalid table identity")
    cursor, steps = Cursor(), []
    for token in token_ids:
        successor = machine.advance(cursor, token)
        steps.append([token, cursor.position, successor.position])
        cursor = successor
    return {"schema": "hepta.ndu.ascii-mask-termination.v1",
            "mask_sha256": hashlib.sha256(machine.mask).hexdigest(),
            "raw_text_sha256": hashlib.sha256(raw_text.encode("ascii")).hexdigest(),
            "token_table_sha256": token_table_sha256, "maximum_new_tokens": machine.maximum_new_tokens,
            "terminal_eos_id": token_ids[-1], "steps": steps}
