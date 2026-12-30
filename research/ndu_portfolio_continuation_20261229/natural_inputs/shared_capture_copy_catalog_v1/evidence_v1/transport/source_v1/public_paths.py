"""Closed directory and filename rules from frozen Copy15 output writers.
Unknown paths remain private; no whole-tree JSON allowance is used.
"""
import re
from pathlib import PurePosixPath

CASES = tuple(str(i) + "_" + p for i in range(4)
              for p in ("ndu", "direct_copy_and_video")) + (
              "functional_learned_and_video", "functional_absent_and_video")
JSON_NAME = r"[A-Za-z0-9_.-]+\.json"
THREE = r"[0-9]{3}\.json"


def make_paths(scientific_sources, transport_names):
    exact = {"science_repo/" + row["relative_path"] for row in scientific_sources}
    exact.update("transport/" + name for name in transport_names)
    exact.update(("RUN_FREEZE.json", "PREPARATION_RECEIPT.json", "SUPERVISOR_COMMAND.json",
                  "SUPERVISION_RECEIPT.json", "science.stdout.log", "science.stderr.log",
                  "supervisor.stdout.log", "supervisor.stderr.log"))
    root_names = ("QUALIFICATION.json", "POLICY_READ_LOG.json", "POLICY_INPUT_AFTER.json",
                  "SELECTION_SEAL.json", "NUMERIC_REVIEW.json", "NUMERIC_FAILED.json",
                  "TERMINAL_AUDIT.json", "TERMINAL_AUDIT_FAILED.json", "FULL_FAILED.json")
    exact.update("results/" + name for name in root_names)
    for mode in ("full", "score"):
        for stem in ("SOURCE_BEFORE_", "RESOURCE_BEFORE_", "SOURCE_AFTER_",
                     "ENTRY_FAILED_", "ENTRY_RECEIPT_"):
            exact.add("results/" + stem + mode + ".json")
    exact.update("results/PROGRESS_%02d.json" % i for i in range(1, 11))
    exact.update("results/SCORE_%02d.json" % i for i in range(11))
    for name, prefix in (("terminal_score", "results/"), ("crash", "results/recovery/"),
                         ("resume_cleanup", "results/recovery/"),
                         ("resume_close", "results/recovery/")):
        for suffix in (".stdout.log", ".stderr.log", ".receipt.json"):
            exact.add(prefix + name + suffix)
    rules = []
    for name in (*CASES, "recovery", "charged_native", "charged_post_video_stem", "raw_refusal"):
        prefix = "results/" + name + "/"
        rules.append(re.escape(prefix) + JSON_NAME)
        for folder in ("admission_observations", "raw_admission"):
            rules.append(re.escape(prefix + folder + "/") + THREE)
    for folder in ("crash_raw_admission", "crash_admission_observations",
                   "resume_cleanup_admission_observations", "resume_close_admission_observations"):
        rules.append(re.escape("results/recovery/" + folder + "/") + THREE)
    for name in (*(str(i) + "_ndu" for i in range(4)), "recovery", "charged_native"):
        for group in range(3):
            for filename in ("INPUT.tsv", "OUTPUT.tsv", "stderr.log", "RECEIPT.json", "VALIDATION.json"):
                exact.add("results/%s/native/%02d/%s" % (name, group, filename))
    # This frozen subtree contains only guard observations and SQLite state.
    # No input assets are copied into it; SQLite and all non-JSON files stay private.
    rules.append(r"results/owner_guards/(?:[A-Za-z0-9_-]+/)*" + JSON_NAME)
    exact.add("results/interface_guards/REJECTIONS.json")
    rules.append(r"results/interface_guards/[0-9]{2}_[A-Za-z0-9_-]+\.json")
    rules.append(r"results/postseal_model_monitor/" + THREE)
    return {"schema": "hepta.copy-catalog-public-path-rules.v1", "exact": sorted(exact),
            "fullmatch_rules": sorted(rules), "unknown_paths_remain_private": True,
            "no_required_presence_claim_for_failed_or_expected_crash_outputs": True}


def permitted(name, allowed):
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or str(p) != name:
        raise ValueError("canonical relative artifact name required")
    if (name.startswith("private_inputs/") or "/fresh_inputs/" in name
            or name.endswith((".f32", ".pt", ".input")) or "sqlite" in p.name.lower()):
        return False
    return name in allowed["exact"] or any(re.fullmatch(rule, name) is not None
                                           for rule in allowed["fullmatch_rules"])
