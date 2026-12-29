"""Local-only projection check in the existing preparation workspace."""
from pathlib import Path
import json
import re
import runpy

P = Path(__file__).resolve().parent
root = P.parent
u = runpy.run_path(str(root/"work389/prepare389.py"))
sha, gitid, check = (u[k] for k in ("sha", "gitid", "require"))


def prepare():
    code = runpy.run_path(str(P/"drive413.py"))
    plan, _, tree, keys = u["freeze"]()
    conf = json.loads((root/"prep398/cold_plan.json").read_bytes())
    check(plan["compiled_source"] == conf["base"], "P389 and P398 input")
    inserted = {k:conf["inserted"][k] for k in ["temporal_trace_anchored", "rate_reader"]}
    inserted.update(received413=[code["KEY"]])
    files = {k:(root/"prep398"/k).read_bytes() for k in code["OLD"]}
    for name, data in files.items():
        check(sha(data) == conf["files"][name], "same kernel")
    files["received413.rs"] = (P/"received413.rs").read_bytes()
    module = code["project"](files)
    lib = (root/"local388"/u["SRC"]/"lib.rs").read_bytes()
    check(gitid("blob", lib) == tree["lib.rs"][1], "upstream library")
    tree["lib.rs"] = ("100644", gitid("blob", code["append"](lib)))
    for k, data in module.items():
        check(k not in tree, "only additional inputs")
        tree[k] = ("100644", gitid("blob", data))
    for name, names in inserted.items():
        tests = re.findall(r"#\[test\]\s*fn (\w+)\(", module[name+".rs"].decode())
        check(sorted(tests) == sorted(s.split("::")[-1] for s in names), "unmodified keys")
    current = keys | set(sum(inserted.values(), []))
    check(len(current) == 351, "libtest registry")
    listing = u["listing"](current)
    return dict(inserted=inserted, base=conf["base"], tree=u["g"]["directory"](tree), lib=tree["lib.rs"][1],
                files={k:sha(v) for k,v in files.items()}, installed={k:sha(v) for k,v in module.items()},
                registered=len(current), registration=sha(listing), listing_bytes=len(listing))


if __name__ == "__main__":
    print(json.dumps(prepare(), indent=2, sort_keys=True))
