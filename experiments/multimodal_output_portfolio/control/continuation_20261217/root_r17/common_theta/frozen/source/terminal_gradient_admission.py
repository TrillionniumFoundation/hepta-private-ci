"""Admit only the complete accepted terminal-v2 gradients; no neural execution."""
import math
from pathlib import Path

SEED = "e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1"
COLLECTION_SHA256 = "94ee7c47cd9367c0dcbc4841b3691aa79b00dfadd9bcf7c15a49b463d67dd515"
SOURCE_JOB = "1a29abc53ea-d253-64b0"
PINS = {
    "manifest": (511760,"71e431234e1cc428534345faa47db146b3aa0452d7253c46a6b9b5069f965d25"),
    "collection": (1879442,COLLECTION_SHA256),
    "result": (2064,"b4ef1de60eb52ed4ac6fe24a1902b3943c672224b0a53b5fbd1b5dd90c9c3192"),
    "runtime": (7185,"2edb6eb4405f1cde0dbe8134a152da9253cce405f487dece19a13dbaeb0ab314"),
    "bank_ledger": (5491,"0139d350d63a3c780e6f191281a7cce173975b17d4d82d99eb114e07e9864fd6"),
    "gradient_audit": (642624,"140e7cbc6b36b68837687b16c1548fe4607b66c33dcb5a0d24dbc46deac3cc49"),
    "independent_review": (2575,"ac2c0c0605c30a62542868d6cb7deb1eba62e8569f69f759a2ce573b1f777995"),
}
ARMS = ("mean","ndu","resource")

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def compare(record, absolute, relative):
    a,b = float.fromhex(record["native_or_secant_hex"]),float.fromhex(record["independent_jvp_hex"])
    need(math.isfinite(a) and math.isfinite(b), "finite original comparison")
    error = abs(a-b)
    tolerance = absolute+relative*max(abs(a),abs(b))
    need(float.fromhex(record["absolute_tolerance_hex"]) == absolute
         and float.fromhex(record["relative_tolerance_hex"]) == relative
         and float.fromhex(record["absolute_error_hex"]) == error
         and float.fromhex(record["tolerance_hex"]) == tolerance
         and record["passed"] is True and error <= tolerance, "unchanged original finite gate")

def admit(spec, runtime, seed):
    declared = spec["terminal_evidence"]
    need(set(declared["files"]) == set(PINS), "closed exact terminal evidence roles")
    root = Path(declared["source_root"])
    need(root.is_absolute() and root.resolve() == root and root != runtime.output
         and declared["source_job"] == SOURCE_JOB, "read-only original terminal root")
    loaded = {}
    for role,expected in PINS.items():
        pin = declared["files"][role]
        need((pin["bytes"],pin["sha256"]) == expected, "exact current terminal pin: "+role)
        loaded[role] = runtime.parse(runtime.read_pin(pin))
    manifest,collection,result,audit,peer = (
        loaded[k] for k in ("manifest","collection","result","gradient_audit","independent_review"))
    need(manifest["schema"] == "terminal-common-theta-gradient-probe.v2.manifest"
         and manifest["functional_complete"] is True and manifest["original_exit_code"] == 0
         and manifest["scientific_training_completed"] is False,
         "complete original finite diagnostic, not training")
    indexed = {r["name"]:r for r in manifest["files"]}
    need(len(indexed) == len(manifest["files"]) == 3554
         and sum(r["bytes"] for r in indexed.values()) == 556825937,
         "whole original manifest index")
    need(result["schema"] == "terminal-common-theta-gradient-probe.v2.result"
         and result["status"] == "complete" and result["exit_code"] == 0
         and result["input_sha256"] == "5b538668209347a7665450856844a4d1dcbea92200da0a2f047d67a5487b3eb3",
         "original input and result identities")
    need(collection["schema"] == "common-theta-terminal-objective-collection.v1"
         and collection["seed_sha256"] == SEED and seed["layout"]["sha256"] == SEED
         and collection["objective_channel"] == "terminal"
         and collection["legacy_quality_channel"] == "fixed_actual_leaf_mass"
         and collection["legacy_proxy_gradients_or_basis_reused"] is False
         and collection["old_legacy_proxy_LP_schema_compatible"] is False
         and collection["quality_constraints_averaged"] is False
         and collection["solver_calls"] == collection["candidate_checkpoints"] == 0,
         "new terminal family only, no old proxy or candidate evidence")
    need(peer["status"] == "FINITE_NATIVE_TERMINAL_SEMANTICS_ACCEPTED_WITH_EXPLICIT_SCOPE"
         and peer["native_confirmed_for_original_frozen_functional_menu"] is True
         and peer["actual_source_job"] == SOURCE_JOB
         and peer["additional_native_directions_required"] == 0,
         "exact completed independent finite review")
    need(loaded["bank_ledger"]["counts"]["entered"] == loaded["bank_ledger"]["counts"]["returned"] == 64
         and loaded["bank_ledger"]["original_decode_function_restored"] is True
         and result["result"]["actual_codec_calls"] == 64
         and result["result"]["gradient_probe_codec_calls"] == 0,
         "historical whole-task64 and gradient0 scopes preserved")
    need(audit["schema"] == "hepta.terminal-native-gradient-readonly-audit.v1"
         and audit["source_job"] == SOURCE_JOB and audit["source_root"] == str(root)
         and audit["full_sha256_pinned_vectors"] == 75 and audit["native_bytes_read"] == 496273800
         and audit["native_block_hashes_verified"] == 1152
         and audit["all_original_files_unchanged_by_stat"] is True
         and all(audit[k] == 0 for k in ("actual_model_forwards","autograd_calls","solver_calls","parameter_updates")),
         "complete pinned ROOT vector audit")

    def take(record):
        need(record == indexed.get(record["name"])
             and not Path(record["name"]).is_absolute()
             and all(x not in ("",".","..") for x in record["name"].split("/")),
             "original manifest member")
        return runtime.read_pin(dict(record,path=str(root/record["name"])))

    independent = []
    for context,record in enumerate(collection["independent_diagnostics"]):
        values = runtime.parse(take(record))
        need(len(values) == 2 and [v["direction"]["name"] for v in values] == ["all16_sparse","policy_only"],
             "two original directions")
        for value in values:
            need(value["context"] == context and value["seed_sha256"] == SEED
                 and value["references_sha256"] == collection["contexts"][context]["references_sha256"],
                 "same fixed context and saved primal references")
            for rows in value["primitive_terminal_secants"].values():
                need(len(rows) == 3, "three original terminal epsilons")
                for row in rows:
                    compare(row,2**-38,2**-24)
        need(values[0]["informative_terminal_direction"] is True
             and all(float.fromhex(x) != 0 for x in values[0]["terminal_jvp_hex"]),
             "nonvacuous original all16 terminal direction")
        independent.append(values)
    need(len(independent) == 8, "whole original context menu")
    comparisons = roots = 0
    for pin in collection["native_diagnostics"]:
        record = runtime.parse(take(pin))
        need(record["passed"] is True and record["tolerance_relaxed_after_observation"] is False
             and len(record["checks"]) == 2, "original native gate")
        for ordinal,one in enumerate(record["checks"]):
            value = independent[record["context"]][ordinal]
            expected = (value["quality_jvp_hex"][record["identity"]] if record["kind"] == "quality"
                        else value["objective_jvp_hex"][record["identity"]])
            need(one["independent_jvp_hex"] == expected
                 and one["probe"] == value["direction"]["name"], "native-independent binding")
            compare(one,2**-42,2**-30)
            comparisons += 1
            if record["kind"] == "objective":
                compare(one["root_value_check"],2**-44,2**-42)
                roots += 1
    need(comparisons == 144 and roots == 48, "complete original native finite menu")

    quality,objective,averages = (collection[k] for k in ("native_quality","native_objective","objective_averages"))
    need((len(quality),len(objective),len(averages)) == (48,24,3)
         and [x["arm"] for x in averages] == list(ARMS), "48/24/3 original vector order")
    original_records = quality+objective+averages
    need(len(audit["vectors"]) == 75, "all original full vectors audited")
    policy_names = ("policy_w","policy_b")
    for ordinal,(record,proof) in enumerate(zip(original_records,audit["vectors"])):
        runtime.check()
        need(record["file"] == proof["file"] == indexed.get(record["file"]["name"])
             and record["file"]["bytes"] == 6616984
             and proof["statistics"]["words"] == 827123
             and proof["statistics"]["nonfinite_words"] == 0
             and len(proof["blocks"]) == 16, "whole finite vector identity")
        policy = [b for b in proof["blocks"] if b["name"] in policy_names]
        need(len(policy) == 2 and sum(b["words"] for b in policy) == 115, "complete policy blocks")
        expected_policy_nonzero = 115 if ordinal < 48 and ordinal%2 == 0 else 0
        need(sum(b["nonzero_words"] for b in policy) == expected_policy_nonzero,
             "actual continuous-law or fixed-law policy semantics")
        if ordinal < 48:
            need(record["ordinal"] == ordinal and record["context"] == ordinal//6
                 and record["local_quality"] == ordinal%6
                 and record["family"] == ("continuous_q" if ordinal%2 == 0 else "legacy_fixed_mass_terminal"),
                 "fresh complete unaveraged quality ordering")
        elif ordinal < 72:
            need(record["context"] == (ordinal-48)//3 and record["arm"] == ARMS[(ordinal-48)%3]
                 and record["applied_channel"] == "terminal"
                 and record["effective_raw_edge_cotangent"] == "all_zero",
                 "fixed terminal objective ordering")
        else:
            rec = proof["independent_average_recompute"]
            need(record["divisor"] == 8 and record["averaging_passes"] == 1
                 and record["summed_contexts"] == list(range(8))
                 and rec["different_bytes"] == rec["different_numeric_words"] == 0
                 and rec["recomputed_sha256"] == record["file"]["sha256"],
                 "independently verified exact saved F64 average bytes")
        if proof["arm"] == "resource":
            need(proof["statistics"]["nonzero_words"] == 0, "full original resource vector zero")

    consumed = {r["file"]["name"]:r["file"] for r in quality+averages}
    need(len(consumed) == 51, "closed51 vector inputs for new basis and objectives")
    def read_gradient(record):
        need(record == consumed.get(record["name"]), "only fixed current51 gradients may enter new solver")
        return take(record)
    for record in consumed.values():
        read_gradient(record)
    receipt = runtime.json("TERMINAL_GRADIENT_ADMISSION.json",dict(
        schema="terminal-common-theta-gradient-admission.v1",source_job=SOURCE_JOB,
        source_root=str(root),source_collection_sha256=COLLECTION_SHA256,
        evidence=declared["files"],new_native_VJP=0,new_gradient_forward_graphs=0,
        inherited_native_VJP=72,inherited_objective_averages=3,consumed_full_vectors=51,
        native_directional_comparisons=144,root_value_comparisons=48,
        original_quality_rows_unaveraged=True,policy_freeze_at_thetaF_words=115,
        original_theta0_protected_words=291920,update_free_words=535088,
        old_proxy_basis_or_LP_reused=False,gradient_files_written=False))
    return collection,read_gradient,root,receipt
