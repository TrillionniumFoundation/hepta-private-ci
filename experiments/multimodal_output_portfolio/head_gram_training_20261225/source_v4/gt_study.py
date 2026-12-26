"""Explicit real two-row admission, then two independent fixed Gram learners."""
from hq_dependencies import Ledger
from hq_anchor_io import restore
from hq_contracts import arrays, initial_head
from hq_physics import emit, prepare
from hq_objective import evaluate
from hq_reverse import pullback
from hq_qualification_semantics import law
from gt_bridge import solve_and_consume
from gt_training import train
import gt_pins as p


def counts(ledgers):
    result={"entered":{},"completed":{}}
    for ledger in ledgers:
        for side in result:
            for name,count in getattr(ledger,side).items():
                result[side][name]=result[side].get(name,0)+count
    return result


def load(admitted):
    qualification=admitted["qualification"]
    owner,observed,support,hard=restore(admitted["qualified_root"]/"data/ANCHOR.npz",p.ANCHOR)
    if owner.seal!=p.ANCHOR_SEAL or hard!=p.HARD_REFERENCE:
        raise ValueError("The retained immutable owner/reference changed")
    return owner,observed,support,hard,qualification


def assert_old(value,record):
    if (value.generation.head.seal!=record["head_seal"]
            or value.external_value.hex()!=record["external_ce"].hex()
            or value.ndu_value.hex()!=record["ndu"].hex()):
        raise AssertionError("The original initial head/scoring words changed")


def qualify(store,admitted,ledgers,qp_log):
    owner,observed,support,hard,qualification=load(admitted)
    results=[]
    for mode,objective,old_index in (("static","external_ce",3),("query","ndu",1)):
        ledger=Ledger(store.child("assembly_"+mode));ledgers.append(ledger)
        cache=prepare(owner,mode,observed,request_id="gram-assembly-"+mode,ledger=ledger)
        value=evaluate(emit(cache,initial_head(owner,mode),ledger),support,ledger)
        store.event("assembly_actual_score_before_old_check",mode=mode,ndu=value.ndu_value,
            external_ce=value.external_value,head_seal=value.generation.head.seal,
            old_record=admitted["old_menu"][old_index])
        assert_old(value,admitted["old_menu"][old_index])
        gradient=pullback(value,objective,ledger,omission="complete")
        returned,bindings=solve_and_consume(value,gradient,"assembly_"+mode,qp_log)
        result={"mode":mode,"objective":objective,"visible_rows":len(bindings["x_words"]),
            "columns":42,"row_map":bindings["row_map_event_then_context"],
            "request_binding":bindings,"status":returned["status"],
            "candidate_statuses":[x["status"] for x in returned["proposals"]],
            "new_parameter_updates":0,"candidate_model_forwards":0}
        store.event("assembly_returned_before_assert",record=result)
        if result["visible_rows"]!=(2 if mode=="static" else 4) or result["status"]!="proposed":
            raise AssertionError("Actual fixed two/four-row admission differs")
        results.append(result)
    actual=counts(ledgers)
    expected={"encoder":2,"prior_law":2,"initial_state":2,"qvi_step":64,
        "fixed_controller":1,"channel_law":1,"head":3,"terminal":3,"implicit":2,
        "terminal_reverse":3,"head_reverse":2,"implicit_reverse":2}
    q=qp_log.result()
    store.event("assembly_counts_before_assert",expected=expected,actual=actual,qp=q)
    if (actual["entered"]!=expected or actual["completed"]!=expected
            or q["completed_head_solves"]!=2 or q["completed_head_consumers"]!=2
            or q["work_counts"]["columns_started"]!=84
            or q["work_counts"]["columns_completed"]!=84
            or q["work_counts"]["columns_failed"]!=0 or q["work_counts"]["kkt_checks"]!=168):
        raise AssertionError("The actual new assembly matrix/cost differs")
    return {"passed":True,"role":"assembly","assembly_cases":results,"counts":actual,"qp":q,
        "anchor":p.ANCHOR,"anchor_seal":owner.seal,"hard_reference_ce":hard,
        "new_parameter_updates":0,"candidate_model_forwards":0,
        "old49_replays":0,"old_head_qualification_replays":0,"confirmation517_reads":0,
        "scope":"Two real retained-context HeadRequests; old Gram whole-head fixtures had four rows"}


def select(old,baseline,query,static,hard,store):
    for value,index in ((baseline,0),(query["initial"],1),(static["initial"],3)):
        assert_old(value,old[index])
    records=[dict(r,origin="retained_original_euclidean_study") for r in old]
    for mode,result in (("query",query),("static",static)):
        value=result["final"]
        records.append({"index":len(records),"name":"gram_"+mode+"_trained",
            "ndu":value.ndu_value,"external_ce":value.external_value,
            "feasible":value.external_value>=hard,"head_seal":value.generation.head.seal,
            "path_units":37 if mode=="query" else 19,"origin":"new_gram_training"})
    store.event("complete_seven_candidate_menu_before_selection",candidates=records,hard_reference_ce=hard)
    feasible=[r for r in records if r["feasible"]]
    chosen=min(feasible,key=lambda r:(-r["ndu"],r["index"])) if feasible else None
    result={"candidates":records,"selected":chosen,"hard_reference_ce":hard,
        "original_baseline_replaced":False,"old_selection_or_failure_rewritten":False,
        "status":"empirically_feasible_selected" if chosen is not None else "no_feasible_candidate"}
    store.event("selection_sealed",result=result,candidate_count=7,
        interpretation="Same two exposed development contexts; no confirmation/generalization claim")
    return result


def run(store,admitted,ledgers,qp_log):
    owner,observed,support,hard,qualification=load(admitted)
    def local(name):
        ledger=Ledger(store.child(name));ledgers.append(ledger)
        return ledger
    static_ledger=local("static_preparation")
    static_cache=prepare(owner,"static",observed,request_id="gram-train-static",ledger=static_ledger)
    baseline=evaluate(emit(static_cache,initial_head(owner,"baseline"),static_ledger),support,static_ledger)
    store.event("actual_bare_before_training",value=baseline.external_value,
        qualified_value=qualification["derived_bare_ce"],original_hard_ce=hard)
    assert_old(baseline,admitted["old_menu"][0])
    query_cache=prepare(owner,"query",observed,request_id="gram-train-query",ledger=local("query_preparation"))
    query=train(query_cache,support,hard,local("query_training"),qp_log)
    static=train(static_cache,support,hard,local("static_training"),qp_log)
    menu=select(admitted["old_menu"],baseline,query,static,hard,store)
    laws={name:law(value,store,name) for name,value in
        (("bare",baseline),("query_initial",query["initial"]),("gram_query_final",query["final"]),
         ("static_initial",static["initial"]),("gram_static_final",static["final"]))}
    for mode,result in (("query",query),("static",static)):
        store.arrays("final_"+mode+"_head",arrays(result["head"]))
    actual=counts(ledgers)
    query_ndu=sum(r["objective"]=="ndu" for r in query["history"])
    expected={"encoder":2,"prior_law":2,"initial_state":2,"qvi_step":64,
        "fixed_controller":1,"channel_law":1,"head":148,"terminal":148,
        "implicit":98,"terminal_reverse":48,"head_reverse":32}
    if query_ndu:
        expected["implicit_reverse"]=2*query_ndu
    q=qp_log.result()
    store.event("all_training_counts_before_assert",expected=expected,actual=actual,qp=q)
    if (actual["entered"]!=expected or actual["completed"]!=expected
            or len(query["history"])!=16 or len(static["history"])!=16
            or q["completed_head_solves"]!=32 or q["completed_head_consumers"]!=32
            or q["work_counts"]["columns_started"]!=1344
            or q["work_counts"]["columns_completed"]!=1344
            or q["work_counts"]["columns_failed"]!=0 or q["work_counts"]["kkt_checks"]!=2688):
        raise AssertionError("The complete fixed training matrix/cost differs")
    return {"passed":True,"role":"train","anchor":p.ANCHOR,"anchor_seal":owner.seal,
        "hard_reference_ce":hard,"counts":actual,"qp":q,"menu":menu,"laws":laws,
        "query_history":query["history"],"static_history":static["history"],
        "query_accepted_updates":sum(r["accepted"] for r in query["history"]),
        "static_accepted_updates":sum(r["accepted"] for r in static["history"]),
        "iterations_per_arm":16,"real_gradient_calls":32,"candidate_forward_evaluations":96,
        "decoder_generation_evaluations":99,"batched_head_calls":148,
        "forward_tick_examples":128,"complete_law_readbacks":5,
        "cached_physical_abstract_units":{"static_prepare":34,"query_prepare":102,
            "head_outputs":592,"sum":728,"excludes_gradient_QP_consumer_and_law_readback":True},
        "inference_path_units":{"static":19,"query":37},
        "qp_objective_not_reported_as_ndu":True,"confirmation517_reads":0,
        "scope":"Exploratory fixed head-only optimization on the same two previously exposed contexts"}
