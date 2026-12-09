"""Reprice two preregistered deterministic cost fallbacks from physical paired rows."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import tarfile

METRICS = ("R_U", "R_RB", "W_plugin", "W_RB_plugin", "credits", "text_NLL")
PRICE = (65, 140, 155)
BASE = 4
MASS = F(2617, 6000)
def sha(data):
    return hashlib.sha256(data).hexdigest()

def as_measures(score):
    return {
        "R_U": F(score["R_U"]), "R_RB": F(score["R_RB"]),
        "W_plugin": 1 / F(score["U_plugin"]),
        "W_RB_plugin": 1 / F(score["U_RB_plugin"]),
        "credits": F(score["credits"]), "text_NLL": F(score["text_NLL"])
    }

def guarded_choice(choice):
    if not isinstance(choice, int) or not 0 <= choice < 9:
        raise ValueError("Unknown frozen option")
    return choice if PRICE[choice // 3] <= 140 else BASE

def analyze(archive, output):
    assert sha(archive.read_bytes()) == "ab271e3a12f2ba17f955282ecff34f9d4232b1940dac61b7703367a9a6bf5e74"
    with tarfile.open(archive, "r:xz") as t:
        def read(name):
            return json.load(t.extractfile(name))
        frozen = read("fitted/FROZEN.json")
        parts = [read(f"fresh/group-{r['index']:03}.json") for r in frozen]
        reference = read("fresh/RESULT.json")
        independent = read("independent-complete-v1/RESULT.json")
    assert len(frozen) == len(parts) == len({r["public_sha256"] for r in frozen}) == 410
    assert all(x["public_sha256"] for x in frozen)
    masses = [F(*map(int, r["prior"])) for r in parts]
    assert sum(masses)==MASS
    result = {}
    table = {}
    for arm in ("original", "linear", "gaussian"):
        levels = {k:F(0) for k in METRICS}
        before = {k:F(0) for k in METRICS}
        base = {k:F(0) for k in METRICS}
        counts, weights = Counter(), Counter()
        changes_sq = F(0)
        for f, row, p in zip(frozen, parts, masses, strict=True):
            assert (row['index'], row['mask'], row['fold'], row['choices']) == (f['index'], f['mask'], f['fold'], f['choices'])
            assert row['choices']['original'] == BASE
            proposed = row['choices'][arm]
            chosen = guarded_choice(proposed)
            ref = as_measures(row['scores']['original'])
            cand = as_measures(row['scores'][arm])
            assert cand['credits'] == PRICE[proposed // 3] and ref['credits'] == 140
            chosen_scores = cand if chosen == proposed else ref
            if chosen == BASE:
                assert chosen_scores == ref
            else:
                changes_sq += p*p
                table.setdefault(f['public_sha256'],{})[arm]=chosen
            tag = "expensive_reverted" if proposed!=chosen else "baseline" if chosen==BASE else "deployed_change"
            counts[tag] += 1
            weights[tag] += p
            for key in METRICS:
                levels[key] += p*chosen_scores[key]
                base[key] += p*ref[key]
                before[key] += p*cand[key]
        check = independent['all'][arm] if 'all' in independent and arm in independent['all'] else reference['all']['arms'][arm]
        assert abs(float(before['W_RB_plugin']/MASS) - 1/check['U_RB']) < 2e-14
        assert abs(float(before['R_RB']/MASS) - check['R_RB']) < 2e-14
        diff = {k:levels[k]-base[k] for k in METRICS}
        assert diff['credits']<=0
        # Four risk contrasts (sampled/RB, linear/Gaussian), two tails each.
        # Hoeffding for independent groups; a paired two-draw risk difference has range [-3,3].
        # Round the display width upward and pad score arithmetic conservatively.
        # The physical-to-ideal numerical bridge belongs to the main confirmation study, not this analysis.
        width = 0.0 if changes_sq == 0 else math.nextafter(6*math.sqrt(float(changes_sq)*math.log(160)/2), math.inf)+1e-10
        result[arm] = {
            'out_of_fold_counts':dict(counts),'full_prior_mass_by_decision':{k:str(v) for k,v in weights.items()},
            'retained_410':{**{k:float(v/MASS) for k,v in levels.items()},'U_plugin':float(MASS/levels['W_plugin']),
                            'U_RB_plugin':float(MASS/levels['W_RB_plugin'])},
            'full_560_differences':{k:float(v) for k,v in diff.items()},
            'full_560_expected_cost_exact':str(140+diff['credits']),
            'changed_sum_squares_full_prior':str(changes_sq),
            'joint_95_measured_score_risk_difference':{k:[float(diff[k])-width,float(diff[k])+width] for k in ('R_U','R_RB')}
        }
    deployment={'baseline_option':BASE,'option_outside_table_or_missing_arm':BASE,'public_hash_to_changed_option':table,
                'option_costs':[PRICE[k//3] for k in range(9)]}
    output.mkdir(parents=True,exist_ok=False)
    for name, data in [('DEPLOY.json',deployment),('RESULT.json',{'prior_retained':str(MASS),
            'original_archive_sha256':sha(archive.read_bytes()),'registered_commit':'e44886454f0c53692496f70f907213bf15899124',
            'uncertainty_scope':'Exploratory fixed-rule Hoeffding ranges for measured group risk. The cost rule was registered after the prior aggregate on these held-out draws was known. This is not a prospective confirmation.',
            'unseen_public_or_ineligible_choice':BASE,'eligibility':410,'fallback_for_remaining':150,
            'scored_paths_already_generated':2460,'new_neural_paths':0,'arms':result})]:
        (output/name).write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('output',type=Path)
    opts=parser.parse_args()
    analyze(opts.archive,opts.output)
