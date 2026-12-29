"""Measure frozen common observations and verify causal replay in one CPU thread."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
from time import perf_counter_ns, process_time_ns

import numpy as np

from ..renewal_evidence_20261228.closed_loop import Policies, Resident, encode

SIZES = ("0.1B", "0.5B", "1B")
ROOT = Path(__file__).resolve().parents[3]
INPUT = ROOT / "research/hcsn_evidence_20261228"
DEST = ROOT / "research/hcsn_value_review_20261228"
ENV = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def configuration():
    from threadpoolctl import threadpool_info
    blas = [{key:b.get(key) for key in ("internal_api","num_threads","version","architecture")}
            for b in threadpool_info() if b["user_api"]=="blas"]
    need(blas and all(b["num_threads"]==1 for b in blas), "need one BLAS thread")
    cpu = next(line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    return dict(cpu=cpu, machine=platform.machine(), python=platform.python_version(), numpy=np.__version__,
                affinity_count=len(os.sched_getaffinity(0)), pools=blas,
                environment={k:os.environ.get(k) for k in ENV}, shared_host=True)


def load(root, size):
    meta = json.loads((INPUT/"closed"/(size+".json")).read_bytes())
    pins = {m["size"]:m["archive_sha256"] for m in map(json.loads,
                (INPUT/"closed_review.jsonl").read_text().splitlines())}
    f = root/size/"trial.npz"
    need(sha256(f.read_bytes()).hexdigest()==pins[size],"trial identity")
    with np.load(f, allow_pickle=False) as z:
        need(z["arms"][:3].tolist()==["dense","reset","compact"],"arm IDs")
        return meta["parent"], (z["outcomes"],z["fees"],z["allow"],z["choices"])


def measure(fn, *args):
    t0 = perf_counter_ns()
    c0 = process_time_ns()
    answer = fn(*args)
    cpu = process_time_ns()-c0
    return answer, [perf_counter_ns()-t0, cpu]


def pick(score, mask):
    need(np.isfinite(score).all(), "score")
    abstain = np.zeros((len(score),1), dtype=np.float64)
    return np.argmax(np.concatenate([abstain, np.where(mask, score, -np.inf)], axis=1),axis=1)


class Small:
    def __init__(self):
        self.memory = {}

    def decide(self, obs, cost, legal):
        value = Policies.compact(self, obs[:,None,:])
        return pick(value-cost, legal)

    def tensors(self):
        return [v for pair in self.memory.values() for v in pair]


class Dense:
    def __init__(self, resident):
        self.model = resident
        self.state = None

    def decide(self, obs, cost, legal):
        y = obs[:,None,:]
        x = encode(y,abs(y),cost[:,None,:],legal[:,None,:])
        _, heads, self.state = self.model.forward(x, self.state)
        return pick(heads["ACT"][:,0,:],legal)

    def tensors(self):
        return [v for pair in self.state for v in pair]


def local_copy(tensors):
    # Local staging only. No network or storage round trip is implied.
    raw = b"".join(x.tobytes(order="C") for x in tensors)
    return np.frombuffer(raw, dtype="<f4").copy()


def pack_state(engine,batch,expected):
    tensors = engine.tensors()
    need(all(x.dtype==np.dtype("<f4") for x in tensors), "unexpected state type")
    copied, stamp = measure(local_copy,tensors)
    need(copied.nbytes==expected*batch, "state size")
    np.testing.assert_array_equal(copied, np.concatenate([q.ravel() for q in tensors]))
    return stamp


def feedback(actions,reward):
    seen = actions[:,None]==np.arange(1,5)
    return np.where(seen,2*reward-1,0.).astype("<f4")


def profile(model, data, batch):
    outcomes,fees,allowed,choices = data
    dense, dtime = measure(Dense,model)
    compact, ctime = measure(Small)
    other = Small()
    p = {"dense":dense,"compact":compact}
    width = 8*model.cfg.width*model.cfg.layers
    size = dict(dense=width,compact=128)
    warm = {}
    times = {k:[] for k in p}
    copy = {k:[] for k in p}
    observed = np.zeros((batch,4), dtype="<f4")
    compact_observed = observed.copy()
    obs_digest = sha256()
    different = []
    decisions = []
    for i in range(48):
        cost = fees[:batch,i].copy()
        legal = allowed[:batch,i].copy()
        actual = outcomes[:batch,i]
        if i==0:
            # Each warm-up runs on an independent empty state.
            for name, engine in (("compact",Small()), ("dense",Dense(model))):
                _, warm[name] = measure(engine.decide,observed,cost,legal)
        for a in (observed,cost,legal):
            obs_digest.update(a.tobytes())
        selected = {}
        for method in (("compact","dense") if i%2 else ("dense","compact")):
            answer, stamp = measure(p[method].decide,observed,cost,legal)
            selected[method] = answer
            times[method].append(stamp)
        # Compact's own trajectory is a separate correctness comparison, not a timing input.
        own = other.decide(compact_observed,cost,legal)
        need(np.array_equal(own,choices[2,:batch,i]), "compact replay")
        need(np.array_equal(selected["dense"],choices[0,:batch,i]), "dense replay")
        for method in p:
            copy[method].append(pack_state(p[method],batch,size[method]))
        different.extend([i,b.item()] for b in np.flatnonzero(selected["dense"]!=selected["compact"]))
        observed = feedback(selected["dense"],actual)
        compact_observed = feedback(own,actual)
        decisions.append(selected["dense"].astype("i1"))
    need(model.used==set(model.tensors),"incomplete traversal")
    return dict(streams=batch, steps=48, state_bytes_per_stream=size, wrapper_init_ns=dict(dense=dtime,compact=ctime),
                warm_first_call_ns=warm, decision_ns=times, staging_ns=copy,
                order="even t dense first, odd t compact first", common_observation_sha256=obs_digest.hexdigest(),
                ordered_action_sha256=sha256(np.stack(decisions,axis=1).tobytes()).hexdigest(),
                compact_differences_same_prefix_time_world=different, dense_replay_changes=0,
                compact_own_replay_changes=0)


def run(models, trials, size, out):
    conf = configuration()
    parent, data = load(trials,size)
    def resident():
        x = Resident(models/size)
        x.load()
        return x
    model, load_time = measure(resident)
    with model:
        need(model.identity==parent, "wrong checkpoint")
        result = dict(size=size, parent=parent, environment=conf, nanoseconds=["wall","process_cpu"],
                      dense_resident_load_ns=load_time,
                      weight_bytes=sum(int(v.nbytes) for v in model.saved.values()), profiles=[])
        for batch in (1,24):
            result["profiles"].append(profile(model,data,batch))
            print(size, batch, "streams complete", flush=True)
    out.mkdir(exist_ok=True,parents=True)
    with (out/(size+".json")).open("x") as handle:
        handle.write(json.dumps(result,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("models","trials","output"):
        p.add_argument(name,type=Path)
    p.add_argument("size",choices=SIZES)
    a = p.parse_args()
    run(a.models,a.trials,a.size,a.output)
