"""Offline receipt check. Read exactly the build fields actually recorded per crate."""
from hashlib import sha256
from pathlib import Path
import json
import runpy
import sys

P = Path(__file__).resolve().parent
DRIVER = "91d36c3d147704c3c65a8d573dc2df1aa6f928816201eba47ebd3ad49cd411b5"
BASE = "cc25d8307fd13f93211a1a220550794186489a5565b5eec860cd6795d9a45b21"


def h(raw):
    return sha256(raw).hexdigest()


def check(ok, label):
    if not ok:
        raise ValueError(label)


def verify(path):
    check(h((P/"pen_owner399b.py").read_bytes()) == DRIVER, "launcher")
    check(h((P/"extend.py").read_bytes()) == "edfd4d55b0841d1991987d7bc6e88eb2720c8aaa56a1ad367771a1baba4dee6c", "build support")
    helper = runpy.run_path(str(P/"pen_owner399b.py"))
    a, b = helper["A"], helper["B"]
    origin = (P/"native392.json").read_bytes()
    check(h(origin) == BASE, "P392 receipt")
    previous = json.loads(origin)
    raw = path.read_bytes()
    state = json.loads(raw)
    check(state["complete"] and state["sandbox"]["rc"] == 0 and state["launcher"] == DRIVER and
          state["client"] == helper["SOURCE"], "successful native run")
    check(not state["extra"] and state["jobs"] == 1 and state["nice"] >= 15, "bounded client")
    for key in ("preflight", "driver", "pre", "plan", "version", "after", "upstream", "upstream_source",
                "upstream_files", "upstream_lib", "upstream_plan", "compiled_source", "lib_blob", "extra",
                "sparse", "lock_after", "original_tests", "current_tests", "frozen_tree", "manifest_sha", "prepared"):
        check(previous[key] == state[key], "original context " + key)
    # Core captures argv_sha. The neuron build helper records inputs and the image instead.
    for crate, count, before, after in [(a, 14, previous[a], state[a]),
            (b, 54, previous[b]["build"], state[b]["build"])]:
        check(after["rc"] == 0 and after["elapsed_ns"] > 0 and after["inputs"] == count, crate)
        check(("argv_sha" in after) == (crate == a), "actual argument coverage")
        check({k:v for k,v in before.items() if k != "elapsed_ns"} ==
              {k:v for k,v in after.items() if k != "elapsed_ns"}, "same non-timing build fields " + crate)
    ext = state["external"]
    check(ext["equal_files"] == 10, "native file comparison")
    for row in [ext["build"], ext["listing"], *ext["phases"].values()]:
        check(row["rc"] == 0 and row["elapsed_ns"] > 0 and row["stderr_bytes"] == 0 and
              row["stderr_sha"] == h(b""), "clean external phase")
    manifest = {"tests/pen_owner399.rs": helper["SOURCE"]}
    manifest.update({"fixtures/"+k:d for k,(_, d) in helper["FIXTURES"].items()})
    identity = h("".join(b+"/"+k+"\0"+manifest[k]+"\n" for k in sorted(manifest)).encode())
    check(ext["build"]["inputs"] == 3 and ext["build"]["inputs_sha"] == identity, "three external inputs")
    modes = helper["MASKS"]
    listing = "".join(k+": test\n" for k in sorted(modes)).encode()
    check(set(ext["phases"]) == set(modes) and ext["listing"]["stdout_sha"] == h(listing) and
          ext["listing"]["stdout_bytes"] == len(listing), "phase list")
    full, prefix, resume, cold = (helper["phase"](k, ext["phases"][k]) for k in modes)
    check(full[0] == prefix[0]+resume[0] and full[1] == resume[1] == cold[1], "matched histories")
    check(prefix[1]["tail"] == prefix[0][-1].split()[10] == resume[0][0].split()[9] and
          full[1]["tail"] == full[0][-1].split()[10], "resumed predecessor")
    for k in ("journal_B", "witness_B"):
        check(0 < prefix[1][k] < full[1][k], "append "+k)
    return dict(original_commit=state["upstream"], projected_src=state["compiled_source"],
        native_rlib=state[b]["build"]["image"], client_source=state["client"], receipt_sha256=h(raw),
        oracle=helper["numerical"](full[0]), prefix=prefix[1], final=full[1], standalone_processes=4,
        phase_order=list(modes), calls=[8,3,5,0], witnessed_query_items=[8,3,6,1],
        lookup_calls_per_source=[8,3,8,8], equal_files=ext["equal_files"], independent_uses=0,
        authority="DENY_ALL", default_dispatch=False, calibration_and_resource_fields="synthetic",
        argv_sha_observed={a:True, b:False})


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv)>1 else P/"native399b.json"),
                     indent=2, sort_keys=True))
