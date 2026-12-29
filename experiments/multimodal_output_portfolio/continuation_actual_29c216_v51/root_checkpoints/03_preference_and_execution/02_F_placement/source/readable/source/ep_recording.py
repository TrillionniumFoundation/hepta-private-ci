"""Original typed store with immediate fsync/readback ACKs for this new port."""
class ImmediateStore:
    def __init__(self, store):
        self.store = store

    def gate(self):
        self.store.gate()

    def capture(self, name, value, **kwargs):
        self.store.capture(name, value, **kwargs)
        self.store.flush("encoder_projection_immediate_return")
        row = self.store.capture_descriptor(name)
        if row is None or row["recorded"] is not True or row["durable"] is not True:
            raise OSError("No durable ACK before next computation")
        return dict(row)

    def event(self, name, value):
        self.store.event(name, value)
        self.store.flush("encoder_projection_immediate_event")
        if self.store.writer.pending or self.store.writer.poisoned:
            raise OSError("Event is not fully durable")

class Calls:
    MAX_CALLS = 13
    CAPS = {"processor": 16 << 20, "model_forward": 4 << 20,
            "pooling": 65536, "projection_vjp": 8 << 20}

    def __init__(self, store, check, words, torch, np):
        self.store, self.check, self.words = store, check, words
        self.torch, self.np = torch, np
        self.number = self.captures = 0
        self.failed = False
        self.rows = []

    def keep(self, label, value, completed_call=None):
        self.captures += 1
        name = "ep_%05d_" % self.captures + label
        packed = self.words.tensor_words(value, self.torch, self.np)
        receipt = self.store.capture(name, packed, completed_call=completed_call)
        return {"capture": name, "receipt": receipt}

    def call(self, role, request, invoke):
        if self.failed or role not in self.CAPS or self.number >= self.MAX_CALLS:
            raise RuntimeError("Declared finite new projection boundary call budget")
        self.check()
        self.store.gate()
        self.number += 1
        row = {"id": self.number, "role": role, "attempted": False,
               "returned": False, "durable": False}
        self.rows.append(row)
        try:
            row["request"] = self.keep("request_" + role, request)
            self.check()
            self.store.gate()
            row["attempted"] = True
            value = invoke()
        except BaseException as exc:
            self.failed = True
            try:
                row["exception"] = self.keep("exception_" + role,
                    {"id": row["id"], "type": type(exc).__name__, "message": str(exc)})
            except BaseException as secondary:
                row["exception_retention_error"] = repr(secondary)
                if hasattr(exc, "add_note"):
                    exc.add_note("Exception retention also failed: " + repr(secondary))
            raise
        row["returned"] = True
        try:
            # Full tensor words precede semantic/finite/size assertions.
            words = self.words.tensor_words(value, self.torch, self.np)
            self.captures += 1
            name = "ep_%05d_return_" % self.captures + role
            receipt = self.store.capture(name, {"id": row["id"], "role": role, "value": words},
                completed_call={"id": row["id"], "role": role, "returned": True})
            row["return"] = {"capture": name, "receipt": receipt}
            row["durable"] = True
            row["returned_tensor_bytes"] = self.words.tensor_byte_count(words)
            if row["returned_tensor_bytes"] > self.CAPS[role]:
                raise ValueError("Completed return retained; tensor cap exceeded")
        except BaseException:
            self.failed = True
            raise
        return value

    def report(self):
        return {"schema": "ndu.encoder-projection-port.actual-calls.v1",
                "requested": self.number, "failed": self.failed, "calls": tuple(self.rows),
                "abrupt_loss_beyond_saved_frontier": "UNKNOWN",
                "original_CPU28_counts_reused": False}
