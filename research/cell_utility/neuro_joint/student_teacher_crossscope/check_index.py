"""Check archived dependencies and cross-study invariants without external trajectories."""
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).parent
FOLDERS = ("edits", "shards", "notice", "sync", "vacancy", "history", "cert", "scope")
ANCHORS = {
    "edits": ("input", "audit", "results", "repeats", "boundary"),
    "shards": ("audit", "check", "cost"),
    "notice": ("actions", "audit", "results"),
    "sync": ("results", "audit"),
    "vacancy": ("results", "audit"),
    "history": ("results", "audit"),
    "cert": ("results", "labels", "actions"),
    "scope": ("actions", "results", "absence", "audit"),
}


def require(ok):
    if not ok:
        raise ValueError("archive mismatch")


def folder(name):
    return HERE.parent/("student_teacher_cross"+name)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify():
    distinct = set()
    summaries = {}
    links = references = 0
    for name in FOLDERS:
        top = folder(name)
        for stem in ANCHORS[name]:
            report = top/(stem+".json")
            detail = json.loads(report.read_bytes())
            summaries[name, stem] = detail
            distinct.add(report)
            for field in ("sources", "files", "inputs", "source", "programs"):
                if not isinstance(detail.get(field), dict):
                    continue
                for relative, stamp in detail[field].items():
                    p = (top.parent if "/" in relative else top)/relative
                    require(digest(p) == stamp)
                    references += 1
                    distinct.add(p)
        for doc in ("README.md", "PLAN.md") + (("INDEX.md",) if name == "scope" else ()):
            path = top/doc
            distinct.add(path)
            for relative in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                if "://" not in relative:
                    require((top/relative.split("#")[0]).is_file())
                    links += 1
    # Verify the registered synthetic source and every subsequent receipt.
    base = summaries["edits", "input"]
    require(base["action"] == digest(folder("coalition")/"actions.json"))
    require(base["packet"] == summaries["edits", "audit"]["summary"]["packet"])
    require(sum(row["models"] for row in base["records"]) == 2808)
    require(sum(row["opportunities"] for row in base["records"]) == 20332)
    for row in summaries.values():
        if "packet" in row:
            require(row["packet"] == base["packet"])
    require(all(not row["all_three"] for row in summaries["edits", "repeats"]["flags"].values()))
    require(summaries["shards", "audit"]["events"]*145 == summaries["shards", "audit"]["checks"])
    require(summaries["notice", "actions"]["previous"] == digest(folder("shards")/"check.json"))
    require(summaries["notice", "actions"]["decision"] == summaries["notice", "audit"]["decisions"])
    require(summaries["notice", "results"]["per_task"] == summaries["notice", "audit"]["per_task"])
    original = summaries["sync", "audit"]
    cheap = summaries["vacancy", "results"]
    require(cheap["snapshot"] == digest(folder("sync")/"results.json"))
    require(original["decisions"] == cheap["results"]["decisions"])
    for row in summaries["sync", "results"]["results"].values():
        require(row["decisions"] == original["decisions"])
    bill = summaries["vacancy", "audit"]
    require(sum(v["tx"]+v["rx"] for v in cheap["results"]["steps"]) ==
            bill["total"] == 920*original["jobs"])
    population = summaries["history", "results"]
    counts = population["occupancy"]["combined"]
    require(summaries["history", "audit"]["dense"] == population["assignments"] == 405**3)
    require(summaries["cert", "actions"]["baseline"] == digest(folder("sync")/"audit.json"))
    synthesized = summaries["cert", "results"]["synthetic"]
    require(synthesized["histories"] == digest(folder("history")/"results.json"))
    require(synthesized["totals"]["pending"] == counts["stopped"])
    require(synthesized["totals"]["already_ready"] == counts["ready"])
    scope = summaries["scope", "actions"]
    require(scope["frozen"] == digest(folder("cert")/"actions.json"))
    require(scope["early"] == summaries["cert", "actions"]["early"])
    require(scope["predictions"] == summaries["scope", "audit"]["early"])
    plans = summaries["scope", "results"]
    overall = summaries["cert", "results"]["archive"]["overall"]
    facts = summaries["scope", "absence"]["summary"]
    raw = summaries["cert", "labels"]["native"]
    for step, key in (("3", "three"), ("5", "five")):
        closed = overall[step]["unique"]
        paused = original["stages"][int(step)-1]
        require(paused["withheld"] == closed["total"] == raw[key]["requests"])
        require(paused["unsafe_queries"] == closed["stale_extra"]+closed["stale_miss"])
        require(raw[key]["ones"]+raw[key]["zeros"] == facts[key]["settled"])
        require(raw[key]["pending"] == closed["bound_pending"])
        for j, weight in enumerate(plans["weighting"]):
            views = plans["summary"][step][j]
            require(not any(views[4]))
            require(views[2][7] == views[2][6 if step == "3" else 4] ==
                    overall[step][weight]["bound_pending"])
    require(facts["all"] == summaries["scope", "audit"]["universal_absences"])
    require(facts["observed"] == facts["three"]["witnesses"]+facts["five"]["witnesses"])
    manifest = {str(p.relative_to(HERE.parent)): digest(p) for p in distinct}
    return dict(folders=FOLDERS, files=len(manifest), dependency_edges=references, links=links,
                manifest=sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest(),
                requests=overall["all"]["unique"]["total"], combined=405**3, cycle=bill["exact"])


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
