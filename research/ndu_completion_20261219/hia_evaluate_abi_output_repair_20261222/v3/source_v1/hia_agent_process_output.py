"""Retain bounded ordinary runner streams in the existing immutable Agent store.

The caps are cumulative per evaluate/invoke operation. A prefix artifact never
claims to contain the full stream. This does not bound communicate() memory or
replace the subprocess owner, deadline, argument checks, or adoption gates.
"""

from hashlib import sha256

from .hia_agent_store import AgentRejected, decode_data, wire

STDOUT_CAP = 2 * 1024 * 1024
STDERR_CAP = 65536


def exception_summary(error):
    if error is None:
        return None
    return {"type": type(error).__name__,
            "code": getattr(error, "code", None),
            "message": str(error)[:4096]}


class ProcessOutputJournal:
    """One request, sequential captures, one shared pair of byte budgets."""

    def __init__(self, store, binding):
        self.store = store
        self.binding = decode_data(wire(binding))
        self.used = {"stdout": 0, "stderr": 0}
        self.ordinal = 0
        self.complete = True

    def capture(self, stdout, stderr, observation):
        record = {"schema": "hepta.hia.agent.process-output.v1",
                  "binding": self.binding, "ordinal": self.ordinal,
                  "observation": decode_data(wire(observation)),
                  "limits": {"stdout": STDOUT_CAP, "stderr": STDERR_CAP},
                  "limits_scope": "cumulative retained bytes per operation",
                  "streams": {}, "retention_errors": []}
        self.ordinal += 1
        for name, raw, cap in (("stdout", stdout, STDOUT_CAP),
                               ("stderr", stderr, STDERR_CAP)):
            if raw is None:
                record["streams"][name] = {
                    "observed_bytes": None, "observed_sha256": None,
                    "retained_bytes": 0, "artifact": None, "complete": False,
                    "reason": "no_confirmed_complete_pipe_capture"}
                self.complete = False
                continue
            if type(raw) is not bytes:
                raise AgentRejected("E_HIA_PROCESS_OUTPUT",
                    "runner stream is neither exact bytes nor unavailable",
                    "execution", retry_action="stop")
            keep = raw[:max(0, cap - self.used[name])]
            # Reserve before store I/O. Failure never refunds the retention cap.
            self.used[name] += len(keep)
            drained = record["observation"].get("pipes_drained") is True
            full = len(keep) == len(raw) and drained
            row = {"observed_bytes": len(raw),
                   "observed_scope": "complete_stream" if drained else "captured_prefix",
                   "observed_sha256": sha256(raw).hexdigest(),
                   "retained_bytes": len(keep),
                   "retained_sha256": sha256(keep).hexdigest(),
                   "artifact": None, "complete": full,
                   "reason": (None if full else "unconfirmed_pipe_eof" if not drained
                              else "operation_stream_cap")}
            try:
                kind = "process-" + name + ("-complete" if full else "-prefix")
                ref = self.store.put(keep, kind, {
                    "binding": self.binding, "ordinal": record["ordinal"],
                    "observation": record["observation"],
                    "observed_bytes": len(raw),
                    "observed_sha256": row["observed_sha256"],
                    "complete": full})
                if type(ref) is not dict or ref.get("sha256") != row["retained_sha256"]:
                    raise ValueError("retained stream identity differs")
                row["artifact"] = ref
            except Exception as error:
                row["complete"] = False
                row["reason"] = "artifact_retention_failed"
                record["retention_errors"].append({
                    "stream": name, **exception_summary(error)})
            record["streams"][name] = row
            self.complete = self.complete and row["complete"]
        record["used_after"] = dict(self.used)
        record["operation_complete"] = self.complete
        receipt = None
        try:
            receipt = self.store.json(record, "process-output-receipt")
        except Exception as error:
            record["retention_errors"].append({
                "stream": "receipt", **exception_summary(error)})
            self.complete = False
        if record["retention_errors"]:
            observed = record["observation"]
            original = observed.get("first_error")
            first = (str(original) if original is not None else
                     "child returncode=" + str(observed.get("returncode")) +
                     ", timed_out=" + str(observed.get("timed_out")))
            raise AgentRejected("E_HIA_PROCESS_OUTPUT",
                "original observation: " + first[:4096] +
                "; stream retention failed: " +
                str(record["retention_errors"][0])[:1024],
                "execution", retry_action="stop", details_artifact=receipt)
        return {"receipt": receipt, "complete": self.complete,
                "ordinal": record["ordinal"]}


def partial_stream(latest, first, name):
    """Use the latest exception's captured prefix, never join duplicate prefixes."""
    for error in (latest, first):
        value = getattr(error, name, None)
        if type(value) is bytes:
            return value
    return None


def retain_process_output(retainer, stdout, stderr, observation, primary=None):
    """Attach evidence to an existing first error without replacing that error."""
    if retainer is None:
        return None
    observation = dict(observation)
    observation["first_error"] = exception_summary(primary)
    try:
        output = retainer(stdout, stderr, observation)
    except BaseException as secondary:
        if primary is None:
            raise
        primary.output_retention_error = exception_summary(secondary)
        retained = getattr(secondary, "details_artifact", None)
        if retained is not None:
            primary.process_output_receipt = retained
        if getattr(primary, "details_artifact", None) is None:
            primary.details_artifact = getattr(secondary, "details_artifact", None)
        primary.add_note("output retention failed: " + str(secondary)[:1024])
        return None
    if primary is not None:
        primary.process_output_receipt = output["receipt"]
        if getattr(primary, "details_artifact", None) is None:
            primary.details_artifact = output["receipt"]
    return output
