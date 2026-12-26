"""Source/publication and explicitly inherited toolchain identity for this bridge."""
from hashlib import sha256
import json
from pathlib import Path

OLD_MANIFEST = "55535f4f1e96978857ab48f4ba37fe5c5da54e9214b84b013ddbc5c1e6c1f188"
ENVIRONMENT_SHA256 = "226da12021e4c1fd37bb9191d5530935bb6df0c5bb2390a771f3273fd2b3495f"
CORE_SHA256 = "911630a82ab1d384dd03cbc0d28bc64deb799be4e5518d2f71e5cce2a797d481"
HIA_SHA256 = "91713e5682eff82718ce9b49af450eb49eceeef0148831fab64fa23a86d59611"
PYTHON = "/home/qian-qi/work/ndu-hia-z3-deployment-29c21622-20261225-v1/first_deployment_v1/venv/bin/python"
SOURCE_PROFILE = "hia.exact-exp-to-risk-budget.fresh-native.v2"
EXPECTED_EXACT_RECORDS = 344
EXPECTED_COUNTS = {
    "host_bridge_qualification":1, "assemble":1, "emit":1,
    "compile_with_reemit":1, "independent_proof":1,
    "sealed_load":1, "live_binding":1, "native_call":28,
    "bridge_native_compare":28}

def checked_publication(path, expected, commit, source_manifest, source_rows):
    raw=Path(path).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Actual root publication receipt SHA differs")
    body=json.loads(raw)
    if (body.get("schema")!="hia.exp-fee-bridge.actual-publication.v2"
            or body.get("commit")!=commit
            or body.get("source_manifest_sha256")!=source_manifest
            or body.get("remote_files_verified") is not True
            or body.get("files")!=source_rows
            or type(body.get("tree")) is not str or len(body["tree"])!=40
            or any(c not in "0123456789abcdef" for c in body["tree"])):
        raise ValueError("Actual publication/source file identities differ")
    return body,raw

def inherited_environment(lock_path, expected, new_source_manifest, current_job):
    """Revalidate the OLD exact lock; do not forge a new capture/source scope."""
    from admission import runtime_identity
    if expected!=ENVIRONMENT_SHA256:
        raise ValueError("Only the explicitly inherited original lock is admitted")
    lock=runtime_identity(lock_path, expected, OLD_MANIFEST, expected_job=current_job)
    return lock,{"schema":"hia.exp-fee-bridge.environment-use.v1",
        "new_source_manifest_sha256":new_source_manifest,
        "original_lock_sha256":ENVIRONMENT_SHA256,
        "original_lock_source_manifest_sha256":OLD_MANIFEST,
        "original_lock_bytes_unchanged":True,
        "actual_identity_rechecked_this_process":True,
        "new_environment_capture_claimed":False}
