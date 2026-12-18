"""A root-published seal is mandatory before the scoring phase may open evaluation files."""
import json
from pathlib import Path
import re

from io_bound import checked


def open_seal(path, digest, config, protocol_sha, binding_sha):
    seal = json.loads(checked(path,digest).read_text())
    if (seal["schema"]!="hepta.new8-decision-seal.v1"
            or seal["policy_freeze_commit"]!=config["policy_freeze_commit"]
            or seal["policy_sha256"]!=config["policy_sha256"]
            or seal["protocol_sha256"]!=protocol_sha
            or seal["input_binding_sha256"]!=binding_sha
            or seal["complete_decisions"]!=144
            or seal["quality_was_opened_before_seal"] is not False):
        raise ValueError("The independent root decision seal does not match this frozen phase")
    for key in ("decision_source_commit","decision_artifact_commit"):
        if re.fullmatch("[0-9a-f]{40}",seal[key]) is None:
            raise ValueError("Published immutable source and decision commits are required")
    root = Path(seal["decision_directory"]).resolve()
    files = {"DECISION_RESULT.json":"decision_result_sha256","DECISIONS.json":"decisions_sha256",
             "DECISIONS.jsonl":"decisions_jsonl_sha256","INPUT_READS.json":"input_reads_sha256"}
    raw = {name:checked(root/name,seal[key]).read_text() for name,key in files.items()}
    result, decisions, reads = (json.loads(raw[name]) for name in
                               ("DECISION_RESULT.json","DECISIONS.json","INPUT_READS.json"))
    if decisions != [json.loads(line) for line in raw["DECISIONS.jsonl"].splitlines()]:
        raise ValueError("The complete JSON and durable per-decision log differ")
    if (not result["complete"] or result["fatal"] or result["decisions"]!=144
            or result["evaluation_files_opened"] or result["quality_computed"]
            or result["model_calls"] or result["fit_calls"] or result["online_owner_executed"]
            or result["policy_sha256"]!=config["policy_sha256"]
            or result["coefficient_sha256"]!=config["coefficient_sha256"]
            or result["input_binding_sha256"]!=binding_sha
            or result["protocol_sha256"]!=protocol_sha):
        raise ValueError("Only a complete label-blind immutable decision artifact may be scored")
    allowed = re.compile(
        r"POLICY_INPUT_INDEX\.json|policy_inputs/cohort_[0-9]{3}\.npz|"
        r"policy_observations/cohort_[0-9]{3}/node[017]\.(?:json|npz)")
    if any(allowed.fullmatch(row["path"]) is None for row in reads):
        raise ValueError("The decision phase read a file outside its causal observation allowlist")
    if result["actual_file_reads"]!=reads:
        raise ValueError("The durable input-read evidence differs")
    return seal,result,decisions


def unchanged(seal):
    root = Path(seal["decision_directory"]).resolve()
    for name,key in (("DECISION_RESULT.json","decision_result_sha256"),("DECISIONS.json","decisions_sha256"),
                     ("DECISIONS.jsonl","decisions_jsonl_sha256"),("INPUT_READS.json","input_reads_sha256")):
        checked(root/name,seal[key])
