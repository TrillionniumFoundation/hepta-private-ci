"""Complete actual-binary64 READ-bias search on a fixed disclosed DAG corpus."""
from fractions import Fraction as F
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import copy
import gzip
import hashlib
import heapq
import json
import math
import os
import struct
import sys
import time
import traceback
import zipfile

import numpy as np

SIGN = 1 << 63
MASK = (1 << 64)-1
TERMINAL = (0, 4, 5)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def key(x):
    bits = struct.unpack("<Q", struct.pack("<d", float(x)))[0]
    return (~bits & MASK) if bits & SIGN else bits ^ SIGN


def word(k):
    bits = (int(k) ^ SIGN) if int(k) & SIGN else (~int(k) & MASK)
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def words(keys):
    keys = np.asarray(keys, dtype=np.uint64)
    bits = np.where(keys & np.uint64(SIGN), keys ^ np.uint64(SIGN), ~keys)
    return bits.view(np.float64)


def bit_equal(a, b):
    return np.asarray(a, dtype=np.float64).tobytes() == np.asarray(b, dtype=np.float64).tobytes()


def within(k, b0, radius_sq):
    return (F(word(k))-F(b0))**2 <= radius_sq


def parameter_range(b0, radius_sq):
    finite_min, finite_max = key(-np.finfo(np.float64).max), key(np.finfo(np.float64).max)
    old = key(b0)
    lo, hi = finite_min, old
    while lo < hi:
        mid = (lo+hi)//2
        if within(mid, b0, radius_sq):
            hi = mid
        else:
            lo = mid+1
    lower = lo
    lo, hi = old, finite_max
    while lo < hi:
        mid = (lo+hi+1)//2
        if within(mid, b0, radius_sq):
            lo = mid
        else:
            hi = mid-1
    upper = lo
    assert lower <= old <= upper
    assert within(lower, b0, radius_sq) and within(upper, b0, radius_sq)
    assert lower == finite_min or not within(lower-1, b0, radius_sq)
    assert upper == finite_max or not within(upper+1, b0, radius_sq)
    return lower, upper


def fixed_reduction(hidden, read_row):
    assert hidden.shape[1] == 49 and np.all(hidden[:, 48] == 1)
    p = hidden[:, :48]*read_row[None, :48]
    assert np.isfinite(p).all()
    lanes = p[:, :8].copy()
    for offset in (8, 16, 24, 32, 40):
        lanes = lanes+p[:, offset:offset+8]
    c = ((lanes[:, 0]+lanes[:, 1])+(lanes[:, 2]+lanes[:, 3])) + (
        (lanes[:, 4]+lanes[:, 5])+(lanes[:, 6]+lanes[:, 7]))
    assert np.isfinite(c).all()
    return c


def read_score(c, b):
    # Explicit operations match the 49th tail and initial reduction identity.
    return np.add(np.add(c, b), 0.0)


def selected_read(q, other_score, other_action):
    return (q > other_score) | ((q == other_score) & (2 < other_action))


def original_read_word(vg, rows, hidden_row, b):
    edited = rows.copy()
    edited[1, 48] = b
    # Only READ is checked from a scalar call. Never reuse scalar exp outputs.
    return float(vg.strict_scores(edited, hidden_row[None, :])[0][0, 2])


def exact_values(terminals, edges, ticks, actions):
    @lru_cache(None)
    def visit(i):
        a = int(actions[i])
        if a in TERMINAL:
            return terminals[i][a]
        return sum((p*(visit(j)-fee) for p, j, fee in edges[i][a-1]), F(0))
    return [visit(i) for i in range(len(actions))]


class World:
    def __init__(self, graph, keep_actions, initial_actions):
        self.n = len(graph["states"])
        self.initial = int(graph["initial"])
        self.ticks = [int(s["tick"]) for s in graph["states"]]
        self.terminals = [[F(x) for x in row] for row in graph["terminal"]]
        self.edges = [
            [[(F(p), int(j), F(fee)) for p, j, fee in action] for action in row]
            for row in graph["edges"]]
        self.parents = [[] for _ in range(self.n)]
        for i, row in enumerate(self.edges):
            for offset, action in enumerate(row):
                for p, j, fee in action:
                    assert p >= 0 and fee >= 0 and self.ticks[j] > self.ticks[i]
                    if p:
                        self.parents[j].append((i, offset+1, p))
        self.keep_actions = np.asarray(keep_actions, dtype=np.int8).copy()
        self.actions = np.asarray(initial_actions, dtype=np.int8).copy()
        self.keep = exact_values(self.terminals, self.edges, self.ticks, self.keep_actions)
        self.values = exact_values(self.terminals, self.edges, self.ticks, self.actions)
        self.negative = sum(x < y for x, y in zip(self.values, self.keep))
        self.invariant_checks = 0

    def value_of(self, i):
        action = int(self.actions[i])
        if action in TERMINAL:
            return self.terminals[i][action]
        return sum((p*(self.values[j]-fee) for p, j, fee in self.edges[i][action-1]), F(0))

    def switch(self, state):
        assert self.actions[state] != 2
        self.actions[state] = 2
        pending = {state: self.value_of(state)-self.values[state]}
        heap = [(-self.ticks[state], state)]
        old_negative, root_change = self.negative, F(0)
        while heap:
            _, i = heapq.heappop(heap)
            delta = pending.pop(i)
            before = self.values[i]
            after = before+delta
            self.negative += int(after < self.keep[i])-int(before < self.keep[i])
            self.values[i] = after
            # An independently recomputed selected Bellman equation guards each update.
            assert self.value_of(i) == after
            self.invariant_checks += 1
            if i == self.initial:
                root_change += delta
            if not delta:
                continue
            for parent, action, p in self.parents[i]:
                if self.actions[parent] == action:
                    if parent not in pending:
                        pending[parent] = F(0)
                        heapq.heappush(heap, (-self.ticks[parent], parent))
                    pending[parent] += p*delta
        return root_change, self.negative-old_negative

    def full_check(self):
        actual = exact_values(self.terminals, self.edges, self.ticks, self.actions)
        assert actual == self.values
        assert self.negative == sum(x < y for x, y in zip(actual, self.keep))


def selfcheck(vg):
    values = [-np.finfo(float).max, -1., -np.nextafter(0., 1.), -0., 0.,
              np.nextafter(0., 1.), 1., np.finfo(float).max]
    keys = [key(x) for x in values]
    assert keys == sorted(keys) and key(0.) == key(-0.)+1
    assert all(struct.pack("<d", word(k)) == struct.pack("<d", x) for k, x in zip(keys, values))
    low, high = parameter_range(.125, F(1, 16))
    assert word(low) == -.125 and word(high) == .375
    h = np.ones((19, 49))
    h[:, :48] = ((np.arange(19*48).reshape(19, 48)%23)-11)/16
    row = ((np.arange(49)%13)-6)/32
    rows = np.vstack([row, row, row, row])
    c = fixed_reduction(h, row)
    for b in [-2., -.5, -np.nextafter(0., 1.), -0., 0., np.nextafter(0., 1.), .5, 2.]:
        rows[1, 48] = b
        scores = vg.strict_scores(rows, h)[0]
        assert bit_equal(read_score(c, b), scores[:, 2])
    graph = {
        "states": [{"tick": i} for i in range(3)], "initial": 0,
        "terminal": [[0., 0., 0., 0., 0., 0.],
                     [0., 0., 0., 0., 0., 0.],
                     [0., 0., 0., 0., 1., -1.]],
        # Raw nonunit branching and distinct per-branch fees are intentional.
        "edges": [[[], [(0.5, 1, .1), (.25, 1, .2)], []],
                  [[], [(1., 2, 0.)], []], [[], [], []]]}
    w = World(graph, [4, 4, 4], [4, 4, 4])
    assert sum((p*(w.keep[j]-fee) for p, j, fee in w.edges[0][1]), F(0)) < w.keep[0]
    for state in (1, 0):
        w.switch(state)
        w.full_check()
    assert w.negative == 0 and w.values[0] > w.keep[0]
    return {"status": "FOCUSED_NUMERIC_AND_COMPENSATED_DAG_CONTROLS_PASS",
            "signed_zero_adjacency": True, "exact_radius_neighbors": True,
            "original_reduction_checks": 19*8, "nonunit_row_cost_placement": True,
            "negative_local_advantage_positive_full_Delta": True,
            "research_worlds": 0}


def write_json(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def run(root):
    start_cpu, start_wall = time.process_time(), time.monotonic()
    output = root/"result"
    output.mkdir(exist_ok=False)
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    provenance = json.loads((root/"INPUT_PROVENANCE.private.json").read_text())
    phases = {"phase": "initial", "prepared_worlds": 0, "scanned_intervals": 0,
              "switch_events_applied": 0}
    result = None
    journal = None

    def budget():
        limits = protocol["search"]["limits"]
        if time.process_time()-start_cpu > limits["self_cpu_seconds"]:
            raise TimeoutError("frozen CPU budget")
        if time.monotonic()-start_wall > limits["wall_seconds"]:
            raise TimeoutError("frozen wall budget")

    try:
        assert np.__version__ == protocol["numeric_contract"]["numpy"]
        assert sys.byteorder == "little"
        assert provenance["source_pins"] == protocol["input_pins"]["source_pins"]
        source = Path(provenance["source_root"])
        for relative, pin in provenance["source_pins"].items():
            data = (source/relative).read_bytes()
            assert len(data) == pin["bytes"] and sha(data) == pin["sha256"]
        reference = source/"authenticated_v1/044/outer/source/reference"
        semantic = source/"authenticated_v1/044/outer/source/semantic"
        sys.path.insert(0, str(reference))
        import data_contract as dc
        import own_context
        import value_graph as vg
        pins = {name: dc.pin(semantic/(name+".py")) for name in (
            "checked_replay", "legacy_task", "joint_task", "joint_deploy", "run_head_edit", "planning")}
        ctx = own_context.load(pins)
        write_json(output/"FOCUSED_CONTROLS.json", selfcheck(vg))
        archive_path = Path(provenance["archive_path"])
        archive_bytes = archive_path.read_bytes()
        assert len(archive_bytes) == protocol["input_pins"]["archive_bytes"]
        assert sha(archive_bytes) == protocol["input_pins"]["archive_sha256"]
        del archive_bytes
        with zipfile.ZipFile(archive_path) as archive:
            packed = archive.read("repair/candidates/KEEP.MODEL.json.gz")
            assert sha(packed) == protocol["input_pins"]["checkpoint_gzip_sha256"]
            model = json.loads(gzip.decompress(packed))
            assert model["family"] == "renewal" and model["head_dimensions"] == [85, 48, 4]
            rows = np.c_[np.asarray(model["network"]["w2"]), np.asarray(model["network"]["b2"])]
            b0 = float(rows[1, 48])
            radius_sq = sum((F(float(x))**2 for x in rows[:3].flat), F(0))/4
            seal = json.loads(archive.read("repair/candidates/CANDIDATE_SEAL.json"))
            old_radius = seal["results"]["REPAIR_EDIT"]["exact_radius"]["radius_squared"]
            assert radius_sq == F(int(old_radius["numerator"]), int(old_radius["denominator"]))
            lower, upper = parameter_range(b0, radius_sq)
            bmin, bmax = word(lower), word(upper)
            # This bound covers every intermediate in the fixed 48-term sum.
            bound = sum((abs(F(float(x))) for x in rows[1, :48]), F(0))+max(abs(F(bmin)), abs(F(bmax)))
            assert bound < F(np.finfo(np.float64).max)/4
            write_json(output/"PARAMETER_DOMAIN.private.json", {
                "old_bias_hex": b0.hex(), "old_key": key(b0), "lower_key": lower, "upper_key": upper,
                "lower_hex": bmin.hex(), "upper_hex": bmax.hex(), "exact_radius_squared": str(radius_sq),
                "representable_words_including_signed_zeros": str(upper-lower+1),
                "endpoint_and_adjacent_outside_membership_verified": True})
            observations = [json.loads(line) for line in archive.read(
                "repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations) == 128 and [r["ordinal"] for r in observations] == list(range(128))
            policy = ctx.NumpyPolicy(model)
            worlds, events, input_rows = [], [], []
            total, strict_boundary_words, finite_proof_checks = 0, 0, 0
            phases["phase"] = "source_reconstruction_and_all_thresholds"
            for ordinal, obs in enumerate(observations):
                budget()
                prefix = f"repair/confirmation/world_{ordinal:03}/"
                graph_raw = gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
                assert sha(graph_raw) == obs["graph_sha256"]
                graph = json.loads(graph_raw)
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")), allow_pickle=False) as data:
                    H = data["hidden"].copy()
                    saved_scores = data["KEEP_scores"].copy()
                    keep_actions = data["KEEP_actions"].copy()
                assert H.shape == (len(graph["states"]), 49) and np.isfinite(H).all()
                assert np.max(np.abs(H)) <= 1 and sha(H.tobytes()) == obs["hidden_sha256"]
                X, cache = vg.semantic_inputs(ctx, graph["public"], policy, graph["states"], budget)
                assert bit_equal(vg.strict_hidden(model, X), H)
                original_scores = vg.strict_scores(rows, H)[0]
                assert bit_equal(original_scores, saved_scores)
                masks = np.asarray(graph["masks"], dtype=bool)
                assert np.array_equal(np.where(masks, original_scores, -np.inf).argmax(1), keep_actions)
                n = len(H)
                total += n
                assert total <= protocol["search"]["limits"]["max_states"]
                c = fixed_reduction(H, rows[1])
                other_mask = masks.copy()
                other_mask[:, 2] = False
                assert np.all(other_mask.any(1))
                other = np.where(other_mask, original_scores, -np.inf).argmax(1)
                other_score = original_scores[np.arange(n), other]
                for b in (bmin, b0, bmax):
                    changed = rows.copy()
                    changed[1, 48] = b
                    actual = vg.strict_scores(changed, H)[0]
                    assert bit_equal(actual[:, 2], read_score(c, b))
                    assert bit_equal(actual[:, [0, 1, 3, 4, 5]], original_scores[:, [0, 1, 3, 4, 5]])
                    finite_proof_checks += n
                lo_read = masks[:, 2] & selected_read(read_score(c, bmin), other_score, other)
                hi_read = masks[:, 2] & selected_read(read_score(c, bmax), other_score, other)
                assert np.all(~lo_read | hi_read)
                active = np.flatnonzero(hi_read & ~lo_read)
                L = np.full(len(active), lower, dtype=np.uint64)
                U = np.full(len(active), upper, dtype=np.uint64)
                iterations = 0
                while np.any(L < U):
                    middle = L+(U-L)//np.uint64(2)
                    predicate = selected_read(read_score(c[active], words(middle)), other_score[active], other[active])
                    U = np.where(predicate, middle, U)
                    L = np.where(predicate, L, middle+np.uint64(1))
                    iterations += 1
                    assert iterations <= 64
                threshold = np.zeros(n, dtype=np.uint64)
                threshold[active] = L
                for count, state in enumerate(active):
                    if count % 128 == 0:
                        budget()
                    k = int(threshold[state])
                    assert lower < k <= upper
                    for candidate_key, expected in ((k-1, False), (k, True)):
                        b = word(candidate_key)
                        actual = original_read_word(vg, rows, H[state], b)
                        assert bit_equal(np.array([actual]), np.array([read_score(c[state], b)]))
                        assert bool(selected_read(actual, other_score[state], other[state])) == expected
                        strict_boundary_words += 1
                    events.append((k, ordinal, int(state)))
                initial_actions = np.where(lo_read, 2, other)
                w = World(graph, keep_actions, initial_actions)
                worlds.append(w)
                np.savez_compressed(output/f"world_{ordinal:03}.thresholds.private.npz",
                    fixed_reduction=c, other_action=other.astype(np.int8), other_score=other_score,
                    legal_read=masks[:, 2], lower_read=lo_read, upper_read=hi_read, threshold_key=threshold)
                input_rows.append({"ordinal": ordinal, "domain": obs["domain"], "states": n,
                    "graph_sha256": sha(graph_raw), "hidden_sha256": sha(H.tobytes()), "inputs_sha256": sha(X.tobytes()),
                    "source_hidden_and_KEEP_words_match": True, "switch_states": len(active),
                    "strict_threshold_words": 2*len(active), "binary_search_iterations": iterations})
                phases["prepared_worlds"] = ordinal+1
                if (ordinal+1) % 16 == 0:
                    print(json.dumps({"phase": phases["phase"], "worlds": ordinal+1,
                        "states": total, "events": len(events), "cpu_seconds": time.process_time()-start_cpu}), flush=True)
            assert total == protocol["domain"]["states"] == 59256
            assert len(events) <= protocol["search"]["limits"]["max_switch_events"]
            write_json(output/"INPUT_READBACK.private.json", input_rows)
            events.sort()
            np.savez_compressed(output/"ALL_EVENTS.private.npz",
                key=np.asarray([e[0] for e in events], dtype=np.uint64),
                world=np.asarray([e[1] for e in events], dtype=np.int16),
                state=np.asarray([e[2] for e in events], dtype=np.int32))
            phases["phase"] = "complete_policy_interval_scan"
            gain_sum = sum((w.values[w.initial]-w.keep[w.initial] for w in worlds), F(0))
            negative = sum(w.negative for w in worlds)
            best_gain, best_key = F(0), key(b0)
            best_actions = [w.keep_actions.copy() for w in worlds]
            best_interval = [best_key, best_key]
            feasible_intervals, positive_intervals = 0, 0
            journal = (output/"INTERVALS.private.jsonl").open("x")

            def consider(low, high):
                nonlocal best_gain, best_key, best_actions, best_interval
                nonlocal feasible_intervals, positive_intervals
                assert lower <= low <= high <= upper
                candidate_key = min(max(key(b0), low), high)
                better = False
                if negative == 0:
                    assert gain_sum >= 0
                    feasible_intervals += 1
                    positive_intervals += int(gain_sum > 0)
                    dist = abs(F(word(candidate_key))-F(b0))
                    old_dist = abs(F(word(best_key))-F(b0))
                    better = (gain_sum > best_gain or (
                        gain_sum == best_gain and (dist < old_dist or (dist == old_dist and candidate_key < best_key))))
                    if better:
                        best_gain, best_key = gain_sum, candidate_key
                        best_actions = [w.actions.copy() for w in worlds]
                        best_interval = [low, high]
                entry = {"lower_key": low, "upper_key": high, "negative_full_value_states": negative,
                         "root_gain_sum_exact": str(gain_sum), "new_best": better}
                journal.write(json.dumps(entry, separators=(",", ":"))+"\n")
                phases["scanned_intervals"] += 1
                phases["covered_upper_key"] = high

            consider(lower, events[0][0]-1 if events else upper)
            i = 0
            while i < len(events):
                budget()
                k = events[i][0]
                j = i
                while j < len(events) and events[j][0] == k:
                    _, ordinal, state = events[j]
                    dg, dn = worlds[ordinal].switch(state)
                    gain_sum += dg
                    negative += dn
                    j += 1
                # Only the policy after ALL same-word switches is physically realizable.
                next_key = events[j][0] if j < len(events) else upper+1
                consider(k, next_key-1)
                phases["switch_events_applied"] = j
                i = j
                if phases["scanned_intervals"] % 512 == 0:
                    journal.flush()
                    os.fsync(journal.fileno())
                    assert negative == sum(w.negative for w in worlds)
                    assert gain_sum == sum((w.values[w.initial]-w.keep[w.initial] for w in worlds), F(0))
                    print(json.dumps({"phase": phases["phase"], "intervals": phases["scanned_intervals"],
                        "events_applied": i, "best_mean_gain": float(best_gain/128),
                        "cpu_seconds": time.process_time()-start_cpu}), flush=True)
            journal.flush()
            os.fsync(journal.fileno())
            journal.close()
            journal = None
            assert phases["covered_upper_key"] == upper and i == len(events)
            assert phases["scanned_intervals"] == len({e[0] for e in events})+1
            for w in worlds:
                budget()
                w.full_check()
            assert negative == sum(w.negative for w in worlds)
            assert gain_sum == sum((w.values[w.initial]-w.keep[w.initial] for w in worlds), F(0))
            phases["phase"] = "actual_serialized_checkpoint_full_forward_and_exact_DP"
            candidate = copy.deepcopy(model)
            candidate["network"]["b2"][1] = word(best_key)
            reverted = copy.deepcopy(candidate)
            reverted["network"]["b2"][1] = b0
            assert reverted == model
            raw = (json.dumps(candidate, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
            packed_candidate = gzip.compress(raw, mtime=0)
            candidate_path = output/"SELECTED.MODEL.json.gz"
            with candidate_path.open("xb") as f:
                f.write(packed_candidate)
                f.flush()
                os.fsync(f.fileno())
            reloaded = json.loads(gzip.decompress(candidate_path.read_bytes()))
            assert reloaded == candidate
            assert (F(reloaded["network"]["b2"][1])-F(b0))**2 <= radius_sq
            edited_rows = np.c_[np.asarray(reloaded["network"]["w2"]), np.asarray(reloaded["network"]["b2"])]
            edited_policy = ctx.NumpyPolicy(reloaded)
            final_rows, final_gain_sum = [], F(0)
            total_negative_A, total_positive_compensated = 0, 0
            for ordinal, obs in enumerate(observations):
                budget()
                prefix = f"repair/confirmation/world_{ordinal:03}/"
                graph = json.loads(gzip.decompress(archive.read(prefix+"graph.private.json.gz")))
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")), allow_pickle=False) as data:
                    H = data["hidden"].copy()
                    old_scores = data["KEEP_scores"].copy()
                X, _ = vg.semantic_inputs(ctx, graph["public"], edited_policy, graph["states"], budget)
                regenerated = vg.strict_hidden(reloaded, X)
                assert bit_equal(regenerated, H)
                actual_scores = vg.strict_scores(edited_rows, regenerated)[0]
                assert bit_equal(actual_scores[:, [0, 1, 3, 4, 5]], old_scores[:, [0, 1, 3, 4, 5]])
                actions = np.where(graph["masks"], actual_scores, -np.inf).argmax(1)
                assert np.array_equal(actions, best_actions[ordinal])
                w = worlds[ordinal]
                actual_values = exact_values(w.terminals, w.edges, w.ticks, actions)
                gains = [v-k for v, k in zip(actual_values, w.keep)]
                assert all(d >= 0 for d in gains)
                negative_A, compensated = 0, 0
                for state, action in enumerate(actions):
                    action = int(action)
                    qkeep = w.terminals[state][action] if action in TERMINAL else sum(
                        (p*(w.keep[j]-fee) for p, j, fee in w.edges[state][action-1]), F(0))
                    if qkeep < w.keep[state]:
                        negative_A += 1
                        compensated += int(gains[state] >= 0)
                root_gain = gains[w.initial]
                final_gain_sum += root_gain
                total_negative_A += negative_A
                total_positive_compensated += compensated
                np.savez_compressed(output/f"world_{ordinal:03}.selected.private.npz",
                    scores=actual_scores, actions=actions, values=np.asarray([float(v) for v in actual_values]))
                final_rows.append({"ordinal": ordinal, "domain": obs["domain"], "states": w.n,
                    "root_gain_exact": str(root_gain), "root_gain": float(root_gain),
                    "minimum_full_state_gain_exact": str(min(gains)),
                    "changed_actions": int(np.sum(actions != w.keep_actions)),
                    "negative_KEEP_advantage_states": negative_A, "compensated_negative_advantage_states": compensated,
                    "action_sha256": sha(actions.tobytes()), "score_sha256": sha(actual_scores.tobytes())})
            assert final_gain_sum == best_gain
            write_json(output/"SELECTED_PARAMETER.private.json", {
                "best_bias_hex": word(best_key).hex(), "best_key": best_key, "policy_interval_keys": best_interval,
                "exact_delta": str(F(word(best_key))-F(b0)), "exact_delta_squared": str((F(word(best_key))-F(b0))**2),
                "exact_radius_squared": str(radius_sq), "only_original_b2_1_changed": True})
            write_json(output/"PER_WORLD.private.json", final_rows)
            stats = {}
            for domain in ("IID", "OOD"):
                rs = [r for r in final_rows if r["domain"] == domain]
                ds = [F(r["root_gain_exact"]) for r in rs]
                assert len(ds) == 64
                stats[domain] = {"worlds": 64, "mean_gain_exact": str(sum(ds, F(0))/64),
                    "mean_gain": float(sum(ds, F(0))/64), "wins": sum(d > 0 for d in ds),
                    "ties": sum(d == 0 for d in ds), "losses": sum(d < 0 for d in ds),
                    "minimum_gain": float(min(ds)), "maximum_gain": float(max(ds))}
            result = {"status": "COMPLETE_ONE_DIMENSION_F64_GLOBAL_OPTIMUM_ON_DISCLOSED_DOMAIN",
                "worlds": 128, "states": total, "all_admissible_finite_words_covered": True,
                "policy_intervals": phases["scanned_intervals"], "state_switch_events": len(events),
                "feasible_noninferior_intervals": feasible_intervals, "strictly_positive_noninferior_intervals": positive_intervals,
                "best_mean_root_gain_exact": str(best_gain/128), "best_mean_root_gain": float(best_gain/128),
                "selected_changed_parameter_words": int(best_key != key(b0)),
                "exact_edit_l2_norm": float(abs(F(word(best_key))-F(b0))),
                "within_exact_original_Q147_radius": True,
                "selected_checkpoint_gzip_sha256": sha(packed_candidate), "selected_checkpoint_raw_json_sha256": sha(raw),
                "all_state_noninferiority": True, "statistics": stats,
                "negative_KEEP_advantage_states": total_negative_A, "compensated_negative_advantage_states": total_positive_compensated,
                "source_X85_H49_and_original_full_world_forward_verified": True,
                "strict_endpoint_and_original_words": finite_proof_checks, "strict_threshold_predecessor_words": strict_boundary_words,
                "incremental_exact_Bellman_invariant_checks": sum(w.invariant_checks for w in worlds),
                "final_full_forward_exact_DP_passes": 128, "new_random_worlds": 0, "new512_accessed": False,
                "gradient_steps": 0, "fresh_holdout_or_population_claim": False, "production_adoption": False,
                "scope": protocol["scope"], "cpu_seconds": time.process_time()-start_cpu,
                "wall_seconds": time.monotonic()-start_wall, "source_protocol_sha256": sha((root/"PROTOCOL.json").read_bytes())}
    except BaseException:
        result = {"status": "FAILED_OR_INCOMPLETE_PREFIX_PRESERVED", "phase": phases,
            "error": traceback.format_exc(), "all_admissible_finite_words_covered": False,
            "global_optimum_or_exclusion_claim": False, "new_random_worlds": 0, "new512_accessed": False,
            "production_adoption": False, "cpu_seconds": time.process_time()-start_cpu,
            "wall_seconds": time.monotonic()-start_wall}
        if "best_gain" in locals():
            result["verified_interval_best_gain_sum_exact"] = str(best_gain)
            result["candidate_finally_verified"] = False
    finally:
        if journal is not None:
            journal.flush()
            os.fsync(journal.fileno())
            journal.close()
        assert result is not None
        write_json(output/"RESULT.json", result)
        manifest = {str(p.relative_to(output)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                    for p in sorted(output.rglob("*")) if p.is_file()}
        write_json(output/"MANIFEST.json", manifest)
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
