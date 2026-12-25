"""Long-lived, per-episode actor with a current-public-observation JSONL API.

The independent host launches this program inside the actual filesystem/network
boundary, supplies only a public case directory, and executes proposed actions.
The actor cannot open the source registry or reference directory. A new process
is required for every episode; hidden evaluator results never enter this stream.
"""

import argparse
from dataclasses import asdict
import hashlib
import io
import json
from pathlib import Path
import sys

import numpy as np
import torch

from .action_effects import observation_key, public_actions
from .candidate_memory import CandidateMemoryError, CandidateScope
from .candidate_runtime import CandidateRuntime, validate_activation, validate_profile
from .candidate_selector import validate_profile as validate_selector_profile
from .selector_runtime import SelectorRuntime
from .controllers import ControlPlan, Controller, PublicState
from .content_identity import SELECTION_SCHEMA, selection_receipt
from .metering import Meter, atomic_json, file_sha, transport_receipt, canonical_sha
from .neural import FittedPredictor, ReceiptPortfolioModel
from .objective import utility_profile
from .ocr import FIELDS, candidate_features, extract_ocr, requested_field
from .state_codec import (
    checkpoint_binding,
    load_checkpoint,
    read_bounded,
    save_checkpoint,
    validate_continuation,
)


def parameter_sha(model):
    digest = hashlib.sha256()
    for name, value in sorted(model.state_dict().items()):
        tensor = value.detach().cpu().contiguous()
        digest.update(name.encode())
        digest.update(str((str(tensor.dtype), tuple(tensor.shape))).encode())
        digest.update(tensor.numpy().tobytes())
    return digest.hexdigest()


def memory_sha(memory):
    if memory is None:
        return None
    digest = hashlib.sha256()
    for layer in memory:
        for name, value in sorted(layer.items()):
            digest.update(name.encode())
            digest.update(value.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def public_path(root, name):
    if not isinstance(name, str) or Path(name).name != name or name in {".", ".."}:
        raise ValueError("Public paths must be a single file name")
    path = root / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("Public input must be a regular file")
    return path


def metadata(packet, state, budget):
    field = requested_field(packet["prompt"])
    delivery, requirements = state["delivery"], packet["requirements"]
    return [
        *[float(field == name) for name in FIELDS],
        float(delivery["text"] is not None),
        float(delivery["image"] is not None),
        float(requirements["text"]),
        float(requirements["image"]),
        float(state["prepared_roi"] is not None),
        float(state["observation"]["kind"] == "roi"),
        0.0,
        0.0,
        min(state["ocr_line_count"] / 100, 1),
        min(state["step"] / 8, 1),
        max(0.0, min(state["remaining_seconds"] / budget, 1)),
        float(bool(state["delivery"]["text"]) and len(state["delivery"]["text"]) < 256),
    ]


def make_action(action, selected, delta, source_size, state):
    width, height = source_size
    box = np.asarray(selected["bbox"], dtype=float) + np.asarray(delta) * [
        width,
        height,
        width,
        height,
    ]
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    x1, y1 = min(max(0, x1), width - 1), min(max(0, y1), height - 1)
    x2, y2 = min(max(x1 + 1, x2), width), min(max(y1 + 1, y2), height)
    arguments = {}
    if action == "WRITE_TEXT":
        # A committed handoff is public; preserving it does not require a target.
        arguments["text"] = (
            state["delivery"]["text"]
            if state.get("text_committed")
            else selected["text"]
        )
        if arguments["text"] is None:
            arguments["text"] = ""
    elif action in {"PREPARE_ROI", "RENDER_IMAGE"}:
        arguments["bbox"] = [x1, y1, x2, y2]
    return {
        "schema": "ndu.real.actor-action.v1",
        "action": action,
        "arguments": arguments,
    }


_active_meter = None
_last_meter_receipt = None


def finish_meter(meter):
    global _last_meter_receipt
    _last_meter_receipt = transport_receipt(meter.finish())
    return _last_meter_receipt


def checkpoint_result(args, binding, memory, state, action, ocr_pins, meter):
    if args.checkpoint_dir is None:
        return {}
    with meter.stage("sync", "create actor continuation checkpoint"):
        path = args.checkpoint_dir / f"actor-checkpoint-{state['step'] + 1:02d}.json"
        return {
            "checkpoint": save_checkpoint(
                path, binding, memory, state, action, ocr_pins
            )
        }


def candidate_result(
    runtime, state, action, meter, selected_index=None, *, selector=None
):
    if runtime is None:
        return {}
    with meter.stage("sync", "persist candidate selection audit"):
        result = {
            "candidate_memory_profile_sha256": runtime.profile_sha256,
            "candidate_audit": runtime.record(
                Path.cwd(), state, action, selected_index
            ),
        }
        if selector is not None:
            result.update(
                candidate_selector_profile_sha256=selector.profile_sha256,
                selector_audit=selector.record(
                    Path.cwd(), state, action, result["candidate_audit"]
                ),
            )
        return result


def run():
    global _active_meter
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-dir", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--expected-weights-sha256", required=True)
    parser.add_argument("--core", choices=("ordinary", "hepta"), required=True)
    parser.add_argument(
        "--controller",
        choices=("initial", "light", "ndu", "ndu_policy", "tuned_fixed", "voi", "mpc"),
        required=True,
    )
    parser.add_argument("--control-plan", type=Path, required=True)
    parser.add_argument("--deployment-profile", type=Path)
    parser.add_argument("--macro-policy", type=Path)
    parser.add_argument("--expected-macro-policy-sha256")
    parser.add_argument("--macro-wire-trace", action="store_true")
    parser.add_argument("--operation-id", required=True)
    parser.add_argument("--tesseract", default="tesseract")
    parser.add_argument("--tessdata-dir")
    parser.add_argument("--ocr-library-dir")
    parser.add_argument("--start-step", type=int, default=0)
    parser.add_argument("--max-decisions", type=int, default=8)
    parser.add_argument("--training-exploration", action="store_true")
    parser.add_argument("--checkpoint-dir", type=Path)
    parser.add_argument("--resume-checkpoint", type=Path)
    parser.add_argument("--expected-checkpoint-sha256")
    parser.add_argument("--expected-continuation-sha256")
    parser.add_argument("--candidate-memory-profile")
    parser.add_argument("--candidate-selector-profile")
    parser.add_argument("--source-image-sha256")
    args = parser.parse_args()
    if (args.macro_wire_trace or args.macro_policy or args.expected_macro_policy_sha256) and (
        args.candidate_memory_profile is not None
        or args.candidate_selector_profile is not None
    ):
        raise ValueError(
            "Macro and candidate-memory/selector profiles have no combined contract"
        )
    resume = (
        args.resume_checkpoint,
        args.expected_checkpoint_sha256,
        args.expected_continuation_sha256,
    )
    if any(resume) and not all(resume):
        raise ValueError(
            "Resume requires both host-pinned checkpoint and next public input"
        )
    if args.checkpoint_dir is not None and not args.checkpoint_dir.is_dir():
        raise ValueError("Checkpoint directory must be prepared by the host")
    if (args.candidate_memory_profile is None) != (args.source_image_sha256 is None):
        raise ValueError(
            "Candidate memory and immutable source binding must be supplied together"
        )
    candidate_profile = None
    if args.candidate_memory_profile is not None:
        if len(args.candidate_memory_profile.encode()) > 4096:
            raise ValueError("Candidate memory profile exceeds its bound")
        candidate_profile = validate_profile(json.loads(args.candidate_memory_profile))
        validate_activation(
            start_step=args.start_step,
            checkpoint_requested=args.checkpoint_dir is not None or any(resume),
            training_exploration=args.training_exploration,
        )
    selector_profile = None
    if args.candidate_selector_profile is not None:
        if (
            candidate_profile is None
            or len(args.candidate_selector_profile.encode()) > 4096
        ):
            raise ValueError(
                "Selector comparison requires bounded candidate memory and profile"
            )
        selector_profile = validate_selector_profile(
            json.loads(args.candidate_selector_profile)
        )
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    torch.manual_seed(0)
    weights = read_bounded(args.weights, 64 * 1024 * 1024)
    if hashlib.sha256(weights).hexdigest() != args.expected_weights_sha256:
        raise ValueError("Actor model bytes differ from the host pin")
    plan_json = json.loads(args.control_plan.read_text())
    if set(plan_json) != {"control", "episode_wall_seconds", "fixed_schedule", "seed"}:
        raise ValueError("Unexpected public control-plan fields")
    plan = ControlPlan(**plan_json["control"])
    macro_control = None
    if args.macro_policy or args.expected_macro_policy_sha256:
        if (
            not args.macro_policy
            or not args.expected_macro_policy_sha256
            or args.training_exploration
            or any(resume)
            or args.checkpoint_dir is not None
            or args.start_step != 0
            or args.max_decisions < 4
            or plan.memory_mode != "reset"
        ):
            raise ValueError(
                "Macro research requires a fresh reset actor without forced actions"
            )
        from .macro_actor import FrozenMacroControl

        macro_control = FrozenMacroControl(
            read_bounded(args.macro_policy, 8 * 1024 * 1024),
            args.expected_macro_policy_sha256,
            weights_sha256=args.expected_weights_sha256,
            control_sha256=canonical_sha(asdict(plan)),
        )
    profile_digest = canonical_sha(utility_profile(plan))
    control_digest = canonical_sha(asdict(plan))
    deployment = None
    if args.deployment_profile:
        deployment = json.loads(args.deployment_profile.read_text())
        if (
            set(deployment)
            != {
                "schema",
                "weights_sha256",
                "core",
                "memory_mode",
                "utility_profile_sha256",
                "rubric_sha256",
                "recursive_policy_trained",
                "control_profile_sha256",
            }
            or deployment.get("schema") != "ndu.real.deployment-profile.v1"
            or deployment.get("weights_sha256") != args.expected_weights_sha256
            or deployment.get("core") != args.core
            or deployment.get("memory_mode") != plan.memory_mode
            or deployment.get("utility_profile_sha256") != profile_digest
            or deployment.get("control_profile_sha256") != control_digest
            or args.controller == "ndu_policy"
            and not deployment.get("recursive_policy_trained")
        ):
            raise ValueError("Training/deployment model or objective profile differs")
    elif plan.memory_mode != "reset" or args.controller == "ndu_policy":
        raise ValueError(
            "Persistent or learned NDU policy requires its training deployment profile"
        )
    if (
        plan.memory_mode == "persistent"
        and args.start_step != 0
        and not args.resume_checkpoint
    ):
        raise ValueError(
            "Persistent actor cannot resume without its complete episode memory"
        )
    root = args.public_dir.resolve(strict=True)
    packet = json.loads(public_path(root, "case.json").read_text())
    expected = {
        "schema",
        "case_id",
        "prompt",
        "public_text",
        "overview",
        "source_size",
        "initial_delivery",
        "requirements",
        "action_contract",
    }
    if set(packet) != expected or packet["schema"] != "ndu.real.public-case.v1":
        raise ValueError("Invalid public case projection")
    model = ReceiptPortfolioModel(args.core)
    loaded = torch.load(io.BytesIO(weights), map_location="cpu", weights_only=True)
    expected_state = model.state_dict()
    if (
        not isinstance(loaded, dict)
        or set(loaded) != set(expected_state)
        or any(
            not isinstance(value, torch.Tensor)
            or value.shape != expected_state[name].shape
            or value.dtype != expected_state[name].dtype
            or not bool(torch.isfinite(value).all())
            for name, value in loaded.items()
        )
    ):
        raise ValueError("Pinned weights do not match the complete finite model schema")
    model.load_state_dict(loaded, strict=True)
    model.eval()
    if (
        not 0 <= args.start_step < 8
        or not 1 <= args.max_decisions <= 8 - args.start_step
    ):
        raise ValueError("Decision window exceeds the frozen episode bound")
    baseline_parameters = parameter_sha(model)
    candidate_runtime = None
    if candidate_profile is not None:
        candidate_runtime = CandidateRuntime(
            candidate_profile,
            CandidateScope(
                args.operation_id,
                packet["case_id"],
                args.source_image_sha256,
                packet["source_size"]["width"],
                packet["source_size"]["height"],
            ),
            {
                "weights_sha256": args.expected_weights_sha256,
                "parameters_sha256": baseline_parameters,
                "control_profile_sha256": control_digest,
                "public_case_sha256": file_sha(root / "case.json"),
            },
        )
    selector_runtime = (
        SelectorRuntime(selector_profile, candidate_runtime)
        if selector_profile is not None
        else None
    )
    cache, ocr_cache, memory = {}, {}, None
    binding, pending, ocr_pins = None, None, {}
    if args.checkpoint_dir is not None or args.resume_checkpoint is not None:
        binding = checkpoint_binding(
            args, packet, model, plan_json, deployment, baseline_parameters
        )
    if args.resume_checkpoint is not None:
        pending, memory = load_checkpoint(
            args.resume_checkpoint,
            args.expected_checkpoint_sha256,
            binding,
            args.start_step,
        )
        ocr_pins = dict(pending["ocr_pins"])
    fixed_schedule = [
        action
        for action in plan_json["fixed_schedule"]
        if not (
            action == "WRITE_TEXT" and packet["initial_delivery"]["text"] is not None
        )
        and not (
            action == "RENDER_IMAGE"
            and (
                not packet["requirements"]["image"]
                or packet["initial_delivery"]["image"] is not None
            )
        )
    ]
    print(
        json.dumps(
            {
                "schema": "ndu.real.actor-ready.v1",
                "case_id": packet["case_id"],
                "weights_sha256": args.expected_weights_sha256,
                "utility_profile_sha256": profile_digest,
                "memory_mode": plan.memory_mode,
                "control_profile_sha256": control_digest,
                "parameters_sha256": baseline_parameters,
                "content_identity_profile": SELECTION_SCHEMA,
                **(
                    {"macro_policy_sha256": macro_control.sha256}
                    if macro_control
                    else {}
                ),
                "candidate_selector_profile_sha256": selector_runtime.profile_sha256
                if selector_runtime is not None
                else None,
                **(
                    {
                        "candidate_memory_profile_sha256": candidate_runtime.profile_sha256
                    }
                    if candidate_runtime is not None
                    else {}
                ),
            }
        ),
        flush=True,
    )
    for sequence, line in enumerate(sys.stdin, args.start_step):
        if (
            len(line.encode()) > 131072
            or sequence >= args.start_step + args.max_decisions
        ):
            raise ValueError("Actor public stream exceeds the locked bound")
        state = json.loads(line)
        required = {
            "schema",
            "case_id",
            "step",
            "remaining_seconds",
            "prepared_roi",
            "observation",
            "delivery",
            "text_committed",
            "forced_action",
        }
        if (
            set(state) != required
            or state["schema"] != "ndu.real.actor-step.v1"
            or state["case_id"] != packet["case_id"]
            or state["step"] != sequence
        ):
            raise ValueError("Unexpected episode input, label or future field")
        meter = Meter(
            f"{args.operation_id}/decision/{sequence:02d}",
            journal_path=Path.cwd() / f"decision-{sequence:02d}.meter.jsonl",
        )
        _active_meter = meter
        public_input = dict(state)
        if pending is not None:
            with meter.stage("codec", "validate host-pinned continuation"):
                validate_continuation(
                    pending, public_input, args.expected_continuation_sha256
                )
            pending = None
        if (
            macro_control is None
            and not args.training_exploration
            and (
                args.controller == "initial"
                or (
                    args.controller == "tuned_fixed" and sequence >= len(fixed_schedule)
                )
            )
        ):
            # An initial-delivery baseline/final fixed STOP does no unnecessary
            # encoding. Actual process/model loading remains host-metered.
            print(
                json.dumps(
                    {
                        "schema": "ndu.real.actor-observation.v1",
                        "case_id": packet["case_id"],
                        "step": sequence,
                        "action": {
                            "schema": "ndu.real.actor-action.v1",
                            "action": "STOP",
                            "arguments": {},
                        },
                        "public_features": [],
                        "public_metadata": [],
                        "controller": {"forecast_calls": 0},
                        "utility_profile_sha256": profile_digest,
                        "memory_mode": plan.memory_mode,
                        "control_profile_sha256": control_digest,
                        **candidate_result(
                            candidate_runtime,
                            public_input,
                            {
                                "schema": "ndu.real.actor-action.v1",
                                "action": "STOP",
                                "arguments": {},
                            },
                            meter,
                            selector=selector_runtime,
                        ),
                        **checkpoint_result(
                            args,
                            binding,
                            memory,
                            public_input,
                            {
                                "schema": "ndu.real.actor-action.v1",
                                "action": "STOP",
                                "arguments": {},
                            },
                            ocr_pins,
                            meter,
                        ),
                        "meter": finish_meter(meter),
                        "ocr": None,
                        "weights_sha256": args.expected_weights_sha256,
                        "parameters_unchanged": parameter_sha(model)
                        == baseline_parameters,
                    },
                    separators=(",", ":"),
                ),
                flush=True,
            )
            break
        observed = state["observation"]
        if set(observed) != {"path", "sha256", "bbox", "kind"} or observed[
            "kind"
        ] not in {"overview", "roi"}:
            raise ValueError("Invalid currently available image observation")
        image_path = public_path(root, observed["path"])
        with meter.stage("codec", "current image binding"):
            if file_sha(image_path) != observed["sha256"]:
                raise ValueError("Current image bytes changed")
        content_key = observation_key(packet, observed)
        if observed["sha256"] not in ocr_cache:
            with meter.stage("encoder", "actual pixel OCR"):
                lines, ocr_record = extract_ocr(
                    image_path,
                    executable=args.tesseract,
                    tessdata_dir=args.tessdata_dir,
                    library_dir=args.ocr_library_dir,
                    evidence_dir=Path.cwd(),
                    evidence_prefix=f"ocr-{sequence:02d}",
                )
            ocr_cache[observed["sha256"]] = (lines, ocr_record)
        if content_key not in cache:
            lines, ocr_record = ocr_cache[observed["sha256"]]
            with meter.stage("encoder", "public content features"):
                candidates, features = candidate_features(
                    lines,
                    prompt=packet["prompt"],
                    image_path=image_path,
                    source_size=(
                        packet["source_size"]["width"],
                        packet["source_size"]["height"],
                    ),
                    observation_bbox=observed["bbox"],
                    public_text=packet["public_text"],
                )
            cache[content_key] = (candidates, features, len(lines), ocr_record)
            if binding is not None:
                with meter.stage("codec", "verify reconstructed OCR content"):
                    content_pin = canonical_sha(
                        [candidates, features.tolist(), len(lines)]
                    )
                    previous_pin = ocr_pins.get(content_key)
                    if previous_pin is not None and previous_pin != content_pin:
                        raise ValueError(
                            "Recomputed OCR differs from checkpoint content"
                        )
                    ocr_pins[content_key] = content_pin
        candidates, features, line_count, ocr_record = cache[content_key]
        if candidate_runtime is not None:
            with meter.stage("planning", "bounded candidate memory admission"):
                candidates, retained_features = candidate_runtime.offer(
                    sequence, candidates, features.tolist()
                )
                features = np.asarray(retained_features, dtype=features.dtype)
        state["ocr_line_count"] = line_count
        meta = metadata(packet, state, plan_json["episode_wall_seconds"])
        with torch.inference_mode():
            public, logits, delta, memory = model.public_state_step(
                torch.from_numpy(features),
                meta,
                memory=memory,
                memory_mode=plan.memory_mode,
                meter=meter,
            )
            selected_index = int(logits.argmax().item())
        if selector_runtime is not None:
            with meter.stage("planning", "fixed support paired candidate selection"):
                selected_index = selector_runtime.select(
                    sequence,
                    requested_field(packet["prompt"]),
                    candidates,
                    features.tolist(),
                    logits.tolist(),
                )
        legal = public_actions(packet, state)
        public_state = PublicState(
            tuple(float(v) for v in public.tolist()),
            state["remaining_seconds"],
            sequence,
            legal,
        )
        controller = Controller(
            args.controller,
            FittedPredictor(model, meter=meter, memory_mode=plan.memory_mode),
            plan,
            fixed_schedule=fixed_schedule,
            seed=plan_json["seed"],
        )
        if macro_control is not None:
            with meter.stage("planning", "frozen complete-macro controller"):
                action, details = macro_control.next(
                    public_state.features, public_input, legal, public_metadata=meta
                )
        elif state["forced_action"] is not None:
            if not args.training_exploration or state["forced_action"] not in legal:
                raise ValueError(
                    "Only the separate training exploration permits a forced legal action"
                )
            action = state["forced_action"]
            details = {
                "training_exploration_override": True,
                "forecast_calls": 0,
                "prediction_is_external_evidence": False,
            }
        else:
            with meter.stage("planning", "deployed controller"):
                action, details = controller.choose(public_state)
        output = make_action(
            action,
            candidates[selected_index],
            delta[selected_index].tolist(),
            (packet["source_size"]["width"], packet["source_size"]["height"]),
            state,
        )
        with meter.stage("codec", "bind selected content to action payload"):
            selection = (
                selection_receipt(candidates, selected_index, output)
                if action == "WRITE_TEXT"
                else None
            )
        result = {
            "schema": "ndu.real.actor-observation.v1",
            "case_id": packet["case_id"],
            "step": sequence,
            "action": output,
            "content_selection": selection,
            "public_features": list(public_state.features),
            "public_metadata": meta,
            "controller": details,
            "remaining_seconds": state["remaining_seconds"],
            "legal_actions": list(legal),
            "memory_mode": plan.memory_mode,
            "memory_sha256": memory_sha(memory),
            "utility_profile_sha256": profile_digest,
            "control_profile_sha256": control_digest,
            "ocr": ocr_record,
            "weights_sha256": args.expected_weights_sha256,
            "parameters_unchanged": parameter_sha(model) == baseline_parameters,
            **candidate_result(
                candidate_runtime,
                public_input,
                output,
                meter,
                selected_index,
                selector=selector_runtime,
            ),
            **checkpoint_result(
                args, binding, memory, public_input, output, ocr_pins, meter
            ),
            "meter": finish_meter(meter),
        }
        if args.training_exploration or macro_control is not None:
            result.update(
                candidate_features=features.tolist(), candidate_metadata=candidates
            )
            if args.macro_wire_trace or macro_control is not None:
                result["selected_candidate_index"] = selected_index
        print(json.dumps(result, separators=(",", ":"), allow_nan=False), flush=True)
        if action == "STOP":
            break
    return 0


def main():
    try:
        return run()
    except BaseException as error:
        measured = _last_meter_receipt
        if (
            _active_meter is not None
            and not _active_meter.closed
            and not _active_meter.stack
        ):
            measured = finish_meter(_active_meter)
        # A killed process cannot execute this path; the host explicitly marks
        # such subcategory measurements unknown while retaining total elapsed.
        atomic_json(
            Path.cwd() / "actor-failure.json",
            {
                "schema": "ndu.real.actor-failure.v1",
                "error_type": type(error).__name__,
                "message": str(error),
                "meter": measured,
                **(
                    {"candidate_memory_receipt": asdict(error.receipt)}
                    if isinstance(error, CandidateMemoryError)
                    else {}
                ),
            },
        )
        raise


if __name__ == "__main__":
    raise SystemExit(main())
