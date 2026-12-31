"""Read-only record audit; stdlib only, no owner/Stem imports or new samples."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sqlite3
import struct
import traceback

COMMIT = "221562eb2de129fc513cae91e96b9c840f1ee4aa"
SCHEMA = "hepta.hcsn.clock-organ-checkpoint.v1"
SESSION = "fixed-mechanical-sequence"
METHODS = ("hcsn_fast", "hcsn_slow", "uniform", "hcsn_mix", "hcsn_equal",
           "ewma_fast", "ewma_slow", "ewma_mix", "ewma_equal", "unknown_bayes", "last", "majority")
TOL = 2e-12  # Absolute diagnostic tolerance for independent scalar math only.


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate JSON key: "+key)
            out[key] = value
        return out
    def constant(value):
        raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def lse(values):
    top = max(values)
    return top+math.log(math.fsum(math.exp(value-top) for value in values))


def normalized(log_weights):
    values = [math.exp(value) for value in log_weights]
    total = math.fsum(values)
    return [value/total for value in values]


def probability(value):
    z = 4*value
    s = 1/(1+math.exp(-z)) if z >= 0 else math.exp(z)/(1+math.exp(z))
    return .01+.98*s


class Review:
    def __init__(self, root):
        self.root, self.checks, self.max_errors = root, 0, {}
        self.checkpoints, self.pending, self.exact_comparisons = 0, 0, 0
        self.read_files, self.db_summaries, self.phase_counts = set(), {}, {}

    def need(self, condition, label):
        self.checks += 1
        if not condition:
            raise AssertionError(label)

    def exact(self, left, right, label):
        self.exact_comparisons += 1
        self.need(canonical(left) == canonical(right), label)

    def near(self, left, right, label):
        if isinstance(left, (list, tuple)):
            self.need(isinstance(right, (list, tuple)) and len(left) == len(right), label+" shape")
            for a, b in zip(left, right):
                self.near(a, b, label)
            return
        error = abs(left-right)
        self.max_errors[label] = max(self.max_errors.get(label, 0.), error)
        self.need(math.isfinite(error) and error <= TOL, label)

    def load(self, name):
        self.read_files.add(name)
        return parse((self.root/name).read_bytes())

    def lines(self, name):
        self.read_files.add(name)
        return [parse(line) for line in (self.root/name).read_bytes().splitlines() if line]

    def array(self, value, shape, label, low=None, high=None):
        if shape:
            self.need(type(value) is list and len(value) == shape[0], label+" shape")
            for item in value:
                self.array(item, shape[1:], label, low, high)
        else:
            self.need(type(value) in (int, float) and math.isfinite(value), label+" finite")
            self.need(low is None or value >= low, label+" lower")
            self.need(high is None or value <= high, label+" upper")

    def state(self, checkpoint, revision=None):
        self.checkpoints += 1
        self.exact(sorted(checkpoint), sorted(("schema", "identity", "cumulative_losses", "organ")), "checkpoint keys")
        self.need(checkpoint["schema"] == SCHEMA, "checkpoint schema")
        self.exact(checkpoint["identity"], self.identity, "checkpoint identity")
        d, losses = checkpoint["organ"], checkpoint["cumulative_losses"]
        self.exact(sorted(d), sorted(("states", "margins", "ewma", "decays", "hcsn_gate", "ewma_gate",
            "bayes", "last", "total", "observations", "forward_calls", "pending", "closed")), "organ keys")
        n, closed = d["observations"], d["closed"]
        self.need(type(n) is int and 0 <= n <= 2**52-2 and type(closed) is bool, "counter types")
        self.need(not(closed and d["pending"] is not None), "phase exclusivity")
        phase = "CLOSED" if closed else "PENDING" if d["pending"] is not None else "READY"
        self.phase_counts[phase] = self.phase_counts.get(phase, 0)+1
        if revision is not None:
            self.need(revision == 2*n+int(closed)+int(d["pending"] is not None), "event frontier")
        frontier = n+int(closed)
        self.need(type(d["forward_calls"]) is int and d["forward_calls"] == 2*frontier, "committed forward frontier")
        self.exact(sorted(d["states"]), ["fast", "slow"], "two cores")
        c32 = struct.unpack("<f", struct.pack("<f", 1/3))[0]
        for index, name in enumerate(("fast", "slow")):
            s = d["states"][name]
            self.exact(sorted(s), sorted(("core_id", "cursor", "physical_time", "boundary", "ready", "memory", "receipt", "receipt_cursor")), "core state keys")
            self.need(s["core_id"] == self.identity["models"][name]["core_id"], "core identity")
            self.need(type(s["cursor"]) is int and s["cursor"] == frontier and s["physical_time"] == float(frontier), "core frontier")
            self.need(s["receipt"] == 0 and s["receipt_cursor"] == -1, "disabled receipt")
            for field, shape in (("boundary", (1, 4)), ("ready", (1, 4)), ("memory", (4, 1))):
                self.array(s[field], shape, field, -1e-12, 1+1e-12)
            # Fixed-profile readout only: no coefficients, ODE flow, or core call.
            a, b = [c32*(6*(s["boundary"][0][j]-.375)/2) for j in (0, 1)]
            self.near(d["margins"][index], (a-b)-(-a+b), "stored margin scalar check")
        self.array(d["margins"], (2,), "margins")
        self.array(d["ewma"], (2,), "ewma", -1-1e-12, 1+1e-12)
        self.exact(d["decays"], self.decays, "fixed decays")
        self.need(d["last"] in ((0.,) if n == 0 else (-1., 1.)), "last symbol")
        self.need(abs(d["total"]) <= n and d["total"] == int(d["total"]) and (n-int(d["total"])) % 2 == 0, "symbol total")
        self.exact(sorted(losses), sorted(METHODS), "method losses")
        self.array(list(losses.values()), (12,), "top losses", 0)
        for prefix in ("hcsn", "ewma"):
            gate = d[prefix+"_gate"]
            self.exact(sorted(gate), ["expert_loss", "log_weights", "mixture_loss"], "gate keys")
            self.array(gate["log_weights"], (3,), "gate log weights")
            self.array(gate["expert_loss"], (3,), "gate expert loss", 0)
            self.near(lse(gate["log_weights"]), 0., "gate normalization")
            for j, method in enumerate((prefix+"_fast", prefix+"_slow", "uniform")):
                self.exact(gate["expert_loss"][j], losses[method], "duplicated expert loss")
            self.exact(gate["mixture_loss"], losses[prefix+"_mix"], "duplicated gate mixture loss")
            negative = [-x for x in gate["expert_loss"]]
            self.near(gate["log_weights"], [x-lse(negative) for x in negative], "gate cumulative posterior")
            self.near(gate["mixture_loss"], math.log(3)-lse(negative), "gate cumulative mixture identity")
        bank = d["bayes"]
        self.exact(sorted(bank), sorted(("p", "h", "log_odds", "log_weights", "component_loss", "mixture_loss", "observations")), "HMM keys")
        self.exact(bank["p"], [p for p in (.6, .75, .9) for _ in range(4)], "HMM p grid")
        self.exact(bank["h"], [h for _ in range(3) for h in (0., .02, .1, .3)], "HMM hazard grid")
        self.need(type(bank["observations"]) is int and bank["observations"] == n, "HMM frontier")
        for field in ("log_odds", "log_weights", "component_loss"):
            self.array(bank[field], (12,), "HMM "+field, 0 if field == "component_loss" else None)
        self.near(lse(bank["log_weights"]), 0., "HMM normalization")
        self.near(bank["mixture_loss"], losses["unknown_bayes"], "HMM duplicate loss scalar")
        negative = [-x for x in bank["component_loss"]]
        self.near(bank["log_weights"], [x-lse(negative) for x in negative], "HMM cumulative posterior")
        self.near(bank["mixture_loss"], math.log(12)-lse(negative), "HMM cumulative mixture identity")
        if d["pending"] is not None:
            self.pending_state(d)

    def pending_state(self, d):
        self.pending += 1
        saved = d["pending"]
        self.exact(sorted(saved), ["bayes", "ewma", "hcsn", "probabilities"], "pending keys")
        expected = {}
        for prefix, values in (("hcsn", d["margins"]), ("ewma", d["ewma"])):
            p = [probability(x) for x in values]+[.5]
            w = normalized(d[prefix+"_gate"]["log_weights"])
            mix = math.fsum(a*b for a, b in zip(p, w))
            self.exact(sorted(saved[prefix]), ["experts", "mixture", "weights"], "pending gate keys")
            self.near(saved[prefix]["experts"], p, "pending expert probabilities")
            self.near(saved[prefix]["weights"], w, "pending gate weights")
            self.near(saved[prefix]["mixture"], mix, "pending gate mixture")
            expected.update({prefix+"_fast": p[0], prefix+"_slow": p[1],
                             prefix+"_mix": mix, prefix+"_equal": math.fsum(p)/3})
        bank, old = d["bayes"], saved["bayes"]
        self.exact(sorted(old), sorted(("prior_log_odds", "log_plus", "log_minus", "mixture", "mixture_log_plus", "mixture_log_minus")), "pending HMM keys")
        prior, plus, minus = [], [], []
        for p, h, odds in zip(bank["p"], bank["h"], bank["log_odds"]):
            v = odds
            if d["observations"] and h:
                v = lse([math.log1p(-h)+v, math.log(h)])-lse([math.log(h)+v, math.log1p(-h)])
            prior.append(v)
            lp, lm = -lse([0., -v]), -lse([0., v])
            plus.append(lse([math.log(p)+lp, math.log1p(-p)+lm]))
            minus.append(lse([math.log1p(-p)+lp, math.log(p)+lm]))
        mix_plus = lse([a+b for a, b in zip(bank["log_weights"], plus)])
        mix_minus = lse([a+b for a, b in zip(bank["log_weights"], minus)])
        for field, value in (("prior_log_odds", prior), ("log_plus", plus), ("log_minus", minus),
            ("mixture_log_plus", mix_plus), ("mixture_log_minus", mix_minus), ("mixture", math.exp(mix_plus))):
            self.near(old[field], value, "pending HMM "+field)
        expected.update(uniform=.5, unknown_bayes=math.exp(mix_plus), last=probability(d["last"]),
            majority=probability(d["total"]/d["observations"] if d["observations"] else 0.))
        self.exact(sorted(saved["probabilities"]), sorted(METHODS), "pending all probabilities")
        for method in METHODS:
            self.need(0 < saved["probabilities"][method] < 1, "pending probability interior")
            self.near(saved["probabilities"][method], expected[method], "pending public probability")

    def direct_transitions(self, direct):
        payloads, checkpoints = direct["payloads"], direct["checkpoints"]
        self.need(len(payloads) == len(checkpoints) == 25, "25 direct events")
        for seq, (payload, cp) in enumerate(zip(payloads, checkpoints)):
            self.state(cp, seq+1)
            d = cp["organ"]
            if seq < 24 and seq % 2 == 0:
                self.need(d["pending"] is not None and not d["closed"] and payload["index"] == seq//2, "direct PENDING")
                self.exact(payload["probabilities"], d["pending"]["probabilities"], "forecast exposes locked probabilities")
                for prefix, field in (("hcsn", "margins"), ("ewma", "ewma")):
                    self.exact(payload[prefix+"_weights_before"], d["pending"][prefix]["weights"], "forecast locks gate weights")
                    self.exact(payload["hcsn_margins_before" if prefix == "hcsn" else "ewma_scalars_before"], d[field], "forecast old scores")
                for name in ("fast", "slow"):
                    self.need(payload["core_cursors_before"][name] == seq//2 and payload["core_ids_before"][name] == d["states"][name]["core_id"], "forecast old core frontier")
                if seq:
                    before, after = dict(checkpoints[seq-1]["organ"]), dict(d)
                    before.pop("pending"); after.pop("pending")
                    self.exact(before, after, "forecast changes only pending")
                    self.exact(cp["cumulative_losses"], checkpoints[seq-1]["cumulative_losses"], "forecast no loss update")
            elif seq < 24:
                self.observe_transition(checkpoints[seq-1], cp, payload)
        self.query_transition(checkpoints[-2], checkpoints[-1], payloads[-1])

    def observe_transition(self, prev, cp, payload):
        y, d, old = payload["observation"], cp["organ"], prev["organ"]
        pending = old["pending"]
        self.need(y in (-1, 1) and d["pending"] is None and not d["closed"], "direct READY")
        self.need(d["observations"] == old["observations"]+1 and d["last"] == y and d["total"] == old["total"]+y, "observe accumulator")
        for method in METHODS:
            p = pending["probabilities"][method]
            loss = -math.log(p) if y == 1 else -math.log1p(-p)
            self.near(payload["losses"][method], loss, "observe uses stored forecast")
            self.exact(cp["cumulative_losses"][method], prev["cumulative_losses"][method]+payload["losses"][method], "top loss accumulation")
        for prefix in ("hcsn", "ewma"):
            gate, prior = d[prefix+"_gate"], old[prefix+"_gate"]
            ll = [math.log(p) if y == 1 else math.log1p(-p) for p in pending[prefix]["experts"]]
            proposed = [a+b for a, b in zip(prior["log_weights"], ll)]
            self.near(gate["log_weights"], [v-lse(proposed) for v in proposed], "gate observation update")
            self.near(gate["expert_loss"], [a-b for a, b in zip(prior["expert_loss"], ll)], "gate expert accumulation")
            self.near(payload[prefix+"_weights_after"], normalized(gate["log_weights"]), "observe displayed posterior")
        bank, prior, locked = d["bayes"], old["bayes"], pending["bayes"]
        ll = locked["log_plus" if y == 1 else "log_minus"]
        logs = [a+b for a, b in zip(prior["log_weights"], ll)]
        self.near(bank["log_weights"], [v-lse(logs) for v in logs], "HMM observation weights")
        self.near(bank["log_odds"], [v+y*math.log(p/(1-p)) for v, p in zip(locked["prior_log_odds"], bank["p"])], "HMM observation posterior")
        self.exact(bank["component_loss"], [a-b for a, b in zip(prior["component_loss"], ll)], "HMM stored likelihood accumulation")
        self.exact(bank["mixture_loss"], prior["mixture_loss"]-locked["mixture_log_plus" if y == 1 else "mixture_log_minus"], "HMM stored mixture accumulation")
        self.near(d["ewma"], [a*b+(1-a)*y for a, b in zip(d["decays"], old["ewma"])], "EWMA observation recurrence")
        self.exact(payload["core_cursors_after"], {name: d["observations"] for name in ("fast", "slow")}, "observe core cursor receipt")

    def query_transition(self, previous, checkpoint, payload):
        final, old = checkpoint["organ"], previous["organ"]
        self.need(final["closed"] and final["pending"] is None and final["observations"] == 12, "direct CLOSED")
        for field in ("hcsn_gate", "ewma_gate", "bayes", "last", "total", "observations", "decays"):
            self.exact(final[field], old[field], "query freezes learning "+field)
        self.exact(checkpoint["cumulative_losses"], previous["cumulative_losses"], "query freezes top losses")
        self.exact(payload["complete_core_states"], final["states"], "query exposes full core states")
        self.need(payload["gate_weights_unchanged_by_query"] and payload["actual_forward_calls"] == 26, "query committed count")
        self.near(final["ewma"], [a*b for a, b in zip(final["decays"], old["ewma"])], "query EWMA decay")
        mapped = {"hcsn_log_weights": final["hcsn_gate"]["log_weights"], "ewma_log_weights": final["ewma_gate"]["log_weights"],
            "bayes_log_weights": final["bayes"]["log_weights"], "bayes_log_odds": final["bayes"]["log_odds"],
            "bayes_hypothesis_p": final["bayes"]["p"], "bayes_hypothesis_h": final["bayes"]["h"],
            "bayes_observations": 12, "hcsn_margins": final["margins"], "ewma_scalars": final["ewma"],
            "last": final["last"], "observation_sum": final["total"], "observations": 12, "closed": True, "pending": False}
        self.exact(payload["online_state"], mapped, "query complete online-state projection")
        scores = {"uniform": 0., "last": final["last"], "majority": final["total"]}
        for prefix, values in (("hcsn", final["margins"]), ("ewma", final["ewma"])):
            w = normalized(final[prefix+"_gate"]["log_weights"])
            self.near(payload[prefix+"_weights"], w, "query gate display")
            self.exact(payload[prefix+"_expert_losses"], final[prefix+"_gate"]["expert_loss"], "query expert loss display")
            self.exact(payload[prefix+"_internal_mixture_loss"], final[prefix+"_gate"]["mixture_loss"], "query internal loss display")
            scores.update({prefix+"_fast": values[0], prefix+"_slow": values[1],
                prefix+"_mix": math.fsum(a*b for a, b in zip(w, values)), prefix+"_equal": math.fsum(values)/3})
        bank = final["bayes"]
        weights = normalized(bank["log_weights"])
        self.near(payload["bayes_weights"], weights, "query HMM display")
        self.exact(payload["bayes_log_odds"], bank["log_odds"], "query HMM odds")
        self.exact(payload["bayes_component_losses"], bank["component_loss"], "query HMM losses")
        self.exact(payload["bayes_internal_mixture_loss"], bank["mixture_loss"], "query HMM mixture loss")
        scores["unknown_bayes"] = math.fsum(w*math.tanh(v/2) for w, v in zip(weights, bank["log_odds"]))
        for method in METHODS:
            self.near(payload["scores"][method], scores[method], "query score scalar")

    def records(self):
        q, direct, processes = (self.load(name) for name in ("QUALIFICATION.json", "DIRECT_REFERENCE.json", "PROCESS_RUNS.json"))
        self.need(q["passed"] is True and q["error"] is None and q["owner_protocol_commit"] == COMMIT, "completed published run")
        self.identity = direct["identity"]
        self.exact(self.identity, q["owner_identity"], "run/reference identity")
        self.need(self.identity["owner_protocol_commit"] == COMMIT, "fixed protocol")
        self.exact(q["source_sha256_before"], q["source_sha256_after"], "run sources unchanged")
        self.exact(q["processes"], processes, "two process manifests")
        self.decays = direct["checkpoints"][0]["organ"]["decays"]
        self.direct_transitions(direct)
        self.exact(q["final_reference_checkpoint"], direct["checkpoints"][-1], "qualification final reference")
        self.exact(self.load("PARTIAL_CHECKS.json"), q["checks"], "recorded checks manifest")
        records, results = {}, {}
        for report in processes:
            label = report["label"]
            records[label] = self.lines(report["stdout_file"])
            items = [x for x in records[label] if x.get("event") == "worker_result"]
            self.need(len(items) <= 1, "single worker result")
            result = items[0] if items else None
            self.exact(result, report["result"], "raw worker result matches manifest")
            if result is not None:
                results[label] = result
                snap = result["snapshot"]
                self.state(snap["checkpoint"], snap["revision"])
                self.need(digest(canonical(snap["checkpoint"])) == snap["state_sha256"], "worker snapshot checksum")
        reference = results["continuous"]["receipts"]
        self.need(len(reference) == 25, "25 continuous receipts")
        for seq, receipt in enumerate(reference):
            cp = direct["checkpoints"][seq]
            self.need(receipt["sequence"] == seq and receipt["revision"] == seq+1 and receipt["session"] == SESSION, "reference receipt frontier")
            self.exact(receipt["result"], direct["payloads"][seq], "continuous full payload equals direct")
            self.exact(receipt["cumulative_losses"], cp["cumulative_losses"], "receipt complete cumulative losses")
            self.need(receipt["state_sha256"] == digest(canonical(cp)), "receipt full checkpoint digest")
            self.need(receipt["owner_identity_sha256"] == digest(canonical(self.identity)), "receipt owner identity")
        main = ("continuous", "segment_a", "segment_b", "segment_c", "crash_prefix", "observe_retry",
                "next_forecast", "lost_receipt_retry", "crash_recovered_tail", "closed_query_retry")
        for label in main:
            result = results[label]
            for receipt in result["receipts"]:
                self.exact(receipt, reference[receipt["sequence"]], "complete saved receipt "+label)
            snap = result["snapshot"]
            self.exact(snap["checkpoint"], direct["checkpoints"][snap["revision"]-1], "full restored checkpoint "+label)
        segmented = [r for label in ("segment_a", "segment_b", "segment_c") for r in results[label]["receipts"]]
        self.exact(segmented, reference, "three segment full receipt sequence")
        locked = [x["receipt"] for x in records["forecast_committed_kill"] if x.get("event") == "forecast_committed_before_crash"]
        self.need(len(locked) == 1, "one committed forecast before SIGKILL")
        chain = list(results["crash_prefix"]["receipts"])+locked
        for label in ("observe_retry", "next_forecast", "lost_receipt_retry", "crash_recovered_tail"):
            chain += results[label]["receipts"]
        self.exact(chain, reference, "crash chain complete 25 receipt sequence")
        before_events = [x for x in records["observe_before_commit_kill"] if x.get("event") == "fault_before_commit"]
        after_events = [x for x in records["observe_after_commit_kill"] if x.get("event") == "observe_committed_before_receipt_loss"]
        self.need(len(before_events) == len(after_events) == 1 and before_events[0]["sequence"] == 7 and after_events[0]["sequence"] == 9, "declared crash windows")
        self.need(after_events[0]["state_sha256"] == reference[9]["state_sha256"], "lost receipt committed state digest")
        for name in ("continuous.sqlite", "segmented.sqlite", "crash.sqlite", "alias.sqlite", "races.sqlite", "corrupt.sqlite"):
            self.database(name, direct, reference)
        return dict(protocol_commit=COMMIT, qualification_sha256=digest((self.root/"QUALIFICATION.json").read_bytes()),
            owner_identity=self.identity, direct_events=25, direct_observations=12,
            direct_phase_counts={"PENDING": 12, "READY": 12, "CLOSED": 1},
            complete_main_worker_snapshots=len(main), complete_segment_receipts=25, complete_crash_chain_receipts=25,
            harness_checks_reported=len(q["checks"]), harness_calls_reported=q["actual_total_forward_calls"],
            transient_snapshot_checks={key:q["checks"][key] for key in ("pending_restored_without_prefix_forward", "sigkill_rolled_back_event_and_full_state")},
            databases=self.db_summaries, runtime_reported=q["runtime"])

    def database(self, name, direct, reference):
        path = self.root/name
        wal = Path(str(path)+"-wal")
        self.need(not wal.exists() or wal.stat().st_size == 0, "no uncheckpointed WAL "+name)
        self.read_files.add(name)
        connection = sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)
        try:
            metadata = connection.execute("SELECT identity, identity_sha FROM metadata WHERE id=1").fetchone()
            session = connection.execute("SELECT revision,state,state_sha FROM sessions WHERE id=?", (SESSION,)).fetchone()
            events = connection.execute("SELECT seq,kind,receipt,receipt_sha,state_sha FROM events WHERE session=? ORDER BY seq", (SESSION,)).fetchall()
        finally:
            connection.close()
        self.exact(parse(metadata[0]), self.identity, "database metadata")
        self.need(digest(metadata[0]) == metadata[1], "database metadata digest")
        revision, text, saved_sha = session
        cp = parse(text)
        self.state(cp, revision)
        expected_corruption = name == "corrupt.sqlite"
        self.need((digest(text) != saved_sha) if expected_corruption else (digest(text) == saved_sha), "intentional or valid database checksum")
        self.need(len(events) == revision and [row[0] for row in events] == list(range(revision)), "database contiguous frontier")
        if not expected_corruption:
            self.need(not events or events[-1][4] == saved_sha, "database final event checkpoint")
        for seq, kind, receipt_text, receipt_sha, state_sha in events:
            receipt = parse(receipt_text)
            self.need(digest(receipt_text) == receipt_sha, "database receipt digest")
            self.need(receipt["sequence"] == seq and receipt["revision"] == seq+1 and receipt["kind"] == kind and receipt["state_sha256"] == state_sha, "database event binding")
            if name in ("continuous.sqlite", "segmented.sqlite", "crash.sqlite", "alias.sqlite"):
                self.exact(receipt, reference[seq], "database exact saved receipt "+name)
                self.need(state_sha == digest(canonical(direct["checkpoints"][seq])), "database event/direct complete checkpoint digest")
        if name in ("continuous.sqlite", "segmented.sqlite", "crash.sqlite", "alias.sqlite"):
            self.exact(cp, direct["checkpoints"][revision-1], "database complete final state "+name)
        self.db_summaries[name] = dict(revision=revision, observations=cp["organ"]["observations"],
            closed=cp["organ"]["closed"], pending=cp["organ"]["pending"] is not None,
            committed_forward_calls=cp["organ"]["forward_calls"], events=len(events),
            stored_state_sha256=saved_sha, actual_state_sha256=digest(text),
            intentional_checksum_negative_control=expected_corruption)


def run(raw, output):
    raw = raw.resolve()
    formal = sorted(p for p in raw.iterdir() if p.is_file() and not p.name.endswith(("-wal", "-shm")))
    before = {p.name:digest(p.read_bytes()) for p in formal}
    review = Review(raw)
    result = dict(schema="hepta.hcsn.owner-state-record-review.v1", raw_directory=str(raw),
        reviewer_source_sha256=digest(Path(__file__).read_bytes()),
        stdlib_only=True, owner_imports=0, stem_forward_calls=0, new_samples=0,
        exact_record_comparison="Canonical JSON equality without numeric tolerance; floats preserve roundtrip values.",
        scalar_recomputation_absolute_tolerance=TOL,
        sqlite_access="mode=ro&immutable=1; refuse nonempty WAL; no owner import, restore, or step",
        notes=[
            "Scalar checks read saved values only: score map, gate/HMM algebra, cumulative losses, and fixed-profile readout.",
            "No renewal/ODE/affine core update is recomputed, and no original latent task data is generated.",
            "Temporary full snapshots immediately before/after precommit SIGKILL were compared by the original harness but not separately archived.",
            "This review independently reads the direct full pending, saved event state digests/receipts, and restored full snapshots actually present.",
            "An earlier read-only schema inspection may have created empty WAL/SHM files; these are post-run helpers, not formal experiment artifacts.",
            "This finite same-runtime process-crash test does not prove power-loss survival, arbitrary history reachability, or cross-platform bit equivalence."])
    try:
        result.update(review.records())
        after = {p.name:digest(p.read_bytes()) for p in formal}
        review.need(before == after, "all formal raw bytes unchanged during review")
        result.update(passed=True, error=None, raw_bytes_unchanged=True)
    except Exception as error:
        result.update(passed=False, error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    result.update(checks=review.checks, exact_comparisons=review.exact_comparisons,
        checkpoint_instances_checked=review.checkpoints, pending_instances_checked=review.pending,
        phase_instances_checked=review.phase_counts, max_scalar_errors=review.max_errors,
        read_files=sorted(review.read_files), formal_raw_sha256=before,
        excluded_postrun_sidecars=[dict(name=p.name, bytes=p.stat().st_size) for p in sorted(raw.iterdir()) if p.name.endswith(("-wal", "-shm"))])
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key:result.get(key) for key in ("passed", "checks", "exact_comparisons", "checkpoint_instances_checked", "pending_instances_checked", "error")}, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    run(arguments.raw, arguments.output)




