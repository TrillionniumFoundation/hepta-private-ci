"""One fully declared proposal from all18 FIT blocks; never a feasibility gate."""

import argparse
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from admission import inventory, read, require, sha, write


def main():
    parser = argparse.ArgumentParser()
    for name in ("rr-source", "freeze", "blocks", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        setattr(args, name, value.resolve())
    sys.path.insert(0, str(args.rr_source))
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root))
    from evidence_readback import evaluation_rows, frozen_read
    from study_plan import protocol, runs
    p = protocol()
    frozen = frozen_read(args.freeze, root)
    mapping = read(args.blocks)
    for path in (root, args.rr_source, args.freeze, args.blocks, *map(Path, mapping.values())):
        require(not args.output.is_relative_to(path) and not path.is_relative_to(args.output), "Selection overlaps immutable evidence")
    rows, receipts = evaluation_rows(mapping, "FIT", p, frozen, sha(args.freeze / "FROZEN.json"))
    order = [run["run_id"] for run in runs(p)]
    summaries = {name: {key: math.fsum(row[key] for row in values) / len(values)
                        for key in ("ndu_J", "joint", "marginal", "joint_sampled_text")}
                 for name, values in rows.items()}
    eligible = [name for name in order if summaries[name]["joint"] <= p["risk_cap"]]
    if eligible:
        chosen = min(eligible, key=lambda name: (summaries[name]["ndu_J"], summaries[name]["joint"], order.index(name)))
        rule = "minimum_J_among_empirically_risk_eligible"
    else:
        chosen = min(order, key=lambda name: (summaries[name]["joint"], summaries[name]["ndu_J"], order.index(name)))
        rule = "no_empirically_eligible_candidate_minimum_risk_proposal_only"
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "SELECTION.json", {"status": "complete_registered_FIT_selection_before_confirmation",
          "source_pins": frozen["source_pins"], "freeze_sha256": sha(args.freeze / "FROZEN.json"),
          "all_nine_endpoints_retained": True, "FIT_blocks": receipts, "all_endpoint_FIT_means": summaries,
          "eligible_candidate_ids": eligible, "chosen_candidate": chosen, "selection_rule_taken": rule,
          "chosen_model_sha256": frozen["endpoints"][chosen]["model_sha256"],
          "confirmation_results_read": False, "feasibility_or_improvement_certified": False,
          "candidate_accepted_or_deployed": False, "subsequent_all9_confirmation_required": True})
    inventory(args.output)


if __name__ == "__main__":
    main()
