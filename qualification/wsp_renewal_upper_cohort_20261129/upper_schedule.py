"""Pure expansion of supplied seed bytes; never draw entropy or build a graph."""
import numpy as np
import paired_world as P
import public_sampling as S
import upper_cohort as U

NAMESPACE = "hepta-fixed-b-upper-fresh-20261129-v1"
STRATA = ((11, "IID"), (11, "OOD"), (23, "IID"), (23, "OOD"))
COUNT, SEED_BYTES, TABLE_CAP = 512, 32, 4 << 20


def hex_sha(value):
    return type(value) is str and len(value) == 64 and not set(value) - set("0123456789abcdef")


def sampler_domain(name):
    source = P.DOMAINS[name]
    keys = {"durations": "duration", "drives": "drive", "reliabilities": "reliability",
            "prices": "read_price", "delays": "read_delay"}
    return dict({key: source[value] for key, value in keys.items()},
        **{key: source[key] for key in ("latency_price", "repair_price", "failure_probability")})


def build_table(entropy, history_raw, history_pin, cohort_sha256, schedule_fields,
                rows, work, budget=lambda: None):
    """Caller-owned rows retain all returned schedules, even rejected ones.

    Supplied source/history/cohort pins and entropy freshness remain conditional.
    The outer must freeze their authority and durably seal all output before any
    graph, hidden or head call. No retry, replacement or new random draw occurs.
    """
    U.tick(work, budget, "tables_attempted")
    if type(rows) is not list or rows:
        raise ValueError("empty caller-owned schedule prefix required; no resume")
    if type(entropy) is not bytes or len(entropy) != len(STRATA) * COUNT * SEED_BYTES:
        raise ValueError("one complete supplied65536-byte seed table required")
    if not hex_sha(cohort_sha256) or np.__version__ != "2.3.5":
        raise ValueError("fixed cohort digest and original NumPy2.3.5 required")
    if (type(schedule_fields) not in (list, tuple) or not schedule_fields
            or len(schedule_fields) > 32 or len(set(schedule_fields)) != len(schedule_fields)
            or any(type(k) is not str or len(k) > 128 for k in schedule_fields)):
        raise ValueError("authenticated original schedule fields required")
    history = U.decode(U.bound(history_raw, history_pin, work, budget, "4276 history", 1 << 20))
    if (type(history) is not list or len(history) != 4276 or history != sorted(history)
            or len(set(history)) != 4276 or any(not hex_sha(v) for v in history)):
        raise ValueError("complete sorted4276 historical union required")
    seen = set(history)
    for fit, domain in STRATA:
        for index in range(COUNT):
            ordinal = len(rows)
            offset = ordinal * SEED_BYTES
            seed = entropy[offset:offset + SEED_BYTES]
            U.tick(work, budget, "pcg64_initializations_attempted")
            rng = np.random.Generator(np.random.PCG64(int.from_bytes(seed, "little")))
            work["pcg64_initializations_completed"] = work.get("pcg64_initializations_completed", 0) + 1
            identifier = NAMESPACE + "/" + str(fit) + "/" + domain + "/" + str(index)
            U.tick(work, budget, "public_samplers_attempted")
            public = S.public_world(rng, sampler_domain(domain), (.125, .375, .75), identifier)
            work["public_samplers_completed"] = work.get("public_samplers_completed", 0) + 1
            row = dict(ordinal=ordinal, fit=fit, domain=domain, index=index, seed_offset=offset,
                seed_sha256=U.digest(seed), public=public, status="PENDING_VALIDATION")
            rows.append(row)
            P.public_contract(public, domain)
            fingerprint = U.digest(U.canonical({key: public[key] for key in schedule_fields}))
            row["fingerprint"] = fingerprint
            work["fingerprints_completed"] = work.get("fingerprints_completed", 0) + 1
            if fingerprint in seen:
                row["status"] = "HISTORY_OR_WITHIN_DRAW_COLLISION"
                work["collisions"] = work.get("collisions", 0) + 1
                raise ValueError("whole draw rejected: no resampling or schedule replacement")
            seen.add(fingerprint)
            row["status"] = "FRESHNESS_CONDITIONAL_ON_SUPPLIED_HISTORY"
            budget()
    table = dict(schema="hepta-fixed-upper-all-schedules-v1", namespace=NAMESPACE,
        cohort_sha256=cohort_sha256, history_sha256=history_pin["sha256"], history_count=4276,
        entropy_sha256=U.digest(entropy), entropy_bytes=len(entropy),
        schedule_fields=list(schedule_fields), strata=[dict(fit=f, domain=d, n=COUNT) for f, d in STRATA],
        cases=rows)
    payload = U.canonical(table) + b"\n"
    work["schedule_table_bytes_serialized"] = len(payload)
    if len(payload) > TABLE_CAP:
        raise ValueError("bounded complete schedule table; preserve prefix and do not shorten")
    partitions = []
    for i, (fit, domain) in enumerate(STRATA):
        part = U.canonical(rows[i * COUNT:(i + 1) * COUNT]) + b"\n"
        seeds = entropy[i * COUNT * SEED_BYTES:(i + 1) * COUNT * SEED_BYTES]
        partitions.append(dict(fit=fit, domain=domain, n=COUNT,
            seed_table_sha256=U.digest(seeds), seed_table_bytes=len(seeds),
            schedule_rows_sha256=U.digest(part), schedule_rows_bytes=len(part)))
    report = dict(schema="hepta-fixed-upper-schedule-expansion-pure-v1",
        cohort_sha256=cohort_sha256, entropy_sha256=table["entropy_sha256"],
        history_sha256=history_pin["sha256"], table_bytes=len(payload), table_sha256=U.digest(payload),
        partitions=partitions, total_schedules=len(rows), actual_entropy_draws=0,
        source_and_cohort_authority_authenticated=False, provided_entropy_freshness_authenticated=False,
        all_schedules_durably_sealed=False, graph_builds=0, model_calls=0,
        candidate_selection=False, statistical_claim_eligible=False)
    U.canonical(report); budget()
    work["tables_completed"] = work.get("tables_completed", 0) + 1
    return report, payload
