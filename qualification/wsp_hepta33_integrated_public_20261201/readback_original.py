"""Read original official artifacts and metadata only. Never import project science."""
import hashlib, io, json, os, pathlib, time, urllib.request, zipfile
BASE = pathlib.Path(__file__).resolve().parent
C0, W0 = time.process_time(), time.monotonic()
CASES = ("grid_complete_33", "nongrid_weighted_alias_complete")
STATES = (
    (("A_root", 13877), ("A_success_pending", 13991), ("A_deadline_three", 13622)),
    (("B_early_wait", 13877), ("B_late_pending", 13906), ("B_late_three", 13820)),
)
def require(ok, label):
    if not ok: raise ValueError(label)
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def encoded(v):
    return (json.dumps(v, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
def canonical(v):
    return (json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")
def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        require(f.write(raw) == len(raw), "complete local byte write")
        f.flush(); os.fsync(f.fileno())
    sync_dir(path.parent)
    return pin(raw)
def no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "duplicate JSON key"); out[k] = v
    return out
def parse(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
def stream_copy(source, path, cap):
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0; h = hashlib.sha256()
    with path.open("xb") as f:
        while True:
            b = source.read(min(1 << 20, cap + 1 - n))
            if not b: break
            require(n + len(b) <= cap, "declared original byte extent")
            require(f.write(b) == len(b), "complete streamed write")
            n += len(b); h.update(b)
        f.flush(); os.fsync(f.fileno())
    sync_dir(path.parent)
    return {"bytes": n, "sha256": h.hexdigest()}
def whole_pin(path):
    n = 0; h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b: break
            n += len(b); h.update(b)
    return {"bytes": n, "sha256": h.hexdigest()}
q = parse((BASE / "DOWNLOAD.private.json").read_bytes())
expected = parse((BASE / "EXPECTED_SOURCE_PINS.json").read_bytes())
receipt = {"schema": "hepta33-integrated-independent-original-readback-v1",
           "status": "STARTED", "official_run": q["run"], "official_job": q["job"],
           "head": q["head"], "checks_completed": [], "error": None,
           "new_native_or_reference_or_model_evaluations": 0, "array_decodes": 0}
outer_path = BASE / ("Hepta33_Integrated_Public_Original_" + str(q["run"]) + ".zip")
summary = None
try:
    require(q["archive"]["bytes"] <= (900 << 20), "bounded official outer artifact")
    with urllib.request.urlopen(q["url"], timeout=30) as r:
        outer_pin = stream_copy(r, outer_path, q["archive"]["bytes"])
    require(outer_pin == q["archive"], "official outer full SHA and extent")
    receipt["outer_archive"] = outer_pin
    outer = {}
    with zipfile.ZipFile(outer_path) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and len(names) > 0, "unique nonempty outer members")
        require(set(names) <= {"RESULTS.zip", "FINAL_ACCEPTANCE.json", "ENVELOPE_FAILURE.json",
                               "ARCHIVE_REFUSAL.json"}, "fixed original outer members")
        for name in names:
            with z.open(name) as f:
                got = stream_copy(f, BASE / "original_outer" / name,
                                  (896 << 20) if name == "RESULTS.zip" else (4 << 20))
            outer[name] = got
    receipt["outer_members"] = outer
    receipt["checks_completed"].append("complete original outer bytes and all member CRC")
    if "RESULTS.zip" not in outer:
        for name in outer:
            if name.endswith(".json"):
                save(BASE / "evidence" / (name[:-5] + ".original.json"),
                     (BASE / "original_outer" / name).read_bytes())
        receipt["status"] = "ORIGINAL_OUTER_ONLY_NO_COMPLETE_SCIENCE_ARCHIVE"
    else:
        inner_path = BASE / "original_outer/RESULTS.zip"
        acceptance = parse((BASE / "original_outer/FINAL_ACCEPTANCE.json").read_bytes()) if "FINAL_ACCEPTANCE.json" in outer else None
        if acceptance is not None:
            require(outer["RESULTS.zip"] == acceptance["archive"], "inner original extent and SHA")
        with zipfile.ZipFile(inner_path) as z:
            names = z.namelist()
            require(len(names) == len(set(names)), "unique inner members")
            require(len(names) <= 8194, "inner member bound")
            for n in names:
                require(not n.startswith("/") and ".." not in pathlib.PurePosixPath(n).parts
                        and len(n.encode()) <= 512, "safe bounded original member")
            manifest_raw = z.read("MANIFEST.json")
            manifest = parse(manifest_raw)["files"]
            require(set(names) == set(manifest) | {"MANIFEST.json"}, "complete original manifest census")
            observed = {}
            for n in names:
                h = hashlib.sha256(); size = 0
                with z.open(n) as f:
                    while True:
                        b = f.read(1 << 20)
                        if not b: break
                        size += len(b); h.update(b)
                observed[n] = {"bytes": size, "sha256": h.hexdigest()}
                if n in manifest: require(observed[n] == manifest[n], "whole original member: " + n)
            def raw(n): return z.read(n)
            def doc(n): return parse(raw(n))
            sources = doc("SOURCE_MANIFEST.json")
            require(sources == expected, "independent expected full source closure")
            for n, wanted in expected.items():
                require(observed["source/" + n] == wanted, "original executable source: " + n)
            protocol = doc("PROTOCOL.original.json")
            require(pin(raw("PROTOCOL.original.json"))["sha256"] == q["protocol_sha256"], "frozen protocol")
            require(protocol["execution_source_files"] == expected, "source closure in protocol")
            official = doc("OFFICIAL_INVOCATION.json")
            require(official["GITHUB_SHA"] == q["head"] and official["GITHUB_RUN_ID"] == str(q["run"])
                    and official["GITHUB_RUN_NUMBER"] == "1" and official["GITHUB_RUN_ATTEMPT"] == "1"
                    and official["GITHUB_REF"] == protocol["execution_ref"], "official once identity")
            result = doc("RESULT.json")
            build = doc("BUILD_IDENTITY.json") if "BUILD_IDENTITY.json" in names else None
            if build is not None:
                require(observed["RUNNER.elf"] == build["ELF"] == result["standalone_ELF"], "original ELF identity")
                require(raw("RUNNER.elf")[:4] == b"\x7fELF" and build["standalone_builds"] == 1
                        and build["Cargo_commands"] == 0, "one standalone original executable")
            all_success = (acceptance is not None and acceptance["controlled_run_accepted"] is True
                           and result["scientific_cases_complete"] is True and result["failure"] is None)
            case_summaries = []
            if all_success:
                require(q["official_conclusion"] == "success" and len(result["phases"]) == 7,
                        "official success and exact phase census")
                require(acceptance["members"] == len(names), "final member census")
                require(acceptance["archive"] == outer["RESULTS.zip"], "final inner archive identity")
                for phase in result["phases"]:
                    p = phase["process"]
                    require(phase["started"] and phase["returned"] and p["child_exit_code"] == 0
                            and p["cleanup_certain"] and not p["timed_out"]
                            and not p["unexpected_descendants"], "closed successful original phase")
                    for stream, filename in (("stdout", "STDOUT.log"), ("stderr", "STDERR.log")):
                        require(observed["logs/" + phase["name"] + "/" + filename] == phase["streams"][stream],
                                "whole original command stream")
                prep = doc("inputs/PREPARATION_RESULT.json")
                require(prep["status"] == "COMPLETE" and prep["case_count"] == 2 and prep["file_count"] == 12,
                        "two public preparations returned")
                for ci, case in enumerate(CASES):
                    root = "cases/" + case + "/"
                    native, ref = root + "native/", root + "reference/"
                    n, r, w = doc(native+"NATIVE_RESULT.json"), doc(ref+"REFERENCE_RESULT.json"), doc(ref+"WIRE_COMPARE.json")
                    require(n["case"] == r["case"] == w["case"] == case, "case identities")
                    require(n["native_complete"] and not n["independent_reference_accepted"]
                            and n["compile_calls"] == n["evaluation_calls"] == 1, "one native compile/evaluate")
                    require(n["wide_attempted"] == n["wide_returned"] <= 1415446
                            and n["literal_attempted"] == n["literal_returned"] <= 5550, "native complete counters")
                    require(r["status"] == "COMPLETE" and r["reference_calls"] == r["wire_readbacks"] == 1
                            and r["additional_native_model_or_bellman_calls"] == 0, "independent reference census")
                    require(w["status"] == "PASS" and w["result"]["all_complete_path_values_equal"]
                            and not w["result"]["original_f64_or_hepta_checkpoint_or_quality_authority"], "full path comparison")
                    require(w["result"]["nodes"] == n["nodes"] and w["result"]["branches"] == n["edges"],
                            "native and comparison shape census")
                    ex = doc(native+"extras/EXTRAS_FINAL.json")
                    er = doc(ref+"extras/REFERENCE_FINAL.json")
                    require(ex["complete"] and ex["error"] is None and er["status"] == "COMPLETE_PUBLIC_SOURCE_REFERENCE",
                            "original extras terminal")
                    for suffix in ("attempted", "returned", "qualified"):
                        require(ex["summary"]["success85_"+suffix] == er["reference85_"+suffix] == 3,
                                "three returned and qualified states")
                        require(ex["summary"]["fee_"+suffix] == er["reference_fee_"+suffix] == 1,
                                "one returned and qualified fee guard")
                    states = []
                    for state, calls in STATES[ci]:
                        actual = doc(native+"extras/"+state+"/RETURN.json")
                        expected_state = doc(ref+"extras/"+state+".reference.json")
                        for k in ("complete", "attempted", "returned", "mask_predicates", "emission_predicates",
                                  "history_index_complete", "calls", "stages", "mass", "public", "bank", "words"):
                            require(actual[k] == expected_state[k], "original retained state byte-word comparison: "+state+"."+k)
                        require(actual["complete"] and actual["attempted"] == actual["returned"] == calls
                                and len(actual["words"]) == 85, "state original return census")
                        states.append({"state":state,"RN_attempted":actual["attempted"],"RN_returned":actual["returned"],
                                       "words":len(actual["words"]),"retained_stages":len(actual["stages"])})
                    fee = doc(native+"extras/fee/RETURN.json")
                    require(fee["complete"] and fee["error"] is None and not fee["trace_or_NDU_identity"],
                            "fee original return scope")
                    require([fee[k] for k in ("outer_attempted","outer_returned","rn_attempted","rn_returned",
                                               "nested_exact_attempted","nested_exact_returned")] == [36,36,6,6,18,18],
                            "fee fixed independent counters")
                    if ci == 0:
                        refuse = doc(native+"extras/A_budget_refusal/RETURN.json")
                        require((refuse["error"],refuse["attempted"],refuse["returned"]) ==
                                ("RN(OperationBudget)",954,953), "original budget refusal")
                        require(fee["decision"] == "SufficientForIdenticalEdgeFeeWords", "grid fee decision")
                    else:
                        refuse = doc(native+"extras/B_homogeneous_refusal/RETURN.json")
                        require((refuse["error"],refuse["attempted"],refuse["returned"]) ==
                                ("HomogeneousTargetIsNotDeploymentBelief",0,0), "original typed refusal")
                        require(fee["decision"] == "NotEstablished", "nongrid sufficient guard abstains")
                        require(all(w["result"]["declared_witnesses"][k] for k in (
                            "zero_chart_not_pruned","full_prefix_fee_differs_from_zero_prefix_extra",
                            "mass_and_b_not_identified","branch_weights_not_forced_to_one")), "weighted law witnesses")
                    exact_return = doc(ref+"EXACT_REFERENCE_RETURN.json")
                    case_summaries.append({"case":case,"native":n,"full_path_comparison":w["result"],
                        "reference_initial_return":exact_return,"states":states,
                        "extras_counts":ex["summary"],"fee_guard":fee,
                        "expected_refusal":{"error":refuse["error"],"attempted":refuse["attempted"],"returned":refuse["returned"]},
                        "original_wires":{f:observed[native+f] for f in ("COMPILE_RETURNED.bin","RETURNED.bin")}})
                cost = acceptance["cost_after_complete_ZIP_CRC_SHA"]
                require(cost["controlled_CPU_observed_prefix_seconds"] <= 300 and cost["wall_seconds"] <= 600,
                        "original controlled budget")
                require(cost["controlled_CPU_observed_prefix_seconds"] == cost["self_CPU_seconds"]+cost["waited_child_CPU_seconds"],
                        "waited cost counted once")
            else:
                cost = acceptance.get("cost_after_complete_ZIP_CRC_SHA") if acceptance else result.get("cost_before_archive")
            for n in names:
                if n.endswith(".json") and not n.startswith("source/"):
                    save(BASE/"evidence"/"original_members"/n, raw(n))
            for n in outer:
                if n.endswith(".json"):
                    save(BASE/"evidence"/(n[:-5]+".original.json"), (BASE/"original_outer"/n).read_bytes())
            receipt.update({"status": "COMPLETE_PUBLIC_CASES_AND_ORIGINALS_VERIFIED" if all_success else
                                      "COMPLETE_CLOSED_FAILURE_ORIGINALS_VERIFIED",
                            "inner_archive":outer["RESULTS.zip"],"inner_members":len(names),
                            "all_member_CRC_SHA_complete":True,"source_count":len(expected),
                            "ELF":build["ELF"] if build else None,"cases":case_summaries,
                            "actual_owner_cost":cost,"actual_owner_final_tail":"UNKNOWN",
                            "scientific_quality_or_original_private_equivalence":False})
            receipt["checks_completed"].append("complete original inner members, frozen sources and returned records")
            summary = {k:receipt.get(k) for k in ("status","official_run","official_job","head","outer_archive","inner_archive",
                         "inner_members","source_count","ELF","cases","actual_owner_cost","actual_owner_final_tail")}
except BaseException as e:
    receipt["status"] = "INDEPENDENT_READBACK_FAILED_WITH_ORIGINAL_BYTE_PREFIX"
    receipt["error"] = {"type":type(e).__name__,"message":str(e)}
finally:
    receipt["readback_CPU_before_receipt"] = time.process_time()-C0
    receipt["readback_wall_before_receipt"] = time.monotonic()-W0
    receipt["readback_final_write_exit_tail_measured"] = False
    save(BASE/"evidence/INDEPENDENT_READBACK.safe.json",encoded(receipt))
    if summary is not None: save(BASE/"evidence/SUMMARY.safe.json",encoded(summary))
    print(json.dumps({"status":receipt["status"],"error":receipt["error"],"cases":receipt.get("cases"),
                      "readback_CPU":receipt["readback_CPU_before_receipt"],
                      "readback_wall":receipt["readback_wall_before_receipt"]},sort_keys=True))
