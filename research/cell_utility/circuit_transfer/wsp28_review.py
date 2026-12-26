"""Compare a separate offline replay with the pinned main publication. No timing substitutions."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys


def verify(ok, error):
    if not ok:
        raise ValueError(error)


def read(file):
    return json.loads(file.read_bytes())


def validate(folder,replay,hinge):
    src = folder/"literature"/"looped_prefill"
    manifest = (src/"PUBLICATION_MANIFEST.json").read_bytes()
    verify(sha256(manifest).hexdigest()=="3c23a1b4089cd700881f5f2832a53596f5ad6a82d056605ead5777ab92e54537",
           "manifest")
    files = json.loads(manifest)["files"]
    pins = read(src/"PROTOCOL.json")["files"]
    for row in files:
        raw = (src/row["path"]).read_bytes()
        verify(len(raw)==row["bytes"] and sha256(raw).hexdigest()==row["sha256"],"publication")
    for path, row in pins.items():
        raw = (replay/path).read_bytes()
        verify(len(raw)==row["bytes"] and sha256(raw).hexdigest()==row["sha256"],"input")
    original = read(src/"RESULT.public.json")
    local = read(replay/"RESULT.json")
    verify(local["status"]=="PASS" and local["receipt"]["source_pins_verified_before_numpy_import"]
           and local["receipt"]["protocol_sha256"]==sha256((src/"PROTOCOL.json").read_bytes()).hexdigest(),
           "runtime")
    strip = lambda r: {k:v for k,v in r.items() if k not in ("receipt","runtime")}
    verify(strip(original)==strip(local),"measurements")
    cases = local["generic_runs"]
    names = [(s["variant"],s["score_cap_override"]) for s in cases[0]["runs"]]
    verify(len(cases)==8 and len(names)==5 and all(c["all_generated_ids_equal"]
           and [(s["variant"],s["score_cap_override"]) for s in c["runs"]]==names
           and all(r["logits_vs_old"]["bitwise_equal"] for r in c["runs"]) for c in cases),
           "generation")
    released = [c for c in cases if c["case"]["kind"]=="released"]
    verify(len(released)==4,"tasks")
    totals = []
    for j, (label,cap) in enumerate(names):
        stats = [c["runs"][j]["trace"] for c in released]
        metrics = ["forward_calls","layer_calls","layer_query_rows_sum","total_score_elements_computed"]
        totals.append(dict(variant=label, cap=cap, **{k:sum(r[k] for r in stats) for k in metrics}))

    theory = folder/"root_theory"
    main = read(theory/"HINGE_DUAL_QUALIFICATION.json")
    again = read(hinge)
    summarize = lambda r: {k:v for k,v in r.items() if k not in (
                             "wall_seconds","cpu_seconds","max_rss_kib","python")}
    verify(summarize(again)==summarize(main) and again["result"]=="PASS" and
           again["source_sha256"]==sha256((theory/"verify_hinge_dual.py").read_bytes()).hexdigest(),
           "hinge replay")
    fixture = read(theory/"MARGIN_FIXTURE_ARITHMETIC_REVIEW.json")["rows"]
    verify(len(set((x["case"],x["method"]) for x in fixture))==len(fixture)==21 and
           all(0 <= Q(x["objective_excess"]) <= Q(x["gap_upper_bound"]) for x in fixture),"fixture")
    return dict(manifest_entries=len(files), replay_pins=len(pins), numerical_payload_match=True,
                task_variants=len(cases)*len(names), helpers=len(local["helpers"]["cases"]),
                released_totals=totals, hinge_pairs=again["exhaustive_primal_dual_pairs"],
                saved_inequalities=len(fixture), tight={k:v["primal"]
                    for k,v in again["exact_tight_examples"].items()})


if __name__ == "__main__":
    print(json.dumps(validate(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
