"""Resolve a reviewed lock while retaining the original historical compiler."""

LEGACY_REVISION = "0de5657a80f96b138525ac7ee9ce11712a83a10d"
LEGACY_BOOTSTRAP = "76fe758bc49499046169a5b4798c31d57366344c23530b35bc489e4008639273"


def compiler_identity(lock):
    """Return exact revision/image identities, never an artifact's self-report."""
    if lock.get("schema") != "codex.hia.toolchain.v1":
        raise RuntimeError("unknown native toolchain lock schema")
    revision = lock.get("revision")
    image = lock.get("bootstrap_sha256")
    if image is None and revision == LEGACY_REVISION:
        image = LEGACY_BOOTSTRAP
    for value, length in ((revision, 40), (image, 64)):
        if (not isinstance(value, str) or len(value) != length
                or any(c not in "0123456789abcdef" for c in value)):
            raise RuntimeError("toolchain requires exact lowercase revision and bootstrap hashes")
    return revision, image
