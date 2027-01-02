"""New fixed-tau reconstruction; never recreates old runtime or path records.
Original input/materialization functions stay byte-identical. No search or scoring.
"""
from fractions import Fraction as Q
import hashlib
import io
import struct
import zipfile
import bounded_io as B
from quantized_anchor_path import inspect_decoded
from exact_affine_planner import nearest_even_half_word, nonnegative_f32_value

ARCHIVE = {"bytes": 748086, "sha256": "6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"}
PROJECTIONS = {
    "hcsn": {"bytes": 345757, "sha256": "977272215e4e6e36668d7eab4ad9bf88b50d1b2002cb9ff6d0651436a308c03a"},
    "ewma": {"bytes": 345482, "sha256": "a1502a9cc892188be0bcdd559fb65c648244922cd91d87c301a520cf75be798d"},
}
HALFSPACES = {
    "hcsn": {"bytes": 631770, "sha256": "f338e1416a6f70008c77b89c0d2cf97ea71aa04a2e05e97472bcf2808c4bd197"},
    "ewma": {"bytes": 631306, "sha256": "046e016f2a1459932cc3199248584d2183dca82a8e11c2b3c8b17a422c99ea9c"},
}


def original_inputs(raw):
    B.require(B.digest(raw) == ARCHIVE, "EXACT_ORIGINAL_ARCHIVE")
    members = B.zip_members(raw, 30, 8 * B.MIB)
    B.require(len(members) == 30, "EXACT_ORIGINAL_MEMBER_COUNT")
    manifest = B.json_load(members["COMPLETE_MANIFEST.private.json"])
    # The whole ZIP identity is authoritative; its existing manifest is retained.
    B.count("original_archive_members_crc_read", len(members))
    original = B.json_load(members["inputs/ORIGINAL_CONSTRAINTS.json"])
    fit = B.json_load(members["inputs/POSTERIOR_FIT_RESULT.json"])
    descriptors = B.json_load(members["inputs/INPUT_DESCRIPTORS.json"])
    train, expanded_bytes = B.training_json_lines(members["inputs/TRAIN_EPISODES.jsonl.gz"])
    qraw = B.npy_payload(members["inputs/POSTERIOR_JOINT.npy"], (384, 24), "<f8")
    B.require(hashlib.sha256(qraw).hexdigest() == descriptors["fixed_payload_sha256"]["q"], "Q_PAYLOAD_IDENTITY")
    _, qflat = B.finite_words(qraw, 64, "new_q_feature_decodes_for_12D_guards")
    B.require(all(Q() < x <= B.FEATURE_LIMIT for x in qflat), "POSITIVE_POSTERIOR_FEATURES")
    qrows = tuple(qflat[i * 24:(i + 1) * 24] for i in range(384))
    return members, original, fit, descriptors, train, qrows, expanded_bytes, B.digest(B.wire(manifest))


def reconstruct(rep, members, original, fit, descriptors, train, qrows):
    old, fitted = original["probes"][rep], fit["probes"][rep]
    ids, rids, signs, roles, required = (old[k] for k in (
        "constraint_row_indices", "constraint_row_ids", "constraint_signs", "constraint_roles", "required_margins"))
    B.require(all(type(x) is list and len(x) == 354 for x in (ids, rids, signs, roles, required)), "EXACT_354_GUARDS")
    B.require(all(type(i) is int and 0 <= i < 384 for i in ids) and len(set(ids)) == 354
              and all(type(i) is int for i in rids) and len(set(rids)) == 354, "UNIQUE_ORIGINAL_GUARD_ROWS")
    B.require(all(type(s) is int and s in (-1, 1) for s in signs)
              and [train[i]["row_id"] for i in ids] == rids, "GUARD_SIGNS_AND_ROW_IDENTITIES")
    for k, f in (("constraint_row_indices", "old_constraint_row_indices"), ("constraint_row_ids", "old_constraint_row_ids"),
                 ("constraint_signs", "constraint_signs"), ("constraint_roles", "constraint_roles"), ("required_margins", "required_margins")):
        B.require(old[k] == fitted[f], "ORIGINAL_FIT_GUARD_IDENTITY")
    B.require(len(old["rms"]) == 24 and len(fitted["rms"]) == 48
              and fitted["rms"][:24] == old["rms"], "ORIGINAL_48_RMS_VALUES")
    _, rms = B.finite_words(struct.pack("<48d", *map(float, fitted["rms"])), 64, "new_RMS_decodes")
    B.require(all(x > 0 for x in rms), "POSITIVE_RMS")
    fields = B.zip_members(members["inputs/" + rep.upper() + "_FIELDS.npz"], 64, 4 * B.MIB, flat=True)
    name = rep + "_joint_candidate.npy"
    current = B.npy_payload(fields[name], (2, 48), "<f4")
    parent = B.npy_payload(fields[rep + "_prior.npy"], (2, 48), "<f4")
    pins = descriptors["fixed_payload_sha256"]
    B.require(hashlib.sha256(current).hexdigest() == pins[rep + "_current"]
              and hashlib.sha256(parent).hexdigest() == pins[rep + "_parent"], "FULL_FIELD_IDENTITIES")
    words, values = B.finite_words(current, 32, "new_current_field_decodes")
    _, pvalues = B.finite_words(parent, 32, "new_parent_field_decodes")
    B.require(all(values[j] == -values[j + 48] and pvalues[j] == -pvalues[j + 48] for j in range(48)), "CENTERED_ORIGINAL_FIELDS")
    a = tuple(values[72 + 2 * k] - values[24 + 2 * k] for k in range(12))
    B.require(all(x >= 0 and values[24 + 2 * k] == -x / 2 and values[25 + 2 * k] == x / 2
                  and values[72 + 2 * k] == x / 2 and values[73 + 2 * k] == -x / 2 for k, x in enumerate(a)), "FOUR_WORD_EFFECTIVE_PARAMETERS")
    B.require(all(pvalues[24 + j] == pvalues[72 + j] == 0 for j in range(24)), "FIXED_ORIGINAL_ZERO_POSTERIOR_PARENT")
    half_words = tuple(words[72 + 2 * k] for k in range(12))
    B.require(all(0 <= x <= 0x7f7fffff for x in half_words), "NONNEGATIVE_FINITE_HALF_WORDS")
    mean = sum(a, Q()) / 12
    u = tuple(x - mean for x in a)
    old_cost = sum((rms[j] * (abs(values[j] - pvalues[j]) + abs(values[j + 48] - pvalues[j + 48])) for j in range(24)), Q())
    costs = tuple(rms[24 + 2 * k] + rms[25 + 2 * k] for k in range(12))
    saved_raw = members["actual/" + rep.upper() + "_FULL_HALFSPACES.private.json"]
    B.require(B.digest(saved_raw) == HALFSPACES[rep], "QUALIFIED_HALFSPACE_BYTES")
    saved = B.json_load(saved_raw)
    B.require(tuple(B.saved_fraction(x) for x in saved["exact_a"]) == a
              and B.saved_fraction(saved["exact_mean"]) == mean
              and tuple(B.saved_fraction(x) for x in saved["exact_u"]) == u
              and B.saved_fraction(saved["fixed_old_cost"]) == old_cost
              and tuple(B.saved_fraction(x) for x in saved["posterior_cost"]) == costs, "QUALIFIED_BASIS_AND_MOTHER_BUDGET")
    diff = tuple(values[j + 48] - values[j] for j in range(48))
    guards, row_inputs = [], []
    for index, rid, sign, role, margin in zip(ids, rids, signs, roles, required):
        B.check_time()
        feature_values = train[index]["features"][rep]
        B.require(type(feature_values) is list and len(feature_values) == 24
                  and all(type(x) in (int, float) for x in feature_values), "ORIGINAL_FEATURE_ROW")
        _, feature = B.finite_words(struct.pack("<24d", *map(float, feature_values)), 64, "new_protected_feature_decodes")
        B.require(all(abs(x) <= B.FEATURE_LIMIT for x in feature), "ORIGINAL_FEATURE_LIMIT")
        h = feature + qrows[index]
        mu = B.exact_json_f64(margin)
        B.require(mu >= 0, "NONNEGATIVE_MARGIN")
        b = sum((h[j] * diff[j] for j in range(24)), Q())
        old_scale = sum((abs(h[j]) * (abs(values[j]) + abs(values[j + 48])) for j in range(24)), Q())
        coefficients = tuple(sign * (h[24 + 2 * k] - h[25 + 2 * k])
                             - B.GAMMA * (h[24 + 2 * k] + h[25 + 2 * k]) for k in range(12))
        constant = sign * b - B.GAMMA * old_scale - B.TINY - mu
        guards.append({"name": "protected_" + str(rid), "constant": constant, "coefficients": coefficients})
        row_inputs.append({"row_id": rid, "role": role, "sign": sign, "required": mu, "h": h})
        B.count("new_twelve_dimensional_protected_rows")
        B.count("new_guard_coefficients", 12)
    return {"rep": rep, "current": current, "parent": parent, "words": words, "values": values,
            "parent_values": pvalues, "rms": rms, "half_words": half_words, "a": a, "mean": mean, "u": u,
            "old_cost": old_cost, "costs": costs, "guards": tuple(guards), "rows": tuple(row_inputs),
            "npz_members": fields, "npy_name": name}


def materialize_and_check(state, result, persist):
    words = list(state["words"])
    selected = result["selected_half_words"]
    B.require(type(selected) is tuple and len(selected) == 12
              and all(type(w) is int and 0 <= w <= 0x7f7fffff for w in selected),
              "EXACT_SELECTED_FINITE_HALF_WORDS")
    for k, word in enumerate(selected):
        # Preserve exact old signs of zero whenever this component is unchanged.
        if word != state["half_words"][k]:
            words[24 + 2 * k], words[25 + 2 * k] = word | 0x80000000, word
            words[72 + 2 * k], words[73 + 2 * k] = word, word | 0x80000000
    payload = struct.pack("<96I", *words)
    B.require(payload[:96] == state["current"][:96] and payload[192:288] == state["current"][192:288], "ORIGINAL_OLD24_WORDS_FIXED")
    if selected == state["half_words"]:
        B.require(payload == state["current"], "NO_EDIT_IS_BYTE_EXACT_ORIGINAL")
    _, values = B.finite_words(payload, 32, "selected_full_field_word_decodes")
    B.require(all(values[j] == -values[j + 48] for j in range(48))
              and all((values[24 + 2*k], values[25 + 2*k], values[72 + 2*k], values[73 + 2*k])
                      == (-values[72 + 2*k], values[72 + 2*k], values[72 + 2*k], -values[72 + 2*k])
                      and values[72 + 2*k] >= 0 for k in range(12)),
              "MATERIALIZED_CENTERED_NONNEGATIVE_FOUR_WORD_TEMPLATE")
    diff = tuple(values[j + 48] - values[j] for j in range(48))
    rows = []
    for row, guard in zip(state["rows"], state["guards"]):
        B.check_time()
        h = row["h"]
        exact_margin = sum((h[j] * diff[j] for j in range(48)), Q())
        scale = sum((abs(h[j]) * (abs(values[j]) + abs(values[j + 48])) for j in range(48)), Q())
        slack = row["sign"] * exact_margin - B.GAMMA * scale - B.TINY - row["required"]
        a = tuple(diff[24 + 2 * k] for k in range(12))
        grouped = guard["constant"] + sum((x * y for x, y in zip(guard["coefficients"], a)), Q())
        B.require(slack == grouped and slack >= 0, "MATERIALIZED_FULL48_GUARD_EQUALS_12D_AND_PASSES")
        rows.append({"row_id": row["row_id"], "role": row["role"], "sign": row["sign"], "required": row["required"],
                     "exact_margin": exact_margin, "absolute_scale": scale, "roundoff_guard_slack": slack})
        B.count("selected_independent_full48_rows")
        B.count("selected_independent_full48_margin_products", 48)
        B.count("selected_independent_full48_scale_products", 48)
    physical_cost = sum((state["rms"][j] * (abs(values[j] - state["parent_values"][j])
                        + abs(values[j + 48] - state["parent_values"][j + 48])) for j in range(48)), Q())
    selected_check = result["records"][-1]
    B.require(physical_cost == selected_check["weighted_cost"] <= 4, "MATERIALIZED_PHYSICAL_MOTHER_BUDGET")
    rep = state["rep"].upper()
    raw_npy = state["npz_members"][state["npy_name"]]
    candidate_npy = raw_npy[:-384] + payload
    B.require(B.npy_payload(candidate_npy, (2, 48), "<f4") == payload, "MATERIALIZED_NPY_PAYLOAD")
    persist(rep + "_SELECTED.f32le", payload)
    persist(rep + "_SELECTED.npy", candidate_npy)
    npz = io.BytesIO()
    with zipfile.ZipFile(npz, "w", compression=zipfile.ZIP_STORED) as z:
        for name, raw in sorted(state["npz_members"].items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100600 << 16
            z.writestr(info, candidate_npy if name == state["npy_name"] else raw)
    npz_raw = npz.getvalue()
    reread = B.zip_members(npz_raw, 64, 4 * B.MIB, flat=True)
    B.require(set(reread) == set(state["npz_members"])
              and all(raw == (candidate_npy if name == state["npy_name"] else state["npz_members"][name])
                      for name, raw in reread.items()), "SAVED_NPZ_ALL_MEMBER_BYTES")
    persist(rep + "_SELECTED_FIELDS.npz", npz_raw)
    persist(rep + "_SELECTED_FULL48_GUARDS.private.json", B.wire({"representation": state["rep"], "rows": rows,
            "physical_mother_cost": physical_cost, "actual_F64_consumer_checked": False}))
    B.count("new_saved_full_field_payloads")
    return {"payload": B.digest(payload), "npy": B.digest(candidate_npy), "npz": B.digest(npz.getvalue()),
            "changed_full_field_words": sum(x != y for x, y in zip(words, state["words"])),
            "all_original_48_old_words_unchanged": True, "all_354_full48_guards_pass": True,
            "minimum_full48_guard_slack": min(r["roundoff_guard_slack"] for r in rows),
            "physical_mother_cost": physical_cost, "mother_budget": 4,
            "in_place_model_or_checkpoint_modification": False}


OLD_RESULT={"bytes":8512,"sha256":"3eaf328366c6a4037565be1b527d65fcca39d0934548d226be54d96b37b02de7"}
FIXED_TARGETS={
  "hcsn": {
    "payload": {
      "bytes": 384,
      "sha256": "aa6ef9e4ed5975f8f222aa82d575832a8351c21052f8eece2768fdcefce87408"
    },
    "npy": {
      "bytes": 512,
      "sha256": "85b171f2dbc626f8355779227566cb3e660cdc1502f44299dd2ded848f5d0a5c"
    },
    "npz": {
      "bytes": 1274,
      "sha256": "d53c7d30ffc0faa053d53acc21d3f0c9c080827621ab517ab8189c0ef28a6431"
    }
  },
  "ewma": {
    "payload": {
      "bytes": 384,
      "sha256": "65f53cbe9292e7a56702a1597acb13f2c26c9acd62dea0f861e22f5f64f2ed22"
    },
    "npy": {
      "bytes": 512,
      "sha256": "1074a87731932dc6dd620d48106c4f16b1b229047643ae8cacf65904a4d261c9"
    },
    "npz": {
      "bytes": 1274,
      "sha256": "ed5f84fd70bfb66ae2a7dae557ffd75f1f153c55d5c76ca3b32a3ffb4eb0d5d1"
    }
  }
}

def run(raw_archive,projections,old_result_raw,persist):
    B.require(B.digest(old_result_raw)==OLD_RESULT,"RETAINED_OLD_RESULT_ORIGINAL_BYTES")
    old=B.json_load(old_result_raw)
    B.require(old["schema"]=="hepta.real-anchor-f32.owner-result.v1" and
              old["execution_id"]=="wsp-bd719729-real-two-field-anchor-f32-once-v1" and
              old["science_boundary"]=={"entry_attempts":1,"entry_returns":1},
              "OLD_RESULT_TASK_IDENTITY")
    prior=old["science"]
    B.require(prior["actual_F64_consumer_checked"] is False and
              set(prior["representations"])=={"hcsn","ewma"} and
              type(projections) is dict and set(projections)=={"hcsn","ewma"},
              "RECOVERY_NOT_A_CONSUMER_EVALUATION")
    tau=Q(1,2)
    inputs=original_inputs(raw_archive)
    members,original,fit,descriptors,train,qrows,expanded_bytes,_=inputs
    results={}
    for rep in ("hcsn","ewma"):
        B.check_time()
        old_rep=prior["representations"][rep]
        B.require(old_rep["selected_tau"]=={"numerator":"1","denominator":"2"}
                  and old_rep["path_trials"]==2 and
                  old_rep["status"]=="FORMAL_GUARDS_PASSED_CHANGED_WORDS" and
                  all(old_rep["materialized"][k]==d for k,d in FIXED_TARGETS[rep].items()),
                  "PREVIOUSLY_FIXED_TAU_AND_SIX_TARGET_HASHES")
        B.require(B.digest(projections[rep])==PROJECTIONS[rep],"ORIGINAL_PROJECTION_BYTES")
        projected=B.json_load(projections[rep])
        B.require(projected["representation"]==rep and projected["actual_F32_rounding_calls"]==0
                  and projected["actual_model_calls"]==0 and projected["actual_weight_materializations"]==0,
                  "ORIGINAL_CONTINUOUS_POINT_ONLY")
        alpha=B.saved_fraction(projected["answer"]["alpha"])
        gamma=B.saved_fraction(projected["answer"]["gamma"])
        B.require(Q()<=alpha<=1 and gamma>=0,"ORIGINAL_POINT_DOMAIN")
        state=reconstruct(rep,members,original,fit,descriptors,train,qrows)
        target=tuple((gamma+alpha*x)/2 for x in state["u"])
        old_half=tuple(nonnegative_f32_value(w) for w in state["half_words"])
        point=tuple(x+tau*(y-x) for x,y in zip(old_half,target))
        maximum=nonnegative_f32_value(0x7f7fffff)
        B.require(all(Q()<=x<=maximum for x in point),"FIXED_POINT_FINITE_HALF_VALUES")
        rounded=[]
        for value in point:
            B.check_time();B.count("fixed_nearest_even_attempts")
            answer=nearest_even_half_word(value)
            B.count("fixed_nearest_even_returns")
            B.count("fixed_binary_search_comparisons",answer["binary_search_comparisons"])
            rounded.append(answer)
        words=tuple(x["word"] for x in rounded)
        decoded=tuple(x["value"] for x in rounded)
        B.count("fixed_decoded_check_attempts")
        checked=inspect_decoded(decoded,state["guards"],state["old_cost"],state["costs"])
        B.count("fixed_decoded_check_returns")
        B.require(checked["passed"],"FIXED_POINT_ORIGINAL_GUARDS_AND_BUDGET")
        prefix=rep.upper()
        mapping={prefix+"_SELECTED.f32le":prefix+"_RECOVERED.f32le",
                 prefix+"_SELECTED.npy":prefix+"_RECOVERED.npy",
                 prefix+"_SELECTED_FIELDS.npz":prefix+"_RECOVERED_FIELDS.npz",
                 prefix+"_SELECTED_FULL48_GUARDS.private.json":prefix+"_NEW_FULL48_CHECK.private.json"}
        expected={prefix+"_SELECTED.f32le":FIXED_TARGETS[rep]["payload"],
                  prefix+"_SELECTED.npy":FIXED_TARGETS[rep]["npy"],
                  prefix+"_SELECTED_FIELDS.npz":FIXED_TARGETS[rep]["npz"]}
        captured={}
        def capture(name,raw):
            B.require(name in mapping and name not in captured and type(raw) is bytes
                      and len(raw)<=4*B.MIB,"BOUNDED_NEW_RECOVERY_PERSIST")
            if name in expected:B.require(B.digest(raw)==expected[name],"OLD_TARGET_HASH_BEFORE_WRITE")
            persist(mapping[name],raw)
            captured[name]=B.digest(raw)
        # This unpersisted adapter carries a checked cost, never old path history.
        selected={"selected_half_words":words,"records":({"weighted_cost":checked["weighted_cost"]},)}
        material=materialize_and_check(state,selected,capture)
        B.require(set(captured)==set(mapping),"EXACT_FOUR_DURABLE_NEW_OUTPUTS")
        B.require(all(material[k]==d for k,d in FIXED_TARGETS[rep].items()),
                  "ALL_THREE_RECOVERED_ORIGINAL_FIELD_HASHES")
        B.require(material["changed_full_field_words"]==48 and
                  material["physical_mother_cost"]==B.saved_fraction(old_rep["materialized"]["physical_mother_cost"])
                  and material["minimum_full48_guard_slack"]==
                      B.saved_fraction(old_rep["materialized"]["minimum_full48_guard_slack"]),
                  "NEW_EXACT_CHECK_MATCHES_RETAINED_OLD_AGGREGATES")
        result={"representation":rep,"fixed_tau":tau,"fixed_half_words":words,
                "rounded_halfword_calls":12,"path_search_calls":0,"materialized":material,
                "original_field_hashes_matched":True,"old_runtime_records_recovered":False,
                "new_354_full48_checks":True,"actual_F64_consumer_checked":False}
        results[rep]=result
        persist(prefix+"_RECOVERY_SUMMARY.private.json",B.wire(result))
        B.count("fixed_recoveries_completed")
    return {"schema":"hepta.real-two-field-fixed-recovery.actual.v1",
       "representations":results,"counts":dict(B.COUNTS),
       "original_stage_a":ARCHIVE,"original_projection_inputs":PROJECTIONS,
       "retained_original_result":OLD_RESULT,"complete_original_runtime_custody_restored":False,
       "old_runtime_records_recreated":False,"old_28_original_files_recovered":False,
       "new_complete_field_bytes_match_old_hashes":True,"anchor_path_calls":0,
       "projection_calls":0,"new_candidates_selected":0,"score_calls":0,
       "model_filter_RNG_calls":0,"mixed_TRAIN_labels_lexically_decoded_not_used":384,
       "actual_F64_consumer_checked":False,"production_adoptions":0,"live_trades":0}
