"""Saved-record aggregation; sign mirrors are one independent statistical unit."""
import math


def aggregate(records, protocol):
    families = [entry[0] for entry in protocol["scenarios"]]
    expected_pairs = protocol["independent_pairs_per_family"]
    grouped = {name: {} for name in families}
    names = set(records[0]["scores"])
    for row in records:
        if row["family"] not in grouped or type(row["mirror"]) is not int or row["mirror"] not in (-1, 1):
            raise ValueError("unknown family or mirror")
        index = families.index(row["family"])
        if type(row["pair"]) is not int or type(row["seed"]) is not int:
            raise ValueError("integer seed and pair required")
        expected_seed = protocol["seed_base"] + index*100000 + row["pair"]
        if (row["seed"] != expected_seed or type(row["label"]) is not int
                or row["label"] not in (-1, 1) or not isinstance(row["observations"], str)
                or not row["observations"] or set(row["observations"]) - {"+", "-"}
                or len(row["observations"]) != protocol["scenarios"][index][1][-1][0]):
            raise ValueError("record does not satisfy frozen generator contract")
        if (set(row["scores"]) != names or set(row["prequential_log_loss"]) != names
                or not all(math.isfinite(x) for x in row["scores"].values())
                or not all(math.isfinite(x) and x >= 0 for x in row["prequential_log_loss"].values())):
            raise ValueError("complete finite actor records required")
        pair = grouped[row["family"]].setdefault(row["pair"], {})
        if row["mirror"] in pair:
            raise ValueError("duplicate independent-unit member")
        pair[row["mirror"]] = row
    counts, loss, details, deltas = {}, {}, {}, {}
    alpha_each = .05 / (len(families)+1)
    overall_differences = []
    for family, pairs in grouped.items():
        if set(pairs) != set(range(expected_pairs)):
            raise ValueError("incomplete independent units")
        count, nll = dict.fromkeys(names, 0), dict.fromkeys(names, 0.)
        repairs = regressions = 0
        differences = []
        for pair in pairs.values():
            if set(pair) != {-1, 1}:
                raise ValueError("incomplete mirror pair")
            a, b = pair[1], pair[-1]
            if (a["seed"] != b["seed"] or a["label"] != -b["label"]
                    or b["observations"] != a["observations"].translate(str.maketrans("+-", "-+"))):
                raise ValueError("mirror dependency identity mismatch")
            difference = 0.
            for row in pair.values():
                correct = {name: (1 if score > 0 else -1) == row["label"]
                           for name, score in row["scores"].items()}
                for name in names:
                    count[name] += int(correct[name])
                    nll[name] += row["prequential_log_loss"][name] / len(row["observations"])
                repairs += int(correct["regime"] and not correct["base"])
                regressions += int(correct["base"] and not correct["regime"])
                difference += (int(correct["regime"])-int(correct["base"])) / 2
            differences.append(difference)
        denominator = 2*len(pairs)
        counts[family] = count
        loss[family] = {name: value/denominator for name, value in nll.items()}
        mean_difference = sum(differences)/len(differences)
        radius = math.sqrt(2*math.log(1/alpha_each)/len(differences))
        deltas[family] = 100*(count["regime"]-count["hcsn_fast"])/denominator
        details[family] = dict(independent_pairs=len(pairs), denominator=denominator,
            repairs_records=repairs, regressions_records=regressions,
            paired_mean_delta_vs_base=mean_difference,
            one_sided_lower_delta=max(-1., mean_difference-radius),
            one_sided_radius=radius, alpha=alpha_each)
        overall_differences.extend(differences)
    old_gate = all(deltas[f] >= (5 if f.startswith("static") else -2) for f in families[:6])
    new_gate = all(details[f]["paired_mean_delta_vs_base"] >= -.02 for f in families[6:])
    new_nll_gain = sum(loss[f]["base"]-loss[f]["regime"] for f in families[6:]) / 4
    new_accuracy_gain = sum(details[f]["paired_mean_delta_vs_base"] for f in families[6:]) / 4
    novel_gate = new_nll_gain > 0 and new_accuracy_gain >= 0
    overall_mean = sum(overall_differences)/len(overall_differences)
    overall_radius = math.sqrt(2*math.log(1/alpha_each)/len(overall_differences))
    overall_lower = max(-1., overall_mean-overall_radius)
    statistical_gate = (old_gate and new_gate and novel_gate and overall_lower > 0
                        and all(v["one_sided_lower_delta"] >= -.02 for v in details.values()))
    return dict(schema="hepta.regime-belief-result.v1", status="completed",
        records=len(records), independent_pairs=len(overall_differences),
        counts_by_family=counts, mean_per_observation_nll_by_family=loss,
        changes_pp_vs_hcsn_fast=deltas, paired_family_details=details,
        novel_mean_nll_gain=new_nll_gain, novel_mean_accuracy_gain=new_accuracy_gain,
        old_six_family_finite_gate=old_gate, new_four_family_finite_gate=new_gate,
        novel_gain_finite_gate=novel_gate, all_finite_gates=old_gate and new_gate and novel_gate,
        overall_paired_mean_delta_vs_base=overall_mean, overall_one_sided_lower=overall_lower,
        simultaneous_alpha=.05, statistical_adoption_gate=statistical_gate,
        promotion_eligible=protocol["promotion_eligible"])
