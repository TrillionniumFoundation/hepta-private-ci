"""Independent retained model, real solver and Stem-return reconciliation."""
import json
import math
import struct
from fractions import Fraction as F
from verification_codec_v1 import (
    TINY, array_digest, array_record, arrays, canon, finite_dot, need,
    numbers, pin, read, sha, state_record,
)

UPSTREAM = "b4f42878a20de6822085c27014262e7e42d4ca0b"
SOURCE = "tools/hcsn/chain_history_budget_20261229_a053/"
PHASE1 = "edit_adopt_lease"
PHASE2 = "consume_after_reopen"


def models(root, plan):
    retained = root / "retained-inputs/native-event-v1"
    raw0 = (retained / "actual/fixture/CURRENT_NUMPY_FIXTURE.npz").read_bytes()
    old = (retained / "preparation/source-baseline/hepta_hcsn_leased_stem_v1.npz").read_bytes()
    raw1 = (root / "actual-v1" / PHASE1 / "MODEL1.npz").read_bytes()
    need(pin(raw0) == dict(bytes=156744, sha256="04574b932add5c475461c54cb873df410a9cf73c3c6962adcb1e61ad13601d05"), "fixed retained NumPy model")
    need(pin(old) == dict(bytes=156746, sha256="a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e"), "unmodified HIA checkpoint")
    om, oa = arrays(old, 22)
    m0, a0 = arrays(raw0, 22)
    m1, a1 = arrays(raw1, 22)
    need(oa == a0 and len(a0) == 21, "original fixture keeps all 21 arrays")
    need(set(om) == set(m0) and [k for k in sorted(om) if om[k] != m0[k]]
         == ["backend", "core_id", "identity", "runtime"], "prior explicit fixture metadata only")
    need(om["backend"] == "hia-f64" and m0["backend"] == m1["backend"] == "numpy",
         "software backend scope")
    need(set(m0) == set(m1) and [k for k in sorted(m0) if m0[k] != m1[k]]
         == ["identity", "parent"], "nonempty readout changes only model lineage metadata")
    need(a0.keys() == a1.keys() and all(a0[k] == a1[k] for k in a0 if k != "readout"),
         "all 20 core/rates/memory arrays identical")
    need(a0["readout"][:2] == a1["readout"][:2] == ("<f4", (28, 71)),
         "fixed F32 28 by 71 readout")
    b0, b1 = a0["readout"][2], a1["readout"][2]
    changed = [i for i in range(28*71) if b0[4*i:4*i+4] != b1[4*i:4*i+4]]
    need(changed == [8*71+70] and b0[4*changed[0]:4*changed[0]+4] == b"\0"*4
         and b1[4*changed[0]:4*changed[0]+4] == struct.pack("<f", 1/16),
         "one exact positive F32 update")
    paths = ["tools/hcsn/leased_stem_20261230/model.py",
             "tools/hcsn/theta_memory_20261229/memory.py",
             "tools/hcsn/direct_stem_20261227/upstream/config.py",
             "tools/hcsn/leased_stem_20261230/hia_kernel.py",
             "tools/hcsn/leased_stem_20261230/affine_step.hepta"]
    buffers = [(root/"runtime-source"/p).read_bytes() for p in paths]
    runtime = array_digest(dict(numpy=plan["runtime"]["numpy"], arithmetic="float64",
                                machine=plan["runtime"]["machine"], byteorder=plan["runtime"]["byteorder"]),
                           {str(i): ("|u1", (len(b),), b) for i, b in enumerate(buffers)})
    core = array_digest(dict(schema=m0["schema"], config=m0["config"], runtime=runtime,
                             encoder=m0["encoder"], backend=m0["backend"], exact_receipt=m0["exact_receipt"]),
                        {k: v for k, v in a0.items() if k != "readout"})
    ids = [array_digest(dict(core=core, contract=m["contract"]), {"readout": a["readout"]})
           for m, a in ((m0, a0), (m1, a1))]
    need(runtime == m0["runtime"] == m1["runtime"] != om["runtime"]
         and core == m0["core_id"] == m1["core_id"], "independent common runtime/core")
    need(ids == [m0["identity"], m1["identity"]] and ids[0] != ids[1]
         and m1["parent"] == ids[0], "independent parent and candidate identities")
    need(runtime == "a807389eda3ff4dbb142556dc4803024affc466e92242596dac998093e3e76fb"
         and core == "9e0e1d2e5b81959dc8004e51d3a07809200048858199fbdfdb9f45d23e756965"
         and ids[0] == "18c8b3ddd023388f02e6f7ab41d611070a6fa5a3d450d5a5fe68c2b972abc3bf",
         "fixed original profile identities")
    native_raw = (root/"runtime-source"/SOURCE/"native_owner_event_v1/native_event.py").read_bytes()
    active_raw = (root/"runtime-source"/SOURCE/"active_cell_consumer_v1/active_cell.py").read_bytes()
    binding = dict(schema="hepta.owner.native-event-receipt.v1",
                   feature_schema="hepta.stem.hidden-theta-receipt-bias.v1",
                   source_ref="ce74c9f0c8a7d09748f91271f39b8fe4f5457853",
                   owner_sha256=sha((root/"runtime-source/tools/hcsn/leased_stem_20261230/owner.py").read_bytes()),
                   stem_sha256=sha(buffers[0]), producer_sha256=sha(native_raw), stem_runtime=runtime,
                   source_binding_kind="trusted-process-file-binding",
                   execution_attestation=False, historical_field_adoption=False)
    need(sha(native_raw) == "34021482f22fd303a009388f8487ec1c13a30ae4a3b8c83549fd847721d6f952"
         and active_raw == (root/"active_cell.py").read_bytes(), "original producer and consumer source pins")
    consumer = dict(schema="hepta.owner.explicit-active-cell-consumer.v1", upstream_profile_ref=UPSTREAM,
                    source_sha256=sha(active_raw), native_source_sha256=sha(native_raw),
                    source_binding_kind="trusted-process-file-binding", execution_attestation=False,
                    model_adoption_authority=False, implicit_model_or_state_fallback=False)
    fixture = read(retained/"actual/fixture/RESULTS.json")
    need(fixture["success"] and fixture["derived_metadata"] == m0 and fixture["original_metadata"] == om
         and fixture["fixture_payload"] == pin(raw0)
         and fixture["original_load_refusal"] == "model schema/runtime changed"
         and fixture["original_HIA_execution_qualified"] is False, "retained fixture provenance")
    return dict(metadata=[m0, m1], arrays=[a0, a1], raw=[raw0, raw1], ids=ids,
                runtime=runtime, core=core, binding=binding, producer=sha(canon(binding)),
                consumer=consumer, original_raw=old)


def traces(directory, kind, count):
    records = read(directory/(kind+"_TRACE.json"))
    need(len(records) == 2*count and (directory/(kind+"_TRACE.jsonl")).read_bytes()
         == b"".join(canon(x)+b"\n" for x in records), "complete immediate "+kind+" stream")
    pairs = []
    for i in range(count):
        call, returned = records[2*i:2*i+2]
        need(call["event"] == "call" and returned["event"] == "return"
             and call["index"] == returned["index"] == i and returned["normal"] is True,
             "actual paired normal return: "+kind)
        pairs.append((call, returned))
    return pairs


def real_solvers(root, m):
    directory = root/"actual-v1"/PHASE1
    pairs = traces(directory, "SOLVER", 3)
    need(traces(root/"actual-v1"/PHASE2, "SOLVER", 0) == [], "no solver on cold consumption")
    old = numbers(m["arrays"][0]["readout"][2], 28*71, "f")
    new = numbers(m["arrays"][1]["readout"][2], 28*71, "f")
    theta = tuple(old[row*71+j] for j in range(71) for row in range(8, 12))
    target_values = [1/16, 2.**129, 1+3*2.**-25]
    budgets = [1/8, 2.**130, 1+7*2.**-26]
    result = []
    for i, (call, returned) in enumerate(pairs):
        need(set(call) == {"event", "index", "theta", "design", "targets", "retained", "options"}
             and set(returned) == {"event", "index", "normal", "candidate", "metrics"}, "closed solver records")
        need(array_record(call["theta"], (71, 4)) == theta, "actual solver original theta")
        need(array_record(call["design"], (1, 71)) == (0.,)*70+(1.,)
             and array_record(call["targets"], (1, 4)) == (target_values[i], 0., 0., 0.),
             "fixed actual solver design/target")
        protected = array_record(call["retained"], (70 if i == 0 else 0, 71))
        need(protected == tuple(float(row == col) for row in range(70) for col in range(71))
             if i == 0 else protected == (), "fixed retained constraints")
        need(call["options"] == dict(ridge=0., rank_rtol=1e-11, feasibility_tolerance=1e-8,
                                    retention_tolerance=1e-10, max_update_norm=budgets[i]),
             "original solver numerical limits")
        proposal = array_record(returned["candidate"], (71, 4))
        delta = [F.from_float(a)-F.from_float(b) for a, b in zip(proposal, theta)]
        norm2 = sum((v*v for v in delta), F())
        need(norm2 <= F.from_float(budgets[i])**2, "actual finite F64 proposal inside norm budget")
        metrics = returned["metrics"]
        need(metrics["constraints_evaluated_on"] == "materialized F64 candidate"
             and math.isfinite(metrics["update_norm"]) and metrics["update_norm"] <= budgets[i]
             and metrics["max_update_norm"] == budgets[i], "actual solver normal return with passed F64 gate")
        if i == 0:
            stored = tuple(struct.unpack("<f", struct.pack("<f", v))[0] for v in proposal)
            need(stored == tuple(new[row*71+j] for j in range(71) for row in range(8, 12)),
                 "positive solver F64 return materializes the published F32 rows")
            stored_norm2 = sum((F.from_float(a)-F.from_float(b))**2 for a, b in zip(stored, theta))
            need(stored_norm2 == F(1, 256), "actual positive stored norm squared")
            result.append(dict(case="positive", normal_F64_return=True, F64_norm_squared=str(norm2)))
        elif i == 1:
            need(proposal[70*4] > 2.**128 and all(math.isfinite(v) for v in proposal),
                 "actual huge F64 proposal exceeds the F32 overflow threshold")
            result.append(dict(case="F32_nonfinite", normal_F64_return=True,
                               F64_norm_squared=str(norm2), actual_F64_bias=proposal[70*4]))
        else:
            stored = tuple(struct.unpack("<f", struct.pack("<f", v))[0] for v in proposal)
            stored_norm2 = sum((F.from_float(a)-F.from_float(b))**2 for a, b in zip(stored, theta))
            need(stored[70*4] == 1+2**-23 and stored_norm2 > F.from_float(budgets[i])**2,
                 "actual rounded finite F32 proposal violates the unchanged stored norm budget")
            result.append(dict(case="F32_actual_norm", normal_F64_return=True,
                               F64_norm_squared=str(norm2), F32_norm_squared=str(stored_norm2)))
    return pairs, result


def real_steps(root, m, initial_state):
    phase1 = traces(root/"actual-v1"/PHASE1, "STEM", 5)
    phase2 = traces(root/"actual-v1"/PHASE2, "STEM", 2)
    weights = [numbers(a["readout"][2], 28*71, "f") for a in m["arrays"]]
    memory_weights = numbers(m["arrays"][0]["memory_weights"][2], 15)
    prefix_state = bytes.fromhex(phase1[0][1]["after"]["state_npz_hex"])
    inputs = []
    for index in range(7):
        x = [0.]*32
        if index == 0:
            x[:3] = [1., .25, -.5]
        elif index in (3, 4):
            x[0], x[5] = -1., .25
        elif index in (5, 6):
            x[3] = .125
        inputs.append(tuple(x))
    elapsed = [.5, 0., 0., .25, .25, 0., 0.]
    model_number = [0, 0, 1, 0, 1, 1, 0]
    decoded = []
    for i, (call, returned) in enumerate(phase1+phase2):
        need(set(call) == {"event", "index", "model", "core", "runtime", "input", "elapsed",
                          "before", "native_backend_supplied"}
             and set(returned) == {"event", "index", "normal", "output", "features", "after"},
             "closed original Stem trace record")
        mi = model_number[i]
        need((call["model"], call["core"], call["runtime"]) == (m["ids"][mi], m["core"], m["runtime"])
             and call["native_backend_supplied"] is False, "actual explicit software Stem identity")
        x = array_record(call["input"], (32,))
        need(x == inputs[i] and call["elapsed"] == elapsed[i], "seven predeclared actual call inputs")
        before, bm, _ = state_record(call["before"], m["core"])
        after, am, aa = state_record(returned["after"], m["core"])
        need(before == (initial_state if i < 5 else prefix_state), "exact carried or initial full State")
        seq = 0 if i < 5 else 1
        need(bm["cursor"] == seq and am["cursor"] == seq+1
             and am["physical_time"] == bm["physical_time"]+elapsed[i], "actual cursor/clock transition")
        need((am["receipt"], am["receipt_cursor"]) ==
             (int(x[0]) if x[0] else bm["receipt"], seq if x[0] else bm["receipt_cursor"]),
             "actual exact receipt transition")
        features = array_record(returned["features"], (71,))
        output = array_record(returned["output"], (28,))
        need(features[-3:] == (float(am["receipt"]), float(am["receipt"] == 0), 1.),
             "native receipt/unknown/bias coordinates")
        memory = numbers(aa["memory"][2], 60)
        for col in range(4):
            terms = [F.from_float(a)*F.from_float(b)
                     for a, b in zip(memory[col*15:(col+1)*15], memory_weights)]
            exact = 2*(sum(terms, F())-F(1, 2))
            bound = 2*F(33, 2**53-33)*(sum(map(abs, terms), F())+F(1, 2))+72*TINY
            need(abs(F.from_float(features[64+col])-exact) <= bound, "original theta finite envelope")
        dots = [finite_dot(weights[mi][j*71:(j+1)*71], features, output[j]) for j in range(28)]
        decoded.append(dict(call=call, returned=returned, before=before, after=after,
                            output=output, features=features, dots=dots, model=mi))
    shifts = []
    for a, b in ((1, 2), (3, 4), (6, 5)):
        old, new = decoded[a], decoded[b]
        need(old["before"] == new["before"] and old["after"] == new["after"]
             and old["returned"]["features"] == new["returned"]["features"],
             "paired full State/features unchanged by readout update")
        need(all(struct.pack("<d", old["output"][j]) == struct.pack("<d", new["output"][j])
                 for j in range(28) if j != 8), "all 27 retained outputs exact bits")
        exact0, bound0 = old["dots"][8]
        exact1, bound1 = new["dots"][8]
        observed = F.from_float(new["output"][8])-F.from_float(old["output"][8])
        need(exact1-exact0 == F(1, 16) and abs(observed-F(1, 16)) <= bound0+bound1
             and observed > 0, "actual new-model effect within independent finite envelope")
        shifts.append(dict(old_trace=a, new_trace=b, observed_difference=str(observed),
                           exact_difference="1/16", absolute_error_bound=str(bound0+bound1)))
    return phase1, phase2, decoded, shifts


def evaluator(root, m, phase1, decoded):
    directory = root/"actual-v1"/PHASE1
    raw = (directory/"EVALUATION_OBSERVATIONS.json").read_bytes()
    probes = json.loads(raw)
    need(len(probes) == 2, "two fixed software probes")
    retained = [j for j in range(28) if j != 8]
    for i, probe in enumerate(probes):
        a, b = 1+2*i, 2+2*i
        old, new = decoded[a], decoded[b]
        need(probe["index"] == i and probe["old_trace_index"] == a and probe["new_trace_index"] == b
             and probe["input"] == old["call"]["input"] == new["call"]["input"]
             and probe["elapsed"] == old["call"]["elapsed"] == new["call"]["elapsed"],
             "evaluator observations bind actual calls")
        for key, actual in (("old_output", old["returned"]["output"]), ("new_output", new["returned"]["output"]),
                            ("old_features", old["returned"]["features"]), ("new_features", new["returned"]["features"]),
                            ("old_after", old["returned"]["after"]), ("new_after", new["returned"]["after"])):
            need(probe[key] == actual, "complete original evaluator data")
        need(probe["old_first_PRED"] == old["output"][8] and probe["new_first_PRED"] == new["output"][8]
             and probe["retained_error"] == max(abs(old["output"][j]-new["output"][j]) for j in retained) == 0.,
             "actual probe losses and retention")
    callbacks = []
    for index, mode in enumerate(("no_improvement", "bias_shift")):
        saved = read(directory/("EVALUATOR_CALL_"+str(index)+".json"))
        delta = 0. if index == 0 else 1/16
        targets = [p["old_first_PRED"]+delta for p in probes]
        old_errors = [p["old_first_PRED"]-t for p, t in zip(probes, targets)]
        new_errors = [p["new_first_PRED"]-t for p, t in zip(probes, targets)]
        old_loss, new_loss = sum(e*e for e in old_errors)/2, sum(e*e for e in new_errors)/2
        expected = dict(mode=mode, parent=m["ids"][0], candidate=m["ids"][1], observations=pin(raw),
                        targets=targets, old_loss=old_loss, new_loss=new_loss, retained_error=0.,
                        independent_cases=2, protocol="authored-native-readout-"+mode+"-software-control-v1",
                        scope="two authored software probes, not natural-task or heldout quality")
        need(saved == expected and all(math.isfinite(v) for v in (old_loss, new_loss)),
             "exact actual evaluator callback from saved observations")
        need((old_loss-new_loss > 1e-12) == (index == 1), "actual original adoption loss gate")
        callbacks.append(saved)
    need({p.name for p in directory.glob("EVALUATOR_CALL_*.json")}
         == {"EVALUATOR_CALL_0.json", "EVALUATOR_CALL_1.json"}, "exactly two evaluator callbacks")
    return callbacks
