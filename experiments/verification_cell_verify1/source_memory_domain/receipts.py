"""Verify mathematical Ed25519 integrity without assigning signer authority."""

import re

from ..model_protocol import canonical, digest
from .contracts import fields


SCHEMA = "hepta.source-memory-domain-receipt.recovery-v2"


def verify_receipt(receipt, expected_statement):
    fields(receipt, ("schema", "algorithm", "public_key_hex", "signature_hex", "statement"))
    if receipt["schema"] != SCHEMA or receipt["algorithm"] != "Ed25519":
        raise ValueError("registered signed integrity envelope required")
    for key, length in (("public_key_hex", 64), ("signature_hex", 128)):
        if type(receipt[key]) is not str or re.fullmatch(r"[0-9a-f]{"+str(length)+r"}", receipt[key]) is None:
            raise ValueError("canonical Ed25519 key and signature required")
    # The optional cryptography dependency is needed only for signed receipts.
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    matches = receipt["statement"] == expected_statement
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(receipt["public_key_hex"])).verify(
            bytes.fromhex(receipt["signature_hex"]), canonical(receipt["statement"]).encode())
        valid = True
    except InvalidSignature:
        valid = False
    return dict(signature_valid=valid, statement_matches=matches,
                integrity_verified=valid and matches, signer_authority="UNANCHORED",
                native_authority=False, receipt_sha256=digest(receipt))
