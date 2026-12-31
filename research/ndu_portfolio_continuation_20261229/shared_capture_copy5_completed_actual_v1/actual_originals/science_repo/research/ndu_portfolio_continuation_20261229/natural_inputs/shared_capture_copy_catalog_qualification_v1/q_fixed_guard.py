"""Three-member fixed comparator admission; no fake paid selector or native table."""
from dataclasses import asdict
import time
from state_codec import tree_digest
from shared_capture_copy_catalog_v1.copy_catalog import AXES, action_cost

class FixedMember:
    def __init__(self, original, session, raw_provider):
        self.original,self.session,self.raw_provider=original,session,raw_provider
        self.kind,self.binding,self.identity=original.kind,original.binding,original.identity
        self.allowed_actions=original.allowed_actions
        self.raw_attempts=self.raw_returns=0
        self.host_history=[]

    @property
    def physical_calls(self):return self.original.physical_calls
    def initial_payload(self):return self.original.initial_payload()
    def validate(self,payload):return self.original.validate(payload)
    def validate_raw_input(self,raw):
        if raw is not None or self.raw_provider is None:raise ValueError("fixed deferred bound input")

    def guard(self,action,quote,pending_required):
        j=self.session.joint
        if j.failed or j.control["phase"]!="READY" or set(j.members)!={"image","video"}:
            raise ValueError("active three-member fixed comparator")
        slot=j.control["fixed_slot"]
        actions=(tuple(map(tuple,self.session.plan["steps"][slot]["actions"])) if slot<8 else
            tuple((k,"stop") for k in ("image","video") if j.members[k].payload["phase"]!="TERMINAL"))
        if type(slot) is not int or not 0<=slot<=8 or (self.kind,action) not in actions:
            raise ValueError("only the fixed comparator's next action")
        control_action=("dispatch" if actions else "wait") if slot<8 else "cleanup"
        view=j.owner.inspect(j.frontier.run_id);processes={r["process_id"]:r for r in view["processes"]}
        if set(processes)!={"controller","image","video"}:raise ValueError("fixed member set")
        tickets=() if j.pending is None else j.pending[1]
        if pending_required and not tickets:raise ValueError("fixed raw/kernel requires pending batch")
        expected={}
        if tickets:
            batch=j.owner.inspect_batch(j.frontier.run_id,j.pending[0])
            if (batch["outcome"]!="pending" or batch["tickets"]!=[asdict(t) for t in tickets]
                    or [(t.frontier.process_id,t.action) for t in tickets]!=[("controller",control_action)]+list(actions)):
                raise ValueError("whole fixed batch precedes any original input/kernel")
            for t in tickets:
                wanted=dict.fromkeys(AXES,0) if t.frontier.process_id=="controller" or t.action=="stop" else (
                    dict(zip(AXES,action_cost(self.session.mode,t.frontier.process_id,t.action))))
                if asdict(t.cost)!=wanted:raise ValueError("fixed ticket physical quote")
                expected[t.frontier.process_id]=(t.frontier,"pending")
        local={"controller":(j.frontier,j.binding,j.control)}
        local.update({k:(m.frontier,m.binding,m.payload) for k,m in j.members.items()})
        for k,(frontier,binding,payload) in local.items():
            f,status=expected.get(k,(frontier,"stopped" if payload["phase"]=="TERMINAL" else "active"))
            row=processes[k]
            if (tree_digest(payload)!=frontier.state_digest or
                (row["epoch"],row["revision"],row["state_digest"],row["status"],row["binding"])!=
                (f.epoch,f.revision,f.state_digest,status,asdict(binding))):
                raise ValueError("fixed full frontier/binding anchor")
        spent={a:sum(o["ticket"]["cost"][a] for o in view["operations"]) for a in AXES}
        if (view["run"]["remaining"]!={a:view["run"]["initial"][a]-spent[a] for a in AXES}
                or view["run"]["used_operations"]!=len(view["operations"])):
            raise ValueError("fixed budget conservation")
        before=(0,0) if slot==0 else tuple(self.session.plan["steps"][slot-1]["progress_after"])
        if tuple(j.members[k].payload["action_index"] for k in ("image","video"))!=before:
            raise ValueError("fixed exact model prefix")
        return quote

    def quote(self,action,payload):
        quote=self.original.quote(action,payload)
        return self.guard(action,quote,False)

    def execute_admitted(self,action,payload,raw_input=None):
        quote=self.quote(action,payload);self.guard(action,quote,True)
        if raw_input is not None:raise ValueError("no caller raw in fixed comparator")
        row=dict(action=action,complete=False,raw_read=False);self.host_history.append(row)
        started=time.perf_counter()
        try:
            raw=None
            if action=="initialize":
                self.validate_raw_input(None);self.raw_attempts+=1
                if self.raw_attempts!=1:raise ValueError("one admitted fixed raw attempt")
                raw=self.raw_provider();self.original.validate_raw_input(raw);self.raw_returns+=1
                row["raw_read"]=True
            result=self.original.execute_admitted(action,payload,raw)
            if result["observed_cost"]!=quote:raise ValueError("original fixed measured cost")
            row["complete"]=True
            return result
        except BaseException as error:
            row.update(error_type=type(error).__name__,error=str(error)[:1024],actual_total_unknown=True)
            raise
        finally:row["wall_seconds"]=time.perf_counter()-started
