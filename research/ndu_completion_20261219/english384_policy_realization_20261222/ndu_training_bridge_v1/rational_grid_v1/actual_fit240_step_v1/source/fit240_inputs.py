"""Admit two fixed retained artifacts; labels and IDs never enter inference."""
import hashlib
import json
from fit240_exact import Q, ONE, ZERO, Stopped, wire

CAPTURE_PIN = (4136837, "1bfd0b1c178e35e4c26930a1a8960558f0e2f70d7bacac2b420a6e3793db5a14")
WEIGHTS_PIN = (1740621, "01d9ba8ff923464f8aacc62a8e5bb3c4a8b97f72ac2849f1b95c8859fee20ddc")
ROOT_ACCEPTANCE = "f757df0973ae4f3df12351bb650adf1f4c0819ae"
IDENTITIES = ("encoder_digest", "tokenizer_digest", "normalizer_digest",
              "quantization_digest", "preprocessing_digest", "adapter_digest")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("duplicate_json_key")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(
                          ValueError("nonfinite_json")))


def admit(capture_raw, weights_raw, R, report):
    for raw, expected in ((capture_raw, CAPTURE_PIN), (weights_raw, WEIGHTS_PIN)):
        R.need(type(raw) is bytes and len(raw) == expected[0]
               and hashlib.sha256(raw).hexdigest() == expected[1],
               "fixed_input_bytes_sha256")
    capture, weights = parse(capture_raw), parse(weights_raw)
    R.need(capture["schema"] == "hepta.joint96.additive-captured-actual.v1",
           "capture_schema")
    originals, readonly = {}, {}
    for records, out, count in ((capture["original_files"], originals, 40),
                                (capture["readonly_verification_inputs"], readonly, 2)):
        R.need(type(records) is list and len(records) == count, "retained_member_count")
        for member in records:
            R.tick()
            name, content = member["name"], member["content"]
            R.need(type(name) is type(content) is str and name not in out,
                   "unique_retained_member")
            raw = content.encode("utf-8")
            R.need(pin(raw) == {"bytes": member["bytes"], "sha256": member["sha256"]},
                   "retained_member_pin")
            out[name] = raw
    policy = parse(readonly["SHARED_PUBLIC_POLICY.json"])
    old = parse(originals["CRITIC_Q24.json"])
    prior = parse(originals["READOUT_240.json"])
    admission = parse(originals["INPUT_ADMISSION.json"])
    R.need(policy["complete"] is True and policy["first_error"] is None
           and policy["unique_public_keys"] == 240 and len(policy["rows"]) == 240,
           "accepted_complete_public_table")
    R.need(weights["schema"] == "hepta.FIT64.joint96.ndu-training-weights.v1"
           and weights["complete"] is True and weights["first_error"] is None
           and len(weights["rows"]) == 240, "accepted_complete_weights")
    R.need(weights["source_pins"]["policy_utf8"] ==
           pin(readonly["SHARED_PUBLIC_POLICY.json"]), "weights_policy_identity")
    R.need(prior["complete"] is True and prior["all_targets_realized"] is True
           and prior["matches"] == 240 and prior["mismatches"] == 0
           and len(prior["rows"]) == 240, "retained_actual_baseline_readout")
    R.need(len(old["heads_q24"]) == len(old["control"]) == 4
           and old["utility_scale"] == 64
           and old["normalized_value_clip_q24"] == [-Q // 16, Q // 16],
           "four_original_columns")
    columns = []
    for a in range(4):
        heads, control = old["heads_q24"][a], old["control"][a]
        R.need(len(heads) == 2 and all(len(h) == 384 for h in heads)
               and len(control["weights_q24"]) == 32, "complete_original_parameters")
        column = heads[0] + heads[1] + control["weights_q24"] + [control["bias_q24"]]
        R.need(len(column) == 801 and all(type(p) is int and abs(p) <= Q for p in column),
               "q24_parameter_domain")
        columns.append(column)
    identity = admission["identity"]
    R.need(set(identity) == set(IDENTITIES), "six_original_identities")
    for value in identity.values():
        R.need(type(value) is str and len(value) == 64
               and all(c in "0123456789abcdef" for c in value)
               and value != "0" * 64, "identity_digest")
    for a, name in enumerate(("emit", "left", "right", "abstain")):
        for side, side_name in enumerate(("left", "right")):
            head = parse(originals["CRITIC_" + name + "_" + side_name + "_HEAD.json"])
            R.need({k: head[k] for k in IDENTITIES} == identity
                   and head["value_q24"] == old["heads_q24"][a][side]
                   and head["local_q24"] == head["value_q24"]
                   and head["query_q24"] == head["key_q24"] == [0] * 384
                   and head["bias_q24"] == 0, "retained_typed_parameter_join")
    total_lambda = R.read(weights["Lambda"])
    R.need(total_lambda[0] > 0, "positive_training_normalizer")
    rows, seen, sum_w, sum_lambda, D = [], set(), ZERO, ZERO, 1
    for index, (saved, weight, before) in enumerate(
            zip(policy["rows"], weights["rows"], prior["rows"])):
        R.tick()
        key = saved["canonical_public_key"]
        R.need(type(key) is str and key not in seen, "unique_public_key")
        seen.add(key)
        x, legal = parse(key)
        R.need(canonical([x, legal]).decode("ascii") == key and len(x) == 800
               and all(type(v) is int and abs(v) <= Q for v in x)
               and len(legal) == 4 and all(type(v) is bool for v in legal)
               and legal[0] and legal[3], "actual_complete_public_input")
        target = saved["selected_slot"]
        R.need(type(target) is int and 0 <= target < 4 and legal[target],
               "legal_teacher_target")
        R.need(weight["index"] == index and weight["canonical_public_key"] == key
               and weight["legal_mask"] == legal and weight["target_slot"] == target
               and weight["audit_new_gid"] == saved["audit_new_gid"],
               "exact_weight_table_join")
        key_sha = hashlib.sha256(key.encode("ascii")).hexdigest()
        R.need(before["index"] == index and before["public_key_sha256"] == key_sha
               and before["target"] == before["selected"] == target
               and before["legal"] == legal and before["matches"] is True,
               "baseline_native_row_join")
        lam, w = R.read(weight["lambda"]), R.read(weight["training_target_weight"])
        R.need(lam[0] >= 0 and w[0] >= 0
               and R.cmp(w, R.over(lam, total_lambda)) == 0,
               "exact_nonnegative_normalized_weight")
        sum_w, sum_lambda = R.plus(sum_w, w), R.plus(sum_lambda, lam)
        g = R.gcd(D, w[1])
        quotient, rem = R.divmod(D, g)
        R.need(rem == 0, "common_denominator_division")
        D = R.mul(quotient, w[1])
        if D.bit_length() > 512:
            raise Stopped("weight_denominator_domain_unresolved")
        rows.append({"index": index, "x": x, "legal": legal, "target": target,
                     "weight": w, "key_sha256": key_sha,
                     "baseline_scores_q32": before["scores_q32"]})
    R.need(R.cmp(sum_w, ONE) == 0 and R.cmp(sum_lambda, total_lambda) == 0,
           "complete_weight_normalization")
    mass = 0
    for row in rows:
        factor, rem = R.divmod(D, row["weight"][1])
        R.need(rem == 0, "exact_common_denominator")
        row["integer_weight"] = R.mul(row["weight"][0], factor)
        mass = R.add(mass, row["integer_weight"])
    R.need(mass == D, "integer_weight_mass_one")
    report.update(complete=True, rows=240, parameters=3204,
                  capture=pin(capture_raw), weights=pin(weights_raw),
                  retained_capture_status=capture["status"],
                  later_root_acceptance_commit=ROOT_ACCEPTANCE,
                  common_weight_denominator=str(D),
                  teacher_normalizer=wire(total_lambda),
                  no_new_baseline_reader=True, hidden_labels_used=False,
                  owner_check_state_executed=False,
                  graph_or_flow_evaluations=0)
    return rows, columns, D, identity
