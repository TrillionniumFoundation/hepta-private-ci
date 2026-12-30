"""Actual hooks, paid owner reservations, and committed output accounting."""
from dataclasses import asdict
from pathlib import Path
import time

from video_forward_owner_v1.forward_meter import ForwardMeter
from shared_capture_conditional_data_v1.trace_files import Emissions
from shared_capture_conditional_selector_v1.portfolio_catalog import AXES, PRICE_SPEC
from .q_io import canonical, identity, write, bound_time

class Meter(ForwardMeter):
    def __init__(self, session, deadline, observations_path):
        super().__init__(session.registry.models)
        self.session, self.deadline = session, deadline
        self.observations = []; self.path = Path(observations_path)
        self.path.mkdir(mode=0o700)
        for kind, model in session.registry.models.items():
            def check(module, args, kind=kind):
                bound_time(self.deadline)
                j = self.session.joint
                if j.pending is None: raise ValueError("neural root without actual paid admission")
                batch_id, tickets = j.pending
                batch = j.owner.inspect_batch(self.session.run_id, batch_id)
                view = j.owner.inspect(self.session.run_id)
                processes = {r["process_id"]: r for r in view["processes"]}
                members = [t.frontier.process_id for t in tickets]
                row = dict(kind=kind, batch_id=batch_id, members=members,
                    tickets=[asdict(t) for t in tickets], used_operations=view["run"]["used_operations"],
                    remaining=view["run"]["remaining"], process=processes[kind],
                    attempted_root_entry=True, validation_passed=False)
                self.observations.append(row);primary=None
                try:
                    if (kind not in members or members[0] != "controller"
                            or batch["outcome"] != "pending" or batch["tickets"] != row["tickets"]
                            or any(processes[k]["status"] != "pending"
                                or processes[k]["pending_operation"] != t.operation_id
                                for k,t in zip(members, tickets))):
                        raise ValueError("entire batch must already be pending")
                    spent = {a: sum(o["ticket"]["cost"][a] for o in view["operations"]) for a in AXES}
                    if (view["run"]["used_operations"] != len(view["operations"])
                            or view["run"]["remaining"] != {
                                a:view["run"]["initial"][a]-spent[a] for a in AXES}):
                        raise ValueError("actual cumulative reservation conservation")
                    row["validation_passed"] = True
                except BaseException as error:
                    primary=error;raise
                finally:
                    try:write(self.path/(str(len(self.observations)-1).zfill(3)+".json"), row)
                    except BaseException as secondary:
                        row["retention_error"]=type(secondary).__name__+":"+str(secondary)[:512]
                        if primary is None:raise
            for root in (model.stem, model.head if kind == "video" else model.decoder):
                self.handles.append(root.register_forward_pre_hook(check))

    def totals(self):
        return {a:sum(r[a] for r in self.rows.values()) for a in AXES[:3]}

def stage_costs(session):
    view = session.owner.inspect(session.run_id); operations = view["operations"]
    prefix = session.batch_prefix
    fees, rows = [], []
    for slot in range(8):
        selected = [o for o in operations if o["operation_id"].startswith(prefix+".slot."+str(slot)+":")]
        if not selected or selected[0]["outcome"] not in ("succeeded", "stopped"):
            raise ValueError("eight real completed slots")
        cost = {a:sum(o["ticket"]["cost"][a] for o in selected) for a in AXES}
        fee = sum(cost[a]*p for a,p in zip(AXES, PRICE_SPEC["resource_ticks_per_unit"]))
        fee += len(selected)*PRICE_SPEC["owner_operation_ticks"]
        rows.append(dict(slot=slot, operations=selected, physical_cost=cost, fee_rate_ticks=fee)); fees.append(fee)
    tail = [o for o in operations if any(o["operation_id"].startswith(prefix+s+":")
                                      for s in (".cleanup", ".close"))]
    fees[-1] += len(tail)*PRICE_SPEC["owner_operation_ticks"]
    rows[-1]["cleanup_close_operations"] = tail; rows[-1]["fee_rate_ticks"] = fees[-1]
    if any(o["outcome"] not in ("succeeded", "stopped") for o in operations):
        raise ValueError("complete successful actual ledger")
    total = {a:sum(o["ticket"]["cost"][a] for o in operations) for a in AXES}
    if (view["run"]["used_operations"] != len(operations)
            or view["run"]["remaining"] != {a:view["run"]["initial"][a]-total[a] for a in AXES}):
        raise ValueError("final owner conservation")
    return fees, rows, total
