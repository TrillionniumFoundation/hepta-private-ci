"""Account for training pairs, target queries and deployment separately on the fixed panel."""
import json
from pathlib import Path
from hashlib import sha256

ROOT = Path(__file__).resolve().parent


def run():
    inputs = {}
    def read(stem):
        data = (ROOT/(stem+".json")).read_bytes()
        inputs[stem] = sha256(data).hexdigest()
        return json.loads(data)
    fit = read("return_fit")
    pred = read("return_predict")
    baseline = read("division_fit")
    old = read("division_predict")
    scores = read("return_score")
    if not (scores["predictions"]==inputs["return_predict"] and pred["fit"]==inputs["return_fit"] and
            pred["old"]==inputs["division_predict"] and old["fit"]==inputs["division_fit"]):
        raise ValueError("source disagreement")
    nr = len(fit["fits"])
    rows = sum(fit["sizes"])
    pos = sum(fit["positive"])
    if (nr,rows,pos)!=(16,380,261):
        raise ValueError("panel")
    halves = baseline["role_visits"]
    if halves!={"G":rows*48*nr,"L":rows*48*nr,"M":rows*48*nr,"P":pos*48*nr}:
        raise ValueError("prior budget")
    arms = {}
    for route,left,right in (("pool","L","M"),("GP","G","P"),("G4","G","members"),
                             ("D0","G","members"),("D","D","members"),("D1","D1","members")):
        head = ("D" if route=="D0" else route) if route[0]=="D" else None
        queries = sum(v["head"][head]["counts"]["queries"] for v in fit["fits"].values()) if head else 0
        branches = sum(v["head"][head]["counts"]["branches"] for v in fit["fits"].values()) if head else 0
        count = halves.get(left,rows*48*nr)+halves.get(right,pos*36*nr)
        test = sum(old["counts"][k+"_branches"] if k in halves else pred["work"][k]["branches"]
                   for k in [left,right])
        nodes = sum((sum(v["nodes"] for name,v in baseline["fits"].items() if name.endswith("_"+k))
                    if k in halves else sum(v["nodes"][k] for v in fit["fits"].values()))
                    for k in (left,right))
        # Count existing member/head serialization separately. D0 needs G partitions and D labels.
        stored = 0
        for k in (left,right):
            if k in halves:
                stored += sum(v["bytes"] for name,v in baseline["fits"].items() if name.endswith("_"+k))
            else:
                stored += sum(v["arm_bytes"][k] for v in fit["fits"].values())
        if count%nr or queries%nr:
            raise ValueError("unequal counts")
        arms[route] = dict(train_sample_tree=count//nr,target_tree_queries=queries//nr,
                           sum_of_two_counts=(count+queries)//nr,all_target_branches=branches,
                           all_inference_branches=test,all_nodes=nodes,
                           all_serialized_parts_bytes=stored if route!="D0" else None)
    shift = arms["D"]["sum_of_two_counts"]-arms["GP"]["sum_of_two_counts"]
    if shift!=1428:
        raise ValueError("accounting")
    advice = {}
    for k in ("D","D1"):
        scores = [v["head"][k] for v in fit["fits"].values()]
        advice[k] = {n:sum(v[n] for v in scores) for n in ("positive","negative","total")}
    return dict(pairs=nr,inputs=inputs,arms=arms,correction_D_minus_GP=shift,advice=advice,
                actions_changed=sum(v["different_advice"] for v in fit["fits"].values()),
                targets_changed=sum(v["different_target"] for v in fit["fits"].values()))


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
