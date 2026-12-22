"""Source-only raw benchmark structural/calibration preflight. No encoder, model, optimizer or network."""
import json, os, stat, time, hashlib
from fractions import Fraction as F

SCHEMA = "hepta.raw-benchmark-preflight.v1"
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
COMMON = "730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
DOMAIN_CERTIFICATE = "3aa7aa1a5c483876d9c4736ecc85c557c71be5eb2a19eca6f885846c4436960e"
ORIGINAL_MODEL_SOURCE = "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"
ORIGINAL_MODAL_SCORING = "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"
FLOORS = json.loads("[[[\"1\",\"1\"],[\"49133810081\",\"51137740800\"],[\"17591544487489603\",\"17591649177600000\"],[\"427921927\",\"445644800\"]],[[\"1\",\"1\"],[\"11977540861\",\"12784435200\"],[\"3518071737874553\",\"3518329835520000\"],[\"63710889173\",\"68183654400\"]],[[\"1\",\"1\"],[\"15149128709\",\"17045913600\"],[\"703650792276311\",\"703665967104000\"],[\"364460199049\",\"409101926400\"]],[[\"1\",\"1\"],[\"49006426757\",\"51137740800\"],[\"3518076626048963\",\"3518329835520000\"],[\"48593110903\",\"51137740800\"]],[[\"1\",\"1\"],[\"229089619\",\"250675200\"],[\"8793701310704423\",\"8795824588800000\"],[\"6240228737\",\"6818365440\"]],[[\"1\",\"1\"],[\"6114976757\",\"6392217600\"],[\"4395935148481523\",\"4397912294400000\"],[\"389593268447\",\"409101926400\"]],[[\"1\",\"1\"],[\"48724696877\",\"51137740800\"],[\"1171657245837541\",\"1172776611840000\"],[\"194430406271\",\"204550963200\"]],[[\"1\",\"1\"],[\"47743294969\",\"51137740800\"],[\"1099361160423007\",\"1099478073600000\"],[\"127137945157\",\"136367308800\"]]]")


def need(ok, message):
    if not ok:
        raise ValueError(message)

def frac(x):
    need(type(x) is list and len(x) == 2 and all(type(v) is str and len(v) <= 128 for v in x), "exact fraction pair")
    n, d = map(int, x)
    need(d > 0, "positive denominator")
    return F(n, d)

def pair(x):
    return [str(x.numerator), str(x.denominator)]

def sha(x):
    return type(x) is str and len(x) == 64 and all(c in "0123456789abcdef" for c in x)

def canonical(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")

def round32(x):
    y = x * (1 << 32)
    q = y.numerator // y.denominator
    r = y.numerator - q * y.denominator
    return F(q + int(2*r > y.denominator or (2*r == y.denominator and q % 2 == 1)), 1 << 32)

def joint(q):
    return sum(q, F(0)) / 8 + min(q) / 2

def inverse_upper(rhs):
    need(F(0) <= rhs <= F(9, 8) + F(1, 64), "original nonnegative NDU inverse domain")
    def h(x):
        return F(9, 8)*x + x*x*x/64
    grid, lo, hi = 1 << 80, 0, 1 << 80
    while hi-lo > 1:
        mid = (lo+hi)//2
        if h(F(mid, grid)) <= rhs:
            lo = mid
        else:
            hi = mid
    return F(lo if h(F(lo, grid)) == rhs else hi, grid)

def continuation_cap(fees):
    value = round32(1-fees[-1])
    journal = [{"depth": len(fees)-1, "terminal_upper": pair(value)}]
    for depth in range(len(fees)-2, 0, -1):
        stop = round32(1-fees[depth])
        candidates = []
        for p in (F(1, 16), F(3, 4)):
            mu = p*stop+(1-p)*value
            rhs = mu-p*(1-p)*(stop-value)**2/4
            candidates.append(rhs)
        value = inverse_upper(max(candidates))
        journal.append({"depth": depth, "stop_upper": pair(stop), "continue_CE_upper": pair(value)})
    return value, journal

def no_update_mass(horizon, update_sets):
    result = []
    for mode in range(4):
        count = sum(mode in x for x in update_sets[:4])
        u, s = min(F(15, 16), F(5*count, 16)), F(1, 16)
        r = F(1)
        for _ in range(horizon):
            r = s+(1-u-s)*r
        result.append(r)
    return result

def root_floor_envelope(floors, mass, initial_fee):
    lower = [max(F(0), 1-(1-f)/r) for f, r in zip(floors, mass)]
    return lower, round32(joint(lower)-initial_fee)


def preflight(request, check=lambda: None):
    need(type(request) is dict and set(request) == {"spec", "observations", "admission"}, "whole request fields")
    spec, observations, admission = request["spec"], request["observations"], request["admission"]
    need(type(spec) is dict and spec.get("schema") == "hepta.raw-preregistration.v1", "spec schema")
    phase = spec.get("phase")
    need(phase in ("structural", "calibration"), "phase")
    need(spec.get("old_results_unchanged") is True, "separate study preserves old results")
    need(type(spec.get("study_id")) is str and 1 <= len(spec["study_id"]) <= 128, "study identity")
    model, control, pricing, quality = (spec[k] for k in ("model", "control", "pricing", "quality"))
    need(model["origin_sha256"] == ORIGIN and frac(model["radius_squared"]) == F(1, 64), "declared original ball")
    need(model["common_checkpoint_sha256"] == COMMON, "same preregistered common initializer")
    need(model["real_geometry_certificate_sha256"] == DOMAIN_CERTIFICATE, "exact-real geometry source")
    horizon = control["horizon"]
    need(type(horizon) is int and 2 <= horizon <= 16, "explicit bounded horizon")
    kind, sets = control["kind"], control["update_sets"]
    need(kind in ("legacy_two_single", "longer_single", "joint_forward", "shared_latent"), "control semantics")
    need(type(sets) is list and len(sets) == 5 and sets[4] == [], "four forward choices and STOP")
    for update in sets[:4]:
        need(type(update) is list and len(update) > 0 and update == sorted(set(update)) and all(type(m) is int and 0 <= m < 4 for m in update), "declared updated modalities")
    if kind in ("legacy_two_single", "longer_single"):
        need(sets == [[0], [1], [2], [3], []], "single-modality update protocol")
    if kind == "legacy_two_single":
        need(horizon == 2 and control["time_feature"] == "remaining/2", "unchanged two-event time feature")
        need(model["source_sha256"] == ORIGINAL_MODEL_SOURCE, "literal original model source in legacy protocol")
    else:
        need(control["time_feature"] == "remaining/horizon", "new normalized time feature requires new source review")
    need(control["ndu_evaluation_epochs"] == horizon, "physical evaluation epochs explicit")
    internal = control["internal_forward_steps"]
    need(type(internal) is list and len(internal) == 4 and all(type(x) is int and 1 <= x <= 100000 for x in internal), "four declared bounded internal forward counts")
    if kind == "legacy_two_single":
        need(internal == [1,1,1,1], "literal original internal forward counts")
    need(pricing["kind"] == "deterministic_depth_fees", "minimal interface requires action-independent cumulative fees")
    fees = [frac(x) for x in pricing["depth_fees"]]
    need(len(fees) == horizon+1 and all(F(0) <= x < 1 for x in fees) and all(a <= b for a, b in zip(fees, fees[1:])), "monotone original-unit depth fees")
    if kind == "legacy_two_single":
        need(fees == [F(5, 32), F(15, 64), F(19, 64)], "literal old fees retained")
    need(quality["joint_definition"] == "sum4_over8_plus_half_min4", "original joint quality")
    need(quality["modal_scoring_sha256"] == ORIGINAL_MODAL_SCORING, "literal original modality quality definition")
    need(quality["q32_rounding"] == "nearest_ties_even" and spec["ndu"] == {"linear":["9","8"],"cubic":["1","64"],"variance_penalty":["1","4"]}, "unchanged NDU and Q32 definitions")
    floor_kind = quality["floor_kind"]
    need(floor_kind in ("literal_original32", "new_task_physical_standard"), "floor version explicit")
    floors = [[frac(x) for x in row] for row in (FLOORS if floor_kind == "literal_original32" else quality["floors"])]
    need(len(floors) == 8 and all(len(row) == 4 and all(F(0) <= x <= 1 for x in row) for row in floors), "eight explicitly mapped quality slots")
    cap, cap_journal = continuation_cap(fees)
    mass = no_update_mass(horizon, sets)
    envelope = []
    for slot, ff in enumerate(floors):
        qlo, phi_lo = root_floor_envelope(ff, mass, fees[0])
        envelope.append({"slot":slot,"root_quality_lower":list(map(pair,qlo)),"root_phi_lower":pair(phi_lo),"root_continue_band_excluded":phi_lo >= cap})
    check()


    pending = []
    def required_pin(obj, key, path):
        if not sha(obj.get(key)):
            pending.append(path)
    for key in ("source_sha256","parameter_mask_sha256","source_review_sha256"):
        required_pin(model,key,"model."+key)
    required_pin(quality,"modal_scoring_sha256","quality.modal_scoring_sha256")
    if floor_kind != "literal_original32":
        required_pin(quality,"floor_standard_sha256","quality.floor_standard_sha256")
        if not quality.get("physical_standard_description"):
            pending.append("quality.physical_standard_description")
    if kind != "legacy_two_single":
        required_pin(pricing,"actual_resource_profile_sha256","pricing.actual_resource_profile_sha256")
    raw = spec.get("raw", {})
    for key in ("source_sha256","ground_truth_source_sha256","encoder_source_sha256","frozen_transform_and_seed_manifest_sha256"):
        required_pin(raw,key,"raw."+key)
    if not raw.get("license_name"):
        pending.append("raw.license_name")
    need(spec.get("inference_information") == ["raw_inputs","encoder_state","remaining_budget","public_decoded_feedback"], "no target or quality oracle in declared inference API")
    arms = spec.get("arms")
    need(type(arms) is list and len(arms) == 2 and [x.get("objective") for x in arms] == ["recursive_NDU","physical_mean"], "two explicit objective arms")
    for i, arm in enumerate(arms):
        need(set(arm) == {"name","objective","trainer_source_sha256"} and type(arm["name"]) is str, "shared protocol arms")
        required_pin(arm,"trainer_source_sha256","arms."+str(i)+".trainer_source_sha256")
    budget = spec.get("shared_search_budget", {})
    for key in ("cpu_seconds","model_calls","codec_calls","candidate_cap"):
        if type(budget.get(key)) is not int or budget[key] <= 0:
            pending.append("shared_search_budget."+key)
    if type(budget.get("gpu_seconds")) is not int or budget["gpu_seconds"] < 0:
        pending.append("shared_search_budget.gpu_seconds")
    required_pin(spec,"optimizer_search_space_sha256","optimizer_search_space_sha256")
    required_pin(spec,"checkpoint_selection_rule_sha256","checkpoint_selection_rule_sha256")
    delta = frac(spec["root_band_margin"])
    need(delta >= F(1,1 << 32), "precommitted positive root band resolution")
    cases = spec.get("case_manifest", [])
    grid = spec.get("calibration_grid", [])
    if not cases or not grid:
        pending.append("frozen_case_manifest_and_calibration_grid")
    result = {"schema":SCHEMA,"study_id":spec["study_id"],"phase":phase,
              "preflight_completed":True,"model_success_claimed":False,"new_model_calls":0,"new_raw_encoder_calls":0,"new_optimizer_calls":0,
              "original_domain_certificate_sha256":DOMAIN_CERTIFICATE,"scope":"exact-real structural envelope and externally produced common-initialization metadata",
              "native_F32_uniform_bridge_proved":False,"source_semantics_verified_by_this_program":False,
              "conditional_geometry_transfer_established_here":False,
              "geometry_transfer_scope":"New control kinds require external source proof of original five-action115metric/extended-state bounds and exact declared update semantics.",
              "raw_or_payload_bytes_decoded_by_this_program":False,"provider_execution_authenticated_by_this_program":False,
              "unmodified_modality_mass_lower":list(map(pair,mass)),"continue_NDU_upper":pair(cap),
              "cap_journal":cap_journal,"quality_floor_envelopes":envelope,"pending_bindings":pending}
    if phase == "structural":
        need(observations == [] and admission == {}, "structural stage has no fabricated observations or admission")
        result["status"] = "EXACT_REAL_ROOT_BAND_EXCLUDED" if all(x["root_continue_band_excluded"] for x in envelope) else "NECESSARY_STRUCTURAL_BAND_NOT_EXCLUDED"
        if kind != "legacy_two_single":
            result["status"] = "CONDITIONAL_" + result["status"]
        result["calibration_or_training_authorized_by_this_result"] = False
        return result
    need(not pending, "calibration requires all previously pending source/data/budget bindings")
    need(type(cases) is list and 0 < len(cases) <= 4096 and type(grid) is list and 0 < len(grid) <= 64, "bounded whole case manifest")
    by_id = {}
    raw_ids = set()
    for case in cases:
        need(type(case) is dict and type(case["case_id"]) is str and case["case_id"] not in by_id, "unique case id")
        need(case["split"] in ("calibration","train","validation","heldout") and type(case["slot"]) is int and 0 <= case["slot"] < 8, "fixed split and floor slot")
        ids = case["raw_input_sha256"]
        need(type(ids) is list and len(ids) == 4 and all(sha(x) for x in ids), "whole four raw identities")
        key = tuple(ids)
        need(key not in raw_ids, "no duplicate raw tuple across registered cases")
        raw_ids.add(key)
        by_id[case["case_id"]] = case
    need(all(any(c["split"] == s for c in cases) for s in ("calibration","train","validation","heldout")), "distinct four dataset splits")


    group_splits = {}
    for case in cases:
        group = case.get("source_group_id")
        need(type(group) is str and group, "source group identity")
        need(group not in group_splits or group_splits[group] == case["split"], "no shared source group across splits")
        group_splits[group] = case["split"]
    expected_admission = {"spec_sha256","observations_sha256","registration_receipt_sha256","actual_early_run_receipt_sha256","external_root_admission_sha256"}
    need(type(admission) is dict and set(admission) == expected_admission and all(sha(x) for x in admission.values()), "whole explicit external admission bindings")
    need(admission["spec_sha256"] == hashlib.sha256(canonical(spec)).hexdigest(), "whole canonical spec identity")
    need(admission["observations_sha256"] == hashlib.sha256(canonical(observations)).hexdigest(), "whole canonical observation identity")
    need(type(observations) is list and len(observations) <= 512, "bounded actual early records")
    seen, evaluated = set(), {}
    for record in observations:
        check()
        case_id = record["case_id"]
        need(case_id in by_id and case_id not in seen, "unique registered observation")
        case = by_id[case_id]
        need(case["split"] == "calibration" and record["purpose"] == "common_initialization", "calibration never reads an arm or heldout outcome")
        need(record["raw_input_sha256"] == case["raw_input_sha256"], "registered raw input identities")
        need(record["model_checkpoint_sha256"] == COMMON and record["encoder_source_sha256"] == raw["encoder_source_sha256"], "fixed actual initializer and encoder")
        need(record["modal_scoring_sha256"] == quality["modal_scoring_sha256"], "fixed score implementation")
        need(sha(record["encoder_output_sha256"]) and sha(record["actual_execution_receipt_sha256"]), "bound actual external early execution")
        need(type(record["root_output_sha256"]) is list and len(record["root_output_sha256"]) == 4 and all(sha(x) for x in record["root_output_sha256"]), "all four complete root output identities")
        need(record["all_four_outputs_complete"] is True, "actual complete outputs required")
        q = [frac(x) for x in record["root_modal_quality"]]
        need(len(q) == 4 and all(F(0) <= x <= 1 for x in q), "received exact four quality values")
        phi = round32(joint(q)-fees[0])
        optimistic = [1-r*(1-v) for r,v in zip(mass,q)]
        floor = floors[case["slot"]]
        possible = all(x >= f for x,f in zip(optimistic,floor))
        domain = F(0) <= phi <= 1
        band = phi+delta < cap
        status = "ROOT_NDU_DOMAIN_FAIL" if not domain else ("NECESSARY_BAND_OPEN_ONLY" if possible and band else ("QUALITY_UPPER_ENVELOPE_FAIL" if not possible else "NO_STRICT_ROOT_CONTINUE_BAND"))
        evaluated[case_id] = {"case_id":case_id,"slot":case["slot"],"root_phi":pair(phi),"optimistic_expected_modal_quality":list(map(pair,optimistic)),
                              "quality_not_excluded":possible,"root_NDU_domain_valid":domain,"root_band_not_excluded":band,"status":status}
        seen.add(case_id)
    calibration_ids = {x["case_id"] for x in cases if x["split"] == "calibration"}
    need(seen == calibration_ids, "all predeclared calibration cases retained")
    grid_ids, covered, levels, selected = set(), set(), [], None
    for level in grid:
        need(type(level["difficulty_id"]) is str and level["difficulty_id"] not in grid_ids, "unique ordered difficulty")
        ids = level["case_ids"]
        need(type(ids) is list and len(ids) == 8 and len(set(ids)) == 8 and all(x in calibration_ids and x not in covered for x in ids), "complete disjoint eight-slot calibration level")
        need(sorted(by_id[x]["slot"] for x in ids) == list(range(8)), "all eight fixed floor slots")
        passed = all(evaluated[x]["status"] == "NECESSARY_BAND_OPEN_ONLY" for x in ids)
        if selected is None and passed:
            selected = level["difficulty_id"]
        levels.append({"difficulty_id":level["difficulty_id"],"case_ids":ids,"all_necessary_gates_pass":passed})
        grid_ids.add(level["difficulty_id"])
        covered.update(ids)
    need(covered == calibration_ids, "no unreported calibration exclusion")
    result.update({"status":"CALIBRATION_NECESSARY_GATES_ONLY" if selected is not None else "NO_CALIBRATION_LEVEL_PASSES_NECESSARY_GATES",
                   "canonical_spec_sha256":admission["spec_sha256"],"canonical_observations_sha256":admission["observations_sha256"],
                   "external_admission_bindings":admission,"calibration_rows":[evaluated[x["case_id"]] for x in observations],
                   "difficulty_levels":levels,"selected_difficulty_id":selected,
                   "selection_rule":"first preregistered level with all eight necessary checks; no objective-arm outputs",
                   "shared_parameter_reachability_established":False,"actual_full96_media_fee_or_cold_gates_claimed":False,
                   "NDU_advantage_claimed":False,"heldout_observations_read":0})
    return result


def unique_object(items):
    d = {}
    for k,v in items:
        need(k not in d, "duplicate JSON key")
        d[k] = v
    return d

def main():
    import sys
    wall0 = time.monotonic()
    def check():
        need(time.process_time() <= 38 and time.monotonic()-wall0 <= 48, "bounded private preflight resources")
    need(len(sys.argv) == 1, "zero-argument private entry")
    root = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT", "")
    att = os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION", "")
    need(os.path.isabs(root) and os.path.realpath(root) == root and os.path.isdir(root), "existing private input root")
    need(os.path.isabs(att) and os.path.basename(att) == "hepta-input-attestation.json" and os.path.realpath(att) == att, "existing private protocol attestation path")
    work = os.path.dirname(att)
    ast = os.stat(att, follow_symlinks=False)
    need(stat.S_ISREG(ast.st_mode) and ast.st_uid == os.getuid(), "existing owner attestation untouched")
    path = os.path.join(root, "RAW_PREFLIGHT_REQUEST.json")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o600 and st.st_nlink == 1, "private regular owner0600 input")
        need(0 < st.st_size <= 2*1024*1024, "whole input byte cap")
        chunks, size = [], 0
        while True:
            check()
            b = os.read(fd, min(65536, st.st_size-size+1))
            if not b:
                break
            chunks.append(b)
            size += len(b)
            need(size <= st.st_size, "stable whole input length")
        raw = b"".join(chunks)
        st2 = os.fstat(fd)
        need(len(raw) == st.st_size and (st.st_ino,st.st_size,st.st_mtime_ns) == (st2.st_ino,st2.st_size,st2.st_mtime_ns), "stable whole input")
    finally:
        os.close(fd)
    result = None
    try:
        def nonfinite(_):
            raise ValueError("nonfinite JSON constant")
        request = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=nonfinite)
        check()
        result = preflight(request, check)
        check()
    except Exception as error:
        result = {"schema":SCHEMA,"status":"PREFLIGHT_REJECTED","preflight_completed":False,
                  "error_type":type(error).__name__,"error":str(error),"model_success_claimed":False,
                  "new_model_calls":0,"new_raw_encoder_calls":0,"new_optimizer_calls":0}
    result["input_bytes"] = len(raw)
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    result["private_data"] = True
    result["existing_attestation_and_resource_receipts_untouched"] = True
    output = canonical(result)
    check()
    need(len(output) <= 3*1024*1024, "bounded whole output")
    dest = os.path.join(work, "RAW_PREFLIGHT_RESULT.json")
    fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(output)
        while view:
            check()
            n = os.write(fd, view)
            need(n > 0, "complete output write")
            view = view[n:]
        os.fsync(fd)
        check()
    finally:
        os.close(fd)
    fd = os.open(dest, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        outst = os.fstat(fd)
        need(stat.S_ISREG(outst.st_mode) and outst.st_uid == os.getuid() and stat.S_IMODE(outst.st_mode) == 0o600 and outst.st_size == len(output), "published owner0600 output")
        parts, read_size = [], 0
        while True:
            check()
            part = os.read(fd, 65536)
            if not part:
                break
            read_size += len(part)
            need(read_size <= len(output), "bounded output readback")
            parts.append(part)
        check()
        outst2 = os.fstat(fd)
        need((outst.st_ino,outst.st_size,outst.st_mtime_ns,outst.st_ctime_ns) == (outst2.st_ino,outst2.st_size,outst2.st_mtime_ns,outst2.st_ctime_ns), "stable published output")
        need(b"".join(parts) == output, "whole output readback equality")
    finally:
        os.close(fd)
    check()
    print(json.dumps({"artifact":"RAW_PREFLIGHT_RESULT.json","bytes":len(output),"sha256":hashlib.sha256(output).hexdigest(),"whole_readback":True,"status":result["status"]},sort_keys=True),flush=True)
    check()

if __name__ == "__main__":
    main()
