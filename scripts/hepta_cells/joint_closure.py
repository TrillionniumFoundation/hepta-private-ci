"""Joint cue-task qualification through real PERC/MEM/PRED/CTRL/VERIFY calls.

The unchanged ACT/LEARN capabilities remain in the source version commitment.
This measures the frozen synthetic circuit, not global NDU or general RSI.
"""

import json
import os

import numpy as np

from .component_types import CellError, GroupQualification, digest
from .lifecycle import CellOwner


PROTOCOL = {
    "schema": "hepta.population-joint-cue-evaluation.v1",
    "metric": "mean logistic NLL of the actual CTRL sum of MEM/PRED margins",
    "gate": "local profiles pass; finite joint NLL strictly below parent and no more action errors",
    "scope": "fresh-state held-out numeric cues; ACT/LEARN unchanged; no global NDU claim",
}


def bindings(root):
    from .population_closure import load_model, partition

    return tuple(
        sorted(
            (
                partition(name).digest,
                load_model(root, name, "parent").identity.digest,
                load_model(root, name, "candidate").identity.digest,
            )
            for name in ("mem", "pred")
        )
    )


def evaluate_joint(root):
    from .population_closure import (
        BUDGET,
        TOTAL,
        PROTOCOL as TASK,
        components,
        partition,
        write_json,
    )

    source = json.loads((root / "joint-source.json").read_text())
    if source["digest"] != digest(
        {key: value for key, value in source.items() if key != "digest"}
    ):
        raise CellError("joint source snapshot is inconsistent")
    parents = components(root)
    if {name: component.identity.digest for name, component in parents.items()} != {
        row["cell_id"]: row["identity"] for row in source["versions"]
    }:
        raise CellError(
            "joint evaluator source models differ from the admitted population"
        )
    qualified_bindings = bindings(root)
    candidate_ids = {row[0]: row[2] for row in qualified_bindings}
    results = {}
    owner = CellOwner(root / "joint-evaluation.sqlite")
    try:
        for tag in ("parent", "candidate"):
            cases = []
            expected = {
                name: component.identity.digest for name, component in parents.items()
            }
            if tag == "candidate":
                expected.update(
                    {
                        name: candidate_ids[partition(name).digest]
                        for name in ("mem", "pred")
                    }
                )
            for index, cue in enumerate(TASK["evaluation_cues"]):
                run_id = f"joint:{tag}:{index}"
                cells = components(root, run_id, tag)
                if {
                    name: component.identity.digest for name, component in cells.items()
                } != expected:
                    raise CellError(
                        "joint evaluator component versions changed between cases"
                    )
                for name in ("perc", "mem", "pred", "ctrl", "verify"):
                    owner.create(
                        partition(name, run_id),
                        cells[name],
                        budget=BUDGET,
                        total_work_units=TOTAL,
                    )
                receipts = []

                def step(name, request, payload):
                    receipt = owner.step(
                        partition(name, run_id), cells[name], request, payload
                    )
                    if receipt["status"] != "committed" or not receipt["state_applied"]:
                        raise CellError(
                            "joint evaluation exceeded its declared owner budget"
                        )
                    receipts.append(receipt)
                    return receipt["output"]

                perceived = step("perc", "cue", {"inputs": [[cue, 0.0]]})["logits"]
                mem = step("mem", "cue", {"inputs": perceived})["logits"][0]
                for cursor, observation in enumerate((perceived[0], [0.0, 1.0])):
                    step(
                        "pred",
                        f"observe:{cursor}",
                        {
                            "operation": "observe",
                            "cursor": cursor,
                            "observation": observation,
                        },
                    )
                pred = step(
                    "pred", "predict", {"operation": "predict", "action": [0.0]}
                )["logits"]
                margin = step(
                    "ctrl",
                    "decide",
                    {
                        "left": [row[1] - row[0] for row in (mem, pred)],
                        "right": [1.0, 1.0],
                    },
                )["value"]
                action, label = int(margin > 0), int(cue > 0)
                verified = step(
                    "verify",
                    "verify",
                    {
                        "action": action,
                        "action_partition": partition("act", run_id).digest,
                        "action_request": "evaluated",
                    },
                )
                if verified["passed"] is not True:
                    raise CellError("joint circuit action failed its frozen verifier")
                cases.append(
                    dict(
                        cue=cue,
                        label=label,
                        action=action,
                        margin=margin,
                        nll=float(np.logaddexp(0.0, margin if label == 0 else -margin)),
                        work_units=sum(row["work_units"] for row in receipts),
                    )
                )
            results[tag] = dict(
                cases=cases,
                mean_nll=float(np.mean([row["nll"] for row in cases])),
                action_errors=sum(row["action"] != row["label"] for row in cases),
                work_units=sum(row["work_units"] for row in cases),
            )
    finally:
        owner.close()
    parent, candidate = results["parent"], results["candidate"]
    local = {
        name: json.loads((root / f"{name}-evaluation.json").read_text())
        for name in ("mem", "pred")
    }
    report = dict(
        protocol=PROTOCOL,
        source_snapshot=source,
        members=[list(row) for row in qualified_bindings],
        evaluation_rows_sha256=digest(TASK["evaluation_cues"]),
        evaluator_pid=os.getpid(),
        local_evaluation_digests={name: digest(value) for name, value in local.items()},
        **results,
    )
    report["accepted"] = bool(
        all(value["accepted"] is True for value in local.values())
        and np.isfinite([parent["mean_nll"], candidate["mean_nll"]]).all()
        and candidate["mean_nll"] < parent["mean_nll"]
        and candidate["action_errors"] <= parent["action_errors"]
    )
    write_json(root / "joint-evaluation.json", report)


def joint_qualification(root):
    report = json.loads((root / "joint-evaluation.json").read_text())
    return GroupQualification(
        report["source_snapshot"]["digest"],
        tuple(tuple(row) for row in report["members"]),
        digest(report),
    )


def adopt_joint(root, owner):
    from .population_closure import (
        PROTOCOL as TASK,
        evaluator_callback,
        load_model,
        partition,
        qualification,
    )

    report = json.loads((root / "joint-evaluation.json").read_text())
    qualified = joint_qualification(root)

    def admit(request):
        return (
            request == qualified
            and report["accepted"] is True
            and report["protocol"] == PROTOCOL
            and report["evaluation_rows_sha256"] == digest(TASK["evaluation_cues"])
            and request.members == bindings(root)
            and all(
                report["local_evaluation_digests"][name]
                == qualification(root, name).evaluation_digest
                and evaluator_callback(root)(qualification(root, name))
                for name in ("mem", "pred")
            )
        )

    owner.qualify_group = admit
    members = tuple(
        (partition(name), load_model(root, name, "candidate"))
        for name in ("mem", "pred")
    )
    return owner.adopt_group(members, qualified)
