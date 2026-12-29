"""Independent actual hooks, prefix snapshots and bounded failure observations."""
import hashlib
import json
import os
from pathlib import Path

from four_modal_joint_v1 import four_contract as contract
from four_modal_joint_v1.qualification_common import identity, models, totals, write_json
from four_modal_ndu_joint_v1.controller_state import need
from four_modal_ndu_joint_v1.qualification_common import read_emissions
from qualification_helpers import private_torch_save
from state_codec import clone_tree
from video_forward_owner_v1.forward_meter import ForwardMeter


class AdmissionMeter(ForwardMeter):
    def __init__(self, registry, controller):
        super().__init__(models(registry))
        self.admission_observations = []
        joint = controller.joint
        for kind,model in models(registry).items():
            def check(module, arguments, kind=kind):
                slot,before = joint.control["slot"],tuple(joint.control["progress"])
                name = "four-baseline-slot-"+str(slot).zfill(2)
                view = joint.owner.inspect(joint.frontier.run_id)
                members = {x["process_id"]:x for x in view["processes"]}
                batch = joint.owner.inspect_batch(joint.frontier.run_id,name)
                after = list(before); after[contract.KINDS.index(kind)] += 1
                need(batch["outcome"] == "pending"
                     and [x["frontier"]["process_id"] for x in batch["tickets"]] == ["controller",kind]
                     and batch["tickets"][1]["action"] == contract.next_action(kind,before[contract.KINDS.index(kind)]).split(".")[1]
                     and all(members[k]["status"] == "pending" and members[k]["pending_operation"] == name+":"+k for k in ("controller",kind))
                     and view["run"]["used_operations"] == 2+slot+sum(after)
                     and view["run"]["remaining"] == dict(zip(contract.AXES,contract.remaining(after,contract.FULL_PHYSICAL_COST))),
                     "baseline actual neural work must follow both charged owner tickets")
                self.admission_observations.append(dict(kind=kind,batch_id=name,ticket_count=2,
                    used_operations=view["run"]["used_operations"],remaining=view["run"]["remaining"]))
            roots = (model,) if kind == "text" else (model.stem,model.head if kind == "video" else model.decoder)
            for root in roots:
                self.handles.append(root.register_forward_pre_hook(check))


class Evidence:
    def __init__(self, mode):
        self.mode,self.stage = mode,"entry"
        self.owner = self.registry = self.controller = self.meter = self.audit_runner = None
        self.completed,self.extra = [],{}

    def capture(self):
        readers = [("completed",lambda:self.completed),("extra",lambda:self.extra)]
        if self.registry is not None:
            readers += [("raw_attempts",lambda:self.registry.raw_attempts),("raw_returns",lambda:self.registry.raw_returns)]
        if self.meter is not None:
            readers += [("meter",lambda:self.meter.rows),("admission_observations",lambda:self.meter.admission_observations)]
        if self.controller is not None:
            j = self.controller.joint
            readers += [("joint_history",lambda:j.history),("controller",lambda:dict(
                phase=j.control["phase"],slot=j.control["slot"],progress=j.control["progress"],
                committed_setup_fee_ticks=j.control["setup_fee_ticks"],selector_calls=self.controller.selector_calls,
                admitted_selector_base_fee_ticks=10000000 if self.controller.selector_calls else None,
                pending=j.pending is not None,failed=j.failed)),("owner",lambda:j.owner.inspect(j.frontier.run_id))]
        if self.audit_runner is not None:
            readers += [("offline_native",lambda:dict(calls=self.audit_runner.calls,failed=self.audit_runner.failed,
                                                      receipts=self.audit_runner.receipts))]
        result = dict(schema="hepta.four-baseline-failure-evidence.v1",mode=self.mode,stage=self.stage,
            captured={},omitted={},errors={},hard_kill_physical_cost_recovery_claim=False,
            incomplete_full_value=None,unknown_native_work=None)
        remaining = 950000
        for key,read_value in readers:
            try:
                value = read_value(); raw = contract.canonical(value)
                if len(raw) > remaining:
                    result["omitted"][key] = dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
                else:
                    result["captured"][key] = value; remaining -= len(raw)
            except BaseException as error:
                result["errors"][key] = dict(type=type(error).__name__,message=str(error)[:512])
        return result


def snapshot_prefix(output, controller, kind):
    member = controller.joint.members[kind]
    progress = controller.joint.control["progress"][contract.KINDS.index(kind)]
    name = "prefixes/"+kind+"-"+str(progress).zfill(2)+".pt"
    path = Path(output)/name; path.parent.mkdir(mode=0o700,exist_ok=True)
    private_torch_save(path,clone_tree(member.payload))
    return dict(path=name,kind=kind,progress=progress,phase=member.payload["phase"],
                action_index=member.payload["action_index"],**identity(path))


def final_observation(output, controller, meter):
    state,view = controller.joint.control,controller.observe()
    physical = dict(zip(contract.AXES,contract.spent(state["progress"])))
    need(totals(meter.rows) == {k:physical[k] for k in contract.AXES[:3]},
         "independent hooks must equal the actual serviced prefix")
    actual = dict(controller=clone_tree(state),
        payloads={k:clone_tree(m.payload) for k,m in controller.joint.members.items()},
        emissions=read_emissions(controller))
    private_torch_save(Path(output)/"FINAL_STATES.pt",actual)
    logical = sum(x["value"].numel()*x["value"].element_size() for x in actual["emissions"])
    need(logical == physical["output_bytes"], "all committed logical output bytes")
    with controller.joint.owner._connect() as db:
        sizes = {x["process_id"]:len(x["payload"]) for x in db.execute(
            "SELECT process_id,payload FROM snapshots WHERE run_id=?",(controller.joint.frontier.run_id,))}
    need(set(sizes) == {"controller",*contract.KINDS} and all(0<x<=4194304 for x in sizes.values()),
         "actual five snapshots remain in the unchanged codec range")
    return actual,dict(owner=view,physical_work=physical,meter=meter.rows,
        admission_observations=meter.admission_observations,logical_output_bytes=logical,
        serialized_snapshot_bytes=sizes,storage=controller.joint.owner.storage_receipt(controller.joint.frontier.run_id),
        private_final_states=identity(Path(output)/"FINAL_STATES.pt"))
