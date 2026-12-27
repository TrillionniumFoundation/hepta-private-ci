"""Offline contracts between the six archive experiments. No source logs or network needed."""
from hashlib import sha256
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent.parent


def folder(name):
    return ROOT/("student_teacher_cross"+name)


def read(name,file):
    return (folder(name)/file).read_bytes()


def check(condition):
    if not condition:
        raise ValueError("different archive contract")


def run():
    receipt = {}

    def bind(name,file,claim):
        raw = read(name,file)
        digest = sha256(raw).hexdigest()
        check(claim==digest)
        receipt[name+"/"+file] = digest

    def doc(name,file):
        raw = json.loads(read(name,file+".json"))
        if isinstance(raw.get("files"),dict):
            for key,value in raw["files"].items():
                src,filename = {
                    "window":("memory","models.json"),
                    "accounts":("accounts","results.json"),
                    "support":("suffix","support.json"),
                }.get(key,(name,key))
                bind(src,filename,value)
        return raw

    suffix = doc("suffix","audit")
    bind("suffix","results.json",suffix["digest"])
    check(sum(suffix["checked"].values())==204)
    check(suffix["support_aggregates"]==doc("suffix","support")["versions"]==624)
    doc("suffix","results")
    source = doc("longest","models")
    check(source["models"]==936)
    doc("longest","actions")
    dual = doc("longest","intervals")
    bind("suffix","support.json",dual["source"])
    cert = doc("longest","bounds_verify")
    bind("longest","intervals.json",cert["source"])
    check(cert["lengths"]==dual["last"]+1==28)
    record = doc("longest","results")
    bind("longest","actions.json",record["lock"])
    bind("gatehistory","results.json",record["anchor"])
    bind("longest","results.json",doc("longest","audit")["source"])

    tapes = doc("telecom","actions")
    bind("longest","models.json",tapes["source"])
    control = doc("telecom","results")
    bind("telecom","actions.json",control["actions"])
    for name in ("audit","support"):
        bind("telecom","results.json",doc("telecom",name)["source"])
    witness = doc("telecom","witness")
    bind("telecom","support.json",witness["bound"])
    for target in ("gpt","claude"):
        check(all(row["matches"]==0 for row in witness["records"][target].values()))
    assignment = doc("few","split")
    for src,key,file in (("telecom","action","actions.json"),
                         ("few","plan","PLAN.md"),("few","file","split.py")):
        bind(src,file,assignment[key])
    population = sum(x["test"] for x in assignment["folds"].values())
    check(population==114)
    fits = doc("few","models")
    steps = doc("few","actions")
    bind("few","models.json",steps["train"])
    scores = doc("few","results")
    bind("few","actions.json",scores["actions"])
    bind("few","results.json",doc("few","audit")["source"])
    wire = doc("coalition","transfer")
    bind("few","models.json",wire["source"])
    masks = doc("coalition","actions")
    bind("coalition","transfer.json",masks["transfer"])
    signed = doc("coalition","results")
    bind("coalition","actions.json",signed["files"])
    audit = doc("coalition","audit")
    bind("coalition","results.json",audit["source"])
    check(wire["changes"]==audit["arrivals"]==101088 and signed["exact"]==audit["digest"])
    book = doc("repeat","results")
    bind("coalition","results.json",book["source"])
    bind("repeat","results.json",doc("repeat","audit")["source"])
    check(book["comparisons"]==book["tables"]*3*32==131328)
    targets = ("gpt","claude","o4")
    units = 0
    savings = 0
    for mode in ("service_lookup","lookup"):
        for name in targets:
            full = control["studies"][mode]["full"][name]
            overview = scores["results"][mode]["studies"][name]
            check(full["steps"]==overview["all"]["steps"]==tapes["coverage"][name][mode]["steps"])
            check(full["labels"]==overview["all"]["labels"])
            check(full["metrics"]["1/three/pure"]==overview["all"]["metrics"]["AAR/three/pure"])
            for intent,rows in overview.items():
                if intent!="all":
                    observed = steps["tapes"][name][mode][intent]
                    stamp = masks["modes"][name][mode][intent]
                    check(observed["steps"]==stamp["count"]==rows["steps"])
                    check(observed["tasks"]==stamp["tasks"]==rows["tasks"])
                    check(fits["folds"][intent][mode]["count"]==sum(steps["cohorts"].values()))
                    check(wire["folds"][intent][mode]["models"]==steps["cohorts"]["ART/three"]==468)
                    units+=rows["steps"]
                for axis in ("sources","teachers"):
                    group = signed["results"][mode]["studies"][name][axis][intent]
                    duplicates = book["results"][mode][name][axis][intent]
                    check(group["tasks"]==rows["tasks"]==duplicates["size"])
                    for n,arm in ((7,"ART"),(4,"T"),(3,"AR")):
                        if axis=="sources" or n==7:
                            check(group["values"][n]==rows["metrics"][arm+"/three/pure"][0])
                            savings += 1
                    for party,entry in group["parts"].items():
                        check(entry["shapley"][6]==duplicates[party]["original"])
                        check(duplicates[party]["same_after_merge"]==rows["tasks"])
    check(units==audit["steps"]==20332)
    return dict(bindings=len(receipt),summary=sha256(json.dumps(receipt,sort_keys=True).encode()).hexdigest(),
                variants=2,tasks=population,opportunities=units,subsets=savings,
                attribution_tables=book["tables"],accounting_checks=book["comparisons"])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
