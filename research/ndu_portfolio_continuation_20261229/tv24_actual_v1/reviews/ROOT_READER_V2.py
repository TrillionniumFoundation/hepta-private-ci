"""Read retained TV24 bytes only. No project imports, candidate calls, or references."""
import collections
import hashlib
import json
import math
import pathlib
import stat
import sys
import zipfile
from fractions import Fraction

EXPECTED = json.loads("[{\"path\":\"BUILD_RECEIPT_V1.json\",\"bytes\":2421,\"sha256\":\"11ce1104de7d20bb3e4007f5150dda4c520067ac98e1f0b65548c5a88ccb8b59\",\"git_blob\":\"8b840042f315b96839ec5b0a3670ead9db34b052\"},{\"path\":\"BUILD_RUN.py\",\"bytes\":11909,\"sha256\":\"64f750ba0bd0523ad5f3992c1c5e61b6bfb2c5031377e0d0102714a3af7f7420\",\"git_blob\":\"2dd4776a165b636c8d42a8a34ee977f20f4f15e9\"},{\"path\":\"LOCAL_INVOCATION_V1.json\",\"bytes\":819,\"sha256\":\"bba13e5305a910239b1ce9c1b8801e5adb37cf773733dc430320fee116e6dc57\",\"git_blob\":\"c840f064efe89eeba7c284a3b59d5c2c3fe7ba89\"},{\"path\":\"ORCHESTRATE_ONCE.js\",\"bytes\":9760,\"sha256\":\"fbfb3100cf27bd46ccaf5bf8640d1cfbbd8c1be7badea58882eb11687c43933a\",\"git_blob\":\"f9e954553452d613115d86490888bccb761ec1af\"},{\"path\":\"RUN_PROTOCOL_V1_ZH.md\",\"bytes\":4085,\"sha256\":\"4236f8c84cda2b909b62775f9d9fa85853e6ebde8ec5fa692351ccf35f1a1046\",\"git_blob\":\"25f8639dbde26a0246045dad618e55dbda150b34\"},{\"path\":\"RUN_V1.json\",\"bytes\":7860,\"sha256\":\"ba47701fcaf4acab4b3b90b9c630682c59fc6ce8c5c18b9a52aadaf191f5852d\",\"git_blob\":\"b543b26c8637a8166591f92d013d76a1574b4240\"},{\"path\":\"SCIENCE_WRITER_CONTRACT_V1.json\",\"bytes\":10033,\"sha256\":\"b2be7b37b2fd21ead2aed5c8a3e77bd930e4bce0e9534ef4d4d720fd1d5212e2\",\"git_blob\":\"38df6b42aadd64eea2edffc4b8e6f5a5b3e0ab2c\"},{\"path\":\"SOURCE_FREEZE_V1.json\",\"bytes\":7695,\"sha256\":\"6dbc4e4a47ce2776fdc9919b4c7e544c5a52dc2ca12c9917a27917755236b625\",\"git_blob\":\"00c44f50209578258101fd7e2f1de3ff3a253f08\"},{\"path\":\"basis/INDEPENDENT_WRITER_MAP_V1.json\",\"bytes\":9979,\"sha256\":\"9f8d05010e2bf7850ccf0b0797b16171aec00894566a7cf6fa261b657b575664\",\"git_blob\":\"b57cdd3ca854c36d03743b7805e8d8bd176eea77\"},{\"path\":\"basis/LOCAL_ENVIRONMENT_BEFORE_V1.json\",\"bytes\":4362,\"sha256\":\"21702c54a437dd8a6f555a3fe99b1e324b962cd5afd31617aee6a5ce45114633\",\"git_blob\":\"1e36530b74338fbef1a13d417eaf18a23564992c\"},{\"path\":\"basis/PARENT_RUNTIME_ORIGINALS_V1.json\",\"bytes\":77904,\"sha256\":\"6a08153c9242a4e53713aae816d024e5d5c9d364a3d3b5fd9ca65840ba7ca5dc\",\"git_blob\":\"38ba4c8bd0596636bcccaa533c0fbd07ee5497de\"},{\"path\":\"basis/ROOT_SCIENCE_SOURCE_ACCEPTANCE_V2.json\",\"bytes\":4255,\"sha256\":\"ac4b50b70d77bc1fb385c32f1a4d46c804cbbf7740f258e515b8845b9f8240b6\",\"git_blob\":\"836fc364c9c2b242c64494e289af7447062681f5\"},{\"path\":\"basis/ROUTE_SCOPE_V1.json\",\"bytes\":566,\"sha256\":\"33fd3ed2e270e5abd835e56d4bdd7b1ad5dd05638fb102fbbd2bfbc16ad13bbf\",\"git_blob\":\"bf717b9dda853d99983a3e7752d2514fdaec2642\"},{\"path\":\"basis/SCIENTIFIC_PACKET_IDENTITIES_V1.json\",\"bytes\":5969,\"sha256\":\"f04c127eb0ce430992fdb4edb4a2a4da26fc4c982a1cfe535ff5e9b785660770\",\"git_blob\":\"39cd3f35d9fb3a1b73d6248383f2e0ac60b1ba92\"},{\"path\":\"basis/TRANSPORT_DELTA_V1.json\",\"bytes\":82388,\"sha256\":\"4976d09356b972d9c4db7ee1f57425cfa34ed8c3e7f5f916a978c1fb9d8eb6d9\",\"git_blob\":\"5fbf6f3ae669f4c50d25867a6b31fb117faca1ee\"},{\"path\":\"science/ADD_QUALIFICATION24_SOURCE_V2.patch\",\"bytes\":75109,\"sha256\":\"66f6b584815193064e3c8bac32f0e37b667a8aa7733bc212b29515eb3dd697f2\",\"git_blob\":\"7998a121f18c1e2a339763f81df5c1f9ce1196d2\"},{\"path\":\"science/AUTHOR_SOURCE_REVIEW_V2.json\",\"bytes\":18564,\"sha256\":\"f598efd087569144656772b06b2c581c0f6b25353dc2ad14b488089e28581c5f\",\"git_blob\":\"27656b88590570ead6688cabe19a324dcbb9f6e3\"},{\"path\":\"science/CAPACITY_AND_REFERENCE_PROOF_V1_ZH.md\",\"bytes\":6992,\"sha256\":\"acf15d4c75b615a3113320ad643342037bbf215eae8d1d12124dad744c9c527a\",\"git_blob\":\"dfed053636fde804a426b41432b90d6bae7e0276\"},{\"path\":\"science/FIX_FINAL_FLUSH_DEADLINE_V2.patch\",\"bytes\":495,\"sha256\":\"65f4b0552f7981be9584afa206bde1690d67e9a25ef763665ede9f0151f1a099\",\"git_blob\":\"1fbfe5bf272c0ddda89ad70ba12181f3a4ba772e\"},{\"path\":\"science/FREEZE_V2.json\",\"bytes\":14925,\"sha256\":\"cf17d039369b2de53805dc92ec654feb65745689cb9952930c0a97a4bdd1b329\",\"git_blob\":\"b24e7602f593b5fb012adf8101d9cd614cedccb6\"},{\"path\":\"science/ROOT_FINAL_FLUSH_CORRECTION_V2.json\",\"bytes\":2709,\"sha256\":\"d2d2717837e9ba3ad61c358b4c5343bae167406b2e6c2d152373d3a166fdd8d3\",\"git_blob\":\"11f77b446f390c6e8137b1aedfc42c55e2f70e1d\"},{\"path\":\"science/RUNTIME_BINDING_TEMPLATE_V2.json\",\"bytes\":9667,\"sha256\":\"eb3aa43126e06d2993f557fb3aca60ae8e93f83733734843975b7c1f7bfb7e8d\",\"git_blob\":\"cee06c722b210e72127d1eb2a4db771ee5f86023\"},{\"path\":\"science/SOURCE_AND_CAPACITY_BOUNDS_V2.json\",\"bytes\":3963,\"sha256\":\"d2fb07e73d710b112d1dc876be18669c75aa628f54aa302deaa35af0eaaa7797\",\"git_blob\":\"53dd9a398d1e7a79e5a88eac626c210666ecdbd9\"},{\"path\":\"science/SOURCE_GENERATION_V2.json\",\"bytes\":2053,\"sha256\":\"7023cc1d399dd3f39ac1b3dc24b3862934eea84191992aa4793135e977ef1f14\",\"git_blob\":\"7166c113caf6f0b5d9d58e412681fe4b136eb8fc\"},{\"path\":\"science/basis/AGENTS_ROOT.md\",\"bytes\":22519,\"sha256\":\"c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480\",\"git_blob\":\"faa57cc0db48123e1011f1eb47692cd3bbbcfc3a\"},{\"path\":\"science/basis/ROOT_PRODUCTION17_PUBLICATION_PACKET_V1.json\",\"bytes\":137716,\"sha256\":\"a5bb7760cc71f432c96496a778e9daef99b359fc1eb5b5fd35708b17b61103e2\",\"git_blob\":\"540e740b75b6f9d14a8f66c92a131beb19410462\"},{\"path\":\"science/history_v1/TV24_COMPLETE19_PACKET_V1.json\",\"bytes\":395884,\"sha256\":\"fb332e98248fe910aa1dbec6ee0d449bc0648210ed470d1e6457abd0ae5728a3\",\"git_blob\":\"3d3189404e15f171a8c54de8c4a455803582b33c\"},{\"path\":\"science/history_v1/TV24_READBACK_V1.json\",\"bytes\":6753,\"sha256\":\"3ea341a83bf94e74bdece4700b9f31a891b1dcc330f07b844a8c256dc552e04c\",\"git_blob\":\"f70448fc2a69ac07968d7e40845526ece32a12cd\"},{\"path\":\"science/qualification_tv24_v1/PROTOCOL_V1_ZH.md\",\"bytes\":9350,\"sha256\":\"a4d4244d064f9b2fbcb4b6bcbc5841257818eb90a9cf67f664419cbcf8337890\",\"git_blob\":\"a8e0fc53f14f94194f9c50e56c6a78a6d173bd6b\"},{\"path\":\"science/qualification_tv24_v1/qualify_tv24.py\",\"bytes\":14452,\"sha256\":\"87d9e6005f40c4640aa96dadcd5e6b72a35ff00b39f343daff8c9b155fbe08b8\",\"git_blob\":\"ac5f66f6c83310218a91a70f6cccb7342efc13d1\"},{\"path\":\"science/qualification_tv24_v1/tv24_candidates.py\",\"bytes\":10569,\"sha256\":\"51f7e01050a3e69341e856dcc93ba6dd9d154e13fb80916aa0da9ee080c4d27c\",\"git_blob\":\"f673474ea9f4cc5f9019d15addf65ecf35affa33\"},{\"path\":\"science/qualification_tv24_v1/tv24_fixtures.py\",\"bytes\":3107,\"sha256\":\"1d6353c25bc5aa98b78e2824c968e7b187e9e8f261439d687b466c811a79321c\",\"git_blob\":\"f9802d6111df1459c73cb2afb4a42c54b09ae06a\"},{\"path\":\"science/qualification_tv24_v1/tv24_records.py\",\"bytes\":14136,\"sha256\":\"8b3e3e6adc167b3441651eb2bc4bec7a0de1c9776111585826815f424fd0c538\",\"git_blob\":\"590202348180eeb4b4e93759e2e761bcf0f6adda\"},{\"path\":\"science/qualification_tv24_v1/tv24_references.py\",\"bytes\":8036,\"sha256\":\"3b3886876290e5d20853480bc4441d240ddcb30ef1e26de5311d1d423b6fa3bd\",\"git_blob\":\"2a4fd4dd122dde124807a29e514c8aa6efdb3530\"},{\"path\":\"science/qualification_tv24_v1/tv24_transport_reference.py\",\"bytes\":4207,\"sha256\":\"075052fda6af39054f9b5086bd597cd42d7994506c400b1ac9f237e190c93fc0\",\"git_blob\":\"118b00a3492e620e6afadf657eaa3e61184fec24\"},{\"path\":\"science/qualification_tv24_v1/tv24_vertex_reference.py\",\"bytes\":8355,\"sha256\":\"c774423b50274a1bf010f0afb3c901762b7f0ea0bdc42fcf34bab1b3bf845c3c\",\"git_blob\":\"79fb053a9826dec751431d385193641530df2bba\"},{\"path\":\"science/science_repo/tv_robust_joint_law_v1/__init__.py\",\"bytes\":135,\"sha256\":\"a923e1dd1252ead3562d279b1cf03258b12e5fc462671f3e443ba0bc8a1c8312\",\"git_blob\":\"6edcb7ad295944b3326ef12faf8b5092683cd35c\"},{\"path\":\"science/science_repo/tv_robust_joint_law_v1/exact_law.py\",\"bytes\":10513,\"sha256\":\"4615c5cdb644c78191c72cbd2ac54503dcfc1cdde94b799c988be53e5900ce53\",\"git_blob\":\"97f1e433d607ab66fda066e86c6a6fedc57e8e29\"},{\"path\":\"transport/CAPTURE_ONCE.py\",\"bytes\":5880,\"sha256\":\"954e577e46e320ae294e9275dde2cc7c9c697f97e6a4044a5624eaa5117aa1e1\",\"git_blob\":\"f0098867e16cd6b9a9db359a05a9716bc48236b0\"},{\"path\":\"transport/LAUNCH_ONCE.py\",\"bytes\":7395,\"sha256\":\"e0a96eefd108e4a99780d0e2a270867527e7451a73d27e272495d29b4f33bd95\",\"git_blob\":\"22be52bee66dab93f1a86d1f27e62d2be2f60470\"},{\"path\":\"transport/actions_io.py\",\"bytes\":5833,\"sha256\":\"6385e03de8bad5a80b522133eedebf9f1d59e39299d9ad32fa66ecf642e1aba2\",\"git_blob\":\"fed09e4e7d84d566e3f1d34e567ef88bbf2e3f30\"},{\"path\":\"transport/archive_delivery.py\",\"bytes\":8705,\"sha256\":\"49d62ed6e1216e4dcf58c7f10752712053b460d1bae5383293bbedf3f987be1c\",\"git_blob\":\"958c6b0cbd8e8e28ac3bb457e9564d5da4c47ff9\"},{\"path\":\"transport/completion_supervisor.py\",\"bytes\":10622,\"sha256\":\"acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048\",\"git_blob\":\"4d631fc1e7190986d2f28c96ec6970544e095f9e\"},{\"path\":\"transport/result_checks.py\",\"bytes\":16690,\"sha256\":\"59c7dd1c73f9eb1c05137633cf6f150377474c246a79f0b709477931f08c434b\",\"git_blob\":\"9b1b9b4aa2c340c0b8d0d8a7895bda94f7706f84\"},{\"path\":\"transport/route_support.py\",\"bytes\":7077,\"sha256\":\"0785d6f6fe3c68dae0cb0059a2c5db55d1119a4079d18d466243189603528378\",\"git_blob\":\"1f4479c9c69628c346fa363c1a275d82a7bcc80c\"},{\"path\":\"transport/science_child.py\",\"bytes\":1892,\"sha256\":\"a35789fd390ecb58dbb79f2b444f97c1c72a0e9ff5423036bf2c62637b04c77e\",\"git_blob\":\"0583a2d8313b55f3faacfd98c55760a4c5bf0f14\"},{\"path\":\"transport/transport_limits.py\",\"bytes\":181,\"sha256\":\"9a0dc6273bf856788af330fd0199d615f2cacf6b739cdcc92d2757a8d6fa24bd\",\"git_blob\":\"205a6e98df4b5530be8a5be2ffb6c31c3d3e0b48\"}]")
ARCHIVE = pathlib.Path("/tmp/ndu-tv24-local-launch-ca8ebade3ce1-v1/TV24_COMPLETE_ORIGINALS_V1.zip")
EXPECTED_ARCHIVE_SHA = "059c043b7a62300ac09db313e3735b45db3b297d89b8daed7f0a774267640ecd"
EXPECTED_AUTH_SHA = "47aa43acc6db06f5a7d72c74de6f43d3d09655bab0d7fe1b171c9ea841bfe91e"
GENERATION = "a30785d1d907b075e2bdcd2af7c41d8111414e5fa0fba52f0fdb54369c9d48d3"
checks = []
def check(name, value):
    checks.append({"name": name, "passed": bool(value)})
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def git(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
def pairs(rows):
    result = {}
    for k, v in rows:
        if k in result:
            raise ValueError("Duplicate JSON key")
        result[k] = v
    return result
def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
def decode(v):
    if type(v) is dict:
        if set(v) == {"$integer"}:
            return int(v["$integer"])
        if set(v) == {"$fraction"}:
            n, d = v["$fraction"]
            return Fraction(int(n), int(d))
        if set(v) == {"$tuple"}:
            return tuple(decode(x) for x in v["$tuple"])
        return {k: decode(x) for k, x in v.items()}
    if type(v) is list:
        return [decode(x) for x in v]
    return v

raw = ARCHIVE.read_bytes()
check("archive_bytes_and_hash", len(raw) == 578295 and sha(raw) == EXPECTED_ARCHIVE_SHA)
with zipfile.ZipFile(ARCHIVE) as z:
    infos = z.infolist()
    names = [x.filename for x in infos]
    check("189_unique_regular_relative_members", len(infos) == 189 and len(set(names)) == 189 and all(
        not pathlib.PurePosixPath(x.filename).is_absolute() and ".." not in pathlib.PurePosixPath(x.filename).parts
        and not x.is_dir() and stat.S_IFMT(x.external_attr >> 16) in (0, stat.S_IFREG)
        and not x.flag_bits & 1 for x in infos))
    check("archive_expanded_bound", sum(x.file_size for x in infos) == 2935934)
    check("all_member_crc", z.testzip() is None)
    data = {n: z.read(n) for n in names}
    def get(n):
        return parse(data[n])
    manifest = get("capture/ARCHIVE_MANIFEST_V1.json")
    pins = manifest["originals"]
    check("manifest_complete_188", len(pins) == 188 and {x["path"] for x in pins} == set(names) - {"capture/ARCHIVE_MANIFEST_V1.json"})
    for row in pins:
        b = data[row["path"]]
        check("manifest:" + row["path"], len(b) == row["bytes"] and sha(b) == row["sha256"])
    source_names = {n for n in names if n.startswith("source/")}
    check("complete_48_static_members", source_names == {"source/" + x["path"] for x in EXPECTED} | {"source/EXECUTION_AUTHORIZATION_V1.json"})
    source_identity = []
    for row in EXPECTED:
        b = data["source/" + row["path"]]
        match = len(b) == row["bytes"] and sha(b) == row["sha256"] and git(b) == row["git_blob"]
        check("source_identity:" + row["path"], match)
        source_identity.append({"path": row["path"], "bytes": len(b), "sha256": sha(b), "git_blob": git(b), "exact": match})
    auth = data["source/EXECUTION_AUTHORIZATION_V1.json"]
    check("root_authorization_original", len(auth) == 6282 and sha(auth) == EXPECTED_AUTH_SHA
          and git(auth) == "f48b970c3ad286be6ffab205b1a8cdcd80237229"
          and auth == data["actual/EXECUTION_AUTHORIZATION.json"])
    check("run_original", data["source/RUN_V1.json"] == data["actual/RUN_FREEZE.json"]
          and sha(data["source/RUN_V1.json"]) == "ba47701fcaf4acab4b3b90b9c630682c59fc6ce8c5c18b9a52aadaf191f5852d")
    check("outer_sources_unchanged", data["actual/SOURCE_BEFORE.json"] == data["actual/SOURCE_AFTER.json"])
    check("science_sources_unchanged", data["actual/science/SOURCE_BEFORE.json"] == data["actual/science/SOURCE_AFTER.json"])
    outer_source = get("actual/SOURCE_BEFORE.json")
    for row in outer_source["files"]:
        b = data["source/" + row["path"]]
        check("outer_snapshot:" + row["path"], len(b) == row["bytes"] and sha(b) == row["sha256"])
    science_source = get("actual/science/SOURCE_BEFORE.json")
    check("science_generation_10_files", science_source["generation"] == GENERATION and len(science_source["files"]) == 10)
    for row in science_source["files"]:
        b = row["text"].encode()
        check("science_snapshot:" + row["path"], len(b) == row["bytes"] and sha(b) == row["sha256"]
              and b == data["source/science/" + row["path"]])
    for member, prefix, field in [
            ("actual/OUTPUT_MANIFEST.json", "actual/", "files"),
            ("actual/science/ORIGINALS.json", "actual/science/", "files")]:
        o = get(member)
        for row in o[field]:
            b = data[prefix + row["path"]]
            check("inventory:" + prefix + row["path"], len(b) == row["bytes"] and sha(b) == row["sha256"])
    originals = get("actual/science/ORIGINALS.json")
    attempts = originals["write_attempts"]
    science_names = {n.removeprefix("actual/science/") for n in names if n.startswith("actual/science/")}
    check("science_exact122_and_pre_self120", len(science_names) == 122
          and {x["path"] for x in originals["files"]} == science_names - {"ORIGINALS.json", "COMPLETE.json"})
    check("all_original_writes_complete", len(attempts) == 120 and all(
        x["closed"] and x["complete"] and x["prefix_is_final"] and x["prefix_bytes"] == x["bytes"] for x in attempts))
    order = [x["path"] for x in attempts]
    case_ids = ["P%02d" % i for i in range(1, 11)] + ["R%02d" % i for i in range(1, 15)]
    check("candidate_seal_after_all48_before_reference", all(
        order.index(c + suffix) < order.index("CANDIDATE_SEAL.json") for c in case_ids for suffix in ("_INTENT.json", "_OUTCOME.json"))
        and all(order.index("CANDIDATE_SEAL.json") < order.index("P%02d_REFERENCE_INTENT.json" % i) for i in range(1, 11)))
    qualification = get("actual/science/QUALIFICATION.json")
    stored_check = get("actual/RESULT_READBACK.json")
    candidate_rows = []
    sum_candidate = collections.Counter()
    for c in case_ids:
        o = decode(get("actual/science/" + c + "_OUTCOME.json"))
        check(c + ":passed", o["passed"] and all(v is True for v in o["checks"].values()))
        check(c + ":actual_call", o["call_started"] is True and o["case_id"] == c)
        if c.startswith("P"):
            check(c + ":returned", o["result"] is not None and o["error"] is None and o["work"]["completed"])
            check(c + ":unknown_scope_retained", o["result"]["global_dag_extrema"] is None
                  and o["result"]["scalar_F_value"] is None and o["result"]["inverse_h_value"] is None
                  and o["result"]["statistical_confidence"] is None and o["result"]["execution_permission"] == "DENY_ALL")
        else:
            check(c + ":original_refusal", o["result"] is None and o["error"]["type"] == o["specification"]["expected"])
        candidate_rows.append({"case_id": c, "returned": o["result"] is not None, "exception": None if o["error"] is None else o["error"]["type"], "checkpoint_attempts": o["meter"]["checkpoint_attempts"]})
        sum_candidate["public_calls"] += 1
        sum_candidate["checkpoint_attempts"] += o["meter"]["checkpoint_attempts"]
        for k in ("cdf_coordinates", "sort_assignments", "sort_pair_decisions", "verification_coordinates"):
            sum_candidate[k] += o["work"].get(k, 0)
    check("candidate_original_counters", dict(sum_candidate) == qualification["actual_work_from_full_originals"]["candidate"])
    r14 = decode(get("actual/science/R14_OUTCOME.json"))
    check("R14_occupied_work_unchanged", r14["work"] == {"occupied": 1} and r14["meter"]["checkpoint_attempts"] == 0)
    for c, count, stage in (("R09", 1, "admission"), ("R10", 9, "return")):
        o = decode(get("actual/science/" + c + "_OUTCOME.json"))
        check(c + ":injected_failure_scope", o["error"]["type"] == "InjectedCheckpointStop"
              and o["meter"]["checkpoint_attempts"] == count and o["work"]["stage"] == stage and not o["work"]["completed"])
    reference_rows = []
    sum_reference = collections.Counter()
    for i in range(1, 11):
        c = "P%02d" % i
        o = decode(get("actual/science/" + c + "_REFERENCE_OUTCOME.json"))
        candidate = decode(get("actual/science/" + c + "_OUTCOME.json"))["result"]
        check(c + ":reference_pass", o["passed"] and o["error"] is None and all(x is True for x in o["checks"].values()))
        result, partial = o["result"], o["partial_work"]
        check(c + ":no_nonlinear_reference", result["nonlinear_F_evaluated"] is False)
        d = candidate["denominator"]
        best = tuple(Fraction(x, d) for x in candidate["best_cdf_numerators"])
        worst = tuple(Fraction(x, d) for x in candidate["worst_cdf_numerators"])
        if i <= 9:
            check(c + ":stored_cdf_extrema_match", best == tuple(result["minimum_cdf"]) and worst == tuple(result["maximum_cdf"]))
            records = []
            for pin in o["batches"]:
                b = data["actual/science/" + pin["path"]]
                check(c + ":batch_identity:" + pin["path"], len(b) == pin["bytes"] and sha(b) == pin["sha256"])
                records.extend(decode(parse(b))["records"])
            check(c + ":complete_retained_groups", len(records) == partial["groups_completed"] == result["active_sets"])
            sum_reference["groups_completed"] += partial["groups_completed"]
            sum_reference["batches_emitted"] += len(o["batches"])
            for k in ("constraint_evaluations", "eliminated_rows", "pivot_attempts"):
                sum_reference[k] += partial[k]
        else:
            check(c + ":stored_transport_cdf_match", best == tuple(result["best_cdf"]) and worst == tuple(result["worst_cdf"]))
            check(c + ":complete_retained_moves", len(partial["moves"]) == partial["completed_moves"] == 510)
            sum_reference["completed_moves"] += partial["completed_moves"]
        sum_reference["public_calls"] += 1
        sum_reference["checkpoint_attempts"] += o["meter"]["checkpoint_attempts"]
        reference_rows.append({"case_id": c, "passed": o["passed"], "checkpoint_attempts": o["meter"]["checkpoint_attempts"], "batches": len(o["batches"]), "groups": partial.get("groups_completed"), "moves": partial.get("completed_moves")})
    check("reference_original_counters", dict(sum_reference) == qualification["actual_work_from_full_originals"]["reference"])
    check("qualification_and_stored_reader_agree", qualification["candidate_ledger"] == stored_check["candidate_ledger"]
          and qualification["reference_ledger"] == stored_check["reference_ledger"]
          and qualification["actual_work_from_full_originals"] == stored_check["actual_work_from_full_originals"])
    check("1040_original_checker_checks", stored_check["passed"] is True and stored_check["checks"] == 1040
          and stored_check["new_candidate_calls"] == stored_check["new_reference_calls"] == 0)
    for k in ("global_coupled_row_extrema", "natural_calibration", "net_natural_utility_improvement", "inverse_h_numeric_enclosure", "future_drift"):
        check("scope_unknown:" + k, qualification[k] is None)
    check("no_native_model_training", qualification["external_native_calls"] == qualification["model_forward_calls"] == qualification["training_updates"] == 0)
    supervision = get("actual/SUPERVISION.json")
    terminal = get("actual/TERMINAL_GATE.json")
    capture = get("host/CAPTURE_GATE.json")
    child = get("actual/CHILD_EXIT_RECEIPT.json")
    check("supervised_zero_exit_and_ECHILD", supervision["passed"] and supervision["scientific_exit_code"] == 0
          and not supervision["scientific_timeout"] and supervision["complete_tree_quiescent"]
          and supervision["all_reaped"] == [{"pid": supervision["scientific_leader_pid"], "returncode": 0}]
          and not supervision["leader_left_descendants"] and supervision["cleanup"]["complete"])
    check("terminal_and_capture", terminal["passed"] and terminal["complete_tree_quiescent"]
          and terminal["failure"]["primary"] is None and capture["prearchive_passed"]
          and capture["inner_launcher_exit_code"] == 0 and capture["complete_tree_quiescent"]
          and capture["cleanup"]["complete"] and capture["failure"]["primary"] is None)
    check("memory_scope_remains_per_process", terminal["aggregate_owned_cgroup_memory_verified"] is False
          and terminal["aggregate_owned_cgroup_memory_bytes"] is None)
    report = {"schema":"hepta.root-tv24-retained-original-review.v2",
        "status":"PASS_RETAINED_ORIGINALS" if all(x["passed"] for x in checks) else "FAIL_RETAINED_ORIGINALS",
        "archive":{"bytes":len(raw),"sha256":sha(raw),"members":len(names),"expanded_bytes":sum(x.file_size for x in infos)},
        "source_identity":source_identity,"candidate_rows":candidate_rows,"reference_rows":reference_rows,
        "candidate_actual_counters":dict(sum_candidate),"reference_actual_counters":dict(sum_reference),
        "checks":checks,"check_count":len(checks),"failures":[x["name"] for x in checks if not x["passed"]],
        "actual_scientific_elapsed_ns":qualification["actual_elapsed_ns"],"supervised_scientific_seconds":supervision["scientific_seconds"],
        "source_generation":GENERATION,
        "new_candidate_calls":0,"new_reference_calls":0,"project_imports":0,"models":0,"training":0,
        "scope":"Only retained byte identity, JSON original fields, integer counters, and comparisons of already-retained rational CDF extrema. No source, candidate, vertex solver, transport solver, or numerical checker was imported or rerun."}
out = pathlib.Path("/tmp/ndu-tv24-root-review-ca8ebade3ce1-v1")
out.mkdir(exist_ok=True)
destination = out / "ROOT_RETAINED_ORIGINALS_V2.json"
with destination.open("x") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False)
    handle.write("\n")
print(json.dumps({"path":str(destination),"bytes":destination.stat().st_size,"sha256":sha(destination.read_bytes()),
    "status":report["status"],"checks":len(checks),"failures":report["failures"],
    "candidate_actual_counters":dict(sum_candidate),"reference_actual_counters":dict(sum_reference),
    "scope":report["scope"]},ensure_ascii=False))
sys.exit(0 if report["status"] == "PASS_RETAINED_ORIGINALS" else 1)
