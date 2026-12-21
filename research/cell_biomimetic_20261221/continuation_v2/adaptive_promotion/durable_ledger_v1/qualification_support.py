"""Fixed functional fixtures only: no random sampling, learning or native calls."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
from bindings import CellError, PendingExecution, RequestConflict
from ledger_contract import CAMPAIGN_SCHEMA, PROTOCOL_SCHEMA, BATCH_SCHEMA
from ledger import Ledger

N = 32
CAMPAIGN = dict(schema=CAMPAIGN_SCHEMA, ledger_id="functional-ledger-v1", delta=[1, 20],
                max_attempts=8, max_n=64, max_arm_work=4, max_elapsed_ms=60000)


def ident(label):
    return hashlib.sha256(("functional-ledger-fixture:" + label).encode()).hexdigest()


def spec(kind="good", sampler="functional-sampler-v1"):
    candidate = "candidate-bad" if kind == "bad" else "candidate-good-" + kind
    baseline = "baseline-one" if kind == "bad" else "baseline-zero"
    return dict(schema=PROTOCOL_SCHEMA, candidate_digest=ident(candidate), baseline_digest=ident(baseline),
                scorer_digest=ident("scorer-v1"), distribution_digest=ident("fixed-functional-table-v1"),
                quantization_digest=ident("integer-utility-v1"), sampler_id=sampler, expected_n=N,
                metrics=[dict(id=name, min_q=0, max_q=1, bound_q=1, threshold_q=0, weight=[1, 2])
                         for name in ("utility", "retention")],
                preparation_cost=dict(work_units=None, wall_ns=None, cpu_ns=None))


def write(root, name, value):
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return value


def read(root, name):
    return json.loads((Path(root) / name).read_text())


def expected_campaign():
    from bindings import digest
    return digest([CAMPAIGN_SCHEMA, CAMPAIGN])


def open_ledger(root):
    return Ledger.open(Path(root) / "ledger", expected_campaign())


def batch(reservation, protocol, tag, count=N):
    return dict(schema=BATCH_SCHEMA, reservation=deepcopy(reservation),
                sampler_id=protocol["sampler_id"], distribution_digest=protocol["distribution_digest"],
                batch_receipt_id="batch:" + tag,
                rows=[dict(receipt_id=f"receipt:{tag}:{i}", unit_id=f"unit:{tag}:{i}",
                           reservation_digest=reservation["receipt_digest"],
                           payload=dict(ordinal=i, fixture_tag=tag)) for i in range(count)])


def refused(name, exception, call):
    try:
        call()
    except exception as error:
        return dict(name=name, refused=True, exception=type(error).__name__, message=str(error))
    raise AssertionError(name + " unexpectedly succeeded")


class Bomb:
    @property
    def identity(self):
        raise AssertionError("recovery/replay must not even inspect a new scorer")

    def score(self, *_):
        raise AssertionError("recovery/replay must never dispatch a scorer")


class FixtureScorer:
    identity = ident("scorer-v1")

    def __init__(self, root, crash=False):
        self.root, self.crash = Path(root), crash

    def score(self, arm, model_digest, payload, context):
        # Durable external entry markers count dispatch across os._exit.
        marker = dict(pid=os.getpid(), arm=arm, model_digest=model_digest, payload=payload, context=context)
        write(self.root, f"scorer_entries/j{context['j']:02d}-{context['ordinal']:02d}-{arm}.json", marker)
        if self.crash and context["ordinal"] == 2 and arm == "candidate":
            write(self.root, "INTERRUPTED_SCORER.json", dict(marker, phase="entered-before-return", exit_code=79))
            os._exit(79)
        values = {ident("candidate-good-good"): 1, ident("candidate-good-next"): 1,
                  ident("candidate-bad"): 0, ident("baseline-zero"): 0, ident("baseline-one"): 1}
        if model_digest not in values or type(payload) is not dict:
            raise ValueError("unregistered fixed functional model")
        return dict(metrics_q=[values[model_digest]] * 2, work_units=1)


def reserve(ledger, key, kind="good", sampler="functional-sampler-v1"):
    protocol = spec(kind, sampler)
    receipt = ledger.reserve(key, protocol)
    return protocol, receipt, receipt["protocol_digest"]


def submit(ledger, key, protocol, receipt, payload):
    return ledger.submit(key, receipt["protocol_digest"], payload)
