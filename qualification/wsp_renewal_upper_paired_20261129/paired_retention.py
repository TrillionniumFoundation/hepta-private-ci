"""Synchronous observation of completed work; no filesystem or authority claims."""


class Prefix:
    """A trusted, read-only sink must durably checkpoint before returning.

    A callback failure has unknown acknowledgement: never retry it here. A kill
    can leave the last STARTED stage unresolved. The outer owner must qualify
    files and complete cost independently, including callback I/O and failures.
    """

    def __init__(self, prefix, sink, graph, hidden, pins, work, vg):
        if (prefix is None) != (sink is None):
            raise ValueError("prefix and sink must be supplied together")
        if prefix is not None and (type(prefix) is not dict or prefix or not callable(sink)):
            raise ValueError("empty caller-owned prefix and callable sink required")
        self.data = {} if prefix is None else prefix
        self.sink, self.work, self.vg = sink, work, vg
        self.before, self.sink_failed = dict(vg.WORK), False
        self.data.update(schema="hepta-paired-world-prefix-v1", graph=graph,
            hidden=hidden, head_sha256=dict(pins) if type(pins) is dict else pins, raw={}, reports={},
            exact_certificates={}, differences={}, result=None, error=None,
            checkpoint=None, sink_durability_authenticated=False)

    def emit(self, stage, arm=None):
        if self.sink is None:
            return
        self.work["retention_checkpoints_attempted"] = self.work.get("retention_checkpoints_attempted", 0) + 1
        self.data["checkpoint"] = dict(stage=stage, arm=arm,
            sequence=self.work["retention_checkpoints_attempted"])
        self.data["work"] = dict(self.work)
        self.data["original_work_delta"] = {k: self.vg.WORK[k] - self.before[k] for k in self.before}
        try:
            self.sink(self.data)
        except BaseException:
            self.sink_failed = True
            self.work["retention_callback_errors"] = self.work.get("retention_callback_errors", 0) + 1
            raise
        self.work["retention_checkpoints_returned"] = self.work.get("retention_checkpoints_returned", 0) + 1
        self.data["work"] = dict(self.work)

    def failed(self, error):
        self.data["error"] = dict(type=type(error).__name__, message=str(error)[:1024],
            at_checkpoint=self.data["checkpoint"], sink_acknowledgement_unknown=self.sink_failed)
        if self.sink is not None and not self.sink_failed:
            try:
                self.emit("WORLD_FAILED", (self.data["checkpoint"] or {}).get("arm"))
            except BaseException as secondary:
                # Keep the original scientific exception and the live failure prefix.
                self.data["failure_checkpoint_error"] = dict(type=type(secondary).__name__,
                    message=str(secondary)[:1024], acknowledgement_unknown=True)
        self.data["work"] = dict(self.work)
        self.data["original_work_delta"] = {k: self.vg.WORK[k] - self.before[k] for k in self.before}
