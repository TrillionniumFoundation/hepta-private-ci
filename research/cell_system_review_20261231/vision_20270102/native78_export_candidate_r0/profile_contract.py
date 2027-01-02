"""Pure admission checks for the proposed borrowed-only profile."""
import hashlib

BORROWED_ONLY_PROFILE = "hepta.hia.program.direct-linux-x86_64-borrowed-only.v1"
CORE_SOURCE_SHA256 = "6f6b4d84bd01bfda69a81ae510f16760b555b2dd39d61cce921502df711053c4"
CORE_SOURCE_BYTES = 62809
CORE_HEADER = b"hia-asm.v1 hepta.hia.program.v9 gaussian_prior_migration_words_r0\n"


def _require_borrowed_only_profile(profile, foreign_exports, structured_bytes, document):
    if type(profile) is not str or profile != BORROWED_ONLY_PROFILE:
        raise ValueError("unknown explicit borrowed export profile")
    if type(foreign_exports) is not tuple or len(foreign_exports) != 1:
        raise ValueError("borrowed-only profile requires one explicit borrowed entry")
    if structured_bytes is not None:
        raise ValueError("borrowed-only profile rejects nominal programs")
    if (type(document) is not dict or "exports" not in document
            or type(document["exports"]) is not list or document["exports"] != []):
        raise ValueError("borrowed-only profile requires an explicit empty scalar list")
    # Original pair, extent, name, loan and return-type checks still follow.


def _close_scalar_exports_source(source):
    if type(source) is not bytes:
        raise ValueError("the pinned original Core source must be bytes")
    if (len(source) != CORE_SOURCE_BYTES
            or hashlib.sha256(source).hexdigest() != CORE_SOURCE_SHA256):
        raise ValueError("the original scientific Core source identity changed")
    if not source.startswith(CORE_HEADER):
        raise ValueError("the original Core header changed")
    return CORE_HEADER + b"exports()\n" + source[len(CORE_HEADER):]
