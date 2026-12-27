"""Read-only audit of already saved Fresh16 outputs. No model, RNG, solver or DP."""
from pathlib import Path
from fractions import Fraction as F
import ast
import gzip
import hashlib
import io
import json
import math
import resource
import signal
import struct
import time
import zipfile

BASE = Path(__file__).parent
ROOT = BASE / "extracted"
OUTPUT = BASE / "INDEPENDENT_SAVED_OUTPUT_AUDIT.json"
ARMS = ["parent", "reference", "r3", "accepted_lp"]
LAWS = ["learned", "independent"]
ARCHIVE_SHA = "532445ac35cde2e181a072a9b8962a7b5758b56ae1c2f0bdf1bd15548e47c089"
PROTOCOL_SHA = "27cfaafa504e1f8b2f084b954a037145c159ad27cabe69394bc63afa0f1e0084"
EXPECTED_CANDIDATE_SHA = "326b49f09f9703e3d15744550abaa09258159da21b1cbb47934777b201d49588"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def parsed(b):
    def pairs(items):
        result = {}
        for k, v in items:
            assert k not in result, ("duplicate key", k)
            result[k] = v
        return result
    return json.loads(b, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def read(name):
    return (ROOT / name).read_bytes()

def obj(name):
    return parsed(read(name))

def gunzip(b, limit=64*1024*1024):
    with gzip.GzipFile(fileobj=io.BytesIO(b)) as f:
        data = f.read(limit+1)
    assert len(data) <= limit
    return data

def exact_dict(d):
    n, den = int(d["numerator_hex"], 16), int(d["denominator_hex"], 16)
    assert den > 0
    value = F(n, den)
    assert struct.pack(">d", float(value)) == struct.pack(">d", d["display_float"])
    return value

def pair(p):
    assert isinstance(p, list) and len(p) == 2
    n, d = (int(x, 16) for x in p)
    assert d > 0
    return F(n, d)

def packed(v):
    return {"numerator": str(v.numerator), "denominator": str(v.denominator),
            "display": float(v)}

def words(values):
    return b"".join(struct.pack("<d", float(x)) for x in values)

def flatten(value):
    if isinstance(value, list):
        return [y for x in value for y in flatten(x)]
    assert type(value) in (int, float) and math.isfinite(value)
    return [value]

def npy(data):
    assert data[:6] == b"\x93NUMPY"
    version = tuple(data[6:8])
    assert version in ((1, 0), (2, 0), (3, 0))
    nbytes = 2 if version == (1, 0) else 4
    header_size = int.from_bytes(data[8:8+nbytes], "little")
    assert header_size <= 4096
    start = 8+nbytes+header_size
    header = ast.literal_eval(data[8+nbytes:start].decode("utf-8" if version==(3,0) else "latin1"))
    assert set(header) == {"descr", "fortran_order", "shape"}
    assert header["fortran_order"] is False
    shape = header["shape"]
    assert isinstance(shape, tuple) and all(type(x) is int and 0 < x <= 5461 for x in shape)
    dtype = header["descr"]
    assert dtype in ("<f8", "<i8", "|b1")
    payload = data[start:]
    count = math.prod(shape)
    assert len(payload) == count * (1 if dtype == "|b1" else 8)
    if dtype == "|b1":
        assert all(x in (0, 1) for x in payload)
        values = list(payload)
    elif dtype == "<i8":
        values = [x[0] for x in struct.iter_unpack("<q", payload)]
    else:
        values = [x[0] for x in struct.iter_unpack("<d", payload)]
        assert all(math.isfinite(x) for x in values)
    return {"shape": shape, "dtype": dtype, "payload": payload, "values": values}

def saved_forward(name, n, masks):
    with zipfile.ZipFile(io.BytesIO(read(name))) as z:
        expected = {x+".npy" for x in ("q", "belief", "logit", "mass", "bank", "actions", "legal_masks")}
        assert set(z.namelist()) == expected and len(z.infolist()) == 7
        result = {x[:-4]: npy(z.read(x)) for x in z.namelist()}
    expected_shapes = {"q": (n,6), "belief": (n,), "logit": (n,),
                       "mass": (n,33), "bank": (n,9), "actions": (n,), "legal_masks": (n,6)}
    for key, shape in expected_shapes.items():
        assert result[key]["shape"] == shape, (name, key, result[key]["shape"])
        assert result[key]["dtype"] == ("<i8" if key=="actions" else "|b1" if key=="legal_masks" else "<f8")
    assert result["legal_masks"]["values"] == [int(x) for row in masks for x in row]
    actions = result["actions"]["values"]
    q = result["q"]["values"]
    # This compares saved words and choices only. It performs no Actor forward.
    for i, action in enumerate(actions):
        legal = [j for j, yes in enumerate(masks[i]) if yes]
        assert legal and action in legal
        expected_action = max(legal, key=lambda a:q[6*i+a])
        assert action == expected_action
    return result

def run():
    start_wall = time.monotonic()
    start_cpu = time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (12,15))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (8*1024*1024,)*2)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("readonly audit wall")))
    signal.alarm(45)
    archive = BASE / "materialized/Hepta_WSP_Joint196_Fresh16_Completed_R4_20261220.private.zip"
    raw = archive.read_bytes()
    assert len(raw) == 5320126 and sha(raw) == ARCHIVE_SHA
    packet = obj("COMPLETED_PACKET_MANIFEST.private.json")
    assert packet["schema"] == "hepta-fresh16-completed-packet-r4"
    assert packet["state"] == "MAIN_AND_PREDECLARED_ANALYSIS_COMPLETE"
    assert packet["one_scientific_tape_no_retry"] is True
    actual_names = {str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file()}
    assert actual_names == set(packet["files"]) | {"COMPLETED_PACKET_MANIFEST.private.json"}
    assert len(actual_names) == 315 and len(packet["files"]) == 314
    paths = {}
    for name, pin in packet["files"].items():
        data = read(name)
        assert len(data) == pin["bytes"] and sha(data) == pin["sha256"], name
        assert pin["original_path"] not in paths
        paths[pin["original_path"]] = name
    def pinned(pin):
        name = paths[pin["path"]]
        data = read(name)
        assert len(data) == pin["bytes"] and sha(data) == pin["sha256"], name
        return data
    protocol = obj("event/preparation/PROTOCOL_FROZEN_R4.json")
    assert sha(read("event/preparation/PROTOCOL_FROZEN_R4.json")) == PROTOCOL_SHA
    assert packet["frozen_protocol_sha256"] == PROTOCOL_SHA
    assert protocol["status"] == "FROZEN_APPROVED" and protocol["arms"] == ARMS
    assert protocol["candidate_set_finalized"] is True
    for key, value in protocol.items():
        if key.endswith("_pin") and isinstance(value, dict):
            pinned(value)
    manifest_counts = {}
    for role, expected in (("source_manifest_pin",11),("input_manifest_pin",47)):
        manifest = parsed(pinned(protocol[role]))
        assert len(manifest["files"]) == expected
        for p in manifest["files"]:
            pinned(p)
        manifest_counts[role] = expected
    for prefix, expected in (("event/run",199),("event/analysis_lp_minus_r3",34)):
        manifest = obj(prefix+"/MANIFEST.json")
        assert manifest["self_excluded"] is True and len(manifest["files"]) == expected
        names = {str(p.relative_to(ROOT/prefix)) for p in (ROOT/prefix).rglob("*") if p.is_file()}
        assert names == set(manifest["files"]) | {"MANIFEST.json"}
        for name, pin in manifest["files"].items():
            data = read(prefix+"/"+name)
            assert len(data) == pin["bytes"] and sha(data) == pin["sha256"]
    models = {a:parsed(gunzip(pinned(protocol["models"][a]),2097152)) for a in ARMS}
    assert protocol["models"]["accepted_lp"]["sha256"] == EXPECTED_CANDIDATE_SHA
    dec = parsed(pinned(protocol["candidate_decision_pin"]))
    verified = parsed(pinned(dec["verification_terminal_result_pin"]))
    assert dec["arms"] == ARMS and dec["candidate_bytes_unchanged"] is True
    assert dec["accepted_candidate_sha256"] == dec["verification_candidate_sha256"] == EXPECTED_CANDIDATE_SHA
    assert dec["lp_strict_candidate_accepted"] is True
    assert dec["lp_original_event_accepted"] is False
    assert verified["accepted"] is True and verified["candidate_input_identity"]["sha256"] == EXPECTED_CANDIDATE_SHA
    body = lambda m: canonical({k:v for k,v in m.items() if k!="network"})
    assert all(body(m)==body(models["parent"]) for m in models.values())
    for m in models.values():
        assert m["head_dimensions"] == [85,48,4] and m["n_grid"] == 31
        n=m["network"]
        assert set(n)=={"w1","b1","w2","b2"}
        assert len(n["w1"])==48 and all(len(x)==85 for x in n["w1"])
        assert len(n["b1"])==48 and len(n["w2"])==4 and all(len(x)==48 for x in n["w2"]) and len(n["b2"])==4
    model_differences = {}
    for a in ARMS:
        model_differences[a] = {}
        for k in ("w1","b1","w2","b2"):
            x,y=flatten(models["parent"]["network"][k]),flatten(models[a]["network"][k])
            assert len(x)==len(y)
            model_differences[a][k] = sum(struct.pack("<d",float(u))!=struct.pack("<d",float(v)) for u,v in zip(x,y))
    r3, lp = models["r3"]["network"], models["accepted_lp"]["network"]
    for key in ("w1","b1"):
        assert words(flatten(r3[key])) == words(flatten(lp[key]))
    assert words(r3["w2"][3]+[r3["b2"][3]]) == words(lp["w2"][3]+[lp["b2"][3]])
    aq,bq=flatten(r3["w2"][:3])+r3["b2"][:3],flatten(lp["w2"][:3])+lp["b2"][:3]
    assert len(aq)==len(bq)==147
    changed_q = sum(struct.pack("<d",float(x))!=struct.pack("<d",float(y)) for x,y in zip(aq,bq))
    assert changed_q == 147

    known = [parsed(x) for x in pinned(protocol["known_ledger_pin"]).splitlines()]
    assert len(known) == len(set(known)) == 4080
    assert pinned(protocol["known_mirror_pin"]) == b"".join(hashlib.sha256(x.encode()).digest() for x in known)
    known = set(known)
    samples = parsed(gunzip(read("event/run/private/ALL_WORLDS_BEFORE_ANY_ACTOR_FORWARD.json.gz")))
    assert len(samples) == 16
    seen = set()
    for wi,row in enumerate(samples):
        split,index = ("iid",wi) if wi<8 else ("ood",wi-8)
        assert row["split"]==split and row["index"]==index and row["slot"]==index
        signature = canonical({k:v for k,v in row["public"].items() if k not in ("id","packets","packet_sha256")}).decode()
        assert signature==row["signature"] and signature not in known and signature not in seen
        seen.add(signature)
        proposal=obj("event/run/private/proposals/"+format(wi,"04d")+".json")
        assert proposal["accepted"] is True and proposal["historical_match"] is False
        assert proposal["signature"]==signature and proposal["public"]==row["public"]
        assert proposal["split"]==split and proposal["slot"]==index
    assert len(list((ROOT/"event/run/private/proposals").glob("*.json")))==16
    tape = read("event/run/private/ENTROPY_TAPE.bin")
    entropy = obj("event/run/ENTROPY_COMPLETE.json")
    assert len(tape)==entropy["bytes"]==131072 and sha(tape)==entropy["sha256"]
    assert entropy["seed_bytes"]==16 and entropy["byteorder"]=="big" and entropy["bit_generator"]=="PCG64"

    main=obj("event/run/RESULT.json")
    analysis=obj("event/analysis_lp_minus_r3/RESULT.json")
    supervisor=obj("event/SUPERVISOR_RESULT.json")
    analysis_supervisor=obj("event/ANALYSIS_SUPERVISOR_RESULT.json")
    for s in (supervisor,analysis_supervisor):
        assert s["status"]=="COMPLETE" and s["exit_code"]==0 and s["termination"] is None
        assert s["no_retry"] is True and s["quality_admission"] is False and s["protocol_sha256"]==PROTOCOL_SHA
    assert supervisor["worker_result_sha256"]==sha(read("event/run/RESULT.json"))
    assert analysis_supervisor["child_RESULT_sha256"]==sha(read("event/analysis_lp_minus_r3/RESULT.json"))
    assert main["arms"]==ARMS and main["protocol_sha256"]==analysis["protocol_sha256"]==PROTOCOL_SHA
    assert main["quality_admission"] is False and analysis["quality_admission"] is False
    assert analysis["Q_only_artifact_identity"]["changed_Q_binary64_words"]==changed_q
    empty_streams=[]
    for name in ("event/WORKER.stdout","event/WORKER.stderr","event/ANALYSIS_WORKER.stdout","event/ANALYSIS_WORKER.stderr"):
        assert read(name)==b""
        empty_streams.append(name)

    worlds=[]
    state_count=0
    raw_edge_count=0
    saved_forward_files=0
    rows_checked=0
    exact_values_decoded=0
    main_state_differences=0
    incremental_state_differences=0
    fixed_outputs_same=0
    changed_incremental_states=[]
    for wi,sample in enumerate(samples):
        prefix="event/run/private/world_"+format(wi,"02d")+"/"
        wr=obj(prefix+"WORLD_COMPLETE.json")
        inp=parsed(gunzip(read(prefix+"INPUTS.json.gz")))
        states,masks=inp["states"],inp["masks"]
        n=len(states);root=inp["root"]
        assert n==wr["states"] and 0<n<=5461 and len(masks)==n
        assert all(len(x)==6 and all(type(v)is bool for v in x) and any(x) for x in masks)
        assert root==wr["root"] and 0<=root<n
        assert wr["split"]==sample["split"] and wr["index"]==sample["index"]
        assert inp["public"]==sample["public"]
        keys=[canonical(s).decode() for s in states]
        assert len(set(keys))==n and [s["tick"] for s in states]==sorted(s["tick"] for s in states)
        assert wr["public_sha256"]==sha(canonical(inp["public"]))
        assert wr["state_order_sha256"]==sha(canonical(keys))
        assert set(inp["raw_laws"])==set(LAWS)
        for law in inp["raw_laws"].values():
            assert len(law["posterior"])==len(law["terminal_rewards"])==len(law["edges"])==n
            raw_edge_count+=sum(len(row) for rows in law["edges"] for row in rows)
        forwards={}
        for arm in ARMS:
            forwards[arm]=saved_forward(prefix+arm+"_ORIGINAL_FORWARD.npz",n,masks)
            before=obj(prefix+arm+"_BEFORE_FORWARD.json")
            assert before["states"]==n
            saved_forward_files+=1;rows_checked+=n
        for key in ("mass","bank","belief","logit"):
            assert forwards["r3"][key]["payload"]==forwards["accepted_lp"][key]["payload"]
        for i in range(n):
            for a in (0,4,5):
                q1=forwards["r3"]["q"]["payload"][(6*i+a)*8:(6*i+a+1)*8]
                q2=forwards["accepted_lp"]["q"]["payload"][(6*i+a)*8:(6*i+a+1)*8]
                assert q1==q2
            fixed_outputs_same+=1
        changes={arm:{base:sum(x!=y for x,y in zip(forwards[arm]["actions"]["values"],forwards[base]["actions"]["values"])) for base in ("parent","reference")} for arm in ARMS}
        assert changes==wr["action_changes"]
        incremental_actions=sum(x!=y for x,y in zip(forwards["accepted_lp"]["actions"]["values"],forwards["r3"]["actions"]["values"]))
        enc=parsed(gunzip(read(prefix+"ALL_EXACT_VALUES.json.gz")))
        assert enc["encoding"]=="signed numerator hex, positive denominator hex"
        assert set(enc["values"])==set(LAWS)
        values={}
        for law in LAWS:
            assert set(enc["values"][law])==set(ARMS)
            values[law]={}
            for arm in ARMS:
                assert len(enc["values"][law][arm])==n
                values[law][arm]=[pair(p) for p in enc["values"][law][arm]]
                exact_values_decoded+=n
                assert values[law][arm][root]==exact_dict(wr["root_utility"][law][arm])
        reports={}
        delta_saved=parsed(gunzip(read("event/analysis_lp_minus_r3/private/world_"+format(wi,"02d")+"_LP_MINUS_R3.json.gz")))
        assert delta_saved["states"]==n and delta_saved["root"]==root
        assert delta_saved["split"]==sample["split"] and delta_saved["index"]==sample["index"]
        incremental={}
        for law in LAWS:
            reports[law]={}
            for arm in ARMS:
                reports[law][arm]={"root":values[law][arm][root],"versus":{}}
                for baseline in ("parent","reference"):
                    ds=[x-y for x,y in zip(values[law][arm],values[law][baseline])]
                    main_state_differences+=n
                    reports[law][arm]["versus"][baseline]={"negative":sum(d<0 for d in ds),"minimum":min(ds)}
            ds=[x-y for x,y in zip(values[law]["accepted_lp"],values[law]["r3"])]
            incremental_state_differences+=n
            assert [pair(x) for x in delta_saved["laws"][law]["all_state_deltas"]]==ds
            assert exact_dict(delta_saved["laws"][law]["root_delta"])==ds[root]
            incremental[law]={"root":ds[root],"positive":sum(d>0 for d in ds),"negative":sum(d<0 for d in ds),
                              "equal":sum(d==0 for d in ds),"worst":min(ds),"total":sum(ds,F(0)),"mean":sum(ds,F(0))/n}
            changed=[i for i,d in enumerate(ds) if d]
            for i in changed:
                changed_incremental_states.append({"world":wi,"split":sample["split"],"index":sample["index"],
                                                   "law":law,"state_index":i,"delta":packed(ds[i])})
        worlds.append({"world":wi,"split":sample["split"],"index":sample["index"],"n":n,"root":root,
                       "reports":reports,"changes":changes,"incremental":incremental,"incremental_actions":incremental_actions})
        state_count+=n
        assert wr["counts"]["worlds_completed"]==wi+1
        assert wr["counts"]["states_total"]==state_count
    counts=main["counts"]
    assert counts==packet["main_counts"]
    expected_counts={"states_total":state_count,"actor_predict_calls_started":4*state_count,
                     "actor_predict_calls_completed":4*state_count,"worlds_completed":16,"worlds_enumerated":16,
                     "law_graph_calls":32,"law_graphs_validated":32,"fresh_value_passes":128,
                     "fresh_value_updates":8*state_count,"state_value_comparisons":16*state_count,
                     "all_action_edges_validated":raw_edge_count,"autograd_backward_calls":0,"optimizer_calls":0,
                     "actor_instances":4,"context_policy_instances":1,"oracle_instances":32,
                     "proposal_calls_started":16,"proposal_calls_completed":16,"default_rng_calls":16,"rng_choice_calls":96,
                     "scientific_entropy_calls_started":1,"scientific_entropy_calls_completed":1}
    assert counts==expected_counts
    assert (state_count,saved_forward_files,rows_checked,exact_values_decoded,main_state_differences,incremental_state_differences)==(
        6197,64,24788,49576,99152,12394)
    aggregate_checks=0
    compact=[]
    for split in ("iid","ood"):
        group=[w for w in worlds if w["split"]==split]
        assert len(group)==8
        for law in LAWS:
            for arm in ARMS:
                reported=main["aggregate"][split][law][arm]
                roots=[w["reports"][law][arm]["root"] for w in group]
                assert reported["n_worlds"]==8
                assert exact_dict(reported["mean_root_utility"])==sum(roots,F(0))/8
                for baseline in ("parent","reference"):
                    ds=[w["reports"][law][arm]["root"]-w["reports"][law][baseline]["root"] for w in group]
                    r=reported["versus"][baseline]
                    assert exact_dict(r["mean_root_delta"])==sum(ds,F(0))/8 and exact_dict(r["worst_root_delta"])==min(ds)
                    assert (r["positive_worlds"],r["negative_worlds"],r["equal_worlds"])==(sum(d>0 for d in ds),sum(d<0 for d in ds),sum(d==0 for d in ds))
                    assert r["all_state_negative_count"]==sum(w["reports"][law][arm]["versus"][baseline]["negative"] for w in group)
                    assert exact_dict(r["all_state_minimum_delta"])==min(w["reports"][law][arm]["versus"][baseline]["minimum"] for w in group)
                    assert r["changed_actions"]==sum(w["changes"][arm][baseline] for w in group)
                    aggregate_checks+=1
            q=[w["incremental"][law] for w in group]
            ds=[r["root"] for r in q]
            report=analysis["aggregate"][split][law]
            n=sum(w["n"] for w in group)
            expected={"mean_root_delta":sum(ds,F(0))/8,"worst_root_delta":min(ds),
                      "mean_of_world_mean_all_state_delta":sum((r["mean"] for r in q),F(0))/8,
                      "pooled_state_mean_delta_descriptive_only":sum((r["total"] for r in q),F(0))/n,
                      "worst_all_state_delta":min(r["worst"] for r in q)}
            for key,value in expected.items():
                assert exact_dict(report[key])==value
            assert report["states_total_not_sample_size"]==n and report["n_worlds"]==8
            for key,field in (("all_state_positive_count","positive"),("all_state_negative_count","negative"),("all_state_equal_count","equal")):
                assert report[key]==sum(x[field] for x in q)
            assert (report["positive_worlds"],report["negative_worlds"],report["equal_worlds"])==(sum(x>0 for x in ds),sum(x<0 for x in ds),sum(x==0 for x in ds))
            a=main["aggregate"][split][law]["accepted_lp"]
            compact.append({"split":split,"law":law,"n_worlds":8,"states_not_n":n,
                            "parent_mean_root":main["aggregate"][split][law]["parent"]["mean_root_utility"],
                            "accepted_mean_root":a["mean_root_utility"],"accepted_vs_parent":a["versus"]["parent"],
                            "accepted_vs_reference":a["versus"]["reference"],
                            "accepted_vs_r3":report})
    assert analysis["counts"]["exact_state_value_differences"]==incremental_state_differences
    assert analysis["counts"]["saved_fraction_values_decoded"]==4*state_count
    assert analysis["counts"]["Actor_calls"]==analysis["counts"]["DP_calls"]==analysis["counts"]["scientific_entropy_calls"]==0
    costs={"main_supervisor_original":supervisor,"analysis_supervisor_original":analysis_supervisor,
           "sum_original_reported_totals_CPU_seconds":supervisor["total_CPU_seconds"]+analysis_supervisor["combined_CPU_seconds"],
           "sum_original_reported_wall_seconds":supervisor["wall_seconds"]+analysis_supervisor["wall_seconds_through_exit_and_accounting"],
           "sum_later_component_samples_CPU_seconds":supervisor["worker_CPU_seconds"]+supervisor["supervisor_CPU_seconds"]+analysis_supervisor["child_CPU_seconds_through_exit"]+analysis_supervisor["supervisor_CPU_seconds_through_receipt_preparation"],
           "CPU_scope_note":"Both original total CPU fields are sampled before file/readback accounting; supervisor component samples are later, as verified in source. They are not identical-time additive readings.",
           "original_candidate_decision_costs":dec["costs"]}
    answer={"schema":"wsp601614-fresh16-independent-saved-evidence-audit-v1",
            "status":"ALL_EMBEDDED_BYTES_AND_SAVED_OUTPUT_AGGREGATES_VERIFIED",
            "scope":"No archived Python imported/executed; no model/RNG/solver/DP; recomputed only SHA, saved-word choices, counts, and arithmetic differences of already saved exact values",
            "source_archive":{"bytes":len(raw),"sha256":ARCHIVE_SHA,"library_file_id":"libfile_fde3_f-ce51e4fc049c819194b0c453bdcab64e_8da960a3c0b48191a74898256d846263"},
            "all_members":315,"manifest_pinned_embedded_files":314,"source_input_manifest_counts":manifest_counts,
            "main_output_manifest_files":199,"analysis_output_manifest_files":34,
            "protocol_sha256":PROTOCOL_SHA,
            "four_model_pins":protocol["models"],
            "latest_named_F64_point":{"sha256":EXPECTED_CANDIDATE_SHA,"included":True,"independent_verification_result_sha256":sha(pinned(dec["verification_terminal_result_pin"])),"changed_Q147_binary64_words_vs_r3":changed_q,"all_other_artifact_values_identical_r3":True,"scope":"Exact named already-qualified Q147 point; not a claim about later proposals or FP32 deployment"},
            "network_changed_word_counts_vs_parent":model_differences,
            "sample_integrity":{"worlds":16,"iid":8,"ood":8,"known_history_count":4080,"history_matches":0,"peer_duplicates":0,"stored_proposals":16,"one_tape_bytes":len(tape),"RNG_replayed_by_audit":False},
            "actual_original_counts":counts,"units":{"worlds":16,"worlds_per_domain":8,"paired_law_root_records":32,"state_instances":state_count,"state_law_instances":2*state_count,"law_rows_are_not_independent_samples":True},
            "all_saved_forward_NPZ_files":saved_forward_files,"saved_argmax_rows_checked":rows_checked,
            "decoded_existing_value_words":exact_values_decoded,"reported_main_contrasts_checked":aggregate_checks,
            "incremental_saved_differences_checked":incremental_state_differences,
            "fixed_actual_output_rows_word_identical_r3_vs_lp":fixed_outputs_same,
            "incremental_action_changes":sum(w["incremental_actions"] for w in worlds),
            "changed_incremental_state_law_records":changed_incremental_states,
            "aggregate_quality":compact,"original_worker_stdio_all_empty":empty_streams,
            "supervisor_console_streams_not_embedded_separately":True,
            "runtime_image_bytes_not_embedded":packet["runtime_images_pinned_not_embedded"],
            "costs":costs,
            "inferential_limits":["Simulation worlds relative to the recorded exposure ledger, not live or future Trader markets",
                "Each domain has n=8 world units; two laws and all states are correlated",
                "No fresh root improvement versus reference or R3 in this fixed sample",
                "No matched-budget newly-trained comparison arm and no new FP32 cast evaluation",
                "No candidate redesign or tuning authorized by this audit"],
            "audit_execution":{"CPU_seconds_before_receipt":time.process_time()-start_cpu,
                               "wall_seconds_before_receipt":time.monotonic()-start_wall,
                               "maxRSS_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                               "scientific_model_calls":0,"DP_calls":0,"RNG_calls":0}}
    with OUTPUT.open("x") as f:
        json.dump(answer,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    signal.alarm(0)
    final=OUTPUT.read_bytes()
    print(json.dumps({"status":answer["status"],"result_bytes":len(final),"result_sha256":sha(final),
                      "embedded_pins_verified":314,"forward_files":saved_forward_files,"states":state_count,
                      "original_Actor_calls":counts["actor_predict_calls_completed"],"new_Actor_DP_RNG":0,
                      "audit_cpu_seconds_before_receipt":answer["audit_execution"]["CPU_seconds_before_receipt"]},sort_keys=True))

if __name__=="__main__":
    run()

