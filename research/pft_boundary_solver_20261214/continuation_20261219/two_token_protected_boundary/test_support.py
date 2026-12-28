"""Explicit NumPy-only state mocks adapted from the frozen v1 local fixtures."""
from contextlib import contextmanager
import hashlib
import numpy as np


class MockIdentity:
    def __init__(self, large=False):
        self.large = large
        self.head = np.zeros((300, 128), dtype=np.float32)
        if large:
            self.head[285, 0] = 2**24
            self.head[0, 1] = 2**24
        self.buffer = np.asarray([1.0], dtype=np.float32)
        self.saved = {"parameter": {"embed_out.weight": self.head.copy()}, "buffer": {"fixed": self.buffer.copy()}}
        self.flag, self.training, self.grad = False, False, None
        self.parent_sha = self.state_sha()
        self.restorations = []

    def state_sha(self):
        return hashlib.sha256(self.head.tobytes() + self.buffer.tobytes()).hexdigest()

    def check_parent(self):
        if self.state_sha() != self.parent_sha or self.flag or self.training or self.grad is not None:
            raise ValueError("mock parent not restored")
        return True

    def restore(self, reason):
        self.head[:] = self.saved["parameter"]["embed_out.weight"]
        self.buffer[:] = self.saved["buffer"]["fixed"]
        self.flag, self.training, self.grad = False, False, None
        self.restorations.append({"reason": reason, "verified": self.check_parent()})

    def metadata(self):
        return {"mock_only": True, "restorations": self.restorations, "full_parameter_buffer_sha256": self.parent_sha}


class MockRows:
    classes = np.asarray([0, 285], dtype=np.int64)

    def __init__(self, identity):
        self.identity = identity

    def check_parent(self):
        np.testing.assert_array_equal(self.identity.head, self.identity.saved["parameter"]["embed_out.weight"])

    @contextmanager
    def install(self, proposal):
        parent = self.identity.saved["parameter"]["embed_out.weight"][self.classes].copy()
        expected = (parent.astype(np.float64) + proposal.T).astype(np.float32)
        self.identity.head[self.classes] = expected
        record = {"mock_only": True}
        try:
            yield (expected.astype(np.float64) - parent.astype(np.float64)).T.copy(), record
        finally:
            self.identity.head[self.classes] = parent
            record["restored"] = True


class MockGuard:
    def __init__(self, identity):
        self.identity, self.records = identity, []

    def check(self, classes, expected_rows, stage):
        np.testing.assert_array_equal(self.identity.head[classes].view(np.uint32), expected_rows.view(np.uint32))
        np.testing.assert_array_equal(self.identity.buffer, self.identity.saved["buffer"]["fixed"])
        record = {"stage": stage, "verified": True, "full_parameter_buffer_sha256": self.identity.state_sha()}
        self.records.append(record)
        return record


class MockObserver:
    def __init__(self, identity, failure=None, singular=False, first_wrong=False):
        self.identity, self.failure, self.first_wrong = identity, failure, first_wrong
        self.p = np.eye(128, dtype=np.float32)[2:18].copy()
        self.p[0, 0] = 1 if identity.large else 0.5
        if singular:
            self.p[-1] = self.p[-2]
        self.contexts = []
        self.counts = {"stages": [], "model_invocations_started": 0, "model_invocations_returned": 0}
        for name in ("calls", "prompts", "input_token_visits"):
            for suffix in ("started", "completed"):
                self.counts[name + "_" + suffix] = 0

    def observe(self, contexts, stage):
        record = {"stage": stage, "completed": False}
        self.counts["stages"].append(record)
        self.contexts.append((stage, contexts.copy()))
        self.counts["model_invocations_started"] += 1
        for name, amount in (("calls", 1), ("prompts", len(contexts)), ("input_token_visits", contexts.size)):
            self.counts[name + "_started"] += amount
        if stage == self.failure:
            self.identity.buffer[:] = -7
            self.identity.flag, self.identity.training, self.identity.grad = True, True, object()
            raise RuntimeError("injected protection observation failure")
        if len(contexts) == 16:
            hidden = self.p.copy()
        else:
            hidden = np.zeros((1, 128), dtype=np.float32)
            hidden[0, 0 if contexts.shape[1] == 128 else 1] = 1
        logits = hidden @ self.identity.head.T
        if stage == "candidate_greedy_1" and self.first_wrong:
            logits[:, 7] = 99
        for name, amount in (("calls", 1), ("prompts", len(contexts)), ("input_token_visits", contexts.size)):
            self.counts[name + "_completed"] += amount
        self.counts["model_invocations_returned"] += 1
        record["completed"] = True
        return {"contexts": contexts.copy(), "hidden": hidden, "logits": logits}
