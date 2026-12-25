"""Fixed successful isolation evidence; all original cache gates still execute."""
from pathlib import Path
import json
import os
import stat
import byte_inputs as bio
from byte_inputs import require, read_file, stamp
import worker_inputs as inputs

V9_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v9")
REPAIR = Path("/home/qian-qi/.cache/ndu-worker-v9-cache-isolation-282018167c22-v1")
REPAIR_SOURCE, REPAIR_OUTPUT = REPAIR / "source_v2", REPAIR / "repair_v2"
REPAIR_AUTH = REPAIR / "AUTH_v2.json"
V9_H = {"job_id": "1a2ad708b9a-d253-26c75", "request_digest": "9117cdec2de07f8ecbcd45075f68734d796ab84b3b47058d6644bd3fce813dba", "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True, "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}
V9_FILES = {"RESULT.json": {"bytes": 2428670, "sha256": "5a546c3c9525bb6e3ce3cea269d83b2dd853f9a1784389e91157127fe8dcdd82"}, "commands/compile_real_worker_host.argv.json": {"bytes": 550, "sha256": "f16c221eea9d631a1f0869c5bf0acb8b4ded6c15600f05167e5bc53fd6c64c24"}, "commands/compile_real_worker_host.receipt.json": {"bytes": 13290, "sha256": "a86dea7d838bb58f279c3d546b75bfc28cf407ced4ee00ca49849a2507045217"}, "commands/compile_real_worker_host.stderr.bin": {"bytes": 3825, "sha256": "6266a70e47923d956f34c20a95de7d816701320b23d2a584b76fe64581014a9c"}, "commands/compile_real_worker_host.stdin.bin": {"bytes": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}, "commands/compile_real_worker_host.stdout.bin": {"bytes": 1856084, "sha256": "ac64dee487442f55e0eed55606b7a6f1d90b2013539d16b050eed5b0438248e1"}, "commands/six_explicit_profile_tests.argv.json": {"bytes": 551, "sha256": "e7b80691280a6edd1100c67bacd44b5445f19ad3a616605089c4b022253ad441"}, "commands/six_explicit_profile_tests.receipt.json": {"bytes": 13065, "sha256": "406d9dcf3c0c996560d8c707788770bc8e7751cf720324e71cebac038e42a0f8"}, "commands/six_explicit_profile_tests.stderr.bin": {"bytes": 796, "sha256": "54c30472c9a16273ab5b454b1f5cd116ffd96377163be954812ae6f6bebf63b3"}, "commands/six_explicit_profile_tests.stdin.bin": {"bytes": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}, "commands/six_explicit_profile_tests.stdout.bin": {"bytes": 680, "sha256": "795f87ab54ebe9cd9d3c3617ef80a2437e66a2d49735a0236f2f1b1edb7ad0ca"}, "OUTPUT_MANIFEST.json": {"bytes": 1505, "sha256": "ca48a52939fde947a7e115e68b2832f03bdfd9dd5cb32ae907a48485fb1fda95"}, "FINALIZATION_FAILED.json": {"bytes": 198, "sha256": "b31d23beefc962bbcec73073d2a2de6bd157f4969246b3c7829c9fc814010204"}}
REPAIR_SPEC = {"root": "/home/qian-qi/.cache/ndu-worker-v9-cache-isolation-282018167c22-v1", "H": {"job_id": "1a2adadcc24-d253-27436", "request_digest": "ef7dfcd9ad402ca29e46e563e63110da0bf4426acab643b896707cf40466be0f", "exit_code": 0, "complete": True, "durable": True, "terminal_confirmed": True, "stdout_bytes": 426, "stderr_bytes": 0, "stdout_eof": True, "stderr_eof": True}, "result": {"bytes": 38830, "sha256": "c45c03ad09c8c71d658bc9f64b448e3ad44f21d67e03db8b173a389a601dedf2"}, "manifest": {"bytes": 273, "sha256": "381f951c88582e60a1369ae788174161ee7c92771ede996c22b414c4c9456f64"}, "authority": {"bytes": 657, "sha256": "4f6949c3d457e0529fbe0b8fed9b544771c8ec39f1a89cc55a698a3771ece1a8"}, "source_freeze": {"bytes": 281, "sha256": "f24f2eacbfa9cbcf6fe1b4f48334a7ee45bef623c81a61302b525b7c2e76d7b7"}, "source_publication": "4d9002a997a8c15dd2d6b1506bceedcfc9fd2a2b"}
ISOLATION_SOURCES = {"isolate_cache.py": {"bytes": 26214, "sha256": "cda62d8c45fc6d835643795794f11cbd90182003aed9efd660c8ac0e900267b1"}, "PLAN.json": {"bytes": 3935, "sha256": "df8c44acec4b9802f4a5c87f820fd0cd1f0b3706f17f8917463fabbb48f7cd12"}}
PAYLOAD = {"bytes":30241817,"sha256":"e99fa02d528f1a44d1e371af92cd63c149ead8952a7146ab6bd539c6e8cf2dab"}
STATE = {"schema":"ndu.worker.cache-repair-epoch.v11","v9_passes":[],"repair_passes":[],
    "first_error":None,"admitted":False,"after_complete":False,
    "v10_passes":[],"rules_passes":[],"rules_admitted":False,"rules_after_complete":False,
    "historical_v9_passed":False,"new_retained_baseline_policy":"first complete current-run sample",
    "external_writer_exclusion":None,"IO":[]}
V9 = None


def read_fixed(path, wanted, deadline, row, keep=False):
    row["active"] = str(path)
    found, raw, metadata = read_file(path, deadline, wanted["bytes"], keep=keep)
    row["observations"][str(path)] = {"pin":found,"metadata":metadata}
    require(found == wanted, "fixed_repair_or_v9_bytes:" + str(path))
    return raw


def retained_v9(authority, deadline):
    global V9
    before_io = dict(bio.IO)
    row = {"complete":False,"active":None,"observations":{}}
    require(len(STATE["v9_passes"]) < 2, "two_v9_original_passes")
    STATE["v9_passes"].append(row)
    inputs.INPUTS["cache_repair_epoch"] = STATE
    try:
        require(authority["retained_v9_H"] == V9_H and
                type(authority["retained_v9_H"]["exit_code"]) is int and
                authority["retained_v9_result"] == V9_FILES["RESULT.json"] and
                authority["retained_v9_manifest"] == V9_FILES["OUTPUT_MANIFEST.json"],
                "exact_v9_failure_H_and_originals")
        data = {}
        for name, wanted in V9_FILES.items():
            raw = read_fixed(V9_ROOT / "validation_run_v1" / name, wanted,
                             deadline, row, keep=name.endswith(".json"))
            if name.endswith(".json"):
                data[name] = json.loads(raw)
        failed = data["RESULT.json"]
        require(data["OUTPUT_MANIFEST.json"] == {"files":{k:v for k,v in V9_FILES.items()
                if k not in ("OUTPUT_MANIFEST.json","FINALIZATION_FAILED.json")}},
                "complete_v9_eleven_member_manifest")
        require(failed["schema"] == "ndu.worker.joint-original17-audio23.warm-resource.v9" and
                failed["passed"] is False and failed["passed_cases"] == 6 and
                failed["source_freeze_sha256"] == "2feb29a192de951df3e9d71d637cd369cf6e4eeb011d48e3d48be40f86512e54" and
                len(failed["source_before"]) == 120 and failed["source_before"] == failed["source_after"] and
                failed["first_error"] == {"type":"RuntimeError","message":"actual_expected_exit"} and
                [x["message"] for x in failed["cleanup_errors"]] ==
                ["exact_two_owned_names_same_regular_inode","single_new_cache_file",
                 "only_fixed_old_pack_alias","retained_failed_root_unchanged"] and
                failed["phases"] == dict(admission="completed",warm="completed",profile="completed",
                    compile="incomplete",borrow="not_run",runtime="not_run",memory="not_run",audio="not_run"),
                "v9_six_passed_and_four_close_failures_preserved")
        require([x["name"] for x in failed["commands"]] ==
                ["six_explicit_profile_tests","compile_real_worker_host"], "two_v9_owned_commands")
        for command, code in zip(failed["commands"], (0,101)):
            receipt = data["commands/" + command["name"] + ".receipt.json"]
            require(receipt == command["receipt"] and receipt["returncode"] == code and
                    type(receipt["returncode"]) is int and receipt["cleanup_error"] is None and
                    all(receipt[k] is True for k in ("wait_returned","waitpid_ECHILD","process_group_absent")) and
                    receipt["eof"] == {"stdout":True,"stderr":True}, "v9_named_children_reaped")
        resource = failed["inputs"]["compile_resource"]
        require(resource["readback_completed"] is True and resource["after_completed"] is True and
                resource["first_error"] is None and resource["files_added"] == 1 and
                resource["bytes_written"] == 60117 and resource["after_tree_files"] == 10461,
                "actual_v9_MODULES_addition_not_recreated")
        if len(STATE["v9_passes"]) == 2:
            require(STATE["v9_passes"][0]["complete"] and
                    row["observations"] == STATE["v9_passes"][0]["observations"], "v9_originals_first_last")
        V9 = failed
        row.update(complete=True,active=None,original_files=13,original_bytes=4319214,
                   passed_cases=6,remaining_not_run=34,compile_exit=101)
        return resource
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


def current_six(expected, deadline, row, payload=PAYLOAD):
    errors = []
    for path, record in expected.items():
        observation = {"metadata":None,"xattrs":None,"error":None}
        row["current_six"][path] = observation
        try:
            bio.check_time(deadline)
            p = Path(path)
            require(p.resolve(strict=True) == p, "repaired_path_canonical")
            st = p.lstat()
            observation["metadata"] = list(stamp(st))
            observation["xattrs"] = os.listxattr(p)
            require(observation["metadata"] == [int(x) for x in record["metadata"]] and
                    observation["xattrs"] == [] and stat.S_ISREG(st.st_mode) and
                    stat.S_IMODE(st.st_mode) == 0o600 and st.st_uid == st.st_gid == 1000 and
                    st.st_nlink == 2 and st.st_size == payload["bytes"],
                    "repaired_current_exact_metadata_and_two_links")
        except BaseException as exc:
            observation["error"] = {"type":type(exc).__name__,"message":str(exc)}
            errors.append(exc)
    if errors:
        raise errors[0]
    inodes = [tuple(x["metadata"][:2]) for x in row["current_six"].values()]
    require(len(inodes) == 6 and len(set(inodes)) == 3 and
            all(inodes.count(x) == 2 for x in inodes), "three_independent_two_name_groups")


def repair(authority, deadline):
    before_io = dict(bio.IO)
    row = {"complete":False,"active":None,"observations":{},"current_six":{}}
    require(len(STATE["repair_passes"]) < 2, "two_repair_evidence_passes")
    STATE["repair_passes"].append(row)
    inputs.INPUTS["cache_repair_epoch"] = STATE
    try:
        require(authority["cache_isolation"] == REPAIR_SPEC and
                type(authority["cache_isolation"]["H"]["exit_code"]) is int,
                "exact_actual_cache_isolation_epoch")
        spec = REPAIR_SPEC
        manifest = json.loads(read_fixed(REPAIR_OUTPUT/"MANIFEST.json",spec["manifest"],deadline,row,True))
        require(manifest["schema"] == "ndu.worker-cache-isolation.files.v1" and
                set(manifest["files"]) == {"RESULT.json","JOURNAL.jsonl"} and
                manifest["files"]["RESULT.json"] == spec["result"], "complete_repair_three_outputs")
        result = json.loads(read_fixed(REPAIR_OUTPUT/"RESULT.json",spec["result"],deadline,row,True))
        journal_pin = {"bytes":34616,"sha256":"94e8e6e307acf754bd4a8171ac85621f446574198788050a72b4f77b4fb86a2d"}
        require(manifest["files"]["JOURNAL.jsonl"] == journal_pin, "fixed_actual_repair_journal")
        journal = read_fixed(REPAIR_OUTPUT/"JOURNAL.jsonl",journal_pin,deadline,row,True)
        auth = json.loads(read_fixed(REPAIR_AUTH,spec["authority"],deadline,row,True))
        freeze = json.loads(read_fixed(REPAIR_SOURCE/"SOURCE_FREEZE.json",spec["source_freeze"],deadline,row,True))
        require(freeze == {"schema":"ndu.worker-cache-isolation.source-freeze.v1","files":ISOLATION_SOURCES},
                "exact_isolation_r2_source_freeze")
        raw_sources = {name:read_fixed(REPAIR_SOURCE/name,p,deadline,row,True)
                       for name,p in ISOLATION_SOURCES.items()}
        plan = json.loads(raw_sources["PLAN.json"])
        s = result["state"]
        require(auth["schema"] == "ndu.worker-cache-isolation.authority.v2" and
                auth["key"] == plan["key"] == "ndu-worker-v9-cache-isolation-282018167c22-v2" and
                auth["source_freeze"] == spec["source_freeze"] and
                auth["source_publication"] == s["source_publication"] == spec["source_publication"] and
                auth["external_writer_exclusion"] is None and s["external_writer_exclusion"] is None and
                auth["known_H_statuses"] == s["known_H_statuses"] and
                s["authority_pin"] == spec["authority"], "same_actual_repair_authority_scope")
        require(result["schema"] == "ndu.worker-cache-isolation.result.v1" and result["passed"] is True and
                result["cleanup_errors"] == [] and s["first_error"] is None and s["phase"] == "complete" and
                s["copies"] == s["installed_groups"] == 3 and s["old_removed"] == 6 and
                result["old_payload_write_calls"] == 0 and result["unknown_names_addressed"] is False and
                result["old_failure_rewritten"] is False and result["new_retained_epoch_established"] is False and
                result["namespace_exclusion_verified_by_script"] is False, "completed_repair_not_global_writer_proof")
        require(len(s["steps"]) == 30 and all(x["syscall_returned"] is True and
                x["directory_sync_complete"] is True for x in s["steps"]), "all_thirty_repair_steps_saved")
        lines = journal.splitlines()
        require(journal.endswith(b"\n") and len(lines) == 62 and result["journal"]["pin"] == journal_pin and
                result["journal"]["complete_records_written"] == result["journal"]["complete_records_fsynced"] == 62,
                "complete_repair_journal_bytes")
        events = [json.loads(x) for x in lines]
        require([e["sequence"] for e in events] == list(range(62)) and
                events[0]["event"] == "admitted" and events[-1]["event"] == "verified_complete",
                "ordered_repair_journal")
        for i,step in enumerate(s["steps"]):
            require(events[1+2*i]["event"] == "intent" and events[2+2*i] ==
                    {"sequence":2+2*i,"event":"done","detail":step}, "repair_done_matches_saved_step")
        before = result["source_before"]
        require(s["source_after"] == {k:{"pin":v["pin"],"metadata":v["metadata"]} for k,v in before.items()} and
                before[str(REPAIR_AUTH)]["pin"] == spec["authority"] and
                before[str(REPAIR_SOURCE/"SOURCE_FREEZE.json")]["pin"] == spec["source_freeze"] and
                all(before[str(REPAIR_SOURCE/n)]["pin"] == p for n,p in ISOLATION_SOURCES.items()),
                "complete_isolation_source_first_last")
        require(s["old_before"]["pin"] == s["old_after"]["pin"] == PAYLOAD and
                int(s["old_before"]["metadata"][5]) == 17 and int(s["old_after"]["metadata"][5]) == 11,
                "old_inode_payload_preserved_declared_link_change")
        paths = [str(Path(g["root"])/plan[role+"_relative"]) for g in plan["groups"]
                 for role in ("primary","alias")]
        require(len(s["after"]) == 6 and [x["path"] for x in s["after"]] == paths and
                all(x["pin"] == PAYLOAD and len(x["metadata"]) == 9 for x in s["after"]),
                "six_fixed_repair_endpoints")
        expected = {x["path"]:x for x in s["after"]}
        for i in range(0,6,2):
            require(s["after"][i]["metadata"] == s["after"][i+1]["metadata"], "repaired_pair_exact_metadata")
        require(all(x["metadata"][:2] != s["old_after"]["metadata"][:2] for x in s["after"]),
                "new_inodes_are_not_old_inode")
        current_six(expected,deadline,row)
        if len(STATE["repair_passes"]) == 2:
            first = STATE["repair_passes"][0]
            require(first["complete"] and row["observations"] == first["observations"] and
                    row["current_six"] == first["current_six"], "repair_evidence_and_six_names_first_last")
            STATE["after_complete"] = True
        row.update(complete=True,active=None,actual_H=spec["H"],source_publication=spec["source_publication"],
                   producer_work_before_outputs=result["work_before_outputs"])
        STATE["admitted"] = True
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


V10_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v10")
V10_H = {"job_id":"1a2add19e00-d253-27838","request_digest":"a4bd694375c7979e1b7fa7c7479592ba77c04923fae08fd127b246eec52c3914","exit_code":1,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":False}
V10_FILES = {"RESULT.json":{"bytes":252508,"sha256":"9da44320571710efb9bbda99f28a5383c9d3a40877cc0bab37a46ccaf0e75e91"},"OUTPUT_MANIFEST.json":{"bytes":119,"sha256":"0e7099a2f5d7d0770ea37572d694fc2fa4d094cb9c8fdcb6c20363b15d6f9921"}}
OBSERVATION_SPEC = {"publication":"4cc060db831df4997b40011fc9c896f05f95623c","H":{"job_id":"1a2add65f7e-d253-278b6","request_digest":"d406d2135bdc21a8e839121a3a2a152608d10c12aebac46a445f0ea1bfdfb008","exit_code":0,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_bytes":31505,"stderr_bytes":0,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":False},"files":{"OBSERVATION.json":{"bytes":31505,"sha256":"f728d0536cd12b011dc466f04b184a30ff0e2fb63f7c0b842636cf655ba77e4a"},"RULES_PACK_FULL_SHA_INFO.json":{"bytes":670,"sha256":"8aa82e66a8397251fd73706cbd7322d176d52f103994bba9c875a2c53e1d9942"}}}
RULES_SOURCE, RULES_OUTPUT = REPAIR / "source_v3", REPAIR / "repair_v3"
RULES_AUTH = REPAIR / "AUTH_v3.json"
RULES_SOURCES = {"isolate_cache.py":{"bytes":30034,"sha256":"9ad31851e10eda3f61b9f096e1fec36c8b36adf91868e8f76ab073b150998311"},"PLAN.json":{"bytes":5957,"sha256":"c72f2957f2b6b36843834f3f1f54e387fa875f28c5a99caa35ede5d5b86cbfb7"}}
RULES_SPEC = {"root":"/home/qian-qi/.cache/ndu-worker-v9-cache-isolation-282018167c22-v1","H":{"job_id":"1a2adec04af-d253-27b47","request_digest":"fae9a065696ca5871a1e61e19608dff1588a26e7cd2b302ac538533f5e281eee","exit_code":0,"complete":True,"durable":True,"terminal_confirmed":True,"stdout_bytes":427,"stderr_bytes":0,"stdout_eof":True,"stderr_eof":True,"timed_out":False,"cancelled":False},"result":{"bytes":37547,"sha256":"5af196c77fd9ac57a819fd5d3a6499c84bd8ed9bc610a5b3060ea1c27c01cf83"},"manifest":{"bytes":273,"sha256":"570ef593a8a079a01c27f942b6f7a91ea9243e215a63f33176f0b506e9cea39e"},"journal":{"bytes":35300,"sha256":"a712eb90c6be2d781308ae3941aacab64e5e311d038903978da932272a21c03e"},"authority":{"bytes":1338,"sha256":"d645183b2df7ab0f78408fc32387412cf435f682d102cf63d899def0093d7a9e"},"source_freeze":{"bytes":281,"sha256":"eb61b1f132e698a26702b87cfbd06d3979291a23d4b715072ca224280311d617"},"source_publication":"6fb484173dd9c149f4b3ee0ac120551622605b51"}
RULES_PAYLOAD = {"bytes":41746216,"sha256":"e984cecea946c99e347e59f5d105bdf6d9ba1de23e67e97560fdc427ca676558"}


def retained_v10(authority, deadline):
    before_io = dict(bio.IO)
    row = {"complete":False,"active":None,"observations":{}}
    require(len(STATE["v10_passes"]) < 2, "two_v10_failure_observation_passes")
    STATE["v10_passes"].append(row)
    inputs.INPUTS["cache_repair_epoch"] = STATE
    try:
        require(authority["retained_v10_H"] == V10_H and
                type(authority["retained_v10_H"]["exit_code"]) is int and
                authority["retained_v10_result"] == V10_FILES["RESULT.json"] and
                authority["retained_v10_manifest"] == V10_FILES["OUTPUT_MANIFEST.json"] and
                authority["rules_observation"] == OBSERVATION_SPEC,
                "exact_v10_failure_and_sixty_name_observation")
        data = {n:json.loads(read_fixed(V10_ROOT/"validation_run_v1"/n,p,deadline,row,True))
                for n,p in V10_FILES.items()}
        observed = {n:json.loads(read_fixed(REPAIR/"evidence_v3"/n,p,deadline,row,True))
                    for n,p in OBSERVATION_SPEC["files"].items()}
        failed = data["RESULT.json"]
        require(data["OUTPUT_MANIFEST.json"] == {"files":{"RESULT.json":V10_FILES["RESULT.json"]}} and
                failed["schema"] == "ndu.worker.joint-original17-audio23.repaired-cache-macro.v10" and
                failed["source_freeze_sha256"] == "ea27793e722cb94ca9de8e99e0b28c35846adbd9619dc58337b0e7e955d7c19d" and
                failed["passed"] is False and failed["passed_cases"] == 0 and failed["commands"] == [] and
                failed["first_error"] == {"type":"RuntimeError","message":"exact_two_owned_names_same_regular_inode"} and
                failed["cleanup_errors"] == [{"phase":"old_cache","type":"RuntimeError","message":"cache_first_pass_must_be_complete"}] and
                failed["python_cleanup"] == [] and len(failed["source_before"]) == 121 and
                failed["source_before"] == failed["source_after"] and
                failed["phases"] == dict(admission="incomplete",warm="not_run",profile="not_run",
                    compile="not_run",borrow="not_run",runtime="not_run",memory="not_run",audio="not_run"),
                "v10_failure_zero_commands_macro_not_applied")
        old = failed["old_cache_checks"][0]
        require(old["complete"] is False and len(old["owned_pairs"]) == 5 and
                old["active_relative"] == "git/db/rules_rust-7226a686fb7656c8/objects/pack/pack-731c0e9ba3ffb28fc68a6a7eb741e3c837885b07.pack" and
                failed["inputs"]["cache_repair_epoch"]["admitted"] is True and
                failed["inputs"]["cache_repair_epoch"]["after_complete"] is True,
                "v10_r2_passed_rules_sixth_pair_failed")
        obs = observed["OBSERVATION.json"]
        require(obs["complete"] is True and obs["names"] == 60 and obs["pairs"] == 30 and
                len(obs["observations"]) == 60 and len(obs["checks"]) == 30 and
                all(x["error"] is None and x["first"] == x["last"] for x in obs["observations"]) and
                sum(x["fixed_pair_metadata_gate"] is True for x in obs["checks"]) == 27 and
                obs["cache_payload_bytes_read"] == obs["cache_writes"] == 0 and
                obs["global_writer_exclusion"] is None, "saved_sixty_name_scope_not_new_live_proof")
        if len(STATE["v10_passes"]) == 2:
            require(STATE["v10_passes"][0]["complete"] and
                    row["observations"] == STATE["v10_passes"][0]["observations"],
                    "v10_and_saved_observation_first_last")
        row.update(complete=True,active=None,actual_H=V10_H,observation_H=OBSERVATION_SPEC["H"],
                   passed_cases=0,commands=0,macro_native_applied=False)
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})


def rules_repair(authority, deadline):
    before_io = dict(bio.IO)
    row = {"complete":False,"active":None,"observations":{},"current_six":{}}
    require(len(STATE["rules_passes"]) < 2, "two_rules_evidence_passes")
    STATE["rules_passes"].append(row)
    inputs.INPUTS["cache_repair_epoch"] = STATE
    try:
        require(authority["rules_cache_isolation"] == RULES_SPEC and
                type(authority["rules_cache_isolation"]["H"]["exit_code"]) is int,
                "exact_actual_rules_cache_isolation_epoch")
        require(STATE["admitted"] and STATE["v10_passes"][-1]["complete"],
                "r2_and_v10_current_evidence_before_r3")
        spec = RULES_SPEC
        manifest = json.loads(read_fixed(RULES_OUTPUT/"MANIFEST.json",spec["manifest"],deadline,row,True))
        require(manifest["schema"] == "ndu.worker-cache-isolation.files.v1" and
                set(manifest["files"]) == {"RESULT.json","JOURNAL.jsonl"} and
                manifest["files"]["RESULT.json"] == spec["result"], "complete_repair_three_outputs")
        result = json.loads(read_fixed(RULES_OUTPUT/"RESULT.json",spec["result"],deadline,row,True))
        journal_pin = RULES_SPEC["journal"]
        require(manifest["files"]["JOURNAL.jsonl"] == journal_pin, "fixed_actual_repair_journal")
        journal = read_fixed(RULES_OUTPUT/"JOURNAL.jsonl",journal_pin,deadline,row,True)
        auth = json.loads(read_fixed(RULES_AUTH,spec["authority"],deadline,row,True))
        freeze = json.loads(read_fixed(RULES_SOURCE/"SOURCE_FREEZE.json",spec["source_freeze"],deadline,row,True))
        require(freeze == {"schema":"ndu.worker-cache-isolation.source-freeze.v1","files":RULES_SOURCES},
                "exact_isolation_r3_source_freeze")
        raw_sources = {name:read_fixed(RULES_SOURCE/name,p,deadline,row,True)
                       for name,p in RULES_SOURCES.items()}
        plan = json.loads(raw_sources["PLAN.json"])
        s = result["state"]
        require(auth["schema"] == "ndu.worker-cache-isolation.authority.v3" and
                auth["key"] == plan["key"] == "ndu-worker-v9-cache-isolation-282018167c22-v3" and
                auth["source_freeze"] == spec["source_freeze"] and
                auth["source_publication"] == s["source_publication"] == spec["source_publication"] and
                auth["external_writer_exclusion"] is None and s["external_writer_exclusion"] is None and
                auth["known_H_statuses"] == s["known_H_statuses"] and
                s["authority_pin"] == spec["authority"], "same_actual_repair_authority_scope")
        require(result["schema"] == "ndu.worker-cache-isolation.result.v1" and result["passed"] is True and
                result["cleanup_errors"] == [] and s["first_error"] is None and s["phase"] == "complete" and
                s["copies"] == s["installed_groups"] == 3 and s["old_removed"] == 6 and
                result["old_payload_write_calls"] == 0 and result["unknown_names_addressed"] is False and
                result["old_failure_rewritten"] is False and result["new_retained_epoch_established"] is False and
                result["namespace_exclusion_verified_by_script"] is False, "completed_repair_not_global_writer_proof")
        require(len(s["steps"]) == 30 and all(x["syscall_returned"] is True and
                x["directory_sync_complete"] is True for x in s["steps"]), "all_thirty_repair_steps_saved")
        lines = journal.splitlines()
        require(journal.endswith(b"\n") and len(lines) == 62 and result["journal"]["pin"] == journal_pin and
                result["journal"]["complete_records_written"] == result["journal"]["complete_records_fsynced"] == 62,
                "complete_repair_journal_bytes")
        events = [json.loads(x) for x in lines]
        require([e["sequence"] for e in events] == list(range(62)) and
                events[0]["event"] == "admitted" and events[-1]["event"] == "verified_complete",
                "ordered_repair_journal")
        for i,step in enumerate(s["steps"]):
            require(events[1+2*i]["event"] == "intent" and events[2+2*i] ==
                    {"sequence":2+2*i,"event":"done","detail":step}, "repair_done_matches_saved_step")
        require(s["v10_failure"] == {"first_error":{"type":"RuntimeError","message":"exact_two_owned_names_same_regular_inode"},
                "passed_cases":0,"commands":[]} and
                s["prior_crossterm_repair"] == {"passed":True,"repeated":False,"pin":REPAIR_SPEC["result"]} and
                s["saved_pair_observation"] == {"names":60,"pairs":30,"metadata_passes":27,
                    "current_six_rules_stamp":plan["current_observation"]["stamp"],
                    "pin":OBSERVATION_SPEC["files"]["OBSERVATION.json"],"live_all_pairs_rechecked":False},
                "actual_r3_v10_r2_sixty_name_joins")
        before = result["source_before"]
        expected_sources = {str(RULES_AUTH):spec["authority"],
            str(RULES_SOURCE/"SOURCE_FREEZE.json"):spec["source_freeze"],
            **{str(RULES_SOURCE/n):p for n,p in RULES_SOURCES.items()}}
        for key in ("python","original_result","original_manifest","prior_repair_result",
                    "all_pair_observation","payload_sha_info"):
            p = plan[key]
            expected_sources[p["path"]] = {k:p[k] for k in ("bytes","sha256")}
        require(len(expected_sources) == 10 and set(before) == set(expected_sources) and
                all(before[p]["pin"] == value for p,value in expected_sources.items()),
                "all_ten_fixed_r3_source_inputs")
        require(s["source_after"] == {k:{"pin":v["pin"],"metadata":v["metadata"]} for k,v in before.items()} and
                before[str(RULES_AUTH)]["pin"] == spec["authority"] and
                before[str(RULES_SOURCE/"SOURCE_FREEZE.json")]["pin"] == spec["source_freeze"] and
                all(before[str(RULES_SOURCE/n)]["pin"] == p for n,p in RULES_SOURCES.items()),
                "complete_isolation_source_first_last")
        require(s["old_before"]["pin"] == s["old_after"]["pin"] == RULES_PAYLOAD and
                s["old_before"]["metadata"] == plan["current_observation"]["stamp"] and
                int(s["old_after"]["metadata"][5]) == 11,
                "old_inode_payload_preserved_declared_link_change")
        paths = [str(Path(g["root"])/plan[role+"_relative"]) for g in plan["groups"]
                 for role in ("primary","alias")]
        require(len(s["after"]) == 6 and [x["path"] for x in s["after"]] == paths and
                all(x["pin"] == RULES_PAYLOAD and len(x["metadata"]) == 9 for x in s["after"]),
                "six_fixed_repair_endpoints")
        expected = {x["path"]:x for x in s["after"]}
        for i in range(0,6,2):
            require(s["after"][i]["metadata"] == s["after"][i+1]["metadata"], "repaired_pair_exact_metadata")
        require(all(x["metadata"][:2] != s["old_after"]["metadata"][:2] for x in s["after"]),
                "new_inodes_are_not_old_inode")
        current_six(expected,deadline,row,RULES_PAYLOAD)
        if len(STATE["rules_passes"]) == 2:
            first = STATE["rules_passes"][0]
            require(first["complete"] and row["observations"] == first["observations"] and
                    row["current_six"] == first["current_six"], "repair_evidence_and_six_names_first_last")
            STATE["rules_after_complete"] = True
        row.update(complete=True,active=None,actual_H=spec["H"],source_publication=spec["source_publication"],
                   producer_work_before_outputs=result["work_before_outputs"])
        STATE["rules_admitted"] = True
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__,"message":str(exc)}
        raise
    finally:
        STATE["IO"].append({k:bio.IO[k]-before_io[k] for k in before_io})
