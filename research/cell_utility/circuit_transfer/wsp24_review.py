"""Independent arithmetic on the two published WSP training points, without individual data."""
from fractions import Fraction as Q
from hashlib import sha1,sha256
import json
from pathlib import Path
from struct import pack,unpack
import sys

MAIN = "5f995823f87f0f07b0587ab6e0e8b4d28a8f995e"
MANIFEST = "56db257fc4e5db4bd1ccfac11349608f54036361ab32e0d87bb016e36f02ef4d"
INVENTORY = "8b7c4a439e9c1e104aab2decfba898a4811840aac77e5077341ace9dfdec67d0"
ITEM = "e6_actual_radius_frontier_local_v2/run_q1/RESULT.json"
METRICS = ("mean","risk","calls","J")


def require(ok,name):
    if not ok:
        raise ValueError(name)


def rational(pair):
    x,y = (int(pair[k]) for k in ("numerator","denominator"))
    require(y>0,"denominator")
    return Q(x,y)


def readpoint(row):
    x,y,z,j = (rational(row[k]) for k in METRICS)
    require(x-y/4-z/100==j,"objective")
    return x,y,z,j


def decode(word):
    return Q.from_float(unpack(">d",pack(">Q",word))[0])


def distance(original,row,parameter):
    updated = row["new_bias3_words"]
    require(len(original)==len(updated)==3,"directions")
    computed = []
    for a,b in zip(original,updated):
        # Single rounding of each exact rational difference to the nearest binary64.
        exact = decode(a)-decode(parameter)
        require(pack(">d",float(exact))==pack(">Q",b),"stored bias")
        computed.append(decode(b)-decode(a))
    value = sum(v*v for v in computed)
    require(value==rational(row["distance_squared"]),"distance")
    return value


def sensitivity(base,selected):
    x,y,z,j = [a-b for a,b in zip(selected,base)]
    require(x<0 and y<0 and z<0 and j>0 and j==x-y/4-z/100,"decomposition")
    # J = mean - lambda*risk - c*calls.
    cross_call = (x-y/4)/z
    cross_risk = (x-z/100)/y
    require(0<cross_call<Q(1,100) and 0<cross_risk<Q(1,4),"crossing")
    return dict(mean=x,risk=-y/4,calls=-z/100,net=j,
                minimum_call_price_at_quarter=cross_call,minimum_risk_weight_at_cent=cross_risk,
                common_discount_at_zero=1+x/(-y/4-z/100))


def audit(folder):
    manifest = (folder/"MILESTONE_24_PUBLICATION.json").read_bytes()
    require(sha256(manifest).hexdigest()==MANIFEST,"publication")
    records = json.loads(manifest)["files"]
    table = {v["path"]:v for v in records}
    require(len(table)==len(records)==174,"paths")
    inventory = "".join(f"{table[k]['git_blob']} {k}\n" for k in sorted(table))
    require(sha256(inventory.encode()).hexdigest()==INVENTORY,"Git object alignment")
    entry = table[ITEM]
    raw = (folder/ITEM).read_bytes()
    require(len(raw)==entry["bytes"] and sha256(raw).hexdigest()==entry["sha256"] and
            sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==entry["git_blob"],"public projection")
    r = json.loads(raw)
    require(r["passed"] and r["proposal_emitted"] and r["source_and_inputs_after_equal"],"execution")
    statuses = ("production_eligible","fresh_holdout_quality_evaluated","full_Actor_equivalence",
                "adoption_authorized","original_checkpoint_modified")
    require(all(r[k] is False for k in statuses) and r["TEST_queries"]==r["new_worlds"]==0,"scope")
    s = r["selection"]
    w,limit = s["selected"],s["first_infeasible_left_endpoint"]
    require(w["parameter_word"]==w["cell"]["word_start"],"endpoint")
    d = distance(s["original_bias3_words"],w,w["parameter_word"])
    rejected = distance(s["original_bias3_words"],limit,limit["word_start"])
    require(d<=rational(s["radius_squared"])==decode(s["radius_word"])**2<rejected,"feasibility")
    require(w["cell_index"]<s["feasible_left_endpoints"]==limit["cell_index"]<
            s["full_curve_cells_validated"]==r["counters"]["complete_curve_rows_decoded"],"indices")
    base,candidate = readpoint(r["baseline_metrics"]),readpoint(w["cell"])
    effects = sensitivity(base,candidate)
    require(effects["net"]==rational(s["objective_improvement_from_zero"]),"exact improvement")
    return dict(main=MAIN,manifest=MANIFEST,inventory=INVENTORY,entries=len(records),
                public_result=entry["sha256"],public_bytes=len(raw),original=entry["original"],
                path_replacements=sum(x["occurrences"] for x in entry["path_projection"]),
                selected_index=w["cell_index"],parameter=float(decode(w["parameter_word"])),
                stored_distance_squared=str(d),first_outside_distance_squared=str(rejected),
                feasible_reported=s["feasible_left_endpoints"],intervals_reported=s["full_curve_cells_validated"],
                base=dict(zip(METRICS,map(float,base))),candidate=dict(zip(METRICS,map(float,candidate))),
                effects={k:float(v) for k,v in effects.items()},proposal_id_reported=r["proposal_identity"],
                full_curve_replayed=False,production=False)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2,sort_keys=True))
