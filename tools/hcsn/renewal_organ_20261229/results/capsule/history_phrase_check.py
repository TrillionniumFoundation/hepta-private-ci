"""Verify the preregistered aggregate 12-candidate receipt. No raw inputs."""
import argparse, hashlib, json, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
LOCK = "8d4eff7b329e296345656a251fb7ba77fea26938"
RECEIPT = "32fd6d2c24722def5e38a5e829ab6fab1649f1a2f90cfe210d7a2ea058ff83cd"
TESTS = ("greedy","joint","per_token","clock","subtract","reverse","visual","audio","within_length")


def check(x):
    if not x:
        raise ValueError("aggregate mismatch")


def load(name,digest):
    data = (ROOT/name).read_bytes()
    check(hashlib.sha256(data).hexdigest()==digest)
    return json.loads(data)


def close(x,y):
    check(abs(x-y)<1e-12)


def report():
    phases = load("history_phrase_result.json",RECEIPT)
    groups = load("history_phrase_groups.json","d35280219666fc8449a516d19dec68bc3cf9edc911440a5073722cd350a921b3")
    control = load("history_phrase_control.json","7f94b208f43e459f57747b61ad10f0c86a1494d7a0c290f9eb6d9fd356e2acd3")
    old = load("history_trimodal_stream.json","744f1e98d08cd056899a25abf40166aa0ccfe1a2f8d466ff73f8a24212c39066")
    check(phases["split_sha256"]=="d35280219666fc8449a516d19dec68bc3cf9edc911440a5073722cd350a921b3")
    check(phases["input_sha256"]==groups["input_sha256"]==old["inputs"]["input_sha256"])
    check(phases["commit"]==old["commit"] and phases["archive_sha256"]==old["archive_sha256"])
    check(phases["primary"]=="financial" and phases["batch"]==8)
    check(phases["script_sha256"]==control["script_sha256"] and phases["HIA"]==control["HIA"])
    close(phases["alpha"],.05/9)
    n = groups["groups"]["historical"]["rows"]
    check(phases["items_per_model"]==n==1311 and phases["roles_per_model"]==4)
    check(phases["clock_prefixes"]==1 and phases["candidates_per_model"]==(4*n+1)*12==62940)
    check([groups["groups"][s]["complete_actors"] for s in ("H0","H1")]==[8,8])
    old_models = {q["model"]:q for q in old["autonomous"] if q["selected"]}
    check(len(old_models)==15)
    out = {}
    common = phases["results"]["financial"]["support"]
    for arm,row in phases["results"].items():
        check(row["seed_rows"]==n*3 and row["support"]==common)
        close(row["target_mean_length"],79/12)
        names = []
        for model in row["models"]:
            tag = arm+"-"+str(model["seed"])+"-time60"
            names.append(tag)
            check(arm==model["arm"] and model["weights_sha256"]==old_models[tag]["weights_sha256"])
        check(len(set(names))==len(names)==3)
        old_hits = sum(old_models[name]["metrics"][2]["exact"] for name in names)
        scores = row["methods"]
        check(set(scores)==set(TESTS)|{"direct"} and set(row["contrasts"])==set(TESTS))
        check(scores["clock"]["distinct_per_seed"]==[1]*3)
        close(scores["clock"]["full"],1/12)
        for key,val in scores.items():
            close(val["full"],(val["H0"]+val["H1"])/2)
            check(all(0<=val[nm]<=1 for nm in ("full","H0","H1")))
            if key=="within_length":
                check(val["full"]<=5/12+1e-12)
                continue
            check(0<=val["hits"]<=3*n and len(val["distinct_per_seed"])==3)
            check(key=="greedy" or val["invalid"]==0)
        paired = row["contrasts"]
        for other,stats in paired.items():
            for field in ("full","H0","H1"):
                close(stats[field],scores["direct"][field]-scores[other][field])
            pos,neg,tie = [stats[k] for k in ("wins","losses","ties")]
            check(min(pos,neg,tie)>=0 and pos+neg+tie==16)
            # Independent exact upper tail via the reflected binomial CDF.
            p = sum(math.comb(pos+neg,i) for i in range(neg+1))/(1<<(pos+neg))
            close(stats["p_sign"],p)
            check(stats["passes"]==(p<=.05/9 and stats["H0"]>0 and stats["H1"]>0))
            for subset in ("unseen","singletons"):
                cells = common[subset]["cells"]
                missing = common[subset]["missing"]
                check(cells+missing==192)
                d = scores["direct"]["filtered"][subset]-scores[other]["filtered"][subset]
                close(stats[subset]["observed"],d)
                for term,sgn in (("missing_cell_lower",-1),("missing_cell_upper",1)):
                    close(stats[subset][term],(cells*d+sgn*missing)/192)
        passes = [k for k in TESTS if paired[k]["passes"]]
        out[arm] = dict(actor_phrase_mean={k:v["full"] for k,v in scores.items()},
                        measured_greedy_difference_from_prior=scores["greedy"]["hits"]-old_hits,
                        micro_direct=scores["direct"]["hits"],micro_joint=scores["joint"]["hits"],
                        micro_greedy=scores["greedy"]["hits"],direct_mean_length=scores["direct"]["mean_length"],
                        joint_mean_length=scores["joint"]["mean_length"],directional_passes=passes)
    check(len(out)==5)
    active = set(out["financial"]["directional_passes"])
    claims = dict(gain_over_enumeration_and_single_corrections={"joint","per_token","subtract"}<=active,
                  beyond_length_and_clock={"clock","within_length"}<=active,
                  ordering="reverse" in active,both_modalities={"visual","audio"}<=active)
    return dict(lock=LOCK,result_sha256=RECEIPT,primary="financial",families=out,support=common,
                primary_claims=claims,candidate_evaluations=15*phases["candidates_per_model"])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    data = json.dumps(report(),sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    out = pathlib.Path(__file__).with_suffix(".json")
    if args.check:
        check(out.read_bytes()==data)
    else:
        with out.open("xb") as f:
            f.write(data)
    print(data.decode())
