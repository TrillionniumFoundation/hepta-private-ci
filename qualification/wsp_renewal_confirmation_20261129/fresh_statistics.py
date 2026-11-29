"""Fixed five-checkpoint paired confirmation summaries; no candidate selection."""
import hashlib
import json
import numpy as np


def summarize(records, fits, arms, namespace, cohort_sha):
    expected = {(fit, domain, index) for fit in fits for domain in ("iid", "ood") for index in range(16)}
    indexed = {(row["fit"], row["domain"], row["index"]): row for row in records}
    if len(records) != 160 or set(indexed) != expected:
        raise ValueError("all160 distinct scheduled outcomes required; partial data cannot aggregate")
    tables, by_fit = {}, {}
    for domain in ("iid", "ood"):
        tables[domain], by_fit[domain] = {}, {}
        for arm in arms:
            values = np.array([[indexed[(fit, domain, i)]["arms"][arm]["utility"]
                                for i in range(16)] for fit in fits], dtype=float)
            if values.shape != (5, 16) or not np.isfinite(values).all():
                raise ValueError("finite complete paired utility table required")
            tables[domain][arm] = values
        for arm in arms:
            delta = tables[domain][arm] - tables[domain]["KEEP"]
            rows = []
            for fit, changes in zip(fits, delta):
                metrics = [indexed[(fit,domain,i)]["arms"][arm] for i in range(16)]
                rows.append(dict(fit=fit, mean_utility=float(tables[domain][arm][fits.index(fit)].mean()),
                    parent_mean_utility=float(tables[domain]["KEEP"][fits.index(fit)].mean()),
                    mean_delta=float(changes.mean()),
                    mechanism_means={name:float(np.mean([row[name] for row in metrics])) for name in (
                        "expense_delta","action_changes","old_occupied_action_changes",
                        "new_reachable_states","occupancy_l1")},
                    worst_world_delta=float(changes.min()), losses_above_point05=int(np.sum(changes < -.05)),
                    original_outcome_gate=None if arm == "KEEP" else
                        bool(changes.mean() > 1e-8 and changes.min() >= -.05),
                    keep_control=arm == "KEEP"))
            by_fit[domain][arm] = dict(per_parent=rows, mean_delta=float(delta.mean()),
                worst_world_delta=float(delta.min()), losses_above_point05=int(np.sum(delta < -.05)))
    raw_summary = {}
    for domain in ("iid", "ood"):
        raw_summary[domain] = {}
        for arm in arms:
            rows = []
            for fit in fits:
                values = [indexed[(fit,domain,i)]["raw_diagnostics"].get(arm) for i in range(16)]
                if any(value is None for value in values):
                    rows.append(dict(fit=fit,status="MISSING_RAW_PREDECLARED",available=sum(v is not None for v in values)))
                    continue
                changes = np.array([value["utility"] for value in values])-tables[domain]["KEEP"][fits.index(fit)]
                if not np.isfinite(changes).all():
                    raise ValueError("nonfinite diagnostic raw outcome")
                rows.append(dict(fit=fit,status="DIAGNOSTIC_ONLY",mean_delta=float(changes.mean()),
                    worst_world_delta=float(changes.min()),losses_above_point05=int(np.sum(changes < -.05)),
                    original_outcome_gate=None if arm=="KEEP" else bool(changes.mean()>1e-8 and changes.min()>=-.05)))
            raw_summary[domain][arm] = rows
    canonical = json.dumps([namespace, cohort_sha, "paired-bootstrap-v1"], sort_keys=True,
                           separators=(",", ":"), allow_nan=False).encode()
    seed = int.from_bytes(hashlib.sha256(canonical).digest(), "big")
    rng = np.random.Generator(np.random.PCG64(seed))
    comparisons = []
    for domain in ("iid", "ood"):
        # The same paired within-fit indices serve the two fixed contrasts.
        indices = rng.integers(0, 16, size=(10000, 5, 16))
        for arm in ("Q147_STRICT_V2", "Q147_ACTIVE_SET"):
            delta = tables[domain][arm] - tables[domain]["BP_Q147"]
            draws = delta[np.arange(5)[None, :, None], indices].mean(axis=(1, 2))
            lower = float(np.quantile(draws, .0125, method="linear"))
            comparisons.append(dict(domain=domain, arm=arm, baseline="BP_Q147",
                observed_mean_difference=float(delta.mean()), per_parent_mean_difference=delta.mean(1).tolist(),
                lower_one_sided_98_75_percent=lower, strictly_positive_lower_bound=lower > 0,
                bootstrap_resamples=10000, method="paired within-fit stratified percentile bootstrap",
                simultaneous_target="Bonferroni4 contrasts at family alpha.05; approximate intervals",
                scope="Conditional on these five fixed checkpoints and own-law schedule domains."))
    return dict(per_fit_domain=by_fit, raw_diagnostics=raw_summary,
        direct_vs_baseline=comparisons, bootstrap_seed=str(seed),
        parent_count=5, worlds_per_parent_domain=16, worlds=160,
        zero_spanning_bound_interpretation="Unresolved; not equivalence, noninferiority or proof of no effect.",
        candidate_reselection=False, production_promotions=0)
