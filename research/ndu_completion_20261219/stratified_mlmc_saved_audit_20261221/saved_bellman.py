"""Verify every saved Bellman value by witness and domination; never solve a DP."""
from fractions import Fraction
import gzip
import json

from saved_moments import q, require


def verify_states(args, pins, families, tick):
    plan = pins["plan"]
    costs, maximum = plan["level_costs"], max(plan["budgets"])
    tables = {key: {} for key in families}
    state_count, byte_count = 0, 0
    path = args.run / "science/DP_STATES.jsonl.gz"
    with gzip.open(path, "rb") as stream:
        while True:
            tick()
            raw = stream.readline(plan["maximum_record_bytes"] + 1)
            if not raw:
                break
            byte_count += len(raw)
            require(len(raw) <= plan["maximum_record_bytes"] and raw.endswith(b"\n")
                    and byte_count <= plan["maximum_decompressed_state_bytes"], "Bounded complete saved state line")
            row = json.loads(raw)
            require(set(row) == {"profile", "p", "level", "cost", "allocation", "predecessor_cost", "variance"},
                    "Exact original state schema")
            family, key = (row["profile"], row["p"]), (row["level"], row["cost"])
            require(family in tables and key not in tables[family]
                    and type(key[0]) is int and type(key[1]) is int and -1 <= key[0] <= 4
                    and 0 <= key[1] <= maximum, "Unique existing state key")
            allocation = row["allocation"]
            require(type(allocation) is list and all(type(n) is int and n >= 1 for n in allocation),
                    "Saved positive-integer sample allocation")
            tables[family][key] = dict(variance=q(row["variance"]), allocation=tuple(allocation),
                                      predecessor_cost=row["predecessor_cost"])
            state_count += 1
    require(state_count == plan["saved_states"] == 76035, "All saved states and gzip EOF/CRC consumed")
    expected = {(-1, 0)} | {(level, spent) for level in range(5)
                           for spent in range(sum(costs[:level + 1]), maximum + 1)}
    require(len(expected) == 5069, "Full cost-index domain; no new optimal values are constructed")
    inequalities, reconstructions, family_reports = 0, 0, []
    for family in sorted(tables):
        tick()
        table, levels = tables[family], families[family]["levels"]
        require(set(table) == expected, "Each law contains every reachable exact-cost state and no others")
        require(table[-1, 0] == dict(variance=Fraction(0), allocation=(), predecessor_cost=None), "Saved Bellman base")
        count = 0
        for level in range(5):
            variance, unit_cost = levels[level]["variance"], costs[level]
            # This is only a cache of arithmetic terms, not a table of newly optimized states.
            terms = {n: variance / n for n in range(1, maximum // unit_cost + 1)}
            min_previous = sum(costs[:level])
            for spent in range(sum(costs[:level + 1]), maximum + 1):
                tick()
                row = table[level, spent]
                allocation, value = row["allocation"], row["variance"]
                require(len(allocation) == level + 1 and value >= 0
                        and sum(c * n for c, n in zip(costs, allocation)) == spent
                        and value == sum((levels[j]["variance"] / n for j, n in enumerate(allocation)), Fraction(0)),
                        "Every saved state has its own complete exact allocation reconstruction")
                last = allocation[-1]
                previous_cost = spent - unit_cost * last
                require(type(row["predecessor_cost"]) is int and row["predecessor_cost"] == previous_cost
                        and (level - 1, previous_cost) in table, "Saved predecessor exists at the declared exact cost")
                predecessor = table[level - 1, previous_cost]
                require(allocation[:-1] == predecessor["allocation"]
                        and value == predecessor["variance"] + terms[last], "Selected predecessor is an exact attaining witness")
                # Reverse the producer's old-prefix loop: fix this saved output state and check every legal final n.
                choices = (spent,) if level == 0 else range(1, (spent - min_previous) // unit_cost + 1)
                for n in choices:
                    prefix_cost = spent - unit_cost * n
                    require((level - 1, prefix_cost) in table, "Every enumerated comparison uses a saved reachable prefix")
                    prefix = table[level - 1, prefix_cost]
                    candidate = (prefix["variance"] + terms[n], prefix["allocation"] + (n,))
                    if (value, allocation) > candidate:
                        require(False, "Saved state fails a legal Bellman or lexicographic inequality",
                                dict(profile=family[0], p=family[1], level=level, cost=spent, final_n=n,
                                     saved=(value, allocation), legal_candidate=candidate, prefix_cost=prefix_cost))
                    inequalities += 1
                    count += 1
                    require(inequalities <= plan["maximum_transition_checks"], "Fixed 8M local-comparison limit")
                    if inequalities % 4096 == 0:
                        tick()
                reconstructions += 1
        family_reports.append(dict(profile=family[0], p=family[1], saved_states=len(table),
                                   reconstructed_nonbase_states=len(table) - 1, local_candidate_inequalities=count))
    result = json.loads((args.run / "science/RESULT.json").read_bytes())
    summary = json.loads((args.run / "science/SUMMARY.json").read_bytes())
    require(state_count == result["states"] == summary["states"]
            and inequalities == result["transitions"] == summary["transitions"]
            and byte_count == result["state_json_bytes"] == summary["state_json_bytes"]
            and reconstructions + len(families) == state_count, "Saved state/byte/transition ledgers independently recounted")
    return tables, dict(saved_states_loaded=state_count, saved_states_verified=state_count,
        bases_verified=len(families), allocation_reconstructions=reconstructions,
        legal_candidate_inequalities=inequalities, decompressed_state_bytes=byte_count,
        each_exact_cost_optimal_by_witness_and_induction=True, exact_cost_lexicographic_ties_verified=True,
        newly_solved_dp_tables=0, new_dp_optimum_values=0, families=family_reports)
