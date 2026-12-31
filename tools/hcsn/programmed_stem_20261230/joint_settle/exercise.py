"""CPU-only real pipe exchange, independent native checker and bounded additive control."""
from copy import deepcopy
import json
from statistics import median
import subprocess
import sys
import time

from pipes_local import bootstrap, compare, data, digest, identity, observe, route, workers
from storage import durability, proof

Q = 1 << 24
REPS = 32
CHECKS = ("peer", "mass", "full", "source", "joint")


def record(results, key, verdict):
    stats = results.setdefault(key, dict(tested=0, **{k:0 for k in CHECKS}))
    stats["tested"] += 1
    for k in CHECKS:
        stats[k] += int(verdict[k])


def time_summary(values):
    return dict(median_ns=int(median(values)), p95_ns=sorted(values)[(95*len(values)-1)//100],
                mean_ns=sum(values)//len(values))


def norm(states):
    return [sum(abs(x) for x in s[40:]) for s in states]


def exercise(exe, payload, here):
    stream = json.loads(subprocess.check_output([exe, "source"], input=payload, cwd=here))
    assert len(stream) == 69
    assert digest(stream) == "59c2b3f934326a54d2b97635288398e1a209b0ed9b232d8a55eb03f020039643"
    admitted = tuple(digest(x) for x in stream[3:6])
    altered = deepcopy(stream)
    altered[0][0] = -1
    with workers(exe, "witness") as [observer]:
        other = bootstrap(observer, altered)
    records = {}
    timing = [[], [], [], [], []]
    exchanges = []
    journal = []
    no_change = 0
    episodes = {}
    with workers(exe, "witness", "left", "right") as engines:
        obs, *pair = engines
        root = bootstrap(obs, stream)
        assert other["digest"] != root["digest"] and other["state"] == root["state"]
        prior = root["state"]
        for age, raw in enumerate(stream[3:], 3):
            seq = age+1
            t0 = time.perf_counter_ns()
            good = route(pair, root, prior, raw, seq)
            t1 = time.perf_counter_ns()
            truth = observe(obs, age, raw, REPS)
            t2 = time.perf_counter_ns()
            timing[0].append(truth["duration_ns"][0]//REPS)
            timing[1].append(truth["duration_ns"][1]//REPS)
            timing[2].append(t1-t0)
            timing[3].append(t2-t1)
            good_check = compare(good, root, prior, raw, truth)
            assert good_check["joint"]
            record(records, "good", good_check)
            exchanges.append((good["peer_bytes"],good["local_bytes"]))
            if age < 6:
                journal.append(proof(root, prior, raw, good, truth))
            # Counterfactual errors at this step share the last accepted prefix.
            both = route(pair, root, prior, raw, seq, "both")
            double = compare(both, root, prior, raw, truth)
            assert double["reported_minus_expected"] == Q and not double["mass"]
            record(records, "both_over", double)
            position = route(pair, root, prior, raw, seq, "position")
            moved = compare(position, root, prior, raw, truth)
            assert moved["mass"] and norm(position["state"]) == norm(good["state"])
            if moved["full"]:
                no_change += 1
            else:
                assert moved["different"] == 2 and not moved["joint"]
                record(records, "moved", moved)
            if age == 3:
                assert double["full"]
                episodes["unsaturated_both"] = double
                bad = proof(root, prior, raw, both, truth)
                stale = route(pair, other, prior, raw, seq)
                verdict = compare(stale, root, prior, raw, truth)
                assert verdict["mass"] and verdict["full"] and not verdict["source"]
                record(records, "different_parent", verdict)
                abandoned = proof(other, prior, raw, stale, truth)
                replay = good["frames"]
            if age == 4:
                assert not double["full"] and not moved["full"]
                episodes["saturated_both"] = double
                episodes["moved"] = moved
                with workers(exe, "left", "right") as copies:
                    rejection = route(copies, root, prior, raw, seq, old_frames=replay)
                    assert rejection == {"refusal":"sequence"}
                # Replace both the independent authority and the supplied event by the same
                # different legitimate event. The common-source error cannot be disambiguated.
                alternate = deepcopy(stream)
                alternate[age][0] = alternate[age][16] = Q
                with workers(exe, "witness") as [w]:
                    changed_root = bootstrap(w, alternate)
                    assert changed_root == root
                    observe(w, 3, alternate[3])
                    changed_truth = observe(w, age, alternate[age])
                shared = route(pair, root, prior, alternate[age], seq)
                assert changed_truth["state"] != truth["state"]
                verdict = compare(shared,root,prior,raw,truth)
                record(records, "changed_event_external_reference", verdict)
                assert not verdict["joint"]
                common = compare(shared,root,prior,alternate[age],changed_truth)
                assert common["joint"]
                record(records, "changed_event_common_reference", common)
                aligned_error = proof(root, prior, alternate[age], shared, changed_truth)
                altered_input = alternate[age]
            prior = good["state"]
    assert records["good"]["joint"] == 66 and records["both_over"]["joint"] == 0
    integrity = durability(exe, stream, root, journal, abandoned, bad, aligned_error, altered_input, admitted)
    # Separate real pipe timing without the artificial repetition loop.
    with workers(exe, "witness") as [fresh]:
        assert bootstrap(fresh, stream) == root
        for age, raw in enumerate(stream[3:], 3):
            began = time.perf_counter_ns()
            last = observe(fresh, age, raw)
            timing[4].append(time.perf_counter_ns() - began)
        assert last["state"] == prior
    traffic = dict(rounds_per_clean_step=3, frames_per_clean_step=6,
                   relayed_peer_bytes=sum(b[0] for b in exchanges),
                   controller_bytes=sum(b[1] for b in exchanges))
    labels = ["mass_from_parent", "native_and_split", "lane_exchange", "witness_with_repetitions",
              "witness_pipe_full_plus_mass"]
    durations = {k:time_summary(v) for k,v in zip(labels,timing)}
    durations.update(repetitions_per_input=REPS, steps=len(stream)-3, cargo_profile="dev opt-level=1 debug=0")
    print(json.dumps(durations,sort_keys=True,indent=2),file=sys.stderr)
    return dict(stream=digest(stream), initial_digest=root["digest"], other_digest=other["digest"],
                accepted=records, position_noop=no_change, controls=episodes,
                message_replay=rejection, ledger=integrity, traffic=traffic,
                per_clean_step=dict(coordinates=96, mass_pre_scale_sums=1))
