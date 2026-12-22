"""Supply-chain integrity for published checkpoints: opt-in pins and digest checks.

Runtime loaders keep the Hub default revision unless the caller supplies one. This preserves
compatibility with existing offline caches, including ``HF_HUB_OFFLINE=1`` deployments. The
reviewed commit SHAs below are available for callers that opt in, and every loader accepts an
optional SHA-256 map to verify artifact integrity before weights reach the runtime.

Both halves are reachable the same way. `expected_sha256` falls back to
``LAYA_SHA256_DIGESTS``, and `resolve_revision` falls back to ``LAYA_REVISION``: a commit, branch
or tag applied to every checkpoint load, or the word ``reviewed`` to use `PINNED_REVISIONS` for
whichever repository is being loaded. A `revision` argument still outranks the environment, and an
unset or empty ``LAYA_REVISION`` leaves today's behaviour exactly as it was, so a container pins
its checkpoints with one environment line and no code.

The env fallback is for checkpoints, i.e. the loads in this module's callers (`Agent`,
`ONNXAgent`). `common.build_model`'s training-time base-encoder load is deliberately excluded:
that is a different repository, and it has no reviewed SHA here to resolve to.
"""
import hashlib
import json
import ntpath
import os
from typing import Dict, Optional

# Opt-in reviewed commit SHAs of the published checkpoints. They are not applied
# implicitly, so existing Hub/offline caches keep working; pass one explicitly to pin a load.
PINNED_REVISIONS: Dict[str, str] = {
    "convaiinnovations/laya": "55cf4c4ebb4ebe31b2550e8bdf3bd21b99753851",
    "convaiinnovations/laya-multilingual": "e4e9ddf21a7b1903b7acffd8814ad4307bf63a67",
    "convaiinnovations/laya-typed-decisions": "1a793eb568e6718f15941d08f85432581df534e3",
}

#: Opt-in `LAYA_REVISION` value meaning "the reviewed SHA of the repository being loaded".
#: The alternative is a commit/branch/tag, which is applied to every checkpoint load instead.
REVIEWED = "reviewed"


def _reviewed_pin(model_id_or_path: str) -> Optional[str]:
    """The reviewed SHA for `model_id_or_path`, matching repo ids case-insensitively.

    Hugging Face repo ids are case-insensitive -- ``ConvaiInnovations/Laya`` resolves to the
    same repository as ``convaiinnovations/laya`` -- so a load that spells a released
    checkpoint differently must still find its pin. Refusing it instead would report a
    missing reviewed SHA for a repository that has one, which is the opposite of what the
    control exists for. The table's keys keep the canonical lowercase spelling.
    """
    pinned = PINNED_REVISIONS.get(model_id_or_path)
    if pinned is not None:
        return pinned
    wanted = model_id_or_path.lower()
    for repo, sha in PINNED_REVISIONS.items():
        if repo.lower() == wanted:
            return sha
    return None


def resolve_revision(model_id_or_path: str, revision: Optional[str] = None) -> Optional[str]:
    """Pick the revision to download.

    An explicit `revision` is returned unchanged. Otherwise ``LAYA_REVISION``, stripped; empty or
    unset means "not asked for". The variable holds either a commit SHA/branch/tag, applied to
    every checkpoint load the way `Router(revision=)` applies one, or the word ``reviewed``, which
    looks `model_id_or_path` up in `PINNED_REVISIONS` -- case-insensitively, the way the Hub
    itself reads repo ids, so `laya.load("ConvaiInnovations/Laya")` finds its pin.

    ``reviewed`` for a repository the table has no entry for raises rather than loading it
    unpinned: a pin that quietly resolves to nothing is the failure mode this control exists to
    prevent, and `verify_digests` refuses on the same principle. Everything else returns None so
    huggingface_hub applies its normal default, preserving existing online/offline caches.
    """
    value = (revision or os.environ.get("LAYA_REVISION", "")).strip()
    if not value:
        return None
    if value == REVIEWED:
