"""Six original offline integrations against the exact post-421 upstream projection."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

P = Path(__file__).resolve().parent
S = P if (P/"replay392.py").exists() else P.parent/"bundle415/typed_trace"
U = P if (P/"native421.py").exists() else P.parent/"work421"
R = P if (P/"native421.json").exists() else P.parent/"recap421"
PRIOR = "cc25d8307fd13f93211a1a220550794186489a5565b5eec860cd6795d9a45b21"
LATEST = "1f095df58c51c5c802a46f8fee1cb7e02ebbf54a08820719b13eacc7d667d067"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, digest):
    data = path.read_bytes()
    check(sha(data) == digest, "pinned " + path.name)
    return data


pinned(U/"native421.py","4426246252d04283947a9d2a3a592f7e811104d54bdeb960985cdd998a5ca552")
latest = runpy.run_path(str(U/"native421.py"))
pinned(S/"replay392.py","990e3e6777e480b7dd065a912da58ef1a843767844fbb0ca427a913148b7f034")
prior = runpy.run_path(str(S/"replay392.py"))
u, d, e, A, B = (latest[k] for k in ("u","d","e","A","B"))
check(prior["e"]["REG"] == e["REG"],"unchanged integration registry")
SUPPORT = u["SUPPORT"] + ["native421.py","plan421.json","delta421.gz","replay424.py",
                           "replay392.py","resupply.py","fixture_ids.json","hcsn_pen_phase.rs","supplement"]


def inner(state, params):
    ws,deps = latest["setup"](state,params)
    root = ws/B
    prior["prepare"](state,Path("/orig")/B,root)
    state[B] = {}
    lib = e["build"](state[B],ws,"codex_hepta_neuron",
                     {k:v for k,v in deps.items() if k != "pretty_assertions"},True)
    check(state[B]["build"]["inputs"] == 54, "production source count")
    state["targets"] = {}
    for name in e["REG"]:
        row = state["targets"][name] = {"complete":False}
        try:
            e["one"](row,ws,name,dict(deps,codex_hepta_neuron=lib))
        except Exception as error:
            e["failed"](row,error)
    state["final_source"] = d["tree"](root/"src")
    check(state["final_source"] == state["compiled_source"],"unchanged source")
    check(sha(lib.read_bytes()) == state[B]["build"]["image"][1],"unchanged library")
    state["complete"] = all(row["complete"] for row in state["targets"].values())


def references():
    before = json.loads(pinned(S/"native392.json", PRIOR))
    previous = prior["verify"](S/"native392.json")
    base = json.loads(pinned(R/"native421.json", LATEST))
    native = latest["verify"](R/"native421.json")
    check(previous["commit"] == native["previous"],"predecessor")
    check(previous["tree"] == base["upstream_source"] and native["src"] == base["compiled_source"],"source steps")
    check(native["passed"] == 108 and previous["retained_six"] == 6, "exact reference totals")
    return before,previous,base,native


def report_targets(rows, before):
    check(set(rows) == set(e["REG"]), "four named targets")
    selected, same, elapsed = {}, {}, {}
    for name,(blob,count,listing,chosen) in e["REG"].items():
        out,old = rows[name],before[name]
        check(out["complete"] and out["blob"] == blob and out["listed"] == count and
              out["listing"]["stdout_sha"] == listing, "observed test roster")
        for k in ("build","listing","ignored","test"):
            check(out[k]["elapsed_ns"] > 0 and out[k]["rc"] == 0, "integration step")
        check(out["ignored"]["stdout_bytes"] == 0 and out["ignored"]["stdout_sha"] == sha(b""), "ignored")
        for k in ("inputs","inputs_sha"):
            check(out["build"][k] == old["build"][k], "unchanged test sources and fixtures")
        raw = out["stdout"].encode()
        check(len(raw) == out["test"]["stdout_bytes"] and sha(raw) == out["test"]["stdout_sha"],"transcript")
        check(out["passed"] == old["passed"] == d["passed"](raw,chosen,count-len(chosen)),"same six tests")
        captured = [s for s in out["stdout"].splitlines() if s.startswith(
            ("frozen raw rows=","held=48 ","HCSN_NATIVE_PARITY ","HCSN_TRAINED_PARITY "))]
        check(captured == out["aggregate"], "captured metrics")
        same[name] = prior["normalize"](captured) == prior["normalize"](old["aggregate"])
        selected[name] = out["passed"]
        elapsed[name] = {k:out[k]["elapsed_ns"] for k in ("build","test")}
    metrics = runpy.run_path(str(S/"verify_more.py"))["metrics"](rows)
    return selected,same,metrics,elapsed


def verify(path):
    before,previous,base,native = references()
    state = json.loads(path.read_bytes())
    check(state["complete"] and state["sandbox"]["rc"] == 0 and not state["extra"],"completed projection")
    check(state["launcher"] == sha((P/"replay424.py").read_bytes()), "launcher")
    check(state["jobs"] == 1 and state["nice"] >= 15 and state["load"] < 1.15*state["cpu"] and
          state["available_kib"] > 16*1024**2 and state["tmp_free"] >= 1024**3,"bounded replay")
    for k in ("after","preflight","lock_after","pre","plan","driver","version","upstream","upstream_plan",
              "upstream_files","upstream_lib","upstream_source","target_commit","target_plan","delta_files",
              "compiled_source","final_source","lib_blob"):
        check(state[k] == base[k], "same upstream and projection " + k)
    for k in ("sparse","original_tests","current_tests","frozen_tree","manifest_sha","prepared"):
        check(state[k] == before[k], "same integration input " + k)
    for k in ("inputs","inputs_sha","argv_sha","image"):
        check(state[A][k] == base[A][k] == before[A][k],"same infer core")
    lib = state[B]["build"]
    check(state[A]["rc"] == lib["rc"] == 0 and min(lib["elapsed_ns"],state[A]["elapsed_ns"]) > 0,
          "production builds")
    check(lib["inputs"] == previous["production_inputs"] == 54 and
          lib["inputs_sha"] != before[B]["build"]["inputs_sha"], "new production source")
    selected,same,metric,elapsed = report_targets(state["targets"],before["targets"])
    hits = sum(map(len, selected.values()))
    count = sum(t[1] for t in e["REG"].values())
    check((count,hits)==(16,6), "registry and selected")
    inherited = previous["available_integrations"]
    total = native["library_registry"]["count"] + inherited
    passed = native["passed"] + hits
    return dict(commit=native["commit"],tree=native["src"],rlib=lib["image"],production_inputs=lib["inputs"],
                selected=selected, compiled_integrations=count,integration_passed=hits,reference_integrations=inherited,
                combined=dict(library_passed=native["passed"],integration_passed=hits,distinct_passes=passed,
                              registered_or_inherited=total,not_run=total-passed),
                aggregate_exact_except_timing=same,metric_summary_unchanged=metric == previous["aggregate"],
                aggregate=metric,elapsed_ns=elapsed,compile_ns={A:state[A]["elapsed_ns"],B:lib["elapsed_ns"]},
                previous_integration_receipt=PRIOR, library_receipt=LATEST, new_receipt=sha(path.read_bytes()))


def check_plan():
    before,previous,base,native = references()
    keys,matches,metrics,_ = report_targets(before["targets"],before["targets"])
    check(all(matches.values()) and metrics == previous["aggregate"], "original reader")
    return dict(commit=native["commit"],source=native["src"],launcher=sha((P/"replay424.py").read_bytes()),
                selected=keys,legacy_receipt=PRIOR,new_library_receipt=LATEST,library_passed=native["passed"],
                compiled_targets=len(e["REG"]),expected_registered=sum(t[1] for t in e["REG"].values()))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--verify"]:
        print(json.dumps(verify(Path(sys.argv[2])),sort_keys=True,indent=2))
    elif sys.argv[1:] == ["--plan"]:
        print(json.dumps(check_plan(),sort_keys=True,indent=2))
    else:
        check(P == U == S and (sys.argv[1:] == ["inner"] or len(sys.argv) == 3), "staged execution")
        e["main"](inner,"replay424.py",SUPPORT)
