"""Aggregate a sealed numerical replay without accessing clip IDs or predictions."""
import argparse, hashlib, json, pathlib, statistics

ROOT = pathlib.Path(__file__).resolve().parent


def check(x):
    if not x:
        raise ValueError("verification")


def sealed(name, digest):
    raw = (ROOT/name).read_bytes()
    check(hashlib.sha256(raw).hexdigest() == digest)
    return json.loads(raw)


def report():
    archive = sealed("history_53_source_manifest.json",
                     "e2e18d612578f33d2600c2242deae0136ace43ed7fd47dabed23292aa8d47cd3")
    old = sealed("history_trimodal_scorecard.json", "3c4ebe068e751436971d210e63b9649f9188cb7f563c9c74f1f984466401cec2")
    run = sealed("history_trimodal.json", "6455dc798f4d5bce5799a55599f0ebe0de05449021bdec29a8fba5078db03d31")
    check(archive["sha256"] == run["archive_sha256"] and archive["bytes"] == run["archive_bytes"])
    check(archive["files"]["terminal.json"] == old["sha"])
    check(run["parts"] == 47 and run["counts"]["npz"] == 90 and run["counts"]["json"] == 20)
    check(run["inputs"]["actor_disjoint"] and run["inputs"]["modes"] == 3)
    rows = run["rows"]
    check(len(rows) == len({r["model"] for r in rows}) == 30)
    check(sum(r["selected"] for r in rows)==old["nModels"]==15)
    result = {}
    for arm in sorted(old["arms"]):
        same = [r for r in rows if r["model"].split("-")[0]==arm]
        chosen = [r for r in same if r["selected"]]
        check(len(same)==6 and len(chosen)==3)
        check({r["model"].split("-")[1] for r in chosen}=={"137","311","557"})
        item = old["arms"][arm]
        check(all(r["parameters"]==item["params"] and r["width"]==item["width"] for r in chosen))
        metrics = []
        for i in range(3):
            v = [r["metrics"][i] for r in chosen]
            nll = statistics.mean(t["nll"] for t in v)
            acc = sum(t["correct"] for t in v)/sum(t["tokens"] for t in v)
            exact = sum(t["exact"] for t in v)/sum(t["examples"] for t in v)
            check(max(abs(nll-item["probs"][i]),abs(acc-item["acc"][i]),abs(exact-item["exact"][i]))<1e-12)
            metrics.append(dict(nll=nll,token_accuracy=acc,sequence_accuracy=exact))
        result[arm] = dict(metrics=metrics, parameters=item["params"],
                           teacher_disagreements=sum(r["teacher_top1_differences"] for r in same),
                           max_abs_logp=max(r["max_logp_error"] for r in same),
                           affected_sequences=sum(r["affected_sequences"] for r in same),
                           greedy_disagreements=sum(r["greedy_top1_differences"] for r in same),
                           free_running=sum(r["independent_generation_rows"] for r in same),
                           free_differences=sum(r["independent_sequence_differences"] for r in same))
    deviations = []
    for arm,paired in old["paired"].items():
        for j,d in enumerate(paired):
            diff = result["financial"]["metrics"][j]["nll"]-result[arm]["metrics"][j]["nll"]
            check(d["ci"][0]<=d["difference"]<=d["ci"][1])
            deviations.append(abs(diff-d["difference"]))
    check(len(deviations)==12 and max(deviations)<1e-7)
    return dict(selected_arms=result, max_deviation_from_archived_pair=max(deviations))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    out = report()
    if args.check:
        check(out == json.loads(pathlib.Path(__file__).with_suffix(".json").read_bytes()))
    print(json.dumps(out, sort_keys=True, separators=(",", ":")))
