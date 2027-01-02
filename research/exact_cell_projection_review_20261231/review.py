"""Independently audit retained HIA projection/alpha composition, without execution.

Only standard-library arithmetic and primitive NPZ loading are used. No target
binding, compiler, native wrapper, or candidate oracle is imported.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct

import numpy as np

Q16, Q24, Q30, BIAS = 1 << 16, 1 << 24, 1 << 30, 8 << 24


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ident(data):
    return dict(bytes=len(data), sha256=sha(data))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def integer(text):
    sign = -1 if text.startswith("-") else 1
    digits = text.lstrip("-")
    assert digits and digits.isascii() and digits.isdigit()
    number = 0
    for start in range(0, len(digits), 9):
        chunk = digits[start:start+9]
        number = number*10**len(chunk)+int(chunk)
    return sign*number


def fraction(text):
    parts = text.split("/")
    assert len(parts) in (1, 2)
    return F(integer(parts[0]), integer(parts[1]) if len(parts) == 2 else 1)


def decode_state(raw):
    assert raw[:4] == b"EIS1"
    k, limbs, cursor = struct.unpack_from("<III", raw, 4)
    assert 1 <= k <= 64 and 2 <= limbs <= 1023 and len(raw) == 16+8*k*limbs
    masses = [int.from_bytes(raw[16+4*limbs*i:16+4*limbs*(i+1)], "little") for i in range(2*k)]
    assert min(masses) > 0
    return k, limbs, cursor, masses


def encode_state(k, limbs, cursor, masses):
    return b"EIS1"+struct.pack("<III", k, limbs, cursor)+b"".join(m.to_bytes(4*limbs, "little") for m in masses)


def run(source, output):
    root = Path(__file__).resolve().parents[2]
    output.mkdir(parents=True, exist_ok=False)
    files = {str(p.relative_to(source)):p.read_bytes() for p in source.rglob("*") if p.is_file()}
    def load(name):
        return json.loads(files[name])
    protocol, result, runtime = [load(n) for n in ("PROTOCOL.json", "RESULT.json", "RUNTIME.json")]
    for name, record in load("FROZEN.json").items():
        assert ident(files[name]) == record, name
    assert sha(files["PROTOCOL.json"]) == result["protocol_sha256"] == "8cb95f1fd5ba2787d8c30dc729eadd5f9ef12014824d113324987a9ba88706ce"
    assert sha(canonical(runtime["record"])) == runtime["id"] == result["runtime_id"]
    assert protocol["planned_total_owned_calls"] == result["owned_native_calls"] == 40
    assert protocol["hepta_head"] == "4959d90065628ef211531e7272e74d4f980d11b3"
    for name, digest in protocol["sources"].items():
        assert sha(files["source_snapshot/"+name]) == digest == sha((root/name).read_bytes()), name
    assert sha(files["SOURCE_INPUT_CAPTURE.private.zip"]) == protocol["source_capture_sha256"]
    native_closures = 0
    for name, data in files.items():
        if not name.endswith(".so"):
            continue
        directory = str(Path(name).parent)
        role = directory.split("_")[-1]
        pinned = result["source_and_images"][role]
        assert ident(data) == pinned["image"]
        source_name = str(Path(name).with_suffix(".hepta"))
        assert ident(files[source_name]) == pinned["source"]
        receipt = load(directory+"/build_receipt.json")
        assert receipt["native_image"] == pinned["image"] and receipt["source"] == pinned["source"]
        closure = load(directory+"/closed.json")
        assert closure["closed"] and not closure["active"] and not closure["blocked"]
        native_closures += 1
    assert native_closures == 5
    calls, payloads = {}, {}
    for role in ("projection", "alpha", "integer"):
        calls[role] = load(role.upper()+"_CALLS.json")
        names = [role.upper()+"_PAYLOADS.json"]
        if role != "integer":
            calls[role] += load("COLD_"+role.upper()+"_CALLS.json")
            names.append("COLD_"+role.upper()+"_PAYLOADS.json")
        for name in names:
            for digest, encoded in load(name).items():
                data = bytes.fromhex(encoded)
                assert sha(data) == digest
                assert digest not in payloads or payloads[digest] == data
                payloads[digest] = data
    assert {k:len(v) for k,v in calls.items()} == dict(projection=20, alpha=18, integer=2)
    refs = []
    def check_receipt(call, role, config, before, expected, status=0):
        input_key = "input" if role == "projection" else "config"
        assert call[input_key] == ident(config) and call["before"] == ident(before)
        assert call["after"] == ident(expected) and payloads[sha(expected)] == expected
        assert call["status"] == status
        receipt = call["native_receipt"]
        assert receipt["status"] == "returned" and receipt["termination_confirmed"] and receipt["values"] == [status]
        assert receipt["artifact"]["sha256"] == result["source_and_images"][role]["image"]["sha256"]
        assert len(receipt["buffers"]) == 2 and {b["argument"] for b in receipt["buffers"]} == {0, 1}
        for b in receipt["buffers"]:
            data = config if b["argument"] == 0 else expected
            assert b["kind"] == ("readbuf" if b["argument"] == 0 else "mutbuf")
            assert b["sha256"] == b["artifact"]["sha256"] == sha(data)
            assert b["byte_length"] == len(data) and payloads[sha(data)] == data
            refs.append(sha(data))

    states = {name:bytes.fromhex(v["payload_hex"]) for name,v in protocol["fixed_states"].items()}
    for name, data in states.items():
        assert sha(data) == protocol["fixed_states"][name]["payload_sha256"]
    decisions = load("DECISIONS.json")
    cold = load("COLD_RESULT.json")
    decisions.append(dict(name="cold/dense-cursor-32", state="dense64/32", decision=cold["decision"], receipts=cold["receipts"]))
    schedule = protocol["query_schedule"]+[dict(name="cold/dense-cursor-32",state="dense64/32",head=None,horizon=2)]
    assert len(decisions) == len(schedule) == 18
    projection_calls = calls["projection"][:17]+calls["projection"][-1:]
    summaries = []
    for item, scheduled, pcall, acall in zip(decisions, schedule, projection_calls, calls["alpha"]):
        assert (item["name"], item["state"]) == (scheduled["name"], scheduled["state"])
        decision = item["decision"]
        state = states[item["state"]]
        k, limbs, cursor, masses = decode_state(state)
        total = sum(masses)
        q = [Q30*m//total for m in masses]
        retained, deficit = sum(q), Q30-sum(q)
        expected_projection = b"EIP1"+state[4:16]+struct.pack("<"+"I"*(2*k), *q)+bytes(8*(limbs+1))
        projection_before = b"EIP1"+state[4:16]+b"\xa5"*(8*k+8*(limbs+1))
        check_receipt(pcall, "projection", state, projection_before, expected_projection)
        profile = protocol["profiles"][item["state"].split("/")[0]]
        head_name = scheduled["head"] or profile["head_file"]
        assert decision["head_archive"] == sha(files[head_name])
        assert decision["bank_archive"] == sha(files[profile["weights_file"]]) == profile["weights_id"]
        for key in ("model_id", "config_id", "budget_id"):
            field = {"model_id":"model_id", "config_id":"bank_config", "budget_id":"bank_budget"}[key]
            assert decision[field] == profile[key]
        assert decision["bank_runtime"] == runtime["record"]["bank_runtime"]
        assert decision["scorer_runtime"] == runtime["id"]
        table = decision["table"]
        assert table == ("genesis" if cursor == 0 else "ordinary")+"_"+str(decision["remaining_horizon"])
        assert decision["requested_horizon"] == scheduled["horizon"]
        with np.load(source/head_name, allow_pickle=False) as archive:
            matrix = archive[table].copy()
            errors = archive[table+"_rounding"].copy()
            policies = archive[table+"_policy"].copy()
        n, d = matrix.shape
        assert d == 2*k and all(float(e) == 0 for e in errors)
        rows = [[F.from_float(float(a)) for a in row] for row in matrix]
        coefficients = []
        for row in rows:
            for value in row:
                scaled = value*Q24
                assert scaled.denominator == 1 and -BIAS <= scaled <= BIAS
                coefficients.append(int(scaled)+BIAS)
        config = b"NAC1"+struct.pack("<III", d,n,int(cursor > 0))+struct.pack("<"+"I"*(d*n), *coefficients)
        prefix = b"NAS1"+struct.pack("<III", d,n,cursor)+struct.pack("<"+"I"*d, *q)
        alpha_before = prefix+b"\xa5"*(8*n+4)
        scores = [sum(coefficients[i*d+j]*q[j] for j in range(d)) for i in range(n)]
        selected = max(range(n), key=lambda i:scores[i])
        alpha_after = prefix+struct.pack("<"+"Q"*n,*scores)+struct.pack("<I",selected)
        check_receipt(acall,"alpha",config,alpha_before,alpha_after)
        assert item["receipts"]["projection"] == pcall["native_receipt"]
        assert item["receipts"]["alpha"] == acall["native_receipt"]
        epsilon = sum((abs(F(m,total)-F(word,retained)) for m,word in zip(masses,q)),F(0))
        projected = [sum((value*F(word,retained) for value,word in zip(row,q)),F(0)) for row in rows]
        exact = [sum((value*F(m,total) for value,m in zip(row,masses)),F(0)) for row in rows]
        radii = [(max(row)-min(row))*epsilon/2 for row in rows]
        lower, upper = [v-r for v,r in zip(projected,radii)], [v+r for v,r in zip(projected,radii)]
        action = int(policies[selected,0])
        stable = max(lower[i] for i in range(n) if int(policies[i,0]) == action) > max(upper[i] for i in range(n) if int(policies[i,0]) != action)
        assert epsilon <= F(2*deficit,Q30)
        assert decision["selected_row"] == selected and decision["action"] == action
        assert decision["child_rows"] == policies[selected,1:].tolist()
        assert fraction(decision["value_at_projected_belief_fraction"]) == projected[selected]
        assert fraction(decision["projection_l1_error_fraction"]) == epsilon
        assert fraction(decision["projection_l1_bound_fraction"]) == F(2*deficit,Q30)
        assert [fraction(v) for v in decision["row_error_radius_fractions"]] == radii
        assert [fraction(v) for v in decision["optimal_value_interval_at_exact_belief"]] == [max(lower),max(upper)]
        assert max(lower) <= max(exact) <= max(upper)
        regret = max(F(0),max(upper)-lower[selected])
        assert fraction(decision["selected_policy_regret_bound_fraction"]) == regret
        assert max(exact)-exact[selected] <= regret and decision["action_stable_at_exact_belief"] == stable
        assert decision["state_payload_sha256"] == sha(state)
        assert decision["projection_output_sha256"] == sha(expected_projection)
        assert decision["alpha_config_sha256"] == sha(config) and decision["alpha_output_sha256"] == sha(alpha_after)
        assert decision["projected_mass_units"] == retained and decision["projected_mass_deficit"] == deficit
        assert not any(decision[key] for key in ("state_was_modified","recurrent_projection_feedback","host_projection_quotient_used","external_action_executed"))
        summaries.append(dict(name=item["name"], cursor=cursor, table=table, selected_row=selected, action=action,
            state_sha256=sha(state), exact_projection_and_alpha=True, all_value_intervals_cover=True))
    for case, call in zip(protocol["raw_projection_rejections"], calls["projection"][17:19]):
        source_bytes, before = bytes.fromhex(case["input_hex"]), bytes.fromhex(case["before_hex"])
        if case["name"] == "raw-zero-mass":
            assert source_bytes[:4] == b"EIS1" and int.from_bytes(source_bytes[-8:],"little") == 0
            status = 12
        else:
            assert source_bytes[:4] != b"EIS1"
            status = 10
        assert case["status"] == status
        check_receipt(call,"projection",source_bytes,before,before,status)
    continuation_rows = load("CONTINUATIONS.json")
    for i, profile_name in enumerate(("max-step","dense64")):
        profile = protocol["profiles"][profile_name]
        with np.load(source/profile["weights_file"],allow_pickle=False) as archive:
            prior, transition, emission = [archive[n].copy() for n in ("prior","transition","emission")]
        k, limbs = len(prior),profile["limbs"]
        if i == 0:
            values = [F.from_float(float(v)) for v in prior.ravel()]
            scale = math.lcm(*(v.denominator for v in values))
            state = encode_state(k,limbs,0,[int(v*scale) for v in values])
        else:
            state = states["dense64/32"]
        _,_,cursor,masses = decode_state(state)
        parameters = [(int(F.from_float(float(e[1,0]))*Q16),int(F.from_float(float(t[1,0]))*Q16)) for e,t in zip(emission,transition)]
        config = b"EIC1"+struct.pack("<II",k,limbs)+struct.pack("<"+"I"*(2*k),*[v for pair in parameters for v in pair])
        call = calls["integer"][i]
        observation = call["observation"]
        assert observation in (0,1)
        new = []
        for j,(p,h) in enumerate(parameters):
            plus,minus = masses[2*j:2*j+2]
            if cursor:
                plus,minus = (Q16-h)*plus+h*minus,h*plus+(Q16-h)*minus
            new += [plus*(p if observation else Q16-p),minus*(Q16-p if observation else p)]
        updated = encode_state(k,limbs,cursor+1,new)
        check_receipt(call,"integer",config,state+b"\xa5"*(len(state)-16),updated+updated[16:])
        evidence = F(sum(new),sum(masses)*(Q16**(2 if cursor else 1)))
        assert fraction(continuation_rows[i]["evidence"]) == evidence
        assert continuation_rows[i]["receipt"] == call["native_receipt"]
        if i == 0:
            assert updated == states["max-step/1"]
        else:
            assert sha(state) == continuation_rows[i]["before_sha256"] and sha(updated) == continuation_rows[i]["after_sha256"]
    assert len(refs) == 80 and set(refs) == set(payloads) and len(payloads) == 55
    rejected = load("REJECTIONS.json")
    assert len(rejected) == 24 and all(r["preinvoke"] for r in rejected)
    edit = load("HEAD_EDIT.json")
    changed, count, squared = 0,0,F(0)
    with np.load(source/"dense64.head.npz",allow_pickle=False) as a, np.load(source/"costly.head.npz",allow_pickle=False) as b:
        for name in a.files:
            if a[name].dtype != np.dtype("<f4"):
                continue
            for x,y in zip(a[name].ravel(),b[name].ravel()):
                count += 1
                changed += int(x.tobytes() != y.tobytes())
                squared += (F.from_float(float(x))-F.from_float(float(y)))**2
    assert (count,changed,squared) == (edit["f32_words"],edit["changed_f32_words"],fraction(edit["squared_f32_delta"]))
    byname = {r["name"]:r["decision"] for r in decisions}
    assert fraction(byname["dense-genesis-h2"]["value_at_projected_belief_fraction"]) == F(47,64)
    assert fraction(byname["manual-cost-edit"]["value_at_projected_belief_fraction"]) == F(1,2)
    assert byname["readmit-original-head"] == byname["dense-genesis-h2"]
    report = dict(schema="hepta.exact-cell-projection-independent-record-review.v1",status="passed",
        reviewed_utc=datetime.now(timezone.utc).isoformat(),review_source_sha256=sha(Path(__file__).read_bytes()),
        protocol_sha256=sha(files["PROTOCOL.json"]),original_result_sha256=sha(files["RESULT.json"]),runtime_id=runtime["id"],
        retained_owned_native_calls=40,returned_buffer_refs=80,unique_payloads=55,projection_calls=20,alpha_calls=18,recurrence_calls=2,
        complete_pipeline_decisions=18,exact_rejections=2,reported_preinvoke_rejections=24,source_files_verified=len(protocol["sources"]),
        native_images_and_closures_verified=5,all_quotients_exact=True,all_score_words_exact=True,all_intervals_cover=True,
        direct_edit_f32_words=count,direct_edit_changed_words=changed,exact_recurrence_continues_after_query=True,
        new_native_calls=0,new_scientific_samples=0,production_adoption=False,episode_return_established=False,
        scope="retained numeric query composition; preinvoke rejection records inspected, not re-executed; no external task claim",
        decisions=summaries)
    (output/"REVIEW_RESULT.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k != "decisions"},sort_keys=True,indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    run(args.source,args.output)
