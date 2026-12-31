"""Independent real neural hooks for a fixed same-capture collection path."""
from dataclasses import asdict
import time

from video_forward_owner_v1.forward_meter import ForwardMeter
from . import bank_contract as contract

class TraceMeter(ForwardMeter):
    def __init__(self, registry, controller, deadline):
        super().__init__(dict(registry.models))
        self.observations = []
        self.deadline = deadline
        joint = controller.joint
        for kind, model in registry.models.items():
            def check(module, args, kind=kind):
                if time.monotonic() > self.deadline:
                    raise TimeoutError("fixed collection activity deadline")
                index = joint.control["round"]
                selected = [name for name, _ in contract.actions(index)]
                batch_id = "trace-round-" + str(index).zfill(2)
                view = joint.owner.inspect(joint.frontier.run_id)
                rows = {row["process_id"]:row for row in view["processes"]}
                batch = joint.owner.inspect_batch(joint.frontier.run_id,batch_id)
                members = ["controller", *selected]
                if (kind not in selected or set(rows)!={"controller","image","video"}
                        or batch["outcome"]!="pending"
                        or [t["frontier"]["process_id"] for t in batch["tickets"]]!=members
                        or any(rows[k]["status"]!="pending"
                            or rows[k]["pending_operation"]!=batch_id+":"+k for k in members)
                        or len({row["epoch"] for row in rows.values()})!=1):
                    raise ValueError("whole real model batch must be pending before numerical entry")
                following = contract.progress(index+1)
                if (view["run"]["used_operations"]!=2+index+sum(following)
                        or view["run"]["remaining"]!=contract.remaining(following)):
                    raise ValueError("whole physical quote must be reserved before neural entry")
                self.observations.append(dict(kind=kind,batch_id=batch_id,members=members,
                    used_operations=view["run"]["used_operations"],remaining=view["run"]["remaining"],
                    frontier={key:rows[kind][key] for key in
                        ("run_id","process_id","epoch","revision","state_digest")},
                    actual_root_entry_observed=True))
            for module in (model.stem, model.head if kind=="video" else model.decoder):
                self.handles.append(module.register_forward_pre_hook(check))

    def totals(self):
        return {axis:sum(row[axis] for row in self.rows.values()) for axis in contract.AXES[:3]}

def prefix_view(controller):
    view = controller.observe()
    joint = controller.joint
    return dict(controller_phase=joint.control["phase"],round=joint.control["round"],
        progress=list(joint.control["progress"]),used_operations=view["run"]["used_operations"],
        remaining=dict(view["run"]["remaining"]),controller_frontier=asdict(joint.frontier),
        members={kind:dict(phase=member.payload["phase"],action_index=member.payload["action_index"],
            emitted_count=len(member.payload["history"]),frontier=asdict(member.frontier))
            for kind,member in joint.members.items()},
        future_target_values_read=False)
