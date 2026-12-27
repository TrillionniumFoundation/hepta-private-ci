"""Bind readonly stage inspection to the job's ORIGINAL registered runner.

No CLI paths/digests, no new registry schema, no changed dispatcher guards,
and no importing or executing a historical runner. Only fixed, already-reviewed
readonly adapter ABI versions with the same account/auth/protocol/SDK qualify.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import release_dispatcher as router

JOB_ID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\Z")
READONLY_ADAPTER_ABI = frozenset({
    'a07baf2613d4a4ed7cbf24f2610e8ca46b7f728b7b49471dca3061a7b5fe7d02',  # explicit new closure, old-job readonly methods preserved
    '88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c',  # owned-preparation extension; retained private-v1 readonly view and guards
    'e96e43c69eb6c0f414a02f5e331b3d1699a1fa5f38cf7fda69c4ded377640dd2',  # qualified 256-KiB transport; identical readonly methods
    'ec12ada34cd268bc501ff94ebe28d8f49cc50bd624cdb7c723b14ce77447507d',  # typed upload observation only
    "906eb5d98e44274c1f2638aa90203293cb11ffc63c919eee7be942ace716f594",  # original private-v1
    "309b2e4011a718a5f93be648963337045bce745121c5d6ecc3227bd9923ef259",  # qualified future sink
    "0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417",  # qualified chunks; unchanged readonly ABI
    "6bad4f2ecaaa054f663d412d3416d1da38ea00e47650a93f67bd2afe509b5dcb",  # public work-file contract; retained readonly adapter methods
})
COMMON_SOURCE_PINS = {
    "account_launcher.py": "6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b",
    "authorize_colab.py": "2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9",
    "launch_authorization.py": "67141c1be3cf7bf6015def09406c5661d294338352033844ce749d093230add8",
    "colab_private_protocol.py": "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae",
}
PROFILE_SOURCE_BY_ADAPTER = {
    'a07baf2613d4a4ed7cbf24f2610e8ca46b7f728b7b49471dca3061a7b5fe7d02': '4d41f12908fa7e05a47f640ff8290a4dbfd2014f5af908d50801a8fcf422fbb0',
    '88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c': 'c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa',
    'e96e43c69eb6c0f414a02f5e331b3d1699a1fa5f38cf7fda69c4ded377640dd2': 'fc664542ce0db61828506a24d700295cc0a386518eb271bdf36201af6aba6b45',
    'ec12ada34cd268bc501ff94ebe28d8f49cc50bd624cdb7c723b14ce77447507d': 'fc664542ce0db61828506a24d700295cc0a386518eb271bdf36201af6aba6b45',
    "906eb5d98e44274c1f2638aa90203293cb11ffc63c919eee7be942ace716f594": "f037d5b1b2bc9faeead014a19fd00d3c69d1183ebf270b6f9677331e4e7512f1",
    "309b2e4011a718a5f93be648963337045bce745121c5d6ecc3227bd9923ef259": "f037d5b1b2bc9faeead014a19fd00d3c69d1183ebf270b6f9677331e4e7512f1",
    "0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417": "f037d5b1b2bc9faeead014a19fd00d3c69d1183ebf270b6f9677331e4e7512f1",
    "6bad4f2ecaaa054f663d412d3416d1da38ea00e47650a93f67bd2afe509b5dcb": "fc664542ce0db61828506a24d700295cc0a386518eb271bdf36201af6aba6b45",
}
DISPATCHER_SHA256 = "17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264"


class RegisteredStageError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(condition, code):
    if not condition:
        raise RegisteredStageError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def parse_config(raw):
    value = json.loads(raw, object_pairs_hook=router._unique_object)
    need(isinstance(value, dict), "STAGE_REGISTERED_CONFIG_INVALID")
    return value


@dataclass(frozen=True)
class _DecodedOnly:
    decoded: object


@dataclass(frozen=True)
class _ReadOnlyAdapter:
    # Exactly the attributes the byte-unchanged observer reads. There is no
    # Engine, mutable Ledger constructor, submission, run or release method.
    read_only_ledger: object
    Ledger: _DecodedOnly
    RUNNER: Path
    sha256: object
    private: object
    identity: object
    canonical: object
    OfficialSDKProvider: object
    AdapterError: object


def _resolve(adapter, state_dir, expected_email, job_id, *, home=None):
    need(isinstance(job_id, str) and JOB_ID.fullmatch(job_id), "STAGE_REGISTERED_JOB_INVALID")
    need(isinstance(expected_email, str) and expected_email.strip(), "STAGE_REGISTERED_ACCOUNT_REQUIRED")
    state = router._absolute(str(state_dir))
    need(state.name == "jobs", "STAGE_REGISTERED_ACCOUNT_STATE_INVALID")
    # Same effective-user home policy as the normal dispatcher. The optional
    # argument exists solely for explicit offline fixtures; no CLI exposes it.
    fixed_home = router._absolute(str(home if home is not None else pwd.getpwuid(os.geteuid()).pw_dir))
    config_root = fixed_home / ".config" / "hepta-colab"
    account_path, registry_path = config_root / "accounts.json", config_root / "release-map.json"
    account_raw = router._read_file(account_path, private=True, limit=262144)
    registry_raw = router._read_file(registry_path, private=True, limit=262144)
    accounts, registry = parse_config(account_raw), parse_config(registry_raw)
    entries = accounts.get("accounts")
    need(isinstance(entries, dict), "STAGE_REGISTERED_ACCOUNT_CONFIG_INVALID")
    aliases = []
    for alias, entry in entries.items():
        if (isinstance(alias, str) and isinstance(entry, dict)
                and entry.get("state_dir") == str(state.parent)
                and isinstance(entry.get("email"), str)
                and entry["email"].casefold() == expected_email.casefold()):
            aliases.append(alias)
    need(len(aliases) == 1, "STAGE_REGISTERED_ACCOUNT_BINDING_MISMATCH")
    need(router._account(accounts, aliases[0]) == state, "STAGE_REGISTERED_ACCOUNT_BINDING_MISMATCH")
    releases, current, runners, control, observation = router._routing_envelope(registry)
    need(control is not None, "STAGE_REGISTERED_CONTROL_REQUIRED")
    runner = router._ledger_runner(state, "job_id", job_id)
    need(runner is not None, "STAGE_REGISTERED_ORIGINAL_JOB_MISSING")
    need(runner in runners, "STAGE_REGISTERED_ORIGINAL_RUNNER_UNKNOWN")
    selected = runners[runner]
    original = releases[selected]

    control_root = router._absolute(control["directory"])
    need(Path(__file__).resolve().parent == control_root
         and Path(router.__file__).resolve().parent == control_root
         and Path(adapter.__file__).resolve().parent == control_root
         and Path(adapter.private.__file__).resolve().parent == control_root,
         "STAGE_REGISTERED_IMPORTED_CLOSURE_MISMATCH")
    need(control["files"].get("stage_registered_runner.py") == digest(Path(__file__).read_bytes())
         and control["files"].get("release_dispatcher.py") == DISPATCHER_SHA256
         and digest(Path(router.__file__).read_bytes()) == DISPATCHER_SHA256,
         "STAGE_REGISTERED_RESOLVER_SOURCE_MISMATCH")
    # Use the unmodified normal verifier for BOTH complete source inventories,
    # their private path protections and their declared interpreter identities.
    router._verify_release(control)
    router._verify_release(original)
    need(control["files"].get("hepta_colab.py") in READONLY_ADAPTER_ABI
         and original["files"].get("hepta_colab.py") in READONLY_ADAPTER_ABI,
         "STAGE_REGISTERED_READONLY_ABI_UNSUPPORTED")
    # The new launcher adds only a separate GPU private-context branch.
    # Keep exact per-version source admission for both old and new closures.
    need(original['files']['hepta_colab.py'] != 'a07baf2613d4a4ed7cbf24f2610e8ca46b7f728b7b49471dca3061a7b5fe7d02',
         'STAGE_NEW_GPU_USE_NORMAL_RUN_STATUS')
    for name, expected in COMMON_SOURCE_PINS.items():
        if name == 'account_launcher.py':
            for retained in (control, original):
                pin = '6650e244e3b57a4332c2f414eddc2d4e726c796cf719776ed5abb15ebcf1e89d' if retained['files']['hepta_colab.py'] == 'a07baf2613d4a4ed7cbf24f2610e8ca46b7f728b7b49471dca3061a7b5fe7d02' else '6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b'
                need(retained['files'].get(name) == pin, 'STAGE_EXACT_VERSIONED_LAUNCHER')
        else:
            need(control['files'].get(name) == original['files'].get(name) == expected,
                 'STAGE_REGISTERED_COMMON_SOURCE_UNSUPPORTED')
    for retained in (control, original):
        expected_profile_source = PROFILE_SOURCE_BY_ADAPTER.get(retained["files"].get("hepta_colab.py"))
        need(expected_profile_source is not None
             and retained["files"].get("resource_profiles.py") == expected_profile_source,
             "STAGE_REGISTERED_RESOURCE_SOURCE_PAIR_UNSUPPORTED")
    need(control["python"] == original["python"]
         and control["python_sha256"] == original["python_sha256"],
         "STAGE_REGISTERED_SDK_IDENTITY_MISMATCH")
    need(digest(Path(adapter.__file__).read_bytes()) == control["files"]["hepta_colab.py"]
         and digest(Path(adapter.private.__file__).read_bytes()) == COMMON_SOURCE_PINS["colab_private_protocol.py"],
         "STAGE_REGISTERED_IMPORTED_SOURCE_CHANGED")
    original_runner = Path(original["directory"]) / "remote_runner.py"
    need(digest(router._read_file(original_runner)) == runner,
         "STAGE_REGISTERED_ORIGINAL_RUNNER_CHANGED")

    # A config change during closure inspection is not permission to retry or
    # select another current release. Recheck only immutable job routing data.
    need(router._read_file(account_path, private=True, limit=262144) == account_raw
         and router._read_file(registry_path, private=True, limit=262144) == registry_raw,
         "STAGE_REGISTERED_CONFIG_CHANGED")
    need(router._ledger_runner(state, "job_id", job_id) == runner,
         "STAGE_REGISTERED_JOB_ROUTING_CHANGED")
    view = _ReadOnlyAdapter(
        adapter.read_only_ledger, _DecodedOnly(adapter.Ledger.decoded), original_runner,
        adapter.sha256, adapter.private, adapter.identity, adapter.canonical,
        adapter.OfficialSDKProvider, adapter.AdapterError)
    binding = {
        "schema": "hepta-colab-original-registered-stage-binding-v1",
        "job_id": job_id, "selected_original_release": selected,
        "current_job_release": current, "cross_version": selected != current,
        "original_runner_sha256": runner,
        "original_release_identity_sha256": router._identity_digest("hepta.colab.job-release.v1", original),
        "control_closure_sha256": control["sha256"],
        "accounts_file_sha256": digest(account_raw), "registry_file_sha256": digest(registry_raw),
        "account_auth_protocol_sdk_identity_preserved": True,
        "original_runner_only_read_never_imported_or_executed": True,
        "registry_or_job_state_written": False,
        "resume_release_or_science_authorized": False,
    }
    return view, binding


def resolve_for_stage(adapter, state_dir, expected_email, job_id, *, home=None):
    try:
        return _resolve(adapter, state_dir, expected_email, job_id, home=home)
    except RegisteredStageError:
        raise
    except router.DispatchError as exc:
        code = str(exc)  # this pinned native class contains fixed public codes
        code = code if re.fullmatch(r"[A-Z][A-Z0-9_]{0,95}", code) else "DISPATCH_FAILURE"
        raise RegisteredStageError("STAGE_" + code) from None
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise RegisteredStageError("STAGE_REGISTERED_BINDING_UNAVAILABLE") from None
