"""Post-lock finite decision bounds. No simulator access or individual task inputs."""
from itertools import product
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def frontier(bits, copies):
    """The proposal is fixed after receiving at most 2**bits different symbols."""
    states = range(4)
    rows = set()
    for guesses in product(states, repeat=len(states)):
        if len(set(guesses)) > 1 << bits:
            continue
        exact = deleted = partial = strict = 0
        for required, proposal in enumerate(guesses):
            after = required & proposal
            exact += int(proposal == required)
            deleted += (proposal ^ after).bit_count()
            partial += int(after == required)
            strict += int((proposal if after == proposal else 0) == required)
        rows.add((exact*copies, deleted*copies, partial*copies, strict*copies))

    def better(a, b):
        return a[:3] != b[:3] and a[0] >= b[0] and a[1] <= b[1] and a[2] >= b[2]

    best = sorted({r[:3] for r in rows if not any(better(t, r) for t in rows)})
    return dict(exact=max(a for a, *_ in rows), strict=max(s for *_, s in rows),
                min_deleted_all=min(d for _, d, p, _ in rows if p == len(states)*copies),
                nondominated=[dict(exact=a, deleted=d, after=p) for a, d, p in best])


def summary():
    public = json.loads((HERE.parent/"transfer"/"audit.json").read_text())
    multiplicity = public["speed_counts"]
    if len(multiplicity) != 4 or len(set(multiplicity)) != 1:
        raise ValueError("Requires four equally frequent action sets")
    return {str(bits): frontier(bits, multiplicity[0]) for bits in range(3)}


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
