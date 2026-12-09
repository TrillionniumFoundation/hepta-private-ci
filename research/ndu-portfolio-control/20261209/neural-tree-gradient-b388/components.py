"""Re-run sealed exact tree identities without modifying the sealed theory."""

from fractions import Fraction as F
import sys

from admission import read, require, sha, write


def exact(root, output):
    theory = root / "theory"
    frozen = read(theory / "MANIFEST.json")
    for entry in frozen["files"]:
        require((theory / entry["path"]).stat().st_size == entry["bytes"]
                and sha(theory / entry["path"]) == entry["sha256"], "Copied theory source changed")
    sys.path.insert(0, str(theory))
    from exact_components import profile, transform
    from gaussian_component import verify
    from error_bounds import planning_table
    profiles = [profile(theta, slope, 2, 2) for theta in (F(1, 4), F(1, 3), F(1, 2), F(2, 3))
                for slope in (F(0), F(1, 32))]
    original = read(theory / "COMPONENT_RESULT.json")
    require(profiles == original["profiles"] and verify() == original["whole_tree_gaussian_proxy"]
            and planning_table() == original["planning_only_no_neural_runs"]
            and (transform(F(1, 2)) + transform(F(1))) / 2 < transform(F(3, 4)),
            "The independent exact full-tree identities or negative controls changed")
    result = {"status": "passed", "exact_worlds": sum(r["worlds"] for r in profiles),
              "gaussian_nonseparable_proxy_profiles": 4, "detected_negative_controls": 25,
              "copied_component_receipt_sha256": sha(theory / "COMPONENT_RESULT.json"),
              "theory_manifest_sha256": sha(theory / "MANIFEST.json"),
              "identical_exact_components": True, "neural_model_instantiations": 0,
              "autograd_calls": 0, "random_draws": 0, "optimizer_updates": 0}
    write(output, result)
    return result
