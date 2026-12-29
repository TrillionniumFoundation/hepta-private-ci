"""P406. Reconcile retained Cargo messages and whole-service timing. No execution."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

P = Path(__file__).resolve().parent
SHA = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
TREE = "2cf04cbc100c84c59eb8c834532816dcbf116673"
ART = {
    "17919531726": ("x64",10194468,"f5e8e07659fe23f331be6f2637eaa32bc2a0ff3b203a0ea3615701f54d3f1921"),
    "17922745514": ("protocol",7378839,"cd9773d963952b88fc9298e0f3b45a6df15049da0df40b29d64452fb9b4b87de"),
}
CMD = ("cargo test --locked --release --manifest-path trillionnium/Cargo.toml "
       "-p trnm-pon-node --test public_v3_from_zero --no-run --message-format=json").split()
KEYS = ("usage_usec", "user_usec", "system_usec", "nr_periods", "nr_throttled", "throttled_usec")
H = "from-zero-native-host/"
M = "from-zero-native/"


def need(ok, description):
    if not ok:
        raise ValueError(description)


def h(raw):
    return sha256(raw).hexdigest()


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def cargo(stdout, env, all_rows):
    """Compare complete message multisets, not only package/version names."""
    lines = [json.loads(line) for line in stdout.splitlines()]
    need(lines[-1] == {"reason":"build-finished", "success":True}, "cargo success")
    kind = Counter(x["reason"] for x in lines)
    artifacts = [o for o in lines if o["reason"] == "compiler-artifact"]
    pkgs = {o["package_id"] for o in artifacts}
    tests = [o for o in artifacts if o["target"]["name"] == "public_v3_from_zero"]
    need(len(tests) == 1 and tests[0]["executable"] and tests[0]["target"]["kind"] == ["test"],
         "native target")
    rows, reused = [], []
    for item in lines:
        marker = item.pop("fresh", None)
        need((type(marker) is bool) == (item["reason"] == "compiler-artifact"), "cargo freshness field")
        row = canon(item)
        for k in ("CARGO_HOME","CARGO_TARGET_DIR"):
            need(env[k] and "@" + k + "@" not in row, "build root")
            row = row.replace(env[k], "@" + k + "@")
        rows.append(row)
        if marker is True:
            reused.append(row)
    ordered = sorted(rows)
    if all_rows:
        need(all_rows[0] == ordered, "normalized messages differ")
    all_rows.append(ordered)
    return dict(messages=kind, distinct_packages=len(pkgs), reused=len(reused),
                canonical_sha256=h(canon(ordered).encode()), stdout_sha256=h(stdout))


def counters(obj):
    data = dict(s.split() for s in obj["counters"]["cpu.stat"].splitlines())
    return {k:int(data[k]) for k in KEYS}


def project(directory, key, all_rows):
    _, size, pin = ART[key]
    raw = (directory/(key+".zip")).read_bytes()
    need(len(raw) == size and h(raw) == pin, "pinned ZIP")
    with ZipFile(BytesIO(raw)) as z:
        def read(k):
            return json.loads(z.read(k))

        def child(k, expected):
            record = read(k+"/process.json")
            need(record == expected and record["exit_code"] == 0 and not record["timed_out"], "returned child")
            for stream in ("stdout","stderr"):
                need(h(z.read(k+"/"+stream)) == record[stream+"_sha256"], "child output")
            need(record["user_cpu_ns"]+record["system_cpu_ns"] == record["cpu_ns"] and
                 record["wait4_cpu_resolution_ns"] == 1000, "process CPU")
            return [record["wall_ns"], record["cpu_ns"]]

        m = read(M+"manifest.json")
        p = read(H+"prepare-build.json")
        f = p["format_preparation"]
        need(p["completed"] and not p["native_tests_executed"] and
             m["source_before"] == m["source_after"] == p["source_before"] == p["source_after"], "source")
        s = m["source_before"]
        need(s["tracked_source_identity"] == read("source.json"), "source receipt")
        controller, result = read(H+"controller-result.json"), read(H+"child-result.json")
        need(controller["failure"] is None and not controller["final_host_errors"] and
             not result["host_errors"] and controller["systemd_run_exit"] == result["native_child_exit"] == 1 and
             controller["parent_reused"] is False, "parent context versus application result")
        need(s["tree"] == TREE and s["commit"] == SHA and
             s["tracked_source_identity"]["tracked_worktree_verified"], "fixed revision")
        need(z.read(H+"prepare-build.json") == z.read(M+"format-check/preparation.json") and
             h(z.read(H+"prepare-build.json")) == m["format_preparation"]["receipt_sha256"] and
             m["format_preparation"]["scope"] == "exact-source-preparation-outside-service",
             "outside format receipt")
        need(m["format"] == f["process"] and
             all(m[k] == f["tool_versions"][k] for k in ("rustc","cargo")), "same format and tool versions")
        for filename in ("process.json","stdout","stderr"):
            need(z.read(H+"prepare-format/"+filename) == z.read(M+"format-check/"+filename), "format alias")
        image = z.read(M+"public_v3_from_zero")
        need(h(image) == p["binary_sha256"] == m["binary_sha256_before"] == m["binary_sha256_after"],
             "same native image within job")
        env = p["build_env"]
        need(all(env[k] == v for k,v in m["build_env"].items()), "common build variables")
        need(m["build"]["command"] == p["process"]["command"] == CMD, "identical cargo command")
        builds = [cargo(z.read(k+"/stdout"), env, all_rows) for k in (H+"prepare-build", M+"build")]
        outside = [child(H+"prepare-format", f["process"]), child(H+"prepare-build",p["process"])]
        inside = [child(M+"format-copy",m["format_copy"]), child(M+"build",m["build"])]
        tests = [child(M+t["name"],t["process"]) for t in m["runs"]]
        need("signed_business_reports_confirmation" in m["runs"][-1]["name"], "last test scope")
        terminal = m["terminal"]
        need(m["all_named_tests_passed"] and all(t["passed"] for t in m["runs"]) and len(tests)==5 and
             terminal["native_execution_completed"] and terminal["finalization_completed"] and
             not terminal["acceptance_passed"] and not m["passed"] and
             m["failures"] == ["CONFIRMATION_TARGET"], "returned tests versus acceptance")
        stages = terminal["acceptance_stages"]
        reports = {}
        for stage, item in stages.items():
            content = z.read(M+item["path"])
            pin2 = {"bytes":len(content),"sha256":h(content),"state":"present"}
            need(item["before_validation"] == item["retained_report"] == pin2, "report pin")
            reports[stage] = [item["status"], h(content)]
        q = read(M+"confirmation/report.json")
        phases = []
        for phase in q["phases"]:
            phases.append([phase["requested_window_ns"],len(phase["honest_submissions"]),
                           len(phase["honest_history"]),len(phase["independent_history_page_replay"]),
                           sum(t["replay_accepted"] for t in phase["independent_history_page_replay"]),
                           int(phase["independent_final_confirmation_stage"] is not None),
                           phase["client_confirmed_transactions"]])
        samples = [read(H+k+".json") for k in ("inside-before","inside-after")]
        x,y = samples
        for k in ("parent","limits","installed_unit_sha256","service","boot_id"):
            need(x[k] == y[k], "same managed parent")
        need(not x["read_errors"] and not y["read_errors"] and x["limits"]["cpu.max.burst"]=="0" and
             x["limits"]["cpu.max"]=="25000 100000", "shared CPU limits")
        span = (datetime.fromisoformat(y["observed_utc"]) -
                datetime.fromisoformat(x["observed_utc"])) // timedelta(microseconds=1)
        return dict(zip_sha256=pin, manifest_sha256=h(z.read(M+"manifest.json")), source=s["commit"],
                    tree=s["tree"], test_sha256=s["test_sha256"], image=[len(image),h(image)],
                    tools=f["tool_versions"], jobs=int(env["CARGO_BUILD_JOBS"]), incremental=env["CARGO_INCREMENTAL"],
                    cargo=builds, outside=outside, inside=inside, returned=tests, phases=phases, reports=reports,
                    parent_readings=[counters(o) for o in samples], parent_utc_span_us=span,
                    preparation_set_names=sorted(k for k,v in env.items() if v is not None))


def calculate(rows):
    need(set(rows) == set(ART), "both jobs")
    pairs = [rows[k] for k in ART]
    same = ("source","tree","test_sha256","tools","jobs","incremental")
    need(all(pairs[0][k]==pairs[1][k] for k in same), "shared inputs")
    need(pairs[0]["image"][1] != pairs[1]["image"][1], "different final images")
    hashes = set()
    out = {}
    for key,(label,_,pin) in ART.items():
        r = rows[key]
        need(r["source"]==SHA and r["tree"]==TREE and r["zip_sha256"]==pin, "source and container")
        for c in r["cargo"]:
            need(c["messages"] == {"compiler-artifact":127, "build-script-executed":20, "build-finished":1}
                 and c["distinct_packages"]==97, "cargo structure")
            hashes.add(c["canonical_sha256"])
        need(r["cargo"][1]["reused"] == 127 and r["jobs"]==2 and r["incremental"]=="0", "inner freshness")
        need({k:v[0] for k,v in r["reports"].items()} ==
             {"confirmation_report":"failed","service_report":"passed","sustained_report":"passed"},
             "report acceptance")
        need(r["phases"] == [[4_000_000_000,7,7,7,7,1,1],
             [4_000_000_000,7,2,2,1,0,0] if label=="x64" else [4_000_000_000,7,4,3,3,0,0]],"window counts")
        left,right = r["parent_readings"]
        diff = {k:right[k]-left[k] for k in KEYS}
        need(all(v>=0 for v in diff.values()) and 0<diff["nr_throttled"]<=diff["nr_periods"], "sample deltas")
        need(len(r["outside"])==len(r["inside"])==2 and len(r["returned"])==5,"process accounting")
        waited = r["inside"]+r["returned"]
        accounted = [sum(pair[k] for pair in waited) for k in range(2)]
        outside = sum(pair[0] for pair in r["outside"])
        approx_wall = r["parent_utc_span_us"]*1000
        used_cpu = diff["usage_usec"]*1000
        # UTC and wait4 samples do not yield a single synchronized clock.
        out[label] = dict(cargo_fresh_true_counts=[c["reused"] for c in r["cargo"]],
            outside_steps_sum_ns=outside, inner_cargo_wall_ns=r["inside"][1][0],
            parent_sample_span_us=r["parent_utc_span_us"], parent_counter_delta=diff,
            period_counter_ratio_ppm=diff["nr_throttled"]*1_000_000//diff["nr_periods"],
            seven_children_wall_and_cpu_ns=accounted,
            parent_minus_seven_children_wall_and_cpu_ns=[approx_wall-accounted[0],used_cpu-accounted[1]],
            last_test_wall_and_cpu_ns=r["returned"][-1], accepted_pages=[p[4] for p in r["phases"]],
            in_window_confirmations=[p[6] for p in r["phases"]])
    need(len(hashes) == 1, "shared canonical Cargo multiset")
    return dict(run=51581706042, commit=SHA, normalized_cargo_sha256=hashes.pop(), equal_binary=False,
                prepare_environment_names_only_in_protocol=sorted(
                    set(pairs[1]["preparation_set_names"])-set(pairs[0]["preparation_set_names"])),
                jobs=out, window_throttle_impact_ns=None, baseline_passed=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives",type=Path,help="directory holding the two original numbered ZIP files")
    parser.add_argument("--project",action="store_true",help="print numeric inputs, requires --archives")
    args=parser.parse_args()
    if args.archives:
        all_rows=[]
        data={k:project(args.archives,k,all_rows) for k in ART}
    else:
        need(not args.project,"--project needs --archives")
        data=json.loads((P/"inputs.json").read_bytes())
    result=calculate(data)
    print(json.dumps(data if args.project else result,sort_keys=True,indent=2))
