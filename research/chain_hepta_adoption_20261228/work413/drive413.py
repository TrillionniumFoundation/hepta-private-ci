"""Restore received HTE5 frames in the original isolated Rust kernel and advance one step."""
from pathlib import Path
from hashlib import sha256
import base64
import gzip
import json
import runpy
import sys

P = Path(__file__).resolve().parent
OLD = ["relaxation.rs", "temporal_trace_anchored.rs", "rate_reader.rs"]
KEY = "received413::restore_and_tick"
PLAN = "a615aae07594f410a299f9a007e9c408cea2d48901cb7138a61cc17feb3ab6f9"
PACKET = "af1f3d53f387eeeee6b6d0b2e2dd3140c440a751f722232cbc5875f5b34b6371"


def sha(b):
    return sha256(b).hexdigest()


def ck(ok, label):
    if not ok:
        raise ValueError(label)


def append(lib):
    return lib + (b"\npub mod relaxation;\n\npub mod temporal_trace_anchored;\n"
                  b"\npub mod rate_reader;\n\n#[cfg(test)]\nmod received413;\n")


def project(files):
    module = dict(files)
    module["relaxation.rs"] = files["relaxation.rs"].partition(b"fn main() {")[0]
    return module


def setup():
    raw = (P/"native413.json").read_bytes()
    ck(sha(raw) == PLAN, "native plan")
    plan = json.loads(raw)
    ck(sha((P/"upstream389.py").read_bytes()) ==
       "676c31b3894fe6cb96aa8ca05f8958a01a216149a96f48a68918bfd81570be42", "P389 driver")
    u = runpy.run_path(str(P/"upstream389.py"))
    ck(plan["base"] == u["plan"]["compiled_source"], "upstream source tree")
    inputs = {k:(P/k).read_bytes() for k in OLD+["received413.rs"]}
    ck({k:sha(v) for k,v in inputs.items()} == plan["files"], "source files")
    module = project(inputs)
    ck({k:sha(v) for k,v in module.items()} == plan["installed"], "installed code")
    packet = gzip.decompress((P/"packet413.gz").read_bytes())
    ck(sha(packet) == PACKET and len(packet) == 31460, "received packet")
    return u, plan, module, packet


def execute():
    u, plan, module, packet = setup()
    B, e, d = (u[k] for k in ("B", "e", "d"))

    def inner(state, params):
        ws, deps = u["setup"](state, params)
        root = ws/B
        src = root/"src"
        lib = src/"lib.rs"
        for name, data in module.items():
            with (src/name).open("xb") as f:
                f.write(data)
        lib.write_bytes(append(lib.read_bytes()))
        state.update(compiled_source=d["tree"](src), lib_blob=d["gitid"]("blob",lib.read_bytes()),
                     installed={k:sha((src/k).read_bytes()) for k in module},
                     test_plan=PLAN, received=sha(packet))
        ck(state["compiled_source"] == plan["tree"] and state["lib_blob"] == plan["lib"], "test tree")
        image = d["build"](state, ws, B, deps)
        ck(state[B]["inputs"] == 118, "114 upstream plus four modules")
        raw = d["run"](state, "listing", [str(image), "--list", "--format", "terse"], 12, root)
        keys = u["labels"](raw)
        state["listing"]["count"] = len(keys)
        ck(sha(raw) == plan["registration"] and len(keys) == 351, "libtest listing")
        u["check_names"](keys-set(sum(plan["inserted"].values(),[])), u["plan"]["labels"]["current"])
        skip = d["run"](state, "ignored", [str(image), "--list", "--ignored", "--format", "terse"], 12, root)
        ck(not skip, "ignored tests")
        tmp = Path("/tmp/received413")
        tmp.mkdir()
        (tmp/"input").write_bytes(packet)
        state["groups"] = {}
        u["single"](state, root, image, "received", [KEY], len(keys))
        ck(state["groups"]["received"]["complete"], "selected receive and step")
        ck(sorted(q.name for q in tmp.iterdir()) == ["input", "result"], "test files")
        ck((tmp/"input").read_bytes() == packet, "unchanged input")
        result = (tmp/"result").read_bytes()
        ck(len(result) == 13129, "complete output")
        state.update(output_b64_gzip=base64.b64encode(gzip.compress(result,mtime=0)).decode(),
                     output_sha256=sha(result), complete=True)

    extras = ["drive413.py", "native413.json", "packet413.gz"] + list(module)
    e["main"](inner, "drive413.py", u["SUPPORT"]+extras)


def verify(path):
    u, plan, module, packet = setup()
    s = u["audit"](path, "drive413.py")
    B = u["B"]
    ck(s["test_plan"] == PLAN and s["received"] == PACKET and s["installed"] == plan["installed"], "pins")
    ck(s["compiled_source"] == plan["tree"] and s["lib_blob"] == plan["lib"], "projection")
    ck(s[B]["inputs"] == 118 and not s["extra"], "source count")
    listing = s["listing"]
    ck(listing["count"] == 351 and listing["stdout_sha"] == plan["registration"]
       and listing["stdout_bytes"] == plan["listing_bytes"], "full test roster")
    groups = u["recount"](s, {"received":[KEY]}, 351)
    a = runpy.run_path(str(P/"assemble413.py"))
    expected, ref = a["fifth"](packet[29332-6973:29332], packet[29332:],
                               a["rates"](packet[32:928], packet[:32]))
    actual = gzip.decompress(base64.b64decode(s["output_b64_gzip"], validate=True))
    ck(s["output_sha256"] == sha(actual) and actual == expected, "all native output bytes")
    evidence = json.loads((P/"projection413.json").read_bytes())
    ck(evidence["packet"] == a["stat"](packet) and evidence["reference5"] == ref, "frozen reference")
    return dict(commit=s["upstream"], tree=s["upstream_source"], experiment_tree=s["compiled_source"],
                image=s[B]["image"], inputs=[s[u["A"]]["inputs"],s[B]["inputs"]], registered=351,
                selected=groups, distinct_positive_tests=1, unselected=350, restored=4, replayed=3,
                new_steps=1, new_roundtrip=1, width=256, packet=evidence["packet"],
                output=ref, response_bytes=evidence["ledger"], receipt=sha(path.read_bytes()))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--verify"]:
        print(json.dumps(verify(Path(sys.argv[2])), sort_keys=True, indent=2))
    else:
        execute()
