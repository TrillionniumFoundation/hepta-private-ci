"""Saved-data binding only. No gate, Actor, feature, LP or DP evaluation."""
import gzip
import hashlib
import json
import struct

TARGETS = (330, 333, 336, 339)
LOCALS = (11, 14, 17, 20)
PARENT = "e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4"
PLAN = "c6edf7055a137ac07414cd067bcc33c8739d44f76ac4a058d7368f4ea858d43b"
G597 = "wsp601614-saved597-representation-merge-geometry-20261220-v2"
T4 = "wsp601614-gate4-c593-phase-one-separation-20261221-v1"
CAUSAL = "wsp601614-saved278-local-advantage-20261220-v1"
ROLES = frozenset((
    "lp_x87", "primal_posterior", "t4_result", "t4_process", "t4_tool",
    "x85", "xbar86", "row_labels", "g597_result", "g597_manifest",
    "g597_tool", "g597_byte_review", "parent_e6",
    "old33_world", "old33_forward50", "old33_identity",
    "iid00_world", "iid00_forward50", "iid00_identity",
    "iid00_parent_actions", "causal_result", "causal_policy_plan"))

def require(ok, why):
    if not ok:
        raise ValueError(why)

def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def plain_pin(row):
    return {key: row[key] for key in ("bytes", "sha256")}

def bind_inputs(config, checked_read, charge):
    require(set(config["inputs"]) == ROLES, "all and only frozen residual input roles")
    raw = {role: checked_read(pin) for role, pin in config["inputs"].items()}
    docs = {role: json.loads(raw[role]) for role in (
        "primal_posterior", "t4_result", "t4_process", "t4_tool", "row_labels",
        "g597_result", "g597_manifest", "g597_tool", "g597_byte_review",
        "old33_identity", "iid00_identity", "causal_result")}
    require(ident(raw["parent_e6"])["sha256"] == PARENT, "unchanged complete parent e6")
    require(len(raw["lp_x87"]) == 696, "original complete LP87 vector")
    words = struct.unpack("<87Q", raw["lp_x87"])
    posterior, result, process = (
        docs["primal_posterior"], docs["t4_result"], docs["t4_process"])
    require([format(w, "016x") for w in words] == posterior["original_x87_u64_words"],
            "complete original LP words, without any re-rounding")
    charge("original_LP_integer_word_bindings", 87)
    require(all(((w >> 52) & 2047) != 2047 for w in words), "finite original LP vector")
    charge("original_LP_finite_word_checks", 87)
    require(posterior["proved"] is True
            and posterior["status"] == "REAL_AFFINE_SEPARATOR_PROVED"
            and posterior["nonpositive_rows"] == [], "original strict real posterior")
    require(result["key"] == T4 and result["execution_completed"] is True
            and result["proved"] is True and result["ending_guards_passed"] is True
            and result["status"] == "REAL_AFFINE_SEPARATOR_PROVED"
            and result["named_counters"]["LP_call_intents"] == 1
            and result["named_counters"]["LP_calls_returned"] == 1,
            "one completed original LP and posterior")
    require(process["key"] == T4 and process["overall_passed"] is True
            and process["Popen_intents"] == 1 and process["child_returncode"] == 0
            and process["timeout"] is False and process["unknown_launch_outcome"] is False,
            "original parent process termination")
    records = {x["name"]: x for x in process["entry_result"]["writer_closeout"]["files"]}
    for role, name in (("lp_x87", "LP_X87.f64le"),
                       ("primal_posterior", "PRIMAL_POSTERIOR.json"),
                       ("t4_result", "RESULT.json")):
        require(plain_pin(records[name]) == ident(raw[role]),
                "original T4 process retained whole bytes")
    tool = docs["t4_tool"]
    require(tool["initial"]["chunk_id"] == "d39868"
            and tool["initial"]["session_id"] == 71295
            and tool["terminal"]["chunk_id"] == "e2dfee"
            and tool["terminal"]["exit_code"] == 0, "original T4 external observation")
    observed = json.loads(tool["terminal"]["output"])
    require(observed["overall_passed"] is True
            and plain_pin(observed["process_receipt"]) == ident(raw["t4_process"]),
            "original T4 external observation binds process")

    old, labels = docs["g597_result"], docs["row_labels"]
    manifest, review, tool = (
        docs["g597_manifest"], docs["g597_byte_review"], docs["g597_tool"])
    require(old["key"] == manifest["key"] == G597 and old["passed"] is True
            and old["stage"] == "scientific_body_completed"
            and old["all_input_pins_unchanged"] is True and manifest["passed"] is True,
            "original G597 successful completion")
    require(tool["initial"]["chunk_id"] == "f415a1"
            and tool["initial"]["session_id"] == 52041
            and tool["terminal"]["chunk_id"] == "b5602c"
            and tool["terminal"]["exit_code"] == 0, "original G597 external observation")
    observed = json.loads(tool["terminal"]["output"])
    require(observed["key"] == G597 and observed["passed"] is True
            and plain_pin(observed["result"]) == ident(raw["g597_result"]),
            "original G597 observed result")
    require(review["all_output_pins_passed"] is True
            and review["all597_augmented_rows_match_original_X_bytes"] is True
            and review["new_scientific_diagnostics_or_model_calls"] == 0,
            "original independent byte review scope")
    a = {r["name"]: r for r in manifest["files"]}
    b = {r["name"]: r for r in review["files"]}
    for role, name in (("x85", "X85.f64le"), ("xbar86", "XBAR86.f64le"),
                       ("row_labels", "FIXED_GATE_LABELS.json"),
                       ("g597_result", "RESULT.json")):
        require(plain_pin(a[name]) == ident(raw[role]) == plain_pin(b[name]),
                "same original G597 bytes")
    require(labels["Fresh6_read"] is False and labels["new_values_or_DP"] == 0
            and labels["target_global_rows"] == [320,322,324,325,327,330,333,336,339],
            "historical nine negative value labels remain unchanged")
    require(len(raw["x85"]) == 405960 and len(raw["xbar86"]) == 410736
            and len(labels["row_map"]) == 597, "complete597 fixed row axis")
    xrows, qrows, legal_rows = [], [], []
    cases = (("old33", "old33_08_train_07", 8, 319, 0),
             ("iid00", "exposed128_iid_00", 49, 278, 319))
    identity_rows = []
    for number, (prefix, case, ordinal, n, start) in enumerate(cases):
        world = json.loads(gzip.decompress(raw[prefix + "_world"]))
        hid = docs[prefix + "_identity"]
        forward = raw[prefix + "_forward50"]
        require(set(world) == {"masks","public","raw_laws","root","states"},
                "original world structure")
        require(len(world["states"]) == len(world["masks"]) == n
                and set(world["raw_laws"]) == {"independent","learned"},
                "complete common two-law original world")
        require(hid["case_id"] == case and hid["ordinal"] == ordinal
                and hid["states"] == n and hid["state_order"] == "original raw states list index"
                and hid["same_tanh_return_object"] is True
                and hid["additional_body_or_forward_calls"] == 0,
                "original same-call identity")
        require(plain_pin(hid["candidate"]) == ident(raw["parent_e6"])
                and plain_pin(hid["world_input"]) == ident(raw[prefix + "_world"])
                and plain_pin(hid["forward50"]) == ident(forward)
                and hid["actions"]["bytes"] == n, "whole original parent/world/forward/actions")
        require(len(forward) == n * 400, "complete saved forward50")
        label_case = labels["cases"][number]
        require(label_case["case_id"] == case and label_case["ordinal"] == ordinal
                and label_case["states"] == n and label_case["global_start"] == start,
                "G597 case provenance")
        for local in range(n):
            global_row = start + local
            require(labels["row_map"][global_row] ==
                    {"case_id":case,"global_row":global_row,"state_index":local},
                    "original row mapping")
            mask = world["masks"][local]
            require(type(mask) is list and len(mask) == 6
                    and all(type(v) is bool for v in mask) and any(mask),
                    "original nonempty six-bool mask")
            legal = tuple(index for index, allowed in enumerate(mask) if allowed)
            x = raw["x85"][global_row*680:(global_row+1)*680]
            augmented = raw["xbar86"][global_row*688:(global_row+1)*688]
            require(augmented[:680] == x and augmented[680:] == bytes.fromhex("000000000000f03f"),
                    "raw X85 plus literal +1")
            f = forward[local*400:(local+1)*400]
            require(x[43*8:] == f[8*8:], "same saved mass33/bank9 original words")
            xrows.append(x); qrows.append(f[:48]); legal_rows.append(legal)
            charge("original_row_identity_checks", 1)
            charge("XBAR_X85_raw_row_checks", 1)
            charge("saved_mass_bank_raw_row_checks", 1)
            charge("six_bool_mask_bindings", 6)
        identity_rows.append({"case_id":case,"ordinal":ordinal,"states":n,
                              "global_start":start,"world":ident(raw[prefix+"_world"]),
                              "forward50":ident(forward),"identity":ident(raw[prefix+"_identity"]),
                              "expected_parent_actions":plain_pin(hid["actions"])})
    require(len(xrows) == len(qrows) == len(legal_rows) == 597, "complete residual axis")
    require(len(raw["iid00_parent_actions"]) == 278
            and ident(raw["iid00_parent_actions"]) == identity_rows[1]["expected_parent_actions"],
            "original iid00 e6 actions")
    causal = docs["causal_result"]
    require(causal["key"] == CAUSAL and causal["passed"] is True
            and causal["science_completed"] is True
            and causal["restored_negative_union"] == list(LOCALS)
            and set(causal["laws"]) == {"independent","learned"},
            "completed local advantage result and two laws")
    require(all(causal["laws"][law]["negative_advantage_states"] == list(LOCALS)
                for law in ("independent","learned")), "original complete negative sets")
    require(plain_pin(causal["state_policy_plan"]) == ident(raw["causal_policy_plan"])
            and ident(raw["causal_policy_plan"]) == {"bytes":278,"sha256":PLAN},
            "saved exact target state policy")
    expected_plan = bytearray(raw["iid00_parent_actions"])
    for local, global_row in zip(LOCALS, TARGETS):
        require(expected_plan[local] == 2 and 1 in legal_rows[global_row]
                and len(legal_rows[global_row]) > 1,
                "fixed original R3=1/e6=2 target and a legal competitor")
        expected_plan[local] = 1
        charge("fixed_target_source_checks", 1)
    require(bytes(expected_plan) == raw["causal_policy_plan"],
            "only original negative-a set restored; no other changes")
    return {"direction_raw":raw["lp_x87"][:688],"parent_model_raw":raw["parent_e6"],
            "x85":tuple(xrows),"q6":tuple(qrows),"legal":tuple(legal_rows),
            "targets":TARGETS,"target_policy":raw["causal_policy_plan"],
            "cases":tuple(identity_rows),"row_map":labels["row_map"],
            "binding":{"scope":"same saved inputs and one new residual; no original Actor/DP",
                       "input_pins":config["inputs"],"parent":ident(raw["parent_e6"]),
                       "u688":ident(raw["lp_x87"][:688]),"targets":list(TARGETS),
                       "target_local_rows":list(LOCALS),"cases":identity_rows,
                       "source_only_until_worker_launch":True}}

