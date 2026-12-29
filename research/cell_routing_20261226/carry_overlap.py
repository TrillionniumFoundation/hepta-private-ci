"""Compare the original service lanes with the two native hosts, without pooling duplicate cases."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
IMAGE = "e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d"


def must(ok):
    if not ok:
        raise ValueError("different early or conditional observation")


def load(path, spec):
    data = path.read_bytes()
    must(sha256(data).hexdigest() == spec["sha256"])
    if "bytes" in spec:
        must(len(data) == spec["bytes"])
    return json.loads(data)


def service(root):
    result = json.loads((root/"actual/chain/CHAIN_RESULT.json").read_bytes())
    must(result["all_passed"] is True and result["elf_sha256"] == IMAGE
         and result["carry_lane"] == "baseline" and result["logical_calls"] == 100)
    derive = load(root/"actual/chain/DERIVATION.json", result["derivation"])
    actual = load(HERE/"carry_results.json", {"sha256":"f7de846c3a8833ec3711f336b559df83fa631c4b3b9001fcc642d1c56069d3d0"})
    cases = actual["records"]
    must(len(derive["records"]) == 80 and len(cases) == 20 and actual["retained"]["image"] == IMAGE)
    for phase,n in (("early",20), ("late",80)):
        w = load(root/("actual/chain/"+phase.upper()+"_WORKLOAD.json"),result[phase+"_workload"])
        must(len(w["cases"]) == n and w["warmup_iterations"] == 0 and w["repetitions"] == 1)
        entry = result[phase+"_measurement"]
        pins = load(root/("provider/"+phase+"/MEASUREMENT_ARTIFACT.json"),entry["artifact_reference_file"])
        must(pins == entry["official_artifact"] and pins["sha256"] == entry["measurement"]["sha256"])
        record = load(root/("provider/"+phase+"/MEASUREMENT.json"),entry["measurement"])
        for lane in ("baseline","candidate"):
            report = record["native_runs"][lane]["normal"]["report"]
            must(report["artifact_sha256"] == IMAGE == record[lane+"_artifact"]["sha256"])
            must(report["complete"] is True and report["warmup"] == 0 and report["repetitions"] == 1)
            must(report["measured_calls"] == report["completed_cases"] == report["planned_cases"] == n)
            for i,(c,obs) in enumerate(zip(w["cases"], report["observations"],strict=True)):
                must(c["function"] == "remaining" and obs["status"] == "returned"
                     and obs["mismatch"] is False)
                parent,t = (i,0) if phase == "early" else (i//4,i%4+1)
                group = cases[parent]
                early = group["events"][0][-1]
                e = group["events"][t]
                must(c["arguments"] == e[:5] and obs["values"] == e[-1:])
                if phase == "late":
                    r = derive["records"][i]
                    must(r["plan_index"] == r["actual_early_observation_index"] == parent)
                    must(r["target"] == t-1 and r["original_case_index"] == parent*5+t)
                    must(r["policy_index"] == group["policy"] and r["units"] == group["units"])
                    must(early == c["arguments"][0] == r["actual_early_returned"] == r["late_budget_input"])
                    must(r["late_spend"] == e[1:5] and r["independently_expected_return"] == e[-1])
    return {p:result[p+"_measurement"]["measurement"]["sha256"] for p in ("early","late")}


def main(root):
    reports = [load(HERE/file, {"sha256":pin}) for file,pin in (
        ("carry_screen.json","0519c863ecb16aead5070f40c82f3a177186d6d0ae0cf1e53e1ab1da363df3b8"),
        ("carry_screen_other.json","fb38639327d8382162ec50faf6346e61d071b26854f8bc6fea6fe9c520dec56c"))]
    environments = [{key:r.pop(key) for key in ("np","sqlite","python")} for r in reports]
    must(environments[0]!=environments[1] and reports[0] == reports[1])
    must(reports[0]["images"][1] == IMAGE and reports[0]["per_image"]["post_restart_rows"] == 1472)
    out = {"environments":environments, "all_non_environment_fields_equal":True,
           "duplicate_service_cases_per_lane":100, "measurement":service(root),
           "additional_independent_cases":0, "new_native_execution_by_checker":False}
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
