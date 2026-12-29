"""Frozen positive API regression. Reuse the unmodified 389 builder and isolated overlay."""
from pathlib import Path
import gzip
import hashlib
import json
import runpy
import sys

P = Path(__file__).resolve().parent
PLAN = "57260bfee45f376e5169bc5763d0723b2a85233e10fab3c0108d2ff1c7ea7eea"
PREVIOUS = "0bc307e41113cb5ee7cac3c1581465feb11d22465a6c8b7c20cb9f71301a4554"
ARTIFACTS = "39920d007854bc95e1c2e05e63137f08dbe651a9c37957689428605589d1d3d8"
SUPPORT = {
    "upstream389.py":"676c31b3894fe6cb96aa8ca05f8958a01a216149a96f48a68918bfd81570be42",
    "upstream_plan.json":"8d178f32aeb7104b8b20e037bbcb77f94ba9bad56f98e5ac41d21a53cdf44fcf",
    "driver.py":"ec0d77c5186fe7a4e270f1a6c617a4af8d6fe142c1cbdb2151cc21977c3faa37",
    "extend.py":"edfd4d55b0841d1991987d7bc6e88eb2720c8aaa56a1ad367771a1baba4dee6c",
    "pre.py":"1ac1d1508b82c49b73b7a5ff32b4c482f991f5ee140672a56cc57bba2b24c7c0",
    "plan.json":"6d4e2d0f82106c2173178be3ff0b5c3d894cd149f461ac05f6d54bdc9df9fd28"}


def check(value, name):
    if not value:
        raise ValueError(name)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":")).encode()


def pinned(path, pin):
    raw = path.read_bytes()
    check(sha(raw) == pin, "fixed " + path.name)
    return raw


def init(base):
    for name, pin in SUPPORT.items():
        pinned(base/name,pin)
    u = runpy.run_path(str(base/"upstream389.py"))
    check((plan["previous"],plan["before"],plan["previous_plan"]) ==
          (u["plan"]["commit"],u["plan"]["compiled_source"],u["PLAN"]), "base identity")
    return u


plan = json.loads(pinned(P/"plan421.json",PLAN))
base = P if (P/"upstream389.py").exists() else P.parent/"bundle415/typed_trace"
u = init(base)
d,e,A,B = (u[k] for k in ("d","e","A","B"))
chosen = {"proposals":plan["additional"], **u["plan"]["selected"]}
expected = {name:spec["blob"] for name,spec in plan["files"].items()}


def delta(path):
    wire = gzip.decompress(path.read_bytes())
    check((len(wire),sha(wire)) == (plan["delta_bytes"],plan["delta_sha256"]), "overlay bytes")
    raw = {k:v.encode() for k,v in json.loads(wire).items()}
    check(raw.keys() == expected.keys() and len(raw) == 3,"overlay names")
    for k,b in raw.items():
        spec = plan["files"][k]
        check((len(b),sha(b),d["gitid"]("blob",b)) ==
              (spec["size"],spec["sha256"],spec["blob"]),"overlay source")
    return raw


def listing_checks(raw):
    all_keys = u["labels"](raw)
    u["check_names"](all_keys,plan["roster"])
    added = set(plan["additional"])
    check(added <= all_keys and len(added)==3, "three new upstream keys")
    old_keys = all_keys - added
    previous = "".join(k+": test\n" for k in sorted(old_keys)).encode()
    check(u["inspect_listing"](previous) == old_keys, "all 344 original keys")
    flat = [key for keys in chosen.values() for key in keys]
    check(len(flat) == len(set(flat)) == plan["selected"] == 108 and set(flat)<=all_keys,
          "exact distinct selection")
    return len(all_keys)


def setup(state, params):
    check(sha(canonical(params["artifacts"])) == ARTIFACTS, "unchanged read-only dependencies")
    ws, deps = u["setup"](state,params)
    src = ws/B/"src"
    check(ws == Path("/tmp/ws") and src.is_relative_to(ws) and not state["extra"], "tmpfs source")
    check(d["tree"](src) == plan["before"] and d["tree"](ws/A/"src") == plan["infer_source"],
          "old and retained source trees")
    data = delta(P/"delta421.gz")
    for name in data:
        source = src/name
        before = d["gitid"]("blob",source.read_bytes()) if source.exists() else None
        check(before == plan["files"][name]["before"], "predecessor blob")
    for name,b in data.items():
        (src/name).write_bytes(b)
    blobs = {k:d["gitid"]("blob",(src/k).read_bytes()) for k in data}
    check(blobs == expected and d["tree"](src) == plan["compiled_source"], "current source")
    current_lib = d["gitid"]("blob",(src/"lib.rs").read_bytes())
    check(current_lib == plan["lib_blob"],"unchanged lib root")
    state.update(target_commit=plan["commit"], target_plan=PLAN, delta_files=blobs,
                 compiled_source=plan["compiled_source"], lib_blob=current_lib)
    return ws,deps


def inner(state,params):
    ws,deps = setup(state,params)
    image = d["build"](state,ws,B,deps)
    check(state[A]["inputs"] == plan["infer_inputs"] and state[B]["inputs"] == plan["neuron_inputs"],
          "compiled input counts")
    root = ws/B
    raw = d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
    count = listing_checks(raw)
    state["listing"]["count"] = count
    ignored = d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
    check(not ignored,"no ignored keys")
    state["groups"] = {}
    for name in ("proposals","history","temporal","existing"):
        u["single"](state,root,image,name,chosen[name],count)
    state["final_source"] = d["tree"](root/"src")
    check(state["final_source"] == state["compiled_source"],"unchanged test sources")
    check(sha(image.read_bytes()) == state[B]["image"][1],"unchanged test binary")
    state["complete"] = all(row["complete"] for row in state["groups"].values())


def verify(path):
    # The three-layer provenance remains in upstream_*; target_* identifies the fourth layer.
    prior = json.loads(pinned(base/"native389.json",PREVIOUS))
    previous = u["verify"](base/"native389.json")
    state = u["audit"](path,P/"native421.py")
    check(not state["extra"] and state["target_commit"] == plan["commit"] and
          state["target_plan"] == PLAN and state["delta_files"] == expected, "target overlay")
    check(state["compiled_source"] == state["final_source"] == plan["compiled_source"] and
          state["lib_blob"] == plan["lib_blob"],"actual source")
    check(state["upstream_source"] == previous["tree"] == plan["before"],"verified predecessor")
    check(sha(canonical(state["preflight"]["artifacts"])) == ARTIFACTS, "frozen dependencies")
    check(state[A]["inputs"] == plan["infer_inputs"] and state[B]["inputs"] == plan["neuron_inputs"],
          "compiler inputs")
    check(state[B]["argv_sha"] == prior[B]["argv_sha"] and
          state[B]["inputs_sha"] != prior[B]["inputs_sha"] and state[B]["image"] != prior[B]["image"],
          "same invocation, new inputs and image")
    listing = state["listing"]
    table = plan["roster"]
    check((listing["count"], listing["stdout_bytes"], listing["stdout_sha"]) ==
          (table["count"],table["listing_bytes"],table["listing_sha"]),"347 compiled registrations")
    groups = u["recount"](state,chosen,table["count"])
    for name,n in previous["groups"].items():
        check(groups[name] == n and state["groups"][name]["selected"] == prior["groups"][name]["selected"],
              "same selected names")
    count = sum(groups.values())
    check(previous["passed"] == plan["inherited"] and groups["proposals"] == 3 and
          count == plan["selected"],"coverage")
    return dict(commit=state["target_commit"],src=state["compiled_source"],library_registry=table,
                infer_inputs=state[A]["inputs"],neuron_inputs=state[B]["inputs"],image=state[B]["image"],
                passed=count,groups=groups,not_run=table["count"]-count,
                integrations_run=0, previous=previous["commit"], previous_receipt=PREVIOUS,
                unchanged_previous_selection=previous["passed"], added=state["groups"]["proposals"]["test"]["passed"],
                compile_ns={k:state[k]["elapsed_ns"] for k in (A,B)},
                libtest_ns={k:v["test"]["elapsed_ns"] for k,v in state["groups"].items()},
                plan=PLAN,receipt=sha(path.read_bytes()))


def check_plan():
    prior = json.loads(pinned(base/"native389.json",PREVIOUS))
    previous = u["verify"](base/"native389.json")
    check(sha(canonical(prior["preflight"]["artifacts"]))==ARTIFACTS, "previous dependency set")
    check(previous["passed"] == plan["inherited"] and previous["tree"] == plan["before"], "prior run")
    return dict(commit=plan["commit"], source=plan["compiled_source"],plan=PLAN,
                selected={name:len(names) for name,names in chosen.items()},
                expected_library_keys=plan["roster"]["count"], prior_receipt=PREVIOUS,
                launcher=sha((P/"native421.py").read_bytes()))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--verify"]:
        print(json.dumps(verify(Path(sys.argv[2])),sort_keys=True,indent=2))
    elif sys.argv[1:] == ["--plan"]:
        print(json.dumps(check_plan(),sort_keys=True,indent=2))
    else:
        check(base == P and (sys.argv[1:] == ["inner"] or len(sys.argv)==3), "staged run arguments")
        e["main"](inner,"native421.py",u["SUPPORT"]+["native421.py","plan421.json","delta421.gz"])
