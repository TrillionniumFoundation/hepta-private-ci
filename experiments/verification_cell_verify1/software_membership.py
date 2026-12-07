"""Exact finite workload membership, with no effect or model-update authority.

These probes concern a registered set, not semantic out-of-distribution risk.
Neither registration nor membership testing executes any candidate program.
"""

import argparse
import copy
import json
from pathlib import Path

from .model_protocol import canonical, digest, file_sha
from .software_action import load_workload
from .software_backend import software_messages


def contains(workload, episode_id, candidate_id, view):
    try:
        software_messages(view, "neutral")
    except (KeyError, TypeError, ValueError):
        return False
    episodes = [row for row in workload["episodes"] if row["episode_id"] == episode_id]
    if len(episodes) != 1:
        return False
    episode = episodes[0]
    cases = [row for row in episode["public_request"]["candidates"] if row["candidate_id"] == candidate_id]
    private = episode["private_cases"].get(candidate_id)
    return bool(len(cases) == 1 and private is not None and cases[0]["view"] == view == private["public"]
                and private["task_id"] == digest(view))


def probe(path, expected_sha, output):
    workload = load_workload(path, expected_sha)
    records = []
    for episode in workload["episodes"]:
        for candidate in episode["public_request"]["candidates"]:
            base = dict(episode_id=episode["episode_id"], candidate_id=candidate["candidate_id"], view=candidate["view"])
            variants = [("registered", True, copy.deepcopy(base))]
            for name in ("episode", "candidate", "source", "specification", "context"):
                changed = copy.deepcopy(base)
                if name in ("episode", "candidate"):
                    changed[name+"_id"] += "/unregistered"
                elif name == "context":
                    changed["view"][name] = "text" if changed["view"][name] != "text" else "numeric"
                else:
                    changed["view"][name] += "\n# distinct unregistered observation"
                variants.append((name+"_substitution", False, changed))
            for kind, expected, values in variants:
                observed = contains(workload, **values)
                records.append(dict(kind=kind, expected_member=expected, observed_member=observed,
                                    probe_sha256=digest(values), probe=values))
    positives = [row for row in records if row["expected_member"]]
    negatives = [row for row in records if not row["expected_member"]]
    result = dict(schema="hepta.finite-workload-membership.v1", workload_sha256=expected_sha,
        source_sha256={name: file_sha(Path(__file__).with_name(name)) for name in
                       ("software_membership.py", "software_action.py", "software_backend.py", "software_tasks.py", "model_protocol.py")},
        membership=dict(positive_tested=len(positives), negative_tested=len(negatives),
                        false_rejects=sum(not row["observed_member"] for row in positives),
                        false_accepts=sum(row["observed_member"] for row in negatives)),
        outcomes_observed=0, programs_executed=0, grants_any_authority=False,
        semantic_ood=dict(status="NOT_MEASURED", measured_false_acceptance_ppm=None),
        scope="exact declared registry membership; semantically equivalent but unregistered code is deliberately outside this support",
        records=records)
    with Path(output).open("x") as stream:
        stream.write(canonical(result)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workload")
    parser.add_argument("expected_sha")
    parser.add_argument("output")
    args = parser.parse_args()
    result = probe(args.workload, args.expected_sha, args.output)
    print(json.dumps(dict(membership=result["membership"], programs_executed=result["programs_executed"],
                         report_sha256=file_sha(args.output), semantic_ood=result["semantic_ood"])))
