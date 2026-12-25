"""Checks affected by the narrow NFC repair; no model, GPU, or target API."""
import argparse
import ast
import importlib.util
from pathlib import Path

from freeze_decisions import HERE, sha, write
from constrained_controller.contracts import CORE, read_plan, source_identities
from constrained_controller.inference import raw_features
from constrained_controller.raw_validation import reconstruct_token_bytes, replay_completed_output
from constrained_controller.tokenizer_evidence import validate_normalizer_observations
from constrained_controller.verify_core import raw_fixture, tokenizer_fixture


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    old = (directory / "previous_sources/raw_validation.py").read_bytes()
    new = (HERE / "constrained_controller/raw_validation.py").read_bytes()
    def other_nodes(source):
        return [ast.dump(node) for node in ast.parse(source).body
                if not (isinstance(node, ast.FunctionDef) and node.name == "reconstruct_token_bytes")]
    assert other_nodes(old) == other_nodes(new)
    old_sha, new_sha = sha(old), sha(new)
    assert (directory / "previous_sources/contracts.py").read_text().replace(old_sha, new_sha) == (HERE / "constrained_controller/contracts.py").read_text()
    assert CORE["constrained_controller/raw_validation.py"] == new_sha
    source_identities()
    _, plan_id = read_plan()
    assert plan_id["sha256"] == "b9c2ecde7215e18a8f8d92d0f28cad73e47173029d04b2a4387c76ba0cb0565b"
    checks = ["all raw replay functions outside the byte-table constructor are AST-identical",
              "only raw reconstruction source pin changes in contracts; scientific plan unchanged"]
    definition = tokenizer_fixture()
    reference = reconstruct_token_bytes(definition)
    definition["normalizer"] = {"type": "NFC"}
    assert reconstruct_token_bytes(definition) == reference
    checks.append("exact NFC leaves the synthetic byte table equal to identity reference")
    bad = [{"type": "NFD"}, {"type": "NFKC"}, {"type": "NFKD"}, {"type": "Lowercase"},
           {"type": "Sequence", "normalizers": [{"type": "NFC"}]}, {"type": "NFC", "extra": False}, "NFC", False, []]
    for normalizer in bad:
        try:
            reconstruct_token_bytes(dict(definition, normalizer=normalizer))
        except ValueError:
            pass
        else:
            raise AssertionError("unapproved normalizer admitted")
    checks.append("all nine unapproved normalizer shapes rejected")
    observations = {"configuration": {"type": "NFC"}, "domain": "U+0000..U+007F", "empty_string_checks": 1,
        "ascii_singleton_checks": 128, "ascii_ordered_pair_checks": 16384, "bounded_ascii_sequence_checks": 4,
        "maximum_observed_sequence_length": 128, "general_unicode_concatenation_claim": False}
    validate_normalizer_observations(observations)
    for field, value in (("configuration", {"type": "NFKC"}), ("ascii_ordered_pair_checks", 0), ("general_unicode_concatenation_claim", True)):
        try:
            validate_normalizer_observations(dict(observations, **{field: value}))
        except ValueError:
            pass
        else:
            raise AssertionError("invalid live normalizer receipt admitted")
    checks.append("exact live NFC receipt required; alternate normalizer, missing pairs and general Unicode claim rejected")
    for high, whole in ((False, False), (True, False), (False, True)):
        damaged, row = raw_fixture(high, whole)
        replay_completed_output(damaged, row, reference)
        assert raw_features(damaged, row, "raw7")[:6] == [1.0, 5/63, 0.0, 0.0, 0.0, 1.0]
        assert len(raw_features(damaged, row, "uncertainty10")) == 10
    checks.append("unchanged quote-preserving replay and both feature families retain three raw cases")
    probe_path = directory / "NORMALIZER_PROBE.py"
    specification = importlib.util.spec_from_file_location("normalizer_probe_fixture", probe_path)
    probe = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(probe)
    previous = probe.reconstruct_from_source(probe.PREVIOUS_SOURCE_B64, probe.PREVIOUS_SOURCE_SHA256)
    current = probe.reconstruct_from_source(probe.CURRENT_SOURCE_B64, probe.CURRENT_SOURCE_SHA256)
    assert current(definition) == previous(dict(definition, normalizer=None)) == reference
    checks.append("standalone exact-source probe AST loader agrees with direct reconstruction")
    write(args.out, {"schema": "hepta.ndu.nfc-fix-local-verification.v1", "passed": True,
        "checks": checks, "check_count": len(checks), "unapproved_normalizers_rejected": len(bad),
        "previous_raw_source_sha256": old_sha, "current_raw_source_sha256": new_sha,
        "probe_sha256": sha(probe_path.read_bytes()), "real_tokenizer_archive_checked_by_this_local_test": False,
        "model_calls": 0, "gpu_calls": 0, "scoring_targets_read": False})
    print({"passed": True, "checks": len(checks), "model_calls": 0, "scoring_targets_read": False})


if __name__ == "__main__":
    main()
