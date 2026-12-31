"""Original video state and kernels, with raw access moved behind actual admission."""
from dataclasses import asdict
import time
from .execution_guard import authorize

class DeferredVideoAdapter:
    kind = "video"

    def __init__(self, original, binding, raw_provider):
        if original.kind != "video" or original.binding != asdict(binding):
            raise ValueError("exact bound original video delegate")
        self.original, self.binding = original, asdict(binding)
        self.allowed_actions, self.identity = original.allowed_actions, original.identity
        self.raw_provider, self.joint = raw_provider, None
        self.raw_attempts, self.raw_returns, self.host_history = 0, 0, []

    @property
    def physical_calls(self): return self.original.physical_calls

    def initial_payload(self): return self.original.initial_payload()

    def validate(self, payload): return self.original.validate(payload)

    def attach(self, joint):
        if self.joint is not None or joint.members["video"].adapter is not self:
            raise ValueError("one registered video attachment")
        self.joint = joint

    def validate_raw_input(self, raw):
        if raw is not None or self.raw_provider is None:
            raise ValueError("only a deferred current-past initializer capability")

    def quote(self, action, payload):
        cost = self.original.quote(action, payload)
        authorize(self.joint, self, action, cost, require_pending=False)
        return cost

    def execute_admitted(self, action, payload, raw_input=None):
        cost = self.quote(action, payload)
        authorize(self.joint, self, action, cost, require_pending=True)
        if raw_input is not None: raise ValueError("caller-fed raw video is unavailable")
        start = time.perf_counter()
        row = dict(action=action, completed=False, raw_read=False)
        self.host_history.append(row)
        try:
            raw = None
            if action == "initialize":
                self.validate_raw_input(None)
                self.raw_attempts += 1
                if self.raw_attempts != 1: raise ValueError("single admitted video raw attempt")
                raw = self.raw_provider()
                self.original.validate_raw_input(raw)
                self.raw_returns += 1
                row["raw_read"] = True
            result = self.original.execute_admitted(action, payload, raw)
            if result["observed_cost"] != cost: raise ValueError("unchanged original video quote")
            row["completed"] = True
            return result
        except BaseException as error:
            row.update(error_type=type(error).__name__, error=str(error)[:1024],
                physical_total_unknown=True, automatic_retry=False)
            raise
        finally:
            row["wall_seconds"] = time.perf_counter()-start
