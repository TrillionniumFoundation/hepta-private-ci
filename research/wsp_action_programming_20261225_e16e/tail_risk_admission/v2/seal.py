import gzip
import hashlib
import json
from pathlib import Path
import resource
import time


def identity(body):
    return dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())


def encode(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"


def main():
    started = time.monotonic()
    root = Path(__file__).resolve().parent
    prior_seal = json.loads((root.parent / "V1_SEAL.public.json").read_bytes())
    protocol = json.loads((root / "PROTOCOL.json").read_bytes())
    assert identity((root.parent / "V1_SEAL.public.json").read_bytes()) == protocol["v1_seal"]
    for name, expected in prior_seal["files"].items():
        assert identity((root.parent / name).read_bytes()) == expected
    freeze = json.loads((root / "run1/SOURCE_FREEZE.json").read_bytes())
    snapshot = json.loads(gzip.decompress((root / "run1/SOURCE_SNAPSHOT.json.gz").read_bytes()))
    for name, expected in freeze["source_pins"].items():
        body = (root / name).read_bytes()
        assert identity(body) == expected and body.decode() == snapshot[name]
    result = json.loads((root / "run1/RESULT.public.json").read_bytes())
    precheck = json.loads((root / "PRECHECK.public.json").read_bytes())
    attempts = [json.loads(line) for line in (root / "ATTEMPTS.public.jsonl").read_bytes().splitlines()]
    assert result["completed"] and result["command_exit"] == 0 and result["v1_files_unchanged"]
    assert result["finite_tests"]["all_v1_plans_unchanged_at_original_cap"] == 144
    assert result["source_freeze"] == identity((root / "run1/SOURCE_FREEZE.json").read_bytes())
    assert result["range_widths"] == identity((root / "run1/RANGE_WIDTHS.public.npz").read_bytes())
    assert len(attempts) == 1 and attempts[0]["exit"] == 0 and attempts[0]["CPU_seconds"] == result["CPU_seconds"]
    assert all(result[name] == 0 for name in ("raw_PMFs_read", "new_samples_allocated", "new_samples_launched", "new_worlds", "new_Actor_calls", "new_PMFS", "new_entropy", "new_training_steps"))
    public_names = ["PROTOCOL.json", "DESIGN.md", "README.md", "numerics.py", "plan.py", "seal.py", "PRECHECK.public.json", "ATTEMPTS.public.jsonl", "run1/SOURCE_FREEZE.json", "run1/SOURCE_SNAPSHOT.json.gz", "run1/RESULT.public.json", "run1/ALLOWLIST.public.json", "run1/RANGE_WIDTHS.public.npz"]
    bodies = {name: (root / name).read_bytes() for name in public_names}
    for name, body in bodies.items():
        if name.endswith(".npz"):
            continue
        text = gzip.decompress(body).decode() if name.endswith(".gz") else body.decode()
        assert all(prefix not in text for prefix in ("/" + "workspace/", "/" + "home/", "/" + "tmp/"))
    usage = resource.getrusage(resource.RUSAGE_SELF)
    static_cpu, static_wall = usage.ru_utime + usage.ru_stime, time.monotonic() - started
    own_cpu = precheck["CPU_seconds"] + sum(row["CPU_seconds"] for row in attempts) + static_cpu
    total_cpu = prior_seal["cumulative_measured_CPU_seconds"] + own_cpu
    total_wall = result["cumulative_execution_wall_seconds"] + precheck["wall_seconds"] + static_wall
    assert total_cpu <= 60 and total_wall <= 120
    status = dict(schema="tail-risk-v2-status.v1", completed=True, command_exit=0, implementation_review_complete=True, independent_review="Aquinas review separate; not claimed completed by this receipt", v1_unchanged=True, source_freeze_verified=True, cap_bug_retained_and_fixed=True, old144_plans_unaffected=True, current_population_qualification=False, future_success_probability_claim=False, new_samples_allocated=0, new_samples_launched=0, continuing_user_research_authorization_in_effect=True, new_scientific_calls=0, new_worlds=0, new_Actor_calls=0, new_PMFS=0, new_entropy=0, new_training_steps=0, no_raw_PMF_access=True, result=identity(bodies["run1/RESULT.public.json"]), source_freeze=identity(bodies["run1/SOURCE_FREEZE.json"]))
    ledger = dict(schema="tail-risk-v2-cost-ledger.v1", completed=True, command_exit=0, measured_CPU_seconds=dict(inherited_v1_and_seal=prior_seal["cumulative_measured_CPU_seconds"], v2_precheck=precheck["CPU_seconds"], v2_attempts=sum(row["CPU_seconds"] for row in attempts), final_static_verification=static_cpu, v2_incremental_including_checks=own_cpu, total_tail_task=total_cpu), execution_wall_seconds=dict(v2_precheck=precheck["wall_seconds"], v2_attempts=sum(row["wall_seconds"] for row in attempts), final_static_verification=static_wall, cumulative_tail_task=total_wall), inherited_source_audit_CPU_seconds=result["inherited_source_audit_CPU_seconds"], source_audit_reexecuted=False, inherited_support_audit_included_in_this_worker_total=False, runner_cumulative_excludes_separate_precheck_and_final_static_verification=True, scope="Measured Python planner/test/static processes; interactive source inspection and editing overhead not benchmarked; source audit inherited without rerun", phase_CPU_seconds=result["phase_CPU_seconds"], attempt_count=len(attempts), failed_runner_attempts=sum(row["exit"] != 0 for row in attempts), preserved_v1_helper_failure=result["finite_tests"]["cap14_old_result"], new_scientific_calls=0, old15_label_projection_scope=result["cost_projection_scope"])
    bodies["STATUS.public.json"] = encode(status)
    bodies["COST_LEDGER.public.json"] = encode(ledger)
    inventory = dict(schema="tail-risk-v2-publication-allowlist.v1", scope="Source, source/input identities and aggregate planning receipts only", excludes=["raw PMFs", "per-world records", "argv", "local input paths", "private artifacts"], files={name: identity(body) for name, body in bodies.items()}, v1_seal=protocol["v1_seal"], current_population_qualification=False, continuing_user_research_authorization_in_effect=True, no_new_science_dispatched=True)
    bodies["PUBLICATION_ALLOWLIST.json"] = encode(inventory)
    seal = dict(schema="tail-risk-v2-seal.v1", completed=True, command_exit=0, immutable_from_this_seal=True, publication_allowlist=identity(bodies["PUBLICATION_ALLOWLIST.json"]), status=identity(bodies["STATUS.public.json"]), cost_ledger=identity(bodies["COST_LEDGER.public.json"]), v1_seal=protocol["v1_seal"], cumulative_measured_CPU_seconds=total_cpu, cumulative_execution_wall_seconds=total_wall, new_scientific_calls=0, current_population_qualification=False)
    for name in ("STATUS.public.json", "COST_LEDGER.public.json", "PUBLICATION_ALLOWLIST.json"):
        with (root / name).open("xb") as stream:
            stream.write(bodies[name])
    with (root / "V2_SEAL.public.json").open("xb") as stream:
        stream.write(encode(seal))
    print(json.dumps(dict(completed=True, command_exit=0, seal=identity(encode(seal)), cost_ledger=ledger), sort_keys=True))


if __name__ == "__main__":
    main()
