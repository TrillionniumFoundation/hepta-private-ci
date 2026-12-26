"""Post-completion query acceleration using only original record references."""
from types import MappingProxyType


def build_index(frontiers, ledger, trace):
    indexes, certificates = {}, {}
    for node_id, rows in frontiers.items():
        trace.emit("before_completed_index", node=node_id, full_records=len(rows))
        kept, removed = [], {}
        for candidate in sorted(rows, key=lambda r: (-r.utility, r.ordinal)):
            representative = None
            for prior in kept:
                ledger["index_comparisons"] += 1
                if prior.law_ids != candidate.law_ids:
                    raise AssertionError("An index crossed the exact history law coordinates")
                if (prior.max_work <= candidate.max_work
                        and all(a <= b for a, b in zip(prior.moments, candidate.moments))):
                    representative = prior
                    break
            if representative is None:
                kept.append(candidate)
            else:
                removed[candidate.ordinal] = representative.ordinal
        indexes[node_id] = tuple(sorted(kept, key=lambda r: r.ordinal))
        certificates[node_id] = MappingProxyType(removed)
        ledger["index_records_retained"] += len(kept)
        ledger["index_records_omitted"] += len(removed)
        trace.emit("completed_index", node=node_id, retained=tuple(r.ordinal for r in indexes[node_id]),
                   omitted_to_retained=removed, ledger=dict(ledger))
    return MappingProxyType(indexes), MappingProxyType(certificates)


def best(index, node_id, ids, bounds, cap, minimum_utility=None):
    choices = [r for r in index.get(node_id, ()) if r.law_ids == ids and r.max_work <= cap
               and all(v <= b for v, b in zip(r.moments, bounds))
               and (minimum_utility is None or r.utility >= minimum_utility)]
    return min(choices, key=lambda r: (-r.utility, r.ordinal)) if choices else None
