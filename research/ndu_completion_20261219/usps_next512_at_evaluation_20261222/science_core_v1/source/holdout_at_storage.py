"""Fixed context documents for the existing owned writer. No file API."""
import hashlib
import json
import time
from single_path_support import need

MIB = 1 << 20
CAPS = dict(law=4*MIB, audit=8*MIB, score=32768, intent=16384, commit=65536,
            factor=65536, checkpoint=262144, comparison=4*MIB, failure=16*MIB)
PER_GROUP_COUNTS = dict(law=24, audit=8, score=8, intent=8, commit=8,
                        factor=1, checkpoint=1, comparison=1, failure=1)
PIECES_PER_DOCUMENT = 2000000


def new_work():
    return dict(schema="hepta.usps-next512.serialization.v1",
        documents=[], calls={k: 0 for k in CAPS}, reserved_bytes=0,
        returned_bytes=0, pieces=0, hash_bytes=0, first_error=None,
        ordinary_IO="only the original owner callback performs file operations")


def encoded(value, role, work, deadline):
    need(role in CAPS and work["calls"][role] < PER_GROUP_COUNTS[role], "fixed_group_document_slots")
    cap = CAPS[role]
    work["calls"][role] += 1
    work["reserved_bytes"] += cap
    row = dict(role=role, cap=cap, bytes=0, pieces=0, complete=False, pin=None, error=None)
    work["documents"].append(row)
    raw = bytearray()
    try:
        encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        for piece in encoder.iterencode(value):
            need(time.monotonic() < deadline and row["pieces"] < PIECES_PER_DOCUMENT,
                 "bounded_context_serialization")
            need(piece.isascii() and len(raw) + len(piece) + 1 <= cap, "fixed_document_byte_cap")
            row["pieces"] += 1
            work["pieces"] += 1
            chunk = piece.encode("ascii")
            raw.extend(chunk)
            row["bytes"] += len(chunk)
            work["returned_bytes"] += len(chunk)
        raw.extend(b"\n")
        row["bytes"] += 1
        work["returned_bytes"] += 1
        result = bytes(raw)
        work["hash_bytes"] += len(result)
        row["pin"] = dict(bytes=len(result), sha256=hashlib.sha256(result).hexdigest())
        row["complete"] = True
        return result, dict(row["pin"])
    except BaseException as error:
        row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        if work["first_error"] is None:
            work["first_error"] = dict(row["error"])
        raise


def write_verified(write_owned, name, raw, expected):
    """Caller supplies the original create-only/fsync/whole-readback writer."""
    need(callable(write_owned) and type(name) is str and "/" not in name and "\\" not in name,
         "owned_flat_context_document")
    receipt = write_owned(name, raw)
    need(type(receipt) is dict and receipt == expected, "owner_complete_bytes_readback_receipt")
    return dict(receipt)


def pack_audit(groups, reward, group_pins, metadata):
    """Lossless shared image storage after complete word equality. Not a new law."""
    need(reward["complete"] is True and len(groups) == len(group_pins) == 3,
         "complete_audit_pack")
    packed = []
    for group, original_pin in zip(groups, group_pins):
        law = dict(group["law"])
        leaves = []
        for leaf in law["leaves"]:
            item = {k: v for k, v in leaf.items() if k != "image_hex"}
            index = leaf["leaf_index"]
            if leaf["output_evaluated"]:
                need(tuple(leaf["image_hex"]) == tuple(reward["anchors"][index]["image_hex"]),
                     "lossless_actual_image_reference")
                item["image_anchor"] = index
            else:
                need(leaf["image_hex"] is None, "zero_image_is_not_deduplicated")
                item["image_anchor"] = None
            leaves.append(item)
        law["leaves"] = leaves
        packed.append(dict(group=dict(group, law=law), original_group_pin=original_pin))
    return dict(schema="hepta.usps-next512.context-audit.v1", metadata=metadata,
        groups=packed, reward=reward, exact_reconstruction="restore image_hex from matching reward.anchors; delete image_anchor",
        synthetic_or_unevaluated_old_outputs=False, no_new_exponent_during_reconstruction=True)


def compact_scores(reward, metadata):
    need(reward["complete"] is True and len(reward["scores"]) == 3, "complete_metric_projection")
    fields = ("schema", "profile", "policy", "generation_profile", "index", "identity", "label",
              "binding", "reward_moment160", "known_linear_path_budget_pass",
              "known_linear_expected_budget_pass")
    rows = []
    for score in reward["scores"]:
        row = {k: score[k] for k in fields}
        row["expectations"] = {k: score["expectations"][k] for k in
            ("negative_quality", "pixel", "normalized_linear_mac", "raw_linear_mac")}
        rows.append(row)
    return dict(schema="hepta.usps-next512.context-scores.v1", metadata=metadata,
                scores=rows, unchanged_projection=True, physical_budget_pass=None)
