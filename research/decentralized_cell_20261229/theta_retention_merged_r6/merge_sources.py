"""Construct a reviewable merge from two immutable theta qualifier inputs."""
import difflib
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OURS = HERE.parent / "theta-retention-portability/candidate/tools/hcsn/theta_memory_20261229"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    upstream_bytes = (HERE / "upstream-qualify.py").read_bytes()
    upstream_blob = hashlib.sha1(b"blob " + str(len(upstream_bytes)).encode() + b"\0" + upstream_bytes).hexdigest()
    assert upstream_blob == "0ea9b919d8144c7a87699e5e6f7b8626b84ecd84"
    ours_bytes = (OURS / "qualify.py").read_bytes()
    assert sha(ours_bytes) == "33598723c60a1cdd8c25d87c483d137b76510a41dad1c40e7e14eea2b179b0d3"
    upstream, ours = upstream_bytes.decode(), ours_bytes.decode()
    helpers = ours[ours.index("def _dot2_profiles("):ours.index("def main():")]
    merged = upstream.replace("def main():", helpers + "def main():", 1)
    legacy_start = ours.index("    # Exact-arithmetic K Delta=0 is insufficient:")
    legacy_end = ours.index("    for exponent in (40, 48, 50):", legacy_start)
    legacy = ours[legacy_start:legacy_end].replace(
        "# Revision 5 qualifies the independent dyadic witnesses below instead.",
        "# Revisions 5 and 6 qualify independent dyadic witnesses instead.")
    marker = "    # Exact-arithmetic K Delta=0 is insufficient:"
    merged = merged.replace(marker, legacy + marker, 1)
    controls = "    for exponent in (40, 48, 50):\n        checks.extend(_portable_retention_controls(exponent))\n\n"
    marker = "    # Keep the original, independent update-norm control unchanged."
    merged = merged.replace(marker, controls + marker, 1)
    assert merged.count("qualification_revision=5") == 1
    merged = merged.replace("qualification_revision=5", "qualification_revision=6", 1)
    merged = merged.replace(
        "        checks=checks, uniform_construction=rows, windowed_construction=windowed,\n",
        "        checks=checks, uniform_construction=rows, windowed_construction=windowed,\n"
        "        legacy_rounding_observations=legacy_rounding_observations,\n", 1)
    target = HERE / "candidate/tools/hcsn/theta_memory_20261229"
    target.mkdir(parents=True, exist_ok=True)
    (target / "qualify.py").write_text(merged)
    for name in ("memory.py", "test_retention_witness.py"):
        (target / name).write_bytes((OURS / name).read_bytes())
    assert (target / "memory.py").read_bytes() == (HERE / "upstream/tools/hcsn/theta_memory_20261229/memory.py").read_bytes()
    # Both input series retain the same 39 common controls. These byte slices
    # check their actual common implementation, not only reported counts.
    common_prefix = upstream[upstream.index("def main():"):upstream.index(marker)]
    common_prefix = common_prefix[:common_prefix.index("    # Exact-arithmetic K Delta=0 is insufficient:")]
    assert merged[merged.index("def main():"):].startswith(common_prefix)
    norm_start = upstream.index(marker)
    norm_end = upstream.index("    files = [Path(__file__)", norm_start)
    assert upstream[norm_start:norm_end] in merged
    up_start = upstream.index("    # Exact-arithmetic K Delta=0 is insufficient:")
    up_end = upstream.index(marker, up_start)
    assert upstream[up_start:up_end] in merged
    assert helpers in merged and controls in merged
    for label, prior in (("upstream489", upstream), ("ours58e545", ours)):
        patch = "".join(difflib.unified_diff(
            prior.splitlines(keepends=True), merged.splitlines(keepends=True),
            fromfile="a/tools/hcsn/theta_memory_20261229/qualify.py",
            tofile="b/tools/hcsn/theta_memory_20261229/qualify.py"))
        (HERE / ("qualify-vs-" + label + ".patch")).write_text(patch)
    identity = {
        "schema": "ce99.theta-retention-merge-source.v1",
        "upstream_commit": "489409ae14c07c2c8cded4b9ecb9719625cb45ad",
        "upstream_qualifier_blob": upstream_blob,
        "upstream_qualifier_sha256": sha(upstream_bytes),
        "our_frozen_commit": "58e545e0aa52c799369487b066f6c796d5164d30",
        "our_frozen_qualifier_sha256": sha(ours_bytes),
        "qualification_revision": 6,
        "expected_check_count": 48,
        "composition": {"unchanged_common": 39, "upstream_negative": 3,
                        "our_negative": 3, "our_positive": 3},
        "unchanged_common_body_byte_checked": True,
        "unchanged_upstream_negative_body_byte_checked": True,
        "unchanged_portable_helper_body_byte_checked": True,
        "unchanged_memory_byte_checked": True,
        "files": {p.name: sha(p.read_bytes()) for p in sorted(target.glob("*.py"))},
        "old_cloud_45_check_receipts_apply_to_this_source": False,
    }
    (HERE / "MERGE_SOURCE_IDENTITY.json").write_text(json.dumps(identity, indent=2) + "\n")
    print(json.dumps(identity, indent=2))


if __name__ == "__main__":
    main()
