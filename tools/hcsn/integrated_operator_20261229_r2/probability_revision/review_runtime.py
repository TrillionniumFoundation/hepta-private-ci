"""Bind scientific artifacts to the collected private CPU600 execution."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    checks = []

    def need(condition, name):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    def read(name):
        return json.loads((HERE/name).read_text())

    report = read("RESULTS.colab.json")
    plan = read("receipts/PLAN.json")["plan"]["result"]
    execution = read("receipts/EXECUTION.json")["execution"]["result"]
    collected = read("receipts/COLLECT.json")["result"]
    prepared = read("receipts/PREPARE.json")["result"]
    attestation = read("receipts/hepta-input-attestation.json")
    resources = read("receipts/hepta-process-resources.json")
    archive = read("receipts/PRIVATE_ARCHIVE_INTEGRITY.json")
    need(collected["state"] == "COLLECTED" and collected["receipts"]["release"]["phase"] == "released", "collected and released")
    need(collected["provider"] == "colab" and collected["account"] == plan["account"] == "tomas", "original Colab account")
    need(execution["outcome"]["compute_succeeded"] and report["completed"], "runtime and science success")
    for name in ("request_id", "provider_request_id", "digest", "account_identity_sha256"):
        need(plan[name] == execution[name] == collected[name], "router identity "+name)
    need(prepared["snapshot_sha256"] == report["snapshot_sha256"], "frozen source snapshot")
    for public_name, local_name in (("RESULTS.json", "RESULTS.colab.json"),
        ("hepta-input-attestation.json", "receipts/hepta-input-attestation.json"),
        ("hepta-process-resources.json", "receipts/hepta-process-resources.json")):
        data = (HERE/local_name).read_bytes()
        expected = collected["artifact_manifest"][public_name]
        need(len(data) == expected["size"] and hashlib.sha256(data).hexdigest() == expected["sha256"], "collected hash "+public_name)
    need(attestation["all_file_bytes_verified_before_child"] is True and
         attestation["all_file_bytes_unchanged_after_child"] is True, "private inputs before and after")
    before = dict(attestation, all_file_bytes_unchanged_after_child=None)
    need(hashlib.sha256(json.dumps(before, sort_keys=True, separators=(",", ":")).encode()).hexdigest() ==
         report["input_attestation_sha256"], "before-attestation report binding")
    need(attestation["files"] == plan["intent"]["private_input_files"], "exact private input set")
    need(attestation["manifest_sha256"] == prepared["manifest_sha256"] == plan["intent"]["private_input_manifest_sha256"], "manifest identity")
    for key in ("endpoint", "job_id", "kernel_id", "session_id", "payload_sha256"):
        need(resources["identity"][key] == attestation[key] == execution["private_input_execution"][key], "provider execution identity "+key)
    need(resources["code_sha256"] == prepared["driver_sha256"] == plan["intent"]["source_sha256"], "executed driver identity")
    need(resources["actual_rlimits"] == dict(AS=[17179869184]*2, CORE=[0,0], CPU=[550,560],
        FSIZE=[4194304]*2, NOFILE=[64,64]), "actual CPU600 process limits")
    need(len(resources["affinity"]) == 1 and resources["nice"] >= 15 and
         resources["cgroup_enforced"] is False and resources["source_imports_before_limits"] is False, "one core process profile")
    environment = report["results"]["environment"]
    need(environment["torch_threads"] == 1 and environment["device"] == "cpu" and
         all(value == "1" for value in environment["blas_environment"].values()), "single thread scientific libraries")
    need(archive["passed"] and archive["crc_passed"] and len(archive["fields"]) == 24 and
         all(row["verified"] for row in archive["fields"]), "independent private field integrity")
    need(archive["archive_sha256"] == collected["artifact_manifest"]["PRIVATE_RESULTS.zip"]["sha256"] ==
         report["private_archive"]["sha256"], "private archive identity")
    supplement = read("QUALIFICATION_SINGULAR.local.json")
    need(supplement["passed"] and len(supplement["checks"]) == 8 and all(v["passed"] for v in supplement["checks"]), "local singular-design supplemental gate")
    need(supplement["probability_sha256"] == hashlib.sha256((HERE/"probability.py").read_bytes()).hexdigest(), "supplement source binding")
    output = HERE/"RUNTIME_REVIEW.json"
    if output.exists():
        raise FileExistsError("review evidence may not be overwritten")
    result = dict(schema="hepta.probability-readout.runtime-review.v1", passed=True,
        checks=checks, count=len(checks), reviewer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope="Runtime and saved-artifact identity verification; no new fitting or inference.")
    output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(dict(passed=True, count=len(checks))))


if __name__ == "__main__":
    main()
