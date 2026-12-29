"""Build real weights, edit known rules, and qualify CPU/HIA behavior.

Run from the repository root:
  OPENBLAS_NUM_THREADS=1 python -m tools.hcsn.stem_cell_20261229.qualify \
      --output /tmp/new-output --hepta-source /path/to/Hepta
All construction is on CPU. The saved GPU input is inference-only.
"""

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np

from .editing import StemFieldEditor
from .export_cell import export_population
from .model import ACTIONS, Event, FAMILIES, FEATURE_NAMES, ROLES, StemCell
from .native import NativeHCSN
from .protocol import EDITABLE_ROLES, protocol


def write_json(path, data):
    with Path(path).open("x") as handle:
        json.dump(data, handle, indent=2, allow_nan=False)
        handle.write("\n")


def state_vector(state):
    return np.r_[state.b, state.ready, state.memory.ravel()]


def evaluate(model, case_rows):
    rows = []
    for case in case_rows:
        results, state = model.run([Event(**event) for event in case["events"]])
        trace = [dict(state=state_vector(item.state).tolist(), features=item.features.tolist(),
                      heads=np.stack([item.heads[role] for role in ROLES]).tolist(),
                      action=item.action, clock=item.state.clock) for item in results]
        rows.append(dict(name=case["name"], group=case["group"], events=case["events"],
                         expected_action=case["expected_after"], action=results[-1].action,
                         expected_before=case["expected_before"], reference=trace))
    return rows


def compare(left, right, budgets):
    if not isinstance(left, list) or not isinstance(right, list) or len(left) != 27 or len(right) != 27:
        raise ValueError("the frozen comparison requires 27 nonempty cases")
    state_error = head_error = feature_error = 0.
    same_actions = total = 0
    names = set()
    for a, b in zip(left, right, strict=True):
        for case in (a, b):
            if (not isinstance(case, dict) or not isinstance(case.get("name"), str)
                    or not isinstance(case.get("reference"), list)
                    or len(case["reference"]) != 2):
                raise ValueError("each frozen case requires a name and two observed events")
        if a["name"] != b["name"]:
            raise ValueError("case ordering changed")
        if a["name"] in names:
            raise ValueError("duplicate case identity")
        names.add(a["name"])
        for x, y in zip(a["reference"], b["reference"], strict=True):
            if any(not isinstance(row, dict) or not all(key in row for key in
                   ("state", "features", "heads", "action")) for row in (x, y)):
                raise ValueError("comparison event is missing a required field")
            errors = {}
            for key, shape in (("state", (20,)), ("features", (26,)), ("heads", (11, 4))):
                first, second = np.asarray(x[key]), np.asarray(y[key])
                if (first.shape != shape or second.shape != shape or first.dtype.kind not in "fiu"
                        or second.dtype.kind not in "fiu" or not np.isfinite(first).all()
                        or not np.isfinite(second).all()):
                    raise ValueError("nonfinite or malformed comparison tensor: " + key)
                errors[key] = float(np.max(np.abs(first.astype(np.float64) - second)))
            if x["action"] not in ACTIONS or y["action"] not in ACTIONS:
                raise ValueError("unknown action in comparison")
            state_error = max(state_error, errors["state"])
            feature_error = max(feature_error, errors["features"])
            head_error = max(head_error, errors["heads"])
            same_actions += x["action"] == y["action"]
            total += 1
    result = dict(maximum_state_error=state_error, maximum_feature_error=feature_error,
                  maximum_head_error=head_error, actions_agree=same_actions, event_count=total)
    result["passed"] = (state_error <= budgets["hia_max_abs_state_error"]
                        and feature_error <= budgets["hia_max_abs_state_error"]
                        and head_error <= budgets["hia_max_abs_head_error"]
                        and same_actions == total == 54)
    return result


def source_hashes():
    root = Path(__file__).parent
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.glob("*.py"))}


SOURCES_AT_IMPORT = source_hashes()


def run(output, hepta_source=None):
    initial_sources = source_hashes()
    if initial_sources != SOURCES_AT_IMPORT:
        raise ValueError("source files changed after module import; start a fresh process")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    contract = protocol()
    names = [row["name"] for row in contract["cases"]]
    history_count = sum(row["group"] == "history" for row in contract["cases"])
    new_count = sum(row["group"] == "new_rule" for row in contract["cases"])
    if len(set(names)) != len(names) or (history_count, new_count, len(names)) != (18, 9, 27):
        raise ValueError("frozen case identities or group counts changed")
    # Persist the declared rule, cases, labels, and budgets before evaluating.
    write_json(output / "protocol.json", contract)
    started = time.perf_counter()
    parent = StemCell.direct(scope="qualified-stem")
    parent.save(output / "before")
    before = evaluate(parent, contract["cases"])
    parent_history = sum(row["action"] == row["expected_before"] for row in before if row["group"] == "history")
    parent_new_baseline = sum(row["action"] == row["expected_before"] for row in before if row["group"] == "new_rule")
    editor = StemFieldEditor(parent, editable_roles=EDITABLE_ROLES)
    edits = []
    for role in EDITABLE_ROLES:
        prescribed = np.array(parent.weights[ROLES.index(role)])
        prescribed[2, FEATURE_NAMES.index("uncertainty")] = 2.
        proposal = editor.propose(role, np.eye(len(FEATURE_NAMES)), prescribed.T)
        current = editor.accept(proposal)
        edits.append(dict(role=role, model_id=current.model_id,
                          generation=current.generation,
                          maximum_protected_role_drift=proposal.maximum_role_drift,
                          field=proposal.field_proposal.diagnostics))
        current.save(output / ("edit-" + str(current.generation)))
    candidate = editor.current
    after = evaluate(candidate, contract["cases"])
    old_retained = sum(row["action"] == row["expected_action"] for row in after if row["group"] == "history")
    new_before = sum(row["action"] == row["expected_action"] for row in before if row["group"] == "new_rule")
    new_after = sum(row["action"] == row["expected_action"] for row in after if row["group"] == "new_rule")
    protected = [ROLES.index(role) for role in ROLES if role not in EDITABLE_ROLES]
    preserved = float(np.max(np.abs(candidate.weights[protected] - parent.weights[protected])))
    admitted = (parent_history == history_count and parent_new_baseline == new_count
                and old_retained >= contract["budgets"]["minimum_old_task_passes"]
                and new_after >= contract["budgets"]["minimum_new_rule_passes"]
                and new_after > new_before
                and preserved <= contract["budgets"]["maximum_protected_weight_drift"])
    ablations = []
    for feature in ("ready_0", "memory_0_2"):
        altered = np.array(parent.weights)
        altered[:, :, FEATURE_NAMES.index(feature)] = 0.
        rows = evaluate(parent.with_weights(altered), contract["cases"])
        ablations.append(dict(intervention="zero readout coefficient for " + feature,
                              correct_history=sum(row["action"] == row["expected_action"]
                                                  for row in rows if row["group"] == "history"),
                              denominator=history_count))
    # Persist the actual field, equations and weights, not just an edit verdict.
    np.savez(output / "parameter-field.npz", field=editor.field.weights,
             constraints=editor.field.constraints, targets=editor.field.targets)
    write_json(output / "cpu-before.json", before)
    write_json(output / "cpu-after.json", after)
    qualification = dict(schema="hepta.hcsn.stem.result.v1", protocol_sha256=contract["sha256"],
                         parent_model_id=parent.model_id, candidate_model_id=candidate.model_id,
                         numeric_parameters=int(parent.weights.size), optimizer_steps=0,
                         cpu_construct_edit_evaluate_seconds=time.perf_counter()-started,
                         parent_declared_history=[parent_history, history_count],
                         parent_declared_new_rule_baseline=[parent_new_baseline, new_count],
                         history_retained=[old_retained, history_count], new_rule_before=[new_before, new_count],
                         new_rule_after=[new_after, new_count], ablations=ablations,
                         maximum_protected_role_weight_drift=preserved,
                         candidate_admitted_in_research_profile=admitted,
                         admission_scope="CPU control and optional HIA parity; GPU and Rust consumer qualify separately",
                         production_owner_adopted=False, edits=edits,
                         python=platform.python_version(), numpy=np.__version__,
                         source_sha256=initial_sources, limitations=contract["limits"])
    if hepta_source is not None:
        native = NativeHCSN(output / "native", hepta_source=hepta_source)
        native_parent = StemCell(parent.weights, scope=parent.scope, backend=native)
        native_candidate = StemCell(candidate.weights, scope=candidate.scope,
                                    backend=native, generation=candidate.generation)
        native_before = evaluate(native_parent, contract["cases"])
        native_after = evaluate(native_candidate, contract["cases"])
        native_parent.save(output / "native-before")
        native_candidate.save(output / "native-after")
        native.write_observations()
        write_json(output / "native-before-traces.json", native_before)
        write_json(output / "native-after-traces.json", native_after)
        qualification["hia"] = dict(identity=native.identity,
            before=compare(before, native_before, contract["budgets"]),
            after=compare(after, native_after, contract["budgets"]))
        if not qualification["hia"]["before"]["passed"] or not qualification["hia"]["after"]["passed"]:
            admitted = False
    for name, model in (("before", parent), ("after", candidate)):
        # A readout edit leaves the identity encoder unchanged. Population
        # compatibility requires the same encoder generation for both heads.
        bundle = export_population(model, output / ("population-" + name + ".json"),
            cell_id="cell:hcsn-decision", principal_id="principal:local", scope_id="scope:hcsn",
            runtime_generation=1)
        write_json(output / ("population-" + name + "-description.json"), bundle["description"])
    cells = output / "differentiated-cells"
    cells.mkdir()
    for role in ROLES:
        candidate.differentiate(role).save(cells / role)
    write_json(cells / "families.json", dict(families=FAMILIES, shared_role="Communication",
        scope="research model snapshots; numerical readout specialization, not learned general skills"))
    # A seven-way split carries a real state prefix into independent scopes.
    _trace, source_state = candidate.run([Event(risk=.7, evidence=.2, uncertainty=.4, dt=3.7)])
    splits = output / "seven-way-split"
    splits.mkdir()
    for index, (child, child_state) in enumerate(candidate.split(7, source_state)):
        child_dir = splits / str(index)
        child.save(child_dir)
        child.save_state(child_state, child_dir / "state.json")
    final_sources = source_hashes()
    qualification["source_unchanged"] = final_sources == initial_sources
    if not qualification["source_unchanged"]:
        qualification["final_source_sha256"] = final_sources
        admitted = False
    if admitted:
        candidate.save(output / "adopted")
    qualification["candidate_admitted_in_research_profile"] = admitted
    if qualification["source_unchanged"]:
        write_json(output / "gpu-input.json", dict(schema="hepta.hcsn.stem.gpu-input.v1",
            protocol_sha256=contract["sha256"], source_sha256=initial_sources,
            profiles=[dict(name="before", weights=parent.weights.tolist(), model_id=parent.model_id, cases=before),
                      dict(name="after", weights=candidate.weights.tolist(), model_id=candidate.model_id, cases=after)]))
    write_json(output / "result.json", qualification)
    return qualification


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--hepta-source")
    args = parser.parse_args()
    result = run(args.output, args.hepta_source)
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result["candidate_admitted_in_research_profile"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
