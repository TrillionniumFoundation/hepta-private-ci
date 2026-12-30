"""Logical time model only. No network, wall-clock reads, or outside changes.

The lease limits *actual use* at the consumer. A chosen log entry has one
deterministic meaning regardless of when a replica learns it. Waiting for
quorum cannot make a lease fresh again.
"""
from dataclasses import dataclass
import json


@dataclass(frozen=True)
class Lease:
    job: int
    artifact: str
    issued_by_source: int
    period: int


def allowed(lease, job, artifact, local_time, skew, operation_bound):
    """Single intended use, complementary to the global consumption record."""
    if skew < 0 or operation_bound < 0 or lease.period <= 0:
        raise ValueError("Invalid time assumption")
    if (lease.job, lease.artifact) != (job, artifact):
        return False
    return local_time + operation_bound + 2 * skew < lease.issued_by_source + lease.period


def grid(skew=2, period=16, bound=3):
    """All endpoint errors and all delivery delays through the last possible use."""
    n = allowed_total = bad_naive = excluded = 0
    last = -1
    naive = -1
    universal = []
    for delay in range(period + 2*skew + bound + 1):
        every = True
        for es in range(-skew, skew+1):
            lease = Lease(0, "version1", es, period)  # true issuance at time 0
            for ec in range(-skew, skew+1):
                now = delay + ec
                safe = allowed(lease, 0, "version1", now, skew, bound)
                if not safe:
                    every = False
                for service in range(bound+1):
                    n += 1
                    effect = delay + service
                    if safe:
                        allowed_total += 1
                        assert effect < period
                        last = max(last, effect)
                    elif effect < period:
                        excluded += 1
                    if now < lease.issued_by_source + period:
                        bad_naive += int(effect >= period)
                        naive = max(naive, effect)
        if every:
            universal.append(delay)
    assert universal == list(range(max(period - 4*skew - bound, 0)))
    assert last == period - 1 and naive == period - 1 + 2*skew + bound
    return dict(skew=skew, period=period, operation_bound=bound, trials=n,
                latest_effect=last, accepted=allowed_total, naive_late=bad_naive,
                naive_latest_effect=naive, conservative_refusals=excluded,
                all_offsets_allowed_at=universal)


def study():
    lease = Lease(4, "version1", 0, 16)
    assert not allowed(lease, 5, "version1", 0, 2, 3)
    assert not allowed(lease, 4, "version2", 0, 2, 3)
    # The stricter comparison matters at equality. Worst-case duration, latest
    # source clock offset and earliest consumer offset attain the cutoff.
    assert not allowed(Lease(4, "version1", 2, 16), 4, "version1", 13-2, 2, 3)
    return [grid(), grid(2, 11, 3), grid(0, 16, 0)]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    print(json.dumps(study(), sort_keys=True, indent=2))
