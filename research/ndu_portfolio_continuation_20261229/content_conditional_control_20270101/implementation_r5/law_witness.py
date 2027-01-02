"""Bounded paired training atoms carried by an already committed live response.

The first paid caller must authenticate and parse the entire frozen bank. A
restored witness preserves that provenance chain; it is not a standalone proof
that a subset belongs to a claimed bank hash.
"""
from fractions import Fraction

from shared_capture_conditional_selector_v1.conditional_law import CellLaw
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, unpack_loss

SCHEMA = "hepta.committed-paired-cell-witness.v1"
MAX_BYTES = 12_288


def create_witness(version, paid, law, validated_rows):
    """Only called after version.bank.verify_supplied_bytes and strict estimator."""
    selected = [r for r in validated_rows if r["features"]["cell"] == paid.features["cell"]
                and r["capture_id"] != paid.capture_id]
    rows = [dict(capture_id=r["capture_id"], image_mse=r["loss_bits"]["image_mse"],
                 video_frame_mse=list(r["loss_bits"]["video_frame_mse"])) for r in selected]
    witness = dict(schema=SCHEMA, bank_generation=version.bank.generation(),
        bank_raw_sha256=version.bank.bank_raw_sha256, bank_raw_bytes=version.bank.bank_raw_bytes,
        bank_canonical_digest=version.bank.bank_canonical_digest,
        model_generation=version.bank.model_generation, query_capture_id=paid.capture_id,
        features=dict(paid.features), law_generation=law.generation, rows=rows,
        initial_full_bank_validation_required=True, standalone_membership_certificate=False)
    if restore_law(version, paid, witness) != law:
        raise ValueError("exact F64 paired-atom witness round trip")
    return witness


def restore_law(version, paid, witness):
    expected_keys = {"schema", "bank_generation", "bank_raw_sha256", "bank_raw_bytes",
        "bank_canonical_digest", "model_generation", "query_capture_id", "features",
        "law_generation", "rows", "initial_full_bank_validation_required",
        "standalone_membership_certificate"}
    if (type(witness) is not dict or set(witness) != expected_keys
            or len(canonical(witness)) > MAX_BYTES or witness["schema"] != SCHEMA
            or witness["bank_generation"] != version.bank.generation()
            or witness["bank_raw_sha256"] != version.bank.bank_raw_sha256
            or type(witness["bank_raw_bytes"]) is not int
            or witness["bank_raw_bytes"] != version.bank.bank_raw_bytes
            or witness["bank_canonical_digest"] != version.bank.bank_canonical_digest
            or witness["model_generation"] != version.bank.model_generation
            or witness["query_capture_id"] != paid.capture_id
            or type(witness["features"]) is not dict
            or canonical(witness["features"]) != canonical(paid.features)
            or witness["initial_full_bank_validation_required"] is not True
            or witness["standalone_membership_certificate"] is not False):
        raise ValueError("bounded committed bank/query witness provenance")
    rows = witness["rows"]
    if type(rows) is not list or not 1 <= len(rows) <= 21:
        raise ValueError("one to 21 ordered training atoms")
    captures, images, videos = [], [], []
    for row in rows:
        if type(row) is not dict or set(row) != {"capture_id", "image_mse", "video_frame_mse"}:
            raise ValueError("exact paired witness atom")
        capture = row["capture_id"]
        if type(capture) is not str or capture not in version.bank.capture_ids or capture == paid.capture_id:
            raise ValueError("original train capture with query self-exclusion")
        words = row["video_frame_mse"]
        if type(words) is not list or len(words) != 4:
            raise ValueError("four ordered future-error coordinates of one training atom")
        captures.append(capture)
        images.append(Fraction.from_float(unpack_loss(row["image_mse"])))
        videos.append(tuple(Fraction.from_float(unpack_loss(x)) for x in words))
    if (len(set(captures)) != len(captures)
            or captures != [x for x in version.bank.capture_ids if x in captures]):
        raise ValueError("unique original training support order")
    lineage = dict(schema="hepta.structural-cell-return-law.v1",
        bank_sha256=version.bank.bank_canonical_digest, features=paid.features,
        query_capture_id=paid.capture_id, support_captures=captures,
        image_model="cell mean point estimate, zero conditional risk",
        video_model="uniform paired four-frame empirical error vectors",
        terminal_rounding="floor utility to 1e-10")
    generation = digest(lineage)
    if generation != witness["law_generation"]:
        raise ValueError("original CellLaw lineage differs")
    return CellLaw(generation, paid.capture_id, paid.features["cell"], tuple(captures),
                   sum(images) / len(images), tuple(videos), tuple(images))
