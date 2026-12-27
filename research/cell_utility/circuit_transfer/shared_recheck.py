"""Cross-check the two public tables from the follow-up on shared features."""
from hashlib import sha1
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
REV = "c56c787266bb3f56fc28bab0330014bd4688e9c8"
PINS = {"FULL_RESULT.public.json":"314f4e7a50b543554a03ead0a744c592d62be8f0",
        "MEASURED_COSTS.public.json":"297346a2aebb044339c4e17cbd663668c9b1a9b6"}


def check(t):
    if not t:
        raise ValueError("shared result discrepancy")


def extract(path):
    tables = []
    for k,h in PINS.items():
        b = (path/k).read_bytes()
        check(sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==h)
        tables.append(json.loads(b))
    full,t = tables
    check(full["completed"] and full["all_models_unchanged"] and full["original_methods_unmodified"])
    check(not full["universal_float_equivalence_proved"] and not full["new_training"] and not full["new_worlds"])
    checks = full["checks"]
    counts = full["full_shared_source_counts"]
    check(all(counts[k]==x for k,x in t["full_component_counts"].items()))
    for field,key in (("F64_word_pairs_exact","full_verified_F64_words"),
                      ("full_output_pairs_exact","full_verified_outputs"),
                      ("paired_G_tail_equalities","full_verified_G_tail_equalities")):
        check(checks[field]==t[key])
    times = []
    for r in t["ABBA"]:
        a,b = r["unshared"],r["shared"]
        check(a["queries"]==b["queries"]==512)
        check(abs(a["graph_CPU"]/b["graph_CPU"]-r["graph_CPU_ratio_unshared_over_shared"])<1e-12)
        times.append([r["workload"],a["graph_CPU"],b["graph_CPU"]])
    keep = {k:v for k,v in checks.items() if not k.endswith("_ns")}
    return dict(rev=REV,pins=PINS,observed=keep,based_on_source=t["full_component_counts"],cpu=times)


def verify(d):
    check(d["rev"]==REV and d["pins"]==PINS)
    cases = json.loads((HERE/"terminal_projection.json").read_bytes())
    n,f = cases["cases"],cases["root_submits"]
    outputs = n+4*f
    check(d["observed"]==dict(F64_word_pairs_exact=outputs*50,full_output_pairs_exact=outputs,
          graph_queries=n,paired_G_tail_equalities=16*n,parent_SUBMIT_queries=f,parent_non_SUBMIT_queries=n-f))
    check(d["based_on_source"]==dict(encoder_invocations_source_bound=n+f,
            original_4x48_head_invocations_source_bound=outputs,representation_invocations_source_bound=n))
    times = d["cpu"]
    check([r[0] for r in times]==["b17","ball_direct","ball_adam","full_mlp_adam","all_four"])
    check(all(min(a,b)>0 for _,a,b in times))
    return dict(outputs=outputs,words=outputs*50,same_worlds=n,encoder_calls=n+f,
                ratios=[round(a/b,6) for _,a,b in times])


if __name__=="__main__":
    obj = (extract(Path(sys.argv[1])) if len(sys.argv)>1 else
           verify(json.loads((HERE/"shared_projection.json").read_bytes())))
    print(json.dumps(obj,sort_keys=True,separators=(",",":")))
