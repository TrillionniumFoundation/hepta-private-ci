"""Raw-source interventions rebuild the complete observation-to-decision pipeline."""
from experiment import MODES, Operations, Scalar, availability, generate, replay


def qualify(functions):
    records, equivalents, extra_missing = [], 0, 0
    calls = {"native": 0, "scalar": 0}

    def execute(values, series, mode, native=True):
        operations = Operations(functions) if native else Scalar()
        result = replay(values, series, mode, operations)
        calls["native" if native else "scalar"] += operations.calls
        return result

    for series in range(2):
        values = generate(series, 48)
        for mode in MODES:
            base = execute(values, series, mode)
            assert base == execute(values, series, mode, False)
            equivalents += 1
            times, labels = availability(series, 48, mode)
            indices = [6, 17, 31]
            missing = [i for i in range(1, 48) if times[i] is None]
            if mode == "mixed" and missing:
                indices += [missing[0]]
                extra_missing += 1
            for index in indices:
                changed = values.copy()
                changed[index] += 1000
                _, rows = execute(changed, series, mode)
                paths = [t for t in (times[index], labels[index], labels[index + 1])
                         if t is not None]
                before = min(paths) if paths else 10**9
                assert not paths or before == times[index]
                prefix = sum(row["tick"] < before for row in rows)
                assert base[1][:prefix] == rows[:prefix]
                if times[index] is None:
                    assert labels[index] is None and labels[index + 1] is None
                    assert base[1] == rows
                records.append(dict(series=series, mode=mode, source=index,
                    visible_at=times[index], earliest_information_at=min(paths) if paths else None,
                    unchanged_prefix=prefix,
                    decisions_changed=sum(a["action"] != b["action"]
                        for a, b in zip(base[1][prefix:], rows[prefix:], strict=True)),
                    vote_rows_changed=sum(a["votes"] != b["votes"]
                        for a, b in zip(base[1][prefix:], rows[prefix:], strict=True))))
    assert sum(r["decisions_changed"] for r in records) > 0
    assert extra_missing == 2
    return dict(native_scalar_trajectories=equivalents, operation_calls=calls, raw_interventions=records,
                extra_missing_interventions=extra_missing)
