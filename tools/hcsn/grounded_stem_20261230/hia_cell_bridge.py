"""Frozen single-decision replay into an authority-free local Q24 Cell boundary."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
MODEL = HERE if (HERE/"policy.py").is_file() else HERE/"tools/hcsn/grounded_stem_20261230"
sys.path.insert(0, str(MODEL))
import propose_probe as probe

Q = 1 << 24
DOMAINS = ("hepta.neuron.shared-encoder.input.q24.v1",
           "hepta.neuron.shared-encoder.feature.q24.v1",
           "hepta.neuron.input-features.q24.v1",
           "hepta.inference.stem-feature-vector.v1")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha256(wire(value)).hexdigest()


def vector(values, limit):
    need(0 < len(values) <= limit and all(type(x) is int and abs(x) <= 8*Q for x in values),
         "Q24 width or range")


def four(row):
    """The input scale is 1/64. Undo that scale on binary channels in the projection."""
    import stem
    need(len(row) == 18 and all(type(x) is int and 0 <= x <= (63 if i == 15 else 1)
                               for i,x in enumerate(row)), "unknown feature profile")
    source = [v*(Q//64) for v in row]
    feature = [x if i == 15 else 64*x for i,x in enumerate(source)]
    vector(source, 4096)
    vector(feature, 512)
    results = []
    for i, domain in enumerate(DOMAINS):
        values = source if i == 0 else feature
        width = 4 if i == 3 else 8
        raw = len(values).to_bytes(width, "big") + b"".join(x.to_bytes(8, "big", signed=True) for x in values)
        key = sha256(domain.encode() + raw).hexdigest()
        other = (stem.q24_digest(domain, values) if i < 3 else
                 sha256(domain.encode()+struct.pack(">I", len(values))
                        +np.asarray(values, dtype=">i8").tobytes()).hexdigest())
        need(key == other, "digest parity")
        results.append(key)
    need(len(set(results)) == 4, "domain overlap")
    return {"input_q24": source, "feature_q24": feature, "domains": results}


def channels(drive, prediction):
    vector(drive, 256)
    vector(prediction, 256)
    need(len(drive) == len(prediction), "unequal channels")
    return dict(drive_q24=drive, prediction_q24=prediction)


def observe(obs, kernel):
    """Trace the real VM return in this thread, without changing any policy function."""
    from policy import Policy, MOTHER, CELLS, SPEC, hia_action
    calls = []
    def capture(frame, event, value):
        if event == "return" and frame.f_code is hia_action.choose_receipt.__code__:
            args = frame.f_locals
            calls.append((args["rows"], args["weights"], args["minimum"], args["margin"], value))
    pol = Policy("full", kernel)
    prior = sys.getprofile()
    try:
        sys.setprofile(capture)
        action = pol.propose(obs)
    finally:
        sys.setprofile(prior)
    need(len(calls) == pol.vmcalls <= 1, "unexpected VM dispatch")
    if not calls:
        need(action is None, "unwitnessed action")
        return action, {"kind":"pre_vm_abstain"}
    rows, w, threshold, margin, vm = calls[0]
    roles = [role for role, cell in CELLS.items() if cell.w == w]
    need(len(roles) == 1, "unbound child")
    role = roles[0]
    need(MOTHER.split(role, SPEC["children"][role]) == CELLS[role], "split mismatch")
    need(vm["status"] == "returned" and vm["claims"]["finite_core_execution"], "no VM result")
    index, *scores = vm["values"]
    need(scores == [sum(x*y for x,y in zip(r,w,strict=True)) for r in rows], "score mismatch")
    need((action is None and index == -1) or (action is not None and 0 <= index < len(rows)
         and action.role == role and action.score == scores[index]
         and list(action.point) == obs["nodes"][index]["xy"]), "proposal mismatch")
    base = hia_action.choose_receipt(rows, MOTHER.w, threshold, margin)
    need(base["status"] == "returned" and base["program_sha256"] == vm["program_sha256"],
         "parent mismatch")
    readout = channels([v*(Q//2048) for v in scores],
                       [v*(Q//2048) for v in base["values"][1:]])
    return action, dict(kind="hia", role=role, role_parent=digest(MOTHER.w),
        feature_rows=[four(row) for row in rows], index=index, scores=scores, **readout,
        vm_program=vm["program_sha256"], vm_receipt=digest(vm), mother_receipt=digest(base),
        invocation=digest([rows, w, threshold, margin]),
        mother_invocation=digest([rows, MOTHER.w, threshold, margin]))


class LocalOwner:
    """One in-process writer. Pending dispatch blocks retry until explicit resolution."""
    def __init__(self, cell="action", generation=1, ancestor=None):
        self.binding = ["local-scope", "probe-owner", cell, generation, 1, 1000]
        self.ancestor, self.revoked = ancestor, False
        self.pending, self.log = None, {}

    def check(self, grant, now):
        need(not self.revoked and grant == self.binding and 0 <= now < self.binding[-1],
             "invalid or revoked lease")

    def begin(self, grant, now, op, obs):
        self.check(grant, now)
        request = digest([grant, op, obs, probe.FROZEN])
        if op in self.log:
            need(self.log[op]["request"] == request, "operation conflict")
            return self.log[op]
        need(self.pending is None, "pending dispatch")
        self.pending = [op, request, self.pin(), False]
        return None

    def pin(self):
        return digest([self.binding, self.ancestor, self.revoked, self.log])

    def infer(self, grant, now, op, obs, kernel):
        self.check(grant, now)
        request = digest([grant, op, obs, probe.FROZEN])
        need(self.pending == [op, request, self.pin(), False], "not admitted")
        self.pending[3] = True
        action, packet = observe(obs, kernel)
        packet["payload"] = None if action is None else [list(action.point), action.text]
        return action, dict(request=request, result=packet)

    def commit(self, grant, now, op, response):
        self.check(grant, now)
        need(self.pending and self.pending[0] == op and self.pending[2] == self.pin(), "stale commit")
        need(response["request"] == self.pending[1], "stale response")
        need(self.pending[3], "no dispatch")
        entry = dict(request=self.pending[1], revision=len(self.log)+1,
                     predecessor=self.pending[2], output=digest(response["result"]), authority=False)
        self.log[op] = entry
        self.pending = None
        return entry

    def split(self, name):
        need(not self.revoked and self.pending is None and name != self.binding[2], "split denied")
        return LocalOwner(name, self.binding[3]+1, self.pin())

    def save(self):
        return wire(vars(self))

    @classmethod
    def restore(cls, blob, pin):
        need(sha256(blob).hexdigest() == pin, "snapshot mismatch")
        obj = cls()
        vars(obj).update(json.loads(blob))
        return obj


def controls(owner, obs, original, kernel):
    blocked = []
    def reject(key, fn):
        try:
            fn()
        except ValueError:
            blocked.append(key)
        else:
            raise AssertionError(key)
    blob = owner.save()
    pin = sha256(blob).hexdigest()
    restored = LocalOwner.restore(blob, pin)
    grant = restored.binding.copy()
    need(restored.pin() == owner.pin(), "reopen mismatch")
    need(restored.begin(grant, 101, "P01", obs) == owner.log["P01"], "replay")
    reject("conflicting_replay", lambda: restored.begin(grant, 102, "P01", {}))
    reject("damaged_snapshot", lambda: LocalOwner.restore(blob + b" ", pin))
    for i, name in enumerate(("scope","principal","cell","generation","epoch","lease")):
        bad = grant.copy()
        bad[i] = None
        reject(name, lambda: restored.begin(bad, 102, "P01", obs))
    reject("expired", lambda: restored.begin(grant, 1000, "P01", obs))
    child = restored.split("replica")
    need(child.ancestor == owner.pin() and not child.log, "split lineage")
    child_grant = child.binding.copy()
    reject("old_grant", lambda: child.begin(grant, 103, "P01", obs))
    child.begin(child_grant, 103, "P01", obs)
    _, result = child.infer(child_grant, 103, "P01", obs, kernel)
    reject("parent_response", lambda: child.commit(child_grant, 103, "P01", original))
    pending = child.save()
    recovered = LocalOwner.restore(pending, sha256(pending).hexdigest())
    reject("duplicate_pending", lambda: recovered.begin(child_grant, 104, "P01", obs))
    reject("repeat_dispatch", lambda: recovered.infer(child_grant, 104, "P01", obs, kernel))
    recovered.commit(child_grant, 105, "P01", result)
    need(recovered.log["P01"]["output"] == owner.log["P01"]["output"]
         and restored.save() == owner.save(), "sibling drift")
    recovered.begin(child_grant, 106, "late", obs)
    _, late = recovered.infer(child_grant, 106, "late", obs, kernel)
    recovered.revoked = True
    reject("revoked_commit", lambda: recovered.commit(child_grant, 107, "late", late))
    frozen = recovered.save()
    revoked = LocalOwner.restore(frozen, sha256(frozen).hexdigest())
    reject("revoked_replay", lambda: revoked.begin(child_grant, 108, "P01", obs))
    reject("revoked_split", lambda: revoked.split("next"))
    reject("unequal_width", lambda: channels([1],[1,2]))
    reject("over_width", lambda: channels([1]*257,[1]*257))
    reject("out_of_range", lambda: channels([8*Q+1],[0]))
    reject("bad_feature", lambda: four([1]*15+[64,0,0]))
    return dict(rejected=blocked, child_predecessor=child.ancestor,
                child_receipt=recovered.log["P01"], parent_unchanged=True)


def run():
    for name, expected in probe.FROZEN.items():
        need(sha256((MODEL/name).read_bytes()).hexdigest()==expected, "frozen model changed")
    raw = (MODEL/"propose_receipts.json").read_bytes()
    need(sha256(raw).hexdigest()=="17e4872c489730a03ca61a3ae5a793c5e36e2d88644e2e87c0d47d2b7e8d335e",
         "reference receipt changed")
    from policy import ThetaMemory, SPEC
    need(SPEC["inputs"].index("ordinal") == 15, "feature order")
    kernel = ThetaMemory(backend="hia")
    owner = LocalOwner()
    grant = owner.binding.copy()
    counts, roles, outcomes = Counter(), Counter(), Counter()
    for t, (case, ref) in enumerate(zip(probe.cases(), json.loads(raw)["entries"], strict=True), 1):
        obs, op = probe.observation(case), case["id"]
        need(owner.begin(grant, t, op, obs) is None, "duplicate case")
        action, response = owner.infer(grant, t, op, obs, kernel)
        packet = response["result"]
        verdict = probe.result(case, action)
        need(op == ref["id"] and all(ref[k] == v for k,v in verdict.items()), "frozen replay changed")
        outcomes[verdict["outcome"]] += 1
        entry = owner.commit(grant, t, op, response)
        need(owner.begin(grant, t, op, obs) == entry, "non-idempotent lookup")
        counts[packet["kind"]] += 1
        if packet["kind"] == "hia":
            roles[packet["role"]] += 1
            counts["rows"] += len(packet["scores"])
            counts["vm_abstain"] += int(packet["index"] < 0)
        if op == "P01":
            sample, initial = response, obs
    return dict(schema="research.hcsn.local-cell-bridge.v1", rust_execution=False, device_actions=0,
                probe_sha256=probe.CASES, frozen_receipt_sha256=sha256(raw).hexdigest(), domains=DOMAINS,
                counts=counts, roles=roles, outcomes=outcomes, committed=len(owner.log), parent_pin=owner.pin(),
                example=sample["result"], first_receipt=owner.log["P01"],
                controls=controls(owner, initial, sample, kernel))


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
