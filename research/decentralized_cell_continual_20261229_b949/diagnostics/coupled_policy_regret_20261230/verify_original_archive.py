"""Read and verify the original Actions artifact; never execute retained source."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
SOURCE = "1cb9cb0182a39277d2969f8a238c09103f89ffe4"
RUN = 52857547449
ARTIFACT = 18287251293
ZIP_BYTES = 130105
ZIP_SHA = "66d2653e1e810ee90edf3401dec64ccb10ee1b3d111d276ce17f4185b651e11e"
MANIFEST_SHA = "5b4c24d05a1f5ebd89e62474cb37e9a9523601c9320bfbda2dfcf6ff2362ba4e"
MAX_TOTAL = 16 << 20
HERE = Path(__file__).resolve().parent

class NoRecoupled(urllib.request.HTTPRecoupledHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None

def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def reject(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)

def bounded_read(response, maximum):
    raw = response.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError("remote response exceeds declared byte limit")
    return raw

def github_request(suffix):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPOSITORY}/actions/artifacts/{ARTIFACT}{suffix}",
        headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28",
                 "User-Agent": "hepta-original-evidence-retention"},
    )
    return urllib.request.build_opener(NoRecoupled()).open(request, timeout=30)

def obtain():
    with github_request("") as response:
        metadata_raw = bounded_read(response, 131072)
    metadata = strict_json(metadata_raw)
    if (metadata["id"] != ARTIFACT or metadata["size_in_bytes"] != ZIP_BYTES
        or metadata["digest"] != "sha256:" + ZIP_SHA or metadata["expired"] is not False
        or metadata["workflow_run"]["id"] != RUN
        or metadata["workflow_run"]["head_sha"] != SOURCE):
        raise ValueError("original artifact metadata identity differs")
    try:
        response = github_request("/zip")
    except urllib.error.HTTPError as error:
        if error.code not in (302, 303, 307):
            raise
        location = error.headers.get("Location", "")
        error.close()
        parsed = urllib.parse.urlparse(location)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("invalid artifact download redirect")
        # No Authorization header or cookie is forwarded to the signed object URL.
        request = urllib.request.Request(location, headers={"User-Agent": "hepta-original-evidence-retention"})
        response = urllib.request.urlopen(request, timeout=30)
    with response:
        raw = bounded_read(response, ZIP_BYTES)
    if len(raw) != ZIP_BYTES or hashlib.sha256(raw).hexdigest() != ZIP_SHA:
        raise ValueError("original ZIP size or SHA256 differs")
    return metadata_raw, raw

def expected_names(inputs):
    names = {"ENTERED.json", "EXECUTION.json", "REFERENCE_RESULT.json", "REFERENCE_CHECKS.jsonl"}
    for number, mode in enumerate(("direct", "coupled", "reference"), 1):
        names.update({f"{number:02d}_{mode}_PROCESS.json", mode + ".stdout.log", mode + ".stderr.log"})
    for mode in ("direct", "coupled"):
        sequence = [(tree["id"], kind) for tree in inputs["trees"] for kind in ("bind", "residual")]
        if mode == "coupled":
            sequence += [("R01", "reject"), ("R02", "reject"), ("R03", "reject"),
                         ("R04", "late"), ("R04", "persistent"), ("R05", "work_cap")]
        names.update({mode + "/" + name for name in ("ENTERED.json", "SUMMARY.json", "SEAL.json")})
        for number, (case, kind) in enumerate(sequence, 1):
            names.update(f"{mode}/{number:03d}_{case}_{kind}.{suffix}.json" for suffix in ("entered", "returned"))
    return names

def verify_members(raw, inputs):
    payloads, identities = {}, []
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        if len(infos) != 95 or len({entry.filename for entry in infos}) != 95:
            raise ValueError("original exact 95-member roster differs")
        if sum(entry.file_size for entry in infos) > MAX_TOTAL:
            raise ValueError("archive expanded byte budget exceeded")
        for entry in infos:
            name, path = entry.filename, PurePosixPath(entry.filename)
            mode = (entry.external_attr >> 16) & 0xFFFF
            if (entry.is_dir() or path.is_absolute() or ".." in path.parts
                or "\\" in name or str(path) != name or entry.flag_bits & 1
                or stat.S_IFMT(mode) not in (0, stat.S_IFREG)
                or entry.file_size > MAX_TOTAL):
                raise ValueError("inadmissible original archive entry")
            content = archive.read(entry)  # zipfile checks each original CRC.
            if len(content) != entry.file_size:
                raise ValueError("original member size differs")
            payloads[name] = content
            identities.append({"path": name, "bytes": len(content),
                               "sha256": hashlib.sha256(content).hexdigest()})
    if set(payloads) != expected_names(inputs):
        raise ValueError("complete original member names differ")
    for mode in ("direct", "coupled"):
        seal = strict_json(payloads[mode + "/SEAL.json"])
        if seal["sealed_before_reference_import"] is not True:
            raise ValueError("original pre-reference seal missing")
        selected = {name[len(mode)+1:]: content for name, content in payloads.items()
                    if name.startswith(mode + "/") and name != mode + "/SEAL.json"}
        if set(seal["files"]) != set(selected):
            raise ValueError("original exact sealed roster differs")
        for name, content in selected.items():
            if seal["files"][name] != {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}:
                raise ValueError("original retained member differs from its seal")
    return payloads, identities

def main():
    if (os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
        or os.environ.get("GITHUB_REF") != "refs/heads/research/decentralized-cell-continual-20261229-b949"
        or os.environ.get("GITHUB_EVENT_NAME") != "push"):
        raise ValueError("explicit source-branch evidence verification required")
    output = Path(os.environ["RUNNER_TEMP"]) / "hepta-coupled-original-evidence"
    output.mkdir(exist_ok=False)
    manifest_raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest() != MANIFEST_SHA:
        raise ValueError("original frozen manifest changed")
    manifest = strict_json(manifest_raw)
    input_raw = (HERE / "INPUTS.json").read_bytes()
    input_blob = hashlib.sha1(b"blob " + str(len(input_raw)).encode() + b"\0" + input_raw).hexdigest()
    if input_blob != manifest["input_git_blob"]:
        raise ValueError("original frozen input changed")
    inputs = strict_json(input_raw)
    metadata_raw, archive = obtain()
    payloads, identities = verify_members(archive, inputs)
    header = strict_json(payloads["ENTERED.json"])
    execution = strict_json(payloads["EXECUTION.json"])
    reference = strict_json(payloads["REFERENCE_RESULT.json"])
    if (header["source_commit"] != SOURCE or execution["source_commit"] != SOURCE
        or header["source_manifest_sha256"] != MANIFEST_SHA
        or header["input_git_blob"] != manifest["input_git_blob"]
        or execution["complete"] is not True or len(execution["processes"]) != 3):
        raise ValueError("original execution source or completion differs")
    for record in (header, execution, reference):
        if any(type(record[key]) is not int or record[key] != 0
               for key in ("native_runs", "model_forwards", "training_runs")):
            raise ValueError("original work-kind report differs")
    for index, (name, record) in enumerate(zip(("direct", "coupled", "reference"),
                                              execution["processes"], strict=True), 1):
        if (record["name"] != name or record["exit_code"] != 0 or record["timed_out"] is not False
            or not 0 <= record["elapsed_seconds"] <= 120 or record["stderr_bytes"] != 0
            or strict_json(payloads[f"{index:02d}_{name}_PROCESS.json"]) != record):
            raise ValueError("original terminal process receipt differs")
        for kind in ("stdout", "stderr"):
            raw = payloads[name + "." + kind + ".log"]
            if record[kind + "_bytes"] != len(raw) or record[kind + "_sha256"] != hashlib.sha256(raw).hexdigest():
                raise ValueError("original process stream differs from receipt")
    checks = [strict_json(line) for line in payloads["REFERENCE_CHECKS.jsonl"].splitlines()]
    if (len(checks) != 1900 or not all(row["passed"] is True for row in checks)
        or reference["passed"] is not True or reference["checks"] != 1900
        or reference["checks_passed"] != 1900 or reference["failed_checks"] != []
        or reference["strict_root_regret_reductions"] != 1
        or reference["actual_retained_calls"] != {"direct": 16, "coupled": 22}):
        raise ValueError("original independent check evidence differs")
    report = {
        "schema": "hepta.coupled-regret-original-archive-verification.v1",
        "status": "passed", "original_source": SOURCE, "original_run": RUN,
        "original_artifact": ARTIFACT, "verifier_source": os.environ["GITHUB_SHA"],
        "zip_bytes": len(archive), "zip_sha256": hashlib.sha256(archive).hexdigest(),
        "member_count": len(identities), "expanded_bytes": sum(x["bytes"] for x in identities),
        "members": sorted(identities, key=lambda x: x["path"]),
        "original_checks": len(checks), "original_checks_passed": 1900,
        "all_original_member_crcs_checked": True,
        "all_original_seal_members_checked": True,
        "all_original_process_streams_checked": True,
        "new_candidate_calls": 0, "new_reference_calls": 0,
        "new_native_runs": 0, "new_model_forwards": 0, "new_training_runs": 0,
    }
    (output / "COUPLED_REGRET_EXECUTION_1CB9.zip").write_bytes(archive)
    (output / "ORIGINAL_ARTIFACT_METADATA.json").write_bytes(metadata_raw)
    (output / "ARCHIVE_VERIFICATION.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print("HEPTA_ARCHIVE_VERIFICATION_JSON=" + json.dumps(report, sort_keys=True), flush=True)
    encoded = base64.b64encode(archive).decode("ascii")
    for index, start in enumerate(range(0, len(encoded), 8192)):
        print(f"HEPTA_ZIP_BASE64_{index:04d}=" + encoded[start:start + 8192], flush=True)
    print("HEPTA_ZIP_BASE64_END=" + str(len(encoded)), flush=True)
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        # Never print signed download URLs, Authorization headers or tokens.
        print(json.dumps({"status": "failed", "error_type": type(error).__name__,
                          "http_status": getattr(error, "code", None),
                          "message": str(error) if isinstance(error, ValueError) else None}), flush=True)
        raise SystemExit(1)
