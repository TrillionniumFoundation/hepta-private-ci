"""Replay the archived 71-account comparison through Chain's actual V2 SQLite owner."""
import argparse
import csv
from fractions import Fraction as Q
import io
import json
from pathlib import Path
import tempfile

from family_replay import audit, digest, encode, inventory, require, wire
from verify_chain import CAP, PINS, chain_source, h

DESIGN = "0b3278d576cecbbe6fdbae2030fecfc3efb4f60cf8db35b7cfdea1c22682e9df"
FIELDS = "cluster_id parent_loss candidate_loss parent_cost candidate_cost".split()
N = 71


def evaluate(chain, folder, root):
    require(digest((folder / "design.md").read_bytes()) == DESIGN, "design changed")
    script = digest((folder / "replay.py").read_bytes())
    chain.create_mixture_namespace(root, dict(
        schema=chain.ALLOCATION_SCHEMA, declared_owner_scope_sha256=h("R14 archived simulation"),
        allocation_id_sha256=h("R14 first comparison"), alpha=wire(CAP)))
    family = inventory([root], CAP)[0]
    db = chain.MixtureEvidenceLedger(root / "ledger.sqlite3")
    changes, ceiling = [], Q(1)
    try:
        trial = db.reserve(chain.MixtureTerms(
            h("pooled/" + script), h("domain/" + script), DESIGN,
            h("one-minus-reward-plus-capped-turns/" + DESIGN),
            cost_weight=Q(1), cost_cap=Q(1, 4), net_margin=Q(0),
            minimum_clusters=N, maximum_clusters=N))
        raw = (folder / "paired.csv").read_bytes()
        require(digest(raw) == "88388200492251b0401157914bf60c1f4869c9b40fb593d7f9c719e5a3976fdf",
                "archived comparison changed")
        reader = csv.DictReader(io.StringIO(raw.decode()))
        require(reader.fieldnames == FIELDS, "paired CSV header")
        for ordinal, row in enumerate(reader, 1):
            identity = row["cluster_id"]
            require(identity and None not in row, "account")
            cid, member = h("cluster/" + identity), h("panel/" + identity)
            require(db.commit_cluster(trial, cid, (member,)) == ordinal, "account repeated")
            values = [Q(row[field]) for field in FIELDS[1:]]
            measurement = chain.Measurement(member, *(chain.Interval(x, x) for x in values))
            obs = db.complete_cluster(trial, cid, (measurement,))
            p, c, pc, cc = values
            changes.append(p - c + pc - cc)
            ceiling *= 1 + max(changes[-1], 0) * Q(2, 5)
        require(len(changes) == N, "all accounts required")
    finally:
        db.close()
    result = audit([root], CAP, family)
    repeat = audit([root], CAP, family, result["checkpoint_sha256"])
    require(repeat["checkpoint_compared"] and result["clusters"] == result["members"] == N,
            "archived ledger")
    checked = result["observations"][0]["trials"][0]
    require(checked["conditional_status"] == obs["conditional_status"]
            and checked["trial_sha256"] == trial and checked["alpha"] == wire(Q(1, 40)),
            "trial disagreement")
    a, b = obs["exact_wealth"]
    wealth = Q(int(a, 16), int(b, 16))
    require(wealth <= ceiling, "capital ceiling")
    return dict(schema="hepta-r14-archived-pair-chain-v2", scope="offline simulator replay",
                chain_sources=PINS, design_sha256=DESIGN, replay_sha256=script,
                paired_sha256=digest(raw), trial=checked, alpha="1/40", threshold=40,
                net_mean=str(sum(changes) / N), net_mean_decimal=float(sum(changes) / N),
                positive=sum(x > 0 for x in changes), negative=sum(x < 0 for x in changes),
                tied=changes.count(0), wealth=float(wealth), pathwise_upper=float(ceiling),
                upper_below_threshold=ceiling < 40, original_observation_sha256=h(encode(obs)),
                independent_replay=True, local_checkpoint_compared=True,
                blind=False, full_cost_verified=False, useful_work_authorized=False,
                settlement_authorized=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chain", type=Path)
    parser.add_argument("--outcome", type=Path, default=Path(__file__).resolve().parents[1] / "outcome")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        result = evaluate(chain_source(args.chain), args.outcome, Path(temp).resolve() / "trial")
    print(json.dumps(result, sort_keys=True, indent=2))
