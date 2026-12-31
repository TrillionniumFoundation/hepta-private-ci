"""Exactly one real fixed-baseline path; no original A state or oracle is loaded."""
import json
from pathlib import Path
import time

import torch

from four_modal_joint_v1 import four_contract as contract
from four_modal_joint_v1.four_registry import FourRegistry
from four_modal_ndu_joint_v1.native import NativeIdentity
from joint_state_v1.joint_owner import JointOwner

from .baseline_controller import FixedBaselineJoint
from .baseline_policy import BASELINES
from .inputs import MACRO_PIN
from .physical_checks import AdmissionMeter, final_observation, identity, snapshot_prefix, write_json
from .trajectory import document


def run_one(args, parsed, identities, evidence):
    if args.policy not in BASELINES or args.problem_digest is None:
        raise ValueError("one predetermined baseline and exact common problem")
    output = Path(args.output)
    total_began = mark = time.monotonic()
    registry = FourRegistry.from_paths(args.repo,args.three_inputs,args.video_inputs)
    evidence.registry = registry
    host_times = dict(registry_load_seconds=time.monotonic()-mark)
    mark = time.monotonic()
    parameters = registry.parameter_digests()
    host_times["parameter_hash_seconds"] = time.monotonic()-mark
    mark = time.monotonic()
    owner = JointOwner.create(output/"owner.sqlite")
    evidence.owner = owner
    controller = FixedBaselineJoint.create(owner,args.policy,registry,NativeIdentity(**MACRO_PIN),
                                           parsed["a_qualification"]["objective"],args.policy)
    evidence.controller = controller
    host_times["owner_graph_binding_preparation_seconds"] = time.monotonic()-mark
    if controller.problem_digest != args.problem_digest:
        raise ValueError("common payoff/feasibility problem changed in independent child")
    write_json(output/"PROBLEM_CORRESPONDENCE.json",dict(objective=controller.objective,
        correspondence=controller.correspondence,common_problem_digest=controller.problem_digest))
    meter = AdmissionMeter(registry,controller); evidence.meter = meter
    prefixes = []
    began = time.monotonic()
    try:
        evidence.stage = "baseline_setup"
        mark = time.monotonic()
        controller.setup()
        host_times["setup_admit_build_validate_commit_seconds"] = time.monotonic()-mark
        while controller.joint.control["slot"] < 36:
            if time.monotonic() >= args.deadline:
                raise TimeoutError("fixed single-baseline internal deadline")
            evidence.stage = "slot:"+str(controller.joint.control["slot"])
            result = controller.step()
            if result.records:
                prefixes.append(snapshot_prefix(output,controller,result.records[0]["process_id"]))
        evidence.stage = "cleanup"
        controller.cleanup()
        evidence.stage = "close"
        controller.close()
        evidence.stage = "preserve_actual"
        actual,observation = final_observation(output,controller,meter)
        write_json(output/"PREFIXES.json",prefixes)
        state = controller.joint.control
        expected_raw = {k:int(p>0) for k,p in zip(contract.KINDS,state["progress"])}
        if (registry.raw_attempts != expected_raw or registry.raw_returns != expected_raw
                or registry.parameter_digests() != parameters
                or not torch.equal(args.rng_before,torch.get_rng_state())
                or controller.selector_calls != 1):
            raise ValueError("fixed model/input/RNG/setup semantics changed")
        sources = dict(source_freeze_sha256=args.freeze_sha256,input_manifest_sha256=args.actual_inputs_sha256,
            private_final_states=observation["private_final_states"],
            prefix_manifest=identity(output/"PREFIXES.json"),
            full_problem_correspondence=identity(output/"PROBLEM_CORRESPONDENCE.json"))
        trajectory = document(args.policy,state,observation["owner"],observation["physical_work"],sources,10000000)
        trajectory_identity = write_json(output/"TRAJECTORY.json",trajectory)
        return dict(schema="hepta.four-baseline-actual-path.v1",policy=args.policy,passed=True,
            common_problem_digest=controller.problem_digest,trajectory_identity=trajectory_identity,
            objective=controller.objective,correspondence=controller.correspondence,**observation,
            prefixes=prefixes,raw_attempts=registry.raw_attempts,raw_returns=registry.raw_returns,
            original_model_generation=registry.generation,resource_digest=registry.resource_digest,
            native_deployment_calls=0,declared_native_work=0,selector_calls=1,
            setup_fee_ticks=state["setup_fee_ticks"],setup_selector_receipt=json.loads(state["setup_json"]),
            full_setup_value=None,full_setup_value_pending_offline_audit=True,
            model_parameters_unchanged=True,global_rng_unchanged=True,training_updates=0,
            execution_wall_seconds=time.monotonic()-total_began,
            execution_after_preparation_seconds=time.monotonic()-began,host_observed_times=host_times,
            host_work_is_not_native_work=True,total_planning_computation_zero_claim=False)
    finally:
        meter.close()
