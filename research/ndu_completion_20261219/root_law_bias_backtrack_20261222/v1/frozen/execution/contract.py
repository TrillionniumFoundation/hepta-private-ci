"""Two fixed phases use the same frozen source; their unique output/cache roots and budgets are separate."""
import json
from pathlib import Path
from bootstrap import need

ENTRY = {"qualification": "qualify", "science": "backtrack_prototype"}


def plans(root):
    science = json.loads((root / "WORK_PLAN.proposed.json").read_bytes())
    qualification = json.loads((root / "qualification/PLAN.json").read_bytes())
    need(science["schema"] == "hepta.root-law-bias.finite-backtrack-work.v1"
         and science["seeds"] == [7103, 8207, 9301] and science["inputs_per_seed"] == 512
         and science["steps_k"] == list(range(8)) and science["maximum_complete_trials"] == 24
         and science["profile"] == "half_reference_guard" and science["beta"] == "1/1048576"
         and science["observed"] is None
         and qualification["schema"] == "hepta.root-law-bias.qualification-plan.v1"
         and qualification["cases"] == 10 and qualification["checks"] == 45
         and qualification["observed"] is None, "two_frozen_plans")
    return dict(science=science, qualification=qualification)


def limits(phase, plan):
    need(phase in ENTRY, "fixed_execution_phase")
    value = dict(plan["limits_proposed"])
    value.update(leader_wait_seconds=5, adopted_wait_seconds=5, prelaunch_seconds=30)
    if phase == "qualification":
        value.update(start_free_bytes=268435456, keep_free_bytes=67108864)
    need(all(type(v) is int and v > 0 for v in value.values())
         and value["child_cooperative_seconds"] < value["owner_wait_seconds"]
         < value["final_return_seconds"] < value["outer_supervisor_seconds"], "ordered_fixed_limits")
    return value


def select(frozen, phase):
    need(phase in ENTRY and set(frozen["plan"]) == set(ENTRY)
         and set(frozen["limits"]) == set(ENTRY)
         and frozen["limits"][phase] == limits(phase, frozen["plan"][phase]), "frozen_phase_contract")
    locations = frozen["locations"][phase]
    need(set(locations) == {"outer_output", "outer_cache", "child_cache"}
         and all(Path(v).is_absolute() for v in locations.values())
         and len(set(locations.values())) == 3, "separate_phase_locations")
    return frozen["plan"][phase], frozen["limits"][phase], locations
