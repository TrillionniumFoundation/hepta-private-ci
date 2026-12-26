"""Same SDK RunItemStreamEvent validation as host.adapter. No tool dispatcher."""
from host.adapter.live import VisibleRun
from host.adapter.projection import field
from stream_owner import require

from .session import Base,Outcome


class Live(Base):
    def __init__(self,owner,channel,agent):
        super().__init__(owner,channel)
        self.pending = []
        self.run = VisibleRun.for_sdk(channel,agent)

    def abort(self):
        self.pending.clear()
        self.run.abort()
        super().abort()

    def begin(self,make_view,*,accepted=False):
        with self.approved(accepted):
            self.run.begin(accepted=True)
            self.actor.observe("user",make_view())
            return self.actor.forecast()

    def push(self,make_event,*,make_view=None,make_outcome=None,accepted=False):
        with self.approved(accepted):
            event = make_event()
            self.channel.check()
            self.run.push(lambda:event,accepted=True)
            kind = field(event,"name")
            if kind=="tool_called":
                require(make_view is None and make_outcome is None,"premature projection")
                alias = field(field(event,"item"),"tool_name")
                self.pending.append(self.owner.endpoint.names[alias])
            elif kind=="tool_output":
                # VisibleRun seals the complete group at its first output.
                if self.pending:
                    require(callable(make_outcome),"batch observation")
                    self.actor.answer(tuple(self.pending),make_outcome())
                    self.pending.clear()
                else:
                    require(make_outcome is None,"duplicate batch observation")
                self.channel.check()
                require(callable(make_view),"approved result projection")
                self.actor.observe("tool",make_view())
                if self.channel.phase=="assistant":
                    return self.actor.forecast()
            else:
                require(kind=="message_output_created" and make_view is None and make_outcome is None,
                        "unexpected projection")
                self.actor.answer((),Outcome())
            return None

    def finish(self,make_run,*,accepted=False,success):
        try:
            with self.approved(accepted,terminal=True):
                return self.run.finish(make_run,accepted=True,success=success)
        finally:
            self.abort()
