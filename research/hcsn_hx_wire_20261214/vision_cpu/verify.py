"""Validate the returned Flickr8k CPU aggregates without obtaining the data."""
import json
import edits
import retrieve as r
from retrieve import np, metrics, photo_data as ph


def check(result, replay):
    info = result["data"]
    if not (info == replay["data"] and info["images_sha"] == ph.IMAGE_HASH and
            info["captions_sha"] == ph.TEXT_HASH and info["splits"] == [r.N, r.M] and
            info["photo_revision"] == ph.PHOTO_REV and info["text_revision"] == ph.WORDS_REV and
            info["min_phash"] > 6 and info["normalized_duplicates"] == 0 and
            info["shared_sequences"] == 0 and info["per_img"] == 5):
        raise ValueError("source, partition or split mismatch")
    expected = {"bp/"+s for s in r.BP} | {"cca/"+s for s in r.CCA+r.STATIC}
    if set(result["summary"]) != expected or len(result["rows"]) != 56:
        raise ValueError("missing methods")
    np.testing.assert_allclose(result["chance_pct"], np.array(metrics.chance(r.M))*100, atol=1e-6)
    for method in sorted(expected):
        rows = [rec for rec in result["rows"] if rec["name"] == method]
        seeds = r.SEEDS[:1] if method in ("cca/raw_cca","cca/raw_ridge") else r.SEEDS
        if sorted(q["seed"] for q in rows) != sorted(seeds):
            raise ValueError("seed count")
        if method.startswith("bp/") and any(q["params"] != 8744 for q in rows):
            raise ValueError("BP parameter mismatch")
        for rec in rows:
            if not all(np.isfinite(t) and t>0 for t in rec["seconds"]):
                raise ValueError("invalid fit time")
            for key in ("recall","reverse_x","reverse_y"):
                if key not in rec:
                    continue
                m = np.asarray(rec[key]).reshape(2,3)
                if not (((m >= 0) & (m <= 100)).all() and (np.diff(m,axis=1)>=0).all()):
                    raise ValueError("invalid recall")
        point = result["summary"][method]
        np.testing.assert_allclose(point["recall"], np.mean([q["recall"] for q in rows],axis=0),atol=2e-6)
        np.testing.assert_allclose(point["mean"], np.mean(point["recall"]),atol=2e-6)
        if not (0 < point["permutation_p"] <= point["bonf"] <= 1):
            raise ValueError("invalid permutation test")
        np.testing.assert_allclose(point["bonf"],min(1.,point["permutation_p"]*len(expected)),atol=2e-6)
    for pair, (value,lo,hi) in result["differences"].items():
        a,b = pair.split(" minus ")
        np.testing.assert_allclose(value, result["summary"][a]["mean"]-result["summary"][b]["mean"],atol=2e-6)
        if lo > hi:
            raise ValueError("unordered limits")
    edits.validate(replay)
    np.testing.assert_allclose(result["summary"]["cca/raw_ridge"]["recall"],replay["base"],atol=2e-6)


if __name__ == "__main__":
    records = [json.loads((r.HERE/file).read_text()) for file in ("result.json","edits.json")]
    check(*records)
    print("validated 20 methods, 56 fits, 10 row edits and 15 block extensions")
