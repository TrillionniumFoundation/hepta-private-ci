"""Verify saved endpoint logits, source/weight seals, channel features and paired effects."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp


ARMS = ("credit_loss", "american_put", "off")
PAIRS = (("american_put", "credit_loss"), ("american_put", "off"), ("credit_loss", "off"))
SEEDS = (71, 137, 263)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def geometry(train, held, y, risk):
    train = train.astype(np.float64)
    held = held.astype(np.float64)
    risk = risk.astype(np.float64)
    z = (held-train.mean(0)) / np.maximum(train.std(0), 1e-6)
    z -= z.mean(0)
    eigen = np.linalg.svd(z, compute_uv=False)**2
    total = eigen.sum()
    numerator = sum(np.sum(y==c) * np.dot(z[y==c].mean(0), z[y==c].mean(0)) for c in range(10))
    return {"held_participation_ratio": total**2/np.dot(eigen,eigen) if total else 0.0,
            "held_between_digit_scatter_share": numerator/total if total else 0.0,
            "held_risk_mean": risk.mean(), "held_risk_rms": np.sqrt(np.mean(risk**2)),
            "held_risk_peak_absolute": np.max(np.abs(risk))}


def audit(directories):
    records, comparisons, checks = [], [], []
    for seed, root in zip(SEEDS, directories):
        r = json.loads((root/"result.json").read_text())
        seals = json.loads((root/"pre_held_seal.json").read_text())
        assert r["seed"] == seed and r["indices_file_sha256"] == sha(root/"training_ids.npy")
        ids = np.load(root/"training_ids.npy", allow_pickle=False)
        assert np.array_equal(ids, np.random.default_rng(seed + 10000).integers(0, 6600, (48,24), dtype=np.int64))
        assert len(np.unique(ids)) == r["unique_training_records"]
        initial = r["arms"]["credit_loss"]["initial_parameters"]
        hits, losses = {}, {}
        for arm in ARMS:
            a = r["arms"][arm]
            assert a["initial_parameters"] == initial
            if a["status"] != "COMPLETE":
                records.append({"seed":seed,"arm":arm,"status":a["status"]})
                continue
            weights, pred_file, feat_file = root/(arm+".pt"),root/(arm+"_held.npz"),root/(arm+"_features.npz")
            assert sha(weights) == a["weights_sha256"] == seals[arm]["weights_sha256"]
            assert sha(pred_file) == a["prediction_sha256"] and sha(feat_file) == a["features_sha256"]
            with np.load(pred_file, allow_pickle=False) as p:
                labels, logits = p["label"], p["logits"]
                assert np.array_equal(labels,np.repeat(np.arange(10),220))
                assert np.array_equal(logits.argmax(1),p["predicted"])
                assert hashlib.sha256(logits.tobytes()).hexdigest() == a["held_logits_raw_sha256"]
                hits[arm] = logits.argmax(1) == labels
                losses[arm] = logsumexp(logits.astype(np.float64),axis=1) - logits[np.arange(len(labels)),labels].astype(np.float64)
            with np.load(feat_file, allow_pickle=False) as f:
                observed = geometry(f["training"],f["held"],labels,f["held_risk"])
                assert np.allclose(f["held"][:,-6:],f["held_risk"]/20,rtol=1e-6,atol=1e-7)
            assert all(abs(v-a["geometry"][k]) <= 2e-9 * max(1,abs(v)) for k,v in observed.items())
            assert abs(a["accuracy"]-hits[arm].mean())<2e-15 and abs(a["nll"]-losses[arm].mean())<1e-10
            assert a["per_class_correct"] == hits[arm].reshape(10,220).sum(1).tolist()
            if arm == "off":
                assert observed["held_risk_peak_absolute"] == 0.0
            records.append({"seed":seed,"arm":arm,"status":a["status"],"correct":int(hits[arm].sum()),
                "accuracy":a["accuracy"],"nll":a["nll"],"geometry":observed,"full_arm_seconds":a["charged_with_corpus_seconds"],
                "fit_seconds":a["fit_seconds"],"per_class_correct":a["per_class_correct"],
                "mfcc_delta":float(hits[arm].mean()-r["history"]["previous_correct_on_same_labels"]["mfcc_ridge"]/2200),
                "macroscopic_quote_table":a["initial_quote_tables"].get("cells.0.loss_quotes")})
        for a,b in PAIRS:
            if a in hits and b in hits:
                dif = hits[a].astype(np.int32)-hits[b].astype(np.int32)
                entry = {"seed":seed,"pair":a+"-"+b,"accuracy_delta":dif.mean(),"nll_delta":(losses[a]-losses[b]).mean(),
                         "a_only":int((dif>0).sum()),"b_only":int((dif<0).sum()),"digit_delta":dif.reshape(10,220).mean(1).tolist()}
                reported = r["paired"][a+"_minus_"+b]
                assert (entry["a_only"],entry["b_only"]) == (reported["a_only"],reported["b_only"])
                assert abs(entry["accuracy_delta"]-reported["accuracy_delta"]) < 1e-15
                comparisons.append(entry)
        ok = all(a in hits for a in ARMS) and all(hits["american_put"].sum() > hits[b].sum()
              and losses["american_put"].mean() <= losses[b].mean() for b in ("off","credit_loss"))
        assert bool(ok)==r["literal_gate_this_seed"]
        checks.append({"seed":seed,"gate":bool(ok),"initial_old_fv":r["history"]["parameter_start_eq"],
                       "original_fv_logits_reproduced":r["history"]["new_credit_bitwise_matches_prior_fv"]})
    return {"rows":records,"comparisons":comparisons,"gates":checks,"registered_three_seed_gate":all(c["gate"] for c in checks)}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories",type=Path,nargs=3)
    print(json.dumps(audit(parser.parse_args().directories),allow_nan=False,indent=2))
