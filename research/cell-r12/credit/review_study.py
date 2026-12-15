"""Batch review of the eight sealed snapshot sets, retaining incomplete outcomes."""
import argparse
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from analyze import (CONTROLS, MARGIN, NAMES, TASKS, build_books, combine, costs_for,
                     display, load_triplet, summarize)
from accounting import additional_development_bill, audit_bill, price_counts


def development_bill(selection, profile):
    task = selection["task"]
    priced = {name: price_counts(row["cost"], task, profile)
              for name, row in selection["conditions"].items()}
    root = price_counts(selection["root_cost"], task, profile)
    v2 = "physical_root_cost" in selection
    physical = selection["physical_root_cost"] if v2 else selection["root_cost"]
    actual_counts = {k: physical.get(k, 0) for k in NAMES}
    included = F(0)
    for name, row in selection["conditions"].items():
        if v2 and "root_cost_included" not in row:
            raise ValueError("batched selection omitted its included-root accounting")
        copied_root = row.get("root_cost_included", {} if name == "handwritten" else selection["root_cost"])
        included += price_counts(copied_root, task, profile)
        for metric in NAMES:
            difference = row["cost"].get(metric, 0)-copied_root.get(metric, 0)
            if type(difference) is not int or difference < 0:
                raise ValueError("included root exceeds a condition's actual counters")
            actual_counts[metric] += difference
    physical_price = price_counts(physical, task, profile)
    actual = sum(priced.values())-included+physical_price
    assert actual == price_counts(actual_counts, task, profile)
    return dict(standalone=priced, actual_shared_root_total=actual,
                shared_root_cost=root, physical_root_cost=physical_price,
                included_root_copies=included, actual_operation_counts=actual_counts,
                root_accounting="explicit physical executions" if v2 else "single physical root")

def review(entries, delivery="all"):
    all_books, inputs, bills, development, physical_bills = {}, [], {}, {}, {}
    seen = set()
    for entry in entries:
        selection, audit, meta = load_triplet(*(Path(entry[k]) for k in ("selection", "audit", "plan")))
        key = selection["task"], selection["replicate"]
        if key in seen or key[0] not in TASKS or key[1] not in range(4):
            raise ValueError("duplicate or unregistered task/replicate")
        seen.add(key)
        inputs.append(meta)
        books = build_books(selection, audit, meta["engine"], delivery)
        all_books.update(books)
        for profile in ("free", "metered"):
            bill = development_bill(selection, profile)
            bill["additional_physical_attempts"] = additional_development_bill(
                entry.get("additional_development_executions", ()), key[0], profile)
            bill_key = "/".join(map(str, (*key, profile)))
            bills[bill_key] = bill
            physical_bills[bill_key] = audit_bill(audit, profile, meta,
                entry.get("unreported_executions", ()))
            for control in CONTROLS:
                development[(*key, control, profile)] = bill["standalone"]["adaptive"]-bill["standalone"][control]
    individuals, groups = {}, defaultdict(dict)
    for key, (book, source) in sorted(all_books.items()):
        row = summarize(book, source)
        row["extra_development_cost"] = development[key]
        # A payoff horizon assumes that the same frozen comparison continues to
        # apply; it has no guarantee under a changed future environment.
        spent = max(F(0), development[key])+row["bill_upper"]
        horizon = None
        if row["mean_lower"] > MARGIN:
            ratio = spent/row["mean_lower"]
            horizon = (ratio.numerator+ratio.denominator-1)//ratio.denominator
        row["logical_comparison_payback_horizon"] = horizon
        row["payback_scope"] = "single logical comparison; excludes batch and retry overhead"
        individuals["/".join(map(str, key))] = row
        task, replicate, control, profile = key
        groups[(task, control, profile)][replicate] = book
    aggregates = {}
    for key, by_rep in sorted(groups.items()):
        if set(by_rep) == set(range(4)):
            aggregate = combine([by_rep[i] for i in range(4)])
            # Bounds on equal dispatch prefixes use complete four-program rounds.
            aggregate["prefixes"] = [dict(rounds=k, **combine([by_rep[i] for i in range(4)], k))
                                     for k in (8, 16, 32, 64, 128, 256)]
            aggregates["/".join(key)] = aggregate
    counts = dict(snapshot_sets=len(seen), individual_tests=len(individuals), aggregate_tests=len(aggregates),
                  received=sum(len(b.receipts) for (task, rep, control, profile), (b, _) in all_books.items()
                               if profile == "free"),
                  registered=512*11*len(seen), full_eight_snapshot_sets=len(seen) == 8)
    total_bills = {}
    for profile in ("free", "metered"):
        construction = sum((row["actual_shared_root_total"] for key, row in bills.items()
                            if key.endswith("/"+profile)), F(0))
        development_extra_low = sum((row["additional_physical_attempts"]["physical_cost_lower"]
            for key, row in bills.items() if key.endswith("/"+profile)), F(0))
        development_extra_high = sum((row["additional_physical_attempts"]["physical_cost_upper"]
            for key, row in bills.items() if key.endswith("/"+profile)), F(0))
        lower = sum((row["physical_cost_lower"] for key, row in physical_bills.items()
                     if key.endswith("/"+profile)), F(0))
        upper = sum((row["physical_cost_upper"] for key, row in physical_bills.items()
                     if key.endswith("/"+profile)), F(0))
        finish = sum((row["completion_without_new_failures_upper"] for key, row in physical_bills.items()
                      if key.endswith("/"+profile)), F(0))
        total_bills[profile] = dict(completed_development_artifacts=construction,
            development_lower=construction+development_extra_low,
            development_upper=construction+development_extra_high, audit_lower=lower, audit_upper=upper,
            total_lower=construction+development_extra_low+lower,
            total_upper=construction+development_extra_high+upper,
            completion_without_new_failures_upper=construction+development_extra_high+finish,
            bound_scope="supplied attempts plus explicit unreported job records",
            requires_complete_started_job_inventory=True)
    for key, row in individuals.items():
        profile = key.rsplit("/", 1)[1]
        study_cost = total_bills[profile]["completion_without_new_failures_upper"]
        horizon = None
        if counts["full_eight_snapshot_sets"] and row["mean_lower"] > MARGIN:
            ratio = study_cost/row["mean_lower"]
            horizon = (ratio.numerator+ratio.denominator-1)//ratio.denominator
        row["whole_study_payback_horizon_if_stationary_and_no_future_retry_cost"] = horizon
        row["deployment_total_net_gain_established"] = False
    return dict(delivery=delivery, margin=MARGIN, alpha_per_test=F(1, 8800), inputs=inputs,
                total_study_cost_bounds=total_bills,
                counts=counts, development_costs=bills, physical_audit_costs=physical_bills,
                individuals=individuals, aggregates=aggregates,
                utility_scope="220 tests concern one logical episode; retries are additional physical costs",
                payback_is_conditional_expectation_not_realized_profit=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--delivery", choices=("all", "drop_one_in_twenty", "positive_first"), default="all")
    args = parser.parse_args()
    rows = json.loads(args.inputs.read_text())
    if not isinstance(rows, list) or not 1 <= len(rows) <= 8:
        raise ValueError("supply the available sealed task/replicate triples")
    result = review(rows, args.delivery)
    args.output.write_text(json.dumps(display(result), sort_keys=True, indent=2)+"\n")
    print(json.dumps(result["counts"], sort_keys=True))
