"""Fixed external Fraction targets and a separate failed admission evaluation."""

import hashlib
import json

from fixture_artifacts import require, sha, write
from fixture_owner import BUDGET, image, partition
from hepta_cells.component_types import (
    CellError,
    Partition,
    Qualification,
    StepContext,
    digest,
)
from hepta_cells.native_parameter_observations import (
    NativeObservationManifest,
    NativeParameterCandidate,
)


def trajectory(data, protocol, case, role, costs):
    sequence = data.inputs(protocol, case, role)
    coefficients = protocol["cases"][case][
        "training_teacher" if role == "train" else "evaluation_teacher"
    ]
    state, rows = [0, 0], []
    for entry in sequence["rows"]:
        target = data.teacher_step(state, entry["T"], entry["U"], coefficients)
        costs["state_target_computations"] += 1
        row = dict(entry, H=state, Z=target)
        data.check_row(row)
        rows.append(row)
        state = target
    return {
        "namespace": sequence["namespace"],
        "teacher_coefficients_q8": list(coefficients),
        "initial_state_q24": [0, 0],
        "rows": rows,
    }


def extra_trajectory(data, protocol, case, costs):
    fixed = protocol["extra_observation"]
    coefficients = protocol["cases"][case]["extra_teacher"]
    target = data.teacher_step(fixed["H"], fixed["T"], fixed["U"], coefficients)
    costs["state_target_computations"] += 1
    row = {"index": 0, "H": fixed["H"], "Z": target, "T": fixed["T"], "U": fixed["U"]}
    data.check_row(row)
    return {
        "namespace": f"{protocol['namespace']}/{case}/extra/0",
        "teacher_coefficients_q8": list(coefficients),
        "initial_state_q24": [0, 0],
        "rows": [row],
    }


def logical_sha(owner):
    return hashlib.sha256(
        json.dumps(
            image(owner), sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def evaluate_hold(env, data, key, receipt, costs):
    request = env.port.request(key)
    require(
        receipt["output"]["outcome"] == "Candidate"
        and receipt["output"]["qualification"] is None,
        "fit result cannot supply admission",
    )
    native = receipt["output"]["native_result"]
    manifest = NativeObservationManifest.from_record(request["manifest"])
    candidate = env.source.successor(
        "candidate:fit:" + key,
        *native["candidate"]["coefficients"],
        dataset=manifest.dataset,
        observations=manifest.digest(),
        update_rule=env.port.method_digest,
        evaluation_profile=digest(env.protocol["evaluation"]),
    )
    panel = trajectory(data, env.protocol, env.case, "evaluation", costs)
    require(
        len(panel["rows"]) == 16 and all(row["T"] > 0 for row in panel["rows"]),
        "fixed independent positive-time evaluation",
    )
    result = {
        "source_identity": env.source.component_identity.digest,
        "candidate_identity": candidate.component_identity.digest,
        "training_manifest": manifest.record(),
        "evaluation_profile": env.protocol["evaluation"],
        "targets": panel,
        "models": {},
    }
    truth, scores = [row["Z"] for row in panel["rows"]], {}
    for name, parameters in (("source", env.source), ("candidate", candidate)):
        part = Partition("native-fit-eval", env.case, "pred", "evaluation:" + name)
        model = env.load(part, {"bundle": parameters.record()})
        state, outputs, predictions = model.initial_state(), [], []
        before, native_ns = env.forward.calls, env.forward.native_ns
        for index, payload in enumerate(data.events(panel, model.execution_binding)):
            step = model.step(
                payload,
                state,
                StepContext(part, f"eval:{index:03d}", model.identity, None, BUDGET),
            )
            require(step.work_units == 1, "one actual native block step")
            state = step.state
            outputs.append(step.output)
            predictions.append(step.output["state_q24"][0])
        result["models"][name] = {
            "identity": model.identity.digest,
            "outputs": outputs,
            "final_state": state,
            "native_calls": env.forward.calls - before,
            "native_ns": env.forward.native_ns - native_ns,
        }
        scores[name] = data.score(predictions, truth)
    scores["zero"] = data.score([[0, 0] for _ in truth], truth)
    decision = data.decision(scores["source"], scores["candidate"], scores["zero"])
    result.update(
        scores=scores,
        decision=decision,
        scope="independent data/evaluator and exact qualification; same warm process; functional shifted-teacher control",
    )
    write(env.directory / "EVALUATION.json", result)
    qualification = Qualification(
        env.source.component_identity.digest,
        candidate.component_identity.digest,
        sha(env.directory / "EVALUATION.json"),
    )
    verified = []

    def qualify(offered):
        verified.append(offered)
        return offered == qualification and decision["accepted"]

    env.owner.qualify = qualify
    source_model = env.models["pred"]
    component = NativeParameterCandidate(
        env.forward,
        "pred",
        candidate,
        partition(env.case).run_id,
        source_model.contract,
        source_model.start_us,
        observation_manifest=manifest,
    )
    before = logical_sha(env.owner)
    calls = env.forward.calls
    try:
        env.owner.adopt(partition(env.case), component, qualification)
    except CellError as error:
        rejection = {
            "exception": f"{type(error).__name__}: {error}",
            "qualification": {
                "source_identity": qualification.source_identity,
                "candidate_identity": qualification.candidate_identity,
                "evaluation_digest": qualification.evaluation_digest,
            },
            "state_before": before,
            "state_after": logical_sha(env.owner),
            "native_calls_before": calls,
            "native_calls_after": env.forward.calls,
        }
    else:
        raise ValueError("fixed HOLD control was unexpectedly adopted")
    require(
        verified == [qualification]
        and not decision["accepted"]
        and int(scores["source"]["sse_q48"]) == 0,
        "real independent EVAL rejection was not reached",
    )
    require(
        rejection["state_before"] == rejection["state_after"]
        and calls == env.forward.calls,
        "rejected admission changed state or called native",
    )
    write(env.directory / "HOLD.json", rejection)
    return result, rejection
