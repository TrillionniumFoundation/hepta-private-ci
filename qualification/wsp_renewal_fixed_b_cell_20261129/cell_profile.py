"""Source-bound owned-CPU profile and honest recorded-work observations."""
import hashlib
import json
from pathlib import Path

BOOT_ID = Path("/proc/sys/kernel/random/boot_id")
LIMITS = dict(job_cpu_seconds=480,job_wall_seconds=540,outer_wall_seconds=600,
    parent_cpu_seconds=120,parent_cpu_hard_seconds=125,parent_wall_seconds=135,
    file_bytes=33554432,address_space_bytes=2147483648)


def is_sha(value):
    return type(value) is str and len(value)==64 and all(c in "0123456789abcdef" for c in value)


def verify(expected, path, actual_capsule, same_runtime):
    if not isinstance(expected,dict) or expected.get("kind")!="rog_owned_cpu":
        raise ValueError("complete fixed owned-CPU execution profile required")
    for name in ("profile_sha256","probe_source_sha256","launcher_source_sha256",
                 "observed_capability_sha256","entry_source_sha256"):
        if not is_sha(expected.get(name)):
            raise ValueError("execution profile source/receipt identity incomplete")
    size=expected.get("profile_bytes")
    if type(size) is not int or not 0<size<=65536:
        raise ValueError("bounded exact execution profile size required")
    with Path(path).open("rb") as stream:raw=stream.read(65537)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=expected["profile_sha256"]:
        raise ValueError("original execution profile bytes differ")
    profile=json.loads(raw)
    if profile.get("schema")!="hepta-fixed-b-owned-profile-v1" or profile.get("kind")!="rog_owned_cpu":
        raise ValueError("this study uses the fixed local owned profile, not a cloud status")
    for key in ("probe_source_sha256","launcher_source_sha256","observed_capability_sha256","entry_source_sha256"):
        if profile.get(key)!=expected[key]:
            raise ValueError("observed profile source changed")
    if (profile.get("limits")!=LIMITS or expected.get("limits")!=LIMITS
            or any(type(v) is not int for v in profile["limits"].values())):
        raise ValueError("original complete execution budgets changed")
    if profile.get("boot_id")!=BOOT_ID.read_text().strip():
        raise ValueError("owned-host boot identity changed")
    if any(profile.get("capabilities",{}).get(name) is not True for name in
           ("fork","pidfd_open","pidfd_send_signal","sigchld_default")):
        raise ValueError("ordinary owned-process capability unavailable")
    if not same_runtime(profile["numeric_capsule"],actual_capsule):
        raise ValueError("current binary/dispatch/affinity differs from frozen owned profile")
    return dict(kind="rog_owned_cpu",profile_sha256=expected["profile_sha256"],
        observed_capability_sha256=expected["observed_capability_sha256"],
        probe_source_sha256=expected["probe_source_sha256"],
        launcher_source_sha256=expected["launcher_source_sha256"],
        entry_source_sha256=expected["entry_source_sha256"],
        boot_id_sha256=hashlib.sha256(profile["boot_id"].encode()).hexdigest(),
        scope="Exact local consistency only. The sole owner authenticates original host/terminal observations; this is not a Colab receipt.")


def work_observation(parent_process_work, parents, ledger, completion):
    """Keep recorded source counters separate from absent or incomplete work."""
    known, missing, incomplete = {}, [], []
    sources=[("job_parent_process",parent_process_work)]
    for row in ledger["parents"]:
        if not row.get("attempt_started"):
            continue
        name=str(row["fit"])
        item=parents.get(name,{})
        raw=item.get("raw_result")
        sources.append(("parent_"+name,raw.get("original_work") if isinstance(raw,dict) else None))
        if item.get("phase_qualified") is not True:
            incomplete.append(name)
    for name,work in sources:
        value=work.get("hidden_forward_calls") if isinstance(work,dict) else None
        if type(value) is int and value>=0:
            known[name]=value
        else:
            missing.append(name)
    return dict(expected_hidden_forwards=0,recorded_hidden_forward_calls=sum(known.values()),
        source_counters=known,missing_source_counters=missing,
        incomplete_parent_phases=incomplete,
        whole_job_completed=completion=="NORMAL_COMPLETION",
        exact_complete_job_count_claimed=completion=="NORMAL_COMPLETION" and not missing and not incomplete,
        counter_semantics="Original source WORK counters, not an invented zero for an interrupted opaque operation")
