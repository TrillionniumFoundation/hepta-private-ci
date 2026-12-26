"""Opt-in Python Agents SDK adapter for one local, serial, read-only run.

Keep hooks, controller and verification in the trusted host. Never serialize
state or give hooks to untrusted code. The model gets no new capabilities.
"""
from functools import wraps
from agents import FunctionTool, RunHooks

from teachers import prefix, require
from host.controller import _copy_event


class Arrival:
    """Explicitly deferred, never predicts. No raw lease token retained here.

    Use a fresh, unpinned learning-only session both at entry and commit.
    Only additive examples whose labels do not depend on our suggestions
    are eligible. There is no fallback from a strict version conflict.
    """
    def __init__(self, controller, source, group, trial, *, learn):
        session = controller.start(source, group, trial, learn=learn)
        self.guard, self.items = session, []

    def cancel(self):
        self.guard.cancel()
        self.items = None

    def push(self, event):
        with self.guard._host._transaction():
            self.guard._active()
            item = _copy_event(event, self.guard._domain)
            require(item["seq"] == len(self.items), "arrival order")
            self.items.append(item)

    def commit(self, active, success):
        try:
            ref = self.guard
            require(active is not ref and active._host is ref._host and active._shadow is None
                    and active._source == ref._source and active._learn == ref._learn
                    and active._unit == ref._unit and active._events == [], "arrival binding")
            with ref._host._transaction():
                ref._active()
            for event in self.items:
                active.push(event)
            return active.finish(success=success)
        finally:
            self.cancel()
            active.cancel()


def step(expected, following):
    def decorate(callback):
        @wraps(callback)
        async def guarded(self, context, agent, *args, **kwargs):
            if self.phase == "closed":
                return
            try:
                require(self.phase == expected and agent is self.owner, "hook order")
                await callback(self, context, agent, *args, **kwargs)
                self.phase = following
            except Exception as err:
                self._reject(err)
        return guarded
    return decorate


class Watch(RunHooks):
    """One-use observer. Reject malformed evidence without directing the agent."""
    def __init__(self, agent, tools, cues, sink):
        super().__init__()
        self.phase = "new"
        self.owner = agent
        self.sink = sink
        self.tools = {}
        self.next = self.hits = self.attempts = self.offers = 0
        self.proposal = self.choice = None
        self.reason = None
        try:
            session = sink.guard if isinstance(sink, Arrival) else sink
            require(session._events == [], "unused session")
            allowed = prefix.ACTIONS[session._domain][1:]
            for tool in tools:
                require(isinstance(tool, FunctionTool) and type(tool.name) is str
                        and tool.name in allowed and tool.name not in self.tools
                        and any(t is tool for t in agent.tools), "tool inventory")
                self.tools[tool.name] = tool
            require(self.tools, "empty inventory")
            self.initial = _copy_event(dict(kind="user", seq=0, cues=cues), session._domain)
        except BaseException:
            self.cancel()
            raise

    def cancel(self):
        if self.sink is not None:
            self.sink.cancel()
        self.sink = self.owner = self.initial = self.choice = self.proposal = None
        self.tools.clear()
        self.phase = "closed"

    def _reject(self, err):
        if self.reason is None:
            if isinstance(err, PermissionError):
                self.reason = "permission"
            elif isinstance(err, ValueError) and err.args == ("stale model",):
                self.reason = "stale"
            else:
                self.reason = "invalid"
        self.cancel()

    def _emit(self, kind, **fields):
        out = self.sink.push(dict(seq=self.next, kind=kind, **fields))
        self.next += 1
        if out is not None:
            require(out.after_seq == self.next-1 and kind != "assistant", "alignment")
            self.proposal = out.label

    @step("new", "ready")
    async def on_agent_start(self, context, agent):
        self._emit("user", cues=self.initial["cues"])
        self.initial = None

    @step("ready", "model")
    async def on_llm_start(self, context, agent, system_prompt, input_items):
        pass

    @step("model", "output")
    async def on_llm_end(self, context, agent, response):
        require(len(response.output) == 1, "one output")
        item, = response.output
        if item.type == "function_call":
            require(type(item.name) is str and item.name in self.tools
                    and item.status in (None, "completed"), "unapproved call")
            action = item.name
        else:
            require(item.type == "message" and item.role == "assistant"
                    and item.status == "completed", "unfinished")
            action = "reply"
        self._emit("assistant", action=action, parallel=False)
        self.attempts += 1
        self.offers += int(self.proposal is not None)
        self.hits += int(self.proposal == action)
        self.proposal = None
        self.choice = action

    def _bind(self, tool):
        require(self.tools.get(self.choice) is tool and tool.name == self.choice, "tool binding")

    @step("output", "busy")
    async def on_tool_start(self, context, agent, tool):
        self._bind(tool)

    @step("busy", "ready")
    async def on_tool_end(self, context, agent, tool, result):
        self._bind(tool)
        self._emit("tool")
        self.choice = None

    @step("output", "ended")
    async def on_agent_end(self, context, agent, output):
        require(self.choice == "reply", "no reply")

    async def on_handoff(self, context, from_agent, to_agent):
        self._reject(ValueError("handoff"))

    def finish(self, *, verified, current=None):
        """Call only after Runner returned and the host checked the complete run."""
        try:
            require(self.phase == "ended" and type(verified) is bool, "terminal decision")
            if isinstance(self.sink, Arrival):
                require(callable(current), "new session")
                return self.sink.commit(current(), verified)
            require(current is None, "strict binding")
            return self.sink.finish(success=verified)
        except Exception as err:
            self._reject(err)
            return self.reason
        finally:
            self.cancel()
