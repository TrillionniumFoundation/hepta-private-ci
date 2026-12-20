"""SOURCE-ONLY draft: observe the original private stage; never resume/release."""
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import hashlib
import json
import re

JOB_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
HEX = re.compile(r"[0-9a-f]{64}")
SAFE_ERROR_CODES = frozenset({
    "fixed_cloud_runtime_no_longer_exists", "fixed_session_not_found",
    "fixed_session_identity_mismatch", "account_identity_mismatch",
    "profile_identity_changed", "runner_changed_after_submission",
    "private_protocol_changed_after_submission",
})

def need(ok, code):
    if not ok:
        raise ValueError(code)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate_json_key")
            result[key] = value
        return result
    def reject_constant(_value):
        raise ValueError("nonfinite_json")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)

def error_descriptor(exc, adapter_error_class=None):
    # Never read str/repr/traceback of arbitrary transport exceptions.
    cls = type(exc)
    label = lambda x: x if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", x) else "REDACTED"
    result = {"module": label(cls.__module__), "class": label(cls.__name__)}
    if adapter_error_class is not None and isinstance(exc, adapter_error_class):
        code = str(exc)
        if code in SAFE_ERROR_CODES:
            result["code"] = code
    return result

@dataclass(frozen=True)
class StagePlan:
    job_id: str
    remote_root: str
    identity_items: tuple
    code_sha256: str
    archive_bytes: int
    archive_sha256: str
    expected_claim: bytes
    local_state: str
    profile_sha256: str

    def __post_init__(self):
        need(JOB_ID.fullmatch(self.job_id) is not None, "fixed_uuid_job_id")
        root = PurePosixPath(self.remote_root)
        need(root.is_absolute() and str(root) == self.remote_root and
             self.remote_root.startswith("/content/") and
             all(part not in ("", ".", "..") for part in self.remote_root[1:].split("/")),
             "fixed_job_root")
        need(HEX.fullmatch(self.code_sha256) and HEX.fullmatch(self.archive_sha256) and
             HEX.fullmatch(self.profile_sha256), "fixed_digests")
        need(type(self.archive_bytes) is int and 0 < self.archive_bytes <= 9*1024**2,
             "archive_bounded_by_original_contract")
        need(isinstance(self.expected_claim, bytes) and len(self.expected_claim) <= 65536,
             "bounded_original_claim")
        expected = unique_json(self.expected_claim)
        identity = dict(self.identity_items)
        need(isinstance(expected, dict) and len(self.identity_items) == 5 and
             set(identity) == {"job_id", "payload_sha256", "endpoint", "kernel_id", "session_id"} and
             identity["job_id"] == self.job_id and
             all(expected.get(k) == v for k, v in identity.items()) and
             expected.get("code_sha256") == self.code_sha256, "bound_expected_claim")

    @property
    def root(self):
        return self.remote_root + "/" + self.job_id

    @property
    def stage(self):
        return self.root + ".private-inputs-v1"

    def objects(self):
        return (
            ("stage_claim", self.stage+"/claim.json", 65536),
            ("stage_archive", self.stage+"/inputs.zip", self.archive_bytes),
            ("runner_request", self.root+"/request.json", 65536),
            ("runner_status", self.root+"/status.json", 65536),
        )

def result_base(plan):
    return {
        "schema": "hepta.private-stage-readonly-observation.draft.v1",
        "job_id": plan.job_id, "profile_sha256": plan.profile_sha256,
        "local_state_at_snapshot": plan.local_state,
        "observation_only": True, "atomic_remote_snapshot": False,
        "terminal_job_transition": False, "resume_authorized": False,
        "release_authorized": False, "historical_nonexecution_inferred": False,
        "provider_wire_limit_unchanged": True,
        "object_limit_is_post_read_validation_not_a_new_wire_cap": True,
        "objects": [],
    }

def observe_stage(plan, read_bytes):
    answer = result_base(plan)
    expected = unique_json(plan.expected_claim)
    identity = dict(plan.identity_items)
    for role, path, cap in plan.objects():
        item = {"role": role, "read_attempts": 1, "logical_byte_cap": cap}
        try:
            raw = read_bytes(path)
        except FileNotFoundError:
            item["observation"] = "ABSENT_THIS_READ"
        except Exception as exc:
            item.update(observation="READ_ERROR", error=error_descriptor(exc))
        else:
            if not isinstance(raw, bytes):
                item.update(observation="READ_ERROR", error={"code": "provider_did_not_return_bytes"})
            elif len(raw) > cap:
                item.update(observation="OVERSIZE", observed_bytes=len(raw))
            else:
                item.update(observed_bytes=len(raw), sha256=digest(raw))
                try:
                    if role == "stage_archive":
                        matches = len(raw) == plan.archive_bytes and digest(raw) == plan.archive_sha256
                        scope = "complete_original_archive_bytes_and_sha256"
                    else:
                        value = unique_json(raw)
                        if role == "stage_claim":
                            matches = value == expected
                            scope = "complete_original_claim"
                        else:
                            matches = isinstance(value, dict) and all(value.get(k) == v for k,v in identity.items())
                            if role == "runner_request":
                                matches = matches and value.get("code_sha256") == plan.code_sha256
                            scope = "identity_only_not_terminal_receipt_qualification"
                    item.update(observation="PRESENT_MATCH" if matches else "PRESENT_MISMATCH",
                                match_scope=scope)
                except Exception as exc:
                    item.update(observation="PRESENT_MISMATCH", error=error_descriptor(exc))
        answer["objects"].append(item)
    answer["provider_observation"] = "CREATED_USING_NORMAL_IDENTITY_CHECKS"
    answer["read_calls_attempted"] = len(answer["objects"])
    return answer

def inspect_original_job(profile, state_dir, job_id, *, adapter, provider_factory=None):
    """Proposed normal-adapter entry. adapter is its own module, never CLI input.

    The existing read_only_ledger and OfficialSDKProvider retain their authority.
    No Ledger object is instantiated and no reconciliation/state mutation occurs.
    """
    need(isinstance(job_id, str) and JOB_ID.fullmatch(job_id), "fixed_uuid_job_id")
    with adapter.read_only_ledger(state_dir) as db:
        need(db is not None, "original_ledger_missing")
        row = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        need(row is not None, "original_job_missing")
        need(row["profile_hash"] == profile.fingerprint, "profile_identity_changed")
        job = adapter.Ledger.decoded(row)
        need(job["job_id"] == job_id, "original_job_identity_changed")
        for key in ("endpoint", "kernel_id", "session_id"):
            need(job[key] == getattr(profile, key), "fixed_session_identity_mismatch")
        need(job["remote_dir"] == profile.remote_root+"/"+job_id, "original_namespace_changed")
        need(job["runner_sha256"] == adapter.sha256(adapter.RUNNER.read_bytes()),
             "runner_changed_after_submission")
        need(job["code_sha256"] == adapter.sha256(job["code"].encode("utf-8")),
             "original_code_identity_changed")
        need(job.get("private_input") is not None, "not_a_private_input_job")
        contract = job["private_input"]["contract"]
        need(contract["protocol_sha256"] ==
             adapter.sha256(Path(adapter.private.__file__).read_bytes()),
             "private_protocol_changed_after_submission")
        email = profile.expected_account_email
        need(isinstance(email, str) and email and
             contract["router_binding"]["account_identity_sha256"] ==
             adapter.sha256(("colab:"+email.strip().casefold()).encode()),
             "original_private_account_binding_changed")
        payload = adapter.identity(job) | {
            "private_inputs": contract, "remote_dir": job["remote_dir"],
            "code_sha256": job["code_sha256"], "wall_seconds": job["wall_seconds"],
            "artifacts": job["artifacts"],
        }
        declaration, stage, claim = adapter.private.contract(payload)
        plan = StagePlan(
            job_id=job_id, remote_root=profile.remote_root,
            identity_items=tuple(adapter.identity(job).items()),
            code_sha256=job["code_sha256"],
            archive_bytes=declaration["archive"]["bytes"],
            archive_sha256=declaration["archive"]["sha256"],
            expected_claim=adapter.canonical(claim), local_state=job["state"],
            profile_sha256=profile.fingerprint,
        )
        need(str(stage) == plan.stage, "original_private_stage_namespace_changed")
    factory = provider_factory or adapter.OfficialSDKProvider
    try:
        provider = factory(profile)
    except Exception as exc:
        return result_base(plan) | {
            "provider_observation": "UNAVAILABLE_NO_REMOTE_OBJECT_READS",
            "provider_error": error_descriptor(exc, adapter.AdapterError),
            "read_calls_attempted": 0,
        }
    answer = None
    try:
        answer = observe_stage(plan, provider.read_bytes)
    finally:
        try:
            provider.close()
        except Exception as exc:
            if answer is not None:
                answer["provider_close_error"] = error_descriptor(exc)
    return answer
