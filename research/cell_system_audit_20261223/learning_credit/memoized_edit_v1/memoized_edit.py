"""Bounded reuse of actual pure native trajectories; no cached effect authority."""

from collections import Counter
from dataclasses import asdict, dataclass
import json
import time

from finite_edit import Episode, replay
from native_client import Q, require


def identity(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def validate_episode(episode):
    require(type(episode) is Episode and type(episode.name) is str
            and type(episode.version) is str, "immutable episode identity")
    rows = (episode.initial, episode.theta, episode.matrices, episode.inputs)
    require(all(type(row) is tuple for row in rows)
            and all(type(row) is tuple for row in episode.matrices + episode.inputs), "immutable episode arrays")
    checked = Episode.from_record(dict(name=episode.name, parameter_version=episode.version,
        initial_state_q24=episode.initial, theta_q24=episode.theta, target_q24=episode.target,
        A_lower_q24=episode.matrices, u_q24=episode.inputs))
    require(episode == checked, "complete episode domain")


@dataclass(frozen=True)
class Entry:
    path: tuple
    execution_id: str


class MemoizedReplay:
    def __init__(self, kernel, trace, *, name="main", capacity=64, max_lookups=128):
        require(type(capacity) is int and 1 <= capacity <= 64, "bounded cache capacity")
        require(type(max_lookups) is int and 1 <= max_lookups <= 128, "bounded cache lookups")
        self.kernel, self.trace, self.name = kernel, trace, name
        self.capacity, self.max_lookups = capacity, max_lookups
        self.kernel_identity = identity(kernel.reference)
        self._entries = {}
        self.lookups = self.requests = 0
        self.counts, self.calls, self.wall, self.cpu, self.native_wall = (Counter() for _ in range(5))

    def evaluate(self, episode, theta, group, label):
        start, cpu = time.perf_counter_ns(), time.process_time_ns()
        before, native_before = sum(self.kernel.calls.values()), sum(self.kernel.call_wall_ns.values())
        self.requests += 1
        record = dict(cache=self.name, request=self.requests, group=group, label=label,
                      episode=asdict(episode), theta=theta, status="FAIL")
        try:
            require(group in ("baseline", "candidate", "witness", "boundary"), "declared request group")
            validate_episode(episode)
            require(type(theta) is tuple and len(theta) == 2
                    and all(type(v) is int and abs(v) <= Q for v in theta), "parameter domain")
            require(identity(self.kernel.reference) == self.kernel_identity, "kernel reference identity changed")
            require(self.lookups < self.max_lookups, "cache lookup budget exhausted")
            self.lookups += 1
            # Full values are compared by dict equality, including after a hash collision.
            key = (self.kernel_identity, episode, theta)
            entry = self._entries.get(key)
            hit = entry is not None
            if hit:
                self.kernel.guard_identity()
            else:
                require(len(self._entries) < self.capacity, "cache capacity exhausted")
                phase = "witness" if group == "boundary" else group
                actual = replay(self.kernel, episode, theta, phase, label)
                entry = Entry(tuple(tuple(row) for row in actual["path"]), f"{self.name}:{len(self._entries) + 1}")
            native_calls = sum(self.kernel.calls.values()) - before
            require(native_calls == (0 if hit else len(episode.inputs)), "native replay accounting")
            if not hit:
                self._entries[key] = entry
            elapsed, used_cpu = time.perf_counter_ns() - start, time.process_time_ns() - cpu
            self.counts["hit" if hit else "miss"] += 1
            self.calls[group] += native_calls
            self.wall[group] += elapsed
            self.cpu[group] += used_cpu
            self.native_wall[group] += sum(self.kernel.call_wall_ns.values()) - native_before
            record.update(status="HIT" if hit else "MISS", execution_id=entry.execution_id,
                          native_calls=native_calls, origin_native_calls=len(entry.path), wall_ns=elapsed,
                          cpu_ns=used_cpu)
            # A fresh mutable envelope contains only immutable native trajectory values.
            return dict(theta=theta, context=episode.binding, parent_version=episode.version,
                        path=entry.path, final=entry.path[-1],
                        loss_numerator=(entry.path[-1][1] - episode.target) ** 2,
                        wall_ns=elapsed, cpu_ns=used_cpu, native_calls=native_calls,
                        provenance=dict(cache=self.name, cache_hit=hit, execution_id=entry.execution_id,
                                        origin_native_calls=len(entry.path)))
        except BaseException as error:
            self.counts["rejected"] += 1
            record.update(error=str(error), native_calls=sum(self.kernel.calls.values()) - before,
                          wall_ns=time.perf_counter_ns() - start, cpu_ns=time.process_time_ns() - cpu)
            raise
        finally:
            self.trace.write(json.dumps(record, sort_keys=True) + "\n")
            self.trace.flush()

    def metrics(self):
        steps = sum(len(entry.path) for entry in self._entries.values())
        return dict(requests=self.requests, lookups=self.lookups, counts=dict(self.counts),
                    entries=len(self._entries), native_calls_by_request_group=dict(self.calls),
                    request_wall_ns_by_group=dict(self.wall), request_cpu_ns_by_group=dict(self.cpu),
                    ctypes_call_wall_ns_by_request_group=dict(self.native_wall),
                    retained_trajectory_steps=steps, retained_output_scalars=8 * steps,
                    u64_equivalent_output_payload_bytes=64 * steps,
                    memory_scope="Logical trajectory payload only; Python integers, tuples, full keys, metadata, logs and native workspace are excluded. Not measured process RAM.")


def assess_cached(cache, episode, proposal, baseline):
    require(proposal.context == episode.binding and proposal.parent_version == episode.version,
            "candidate context/parameter version mismatch")
    require(baseline["context"] == episode.binding and baseline["theta"] == episode.theta,
            "baseline must belong to the same context and parameter version")
    value = cache.evaluate(episode, proposal.theta, "candidate", f"{proposal.policy}/{proposal.eta}")
    if value["loss_numerator"] < baseline["loss_numerator"]:
        reason = "STRICT_DECREASE"
    elif value["loss_numerator"] > baseline["loss_numerator"]:
        reason = "LOSS_INCREASE"
    elif proposal.theta != episode.theta:
        reason = "LOSS_EQUAL"
    elif proposal.signal == (0, 0):
        reason = "ZERO_PROPOSAL"
    elif proposal.raw_theta == episode.theta:
        reason = "PARAMETER_ROUNDING_NOOP"
    else:
        reason = "BOUND_CLIP_NOOP"
    return dict(proposal=asdict(proposal), evaluation=value, reason=reason)
