"""One original h controller: fixed bootstrap, 56 units, then one E release.

Only a separately approved invocation may call run(). All model work goes
through UnitSession; scientific rows never enter this module at import.
"""
import pathlib
import traceback

from bindings import ARMS,SEEDS,MAX_ACTIVE_NS,require,put_json,pin,unit
from session_runtime import UnitSession
from unit_envelope import EnvelopeBook
from selection_facts import payload_of,selection_of
from selection_coordinator import generation,e_slots
from study_setup import prepare
import chain_bridge
import failure_bridge
import runtime_measure as measure
from incremental_cost import VerifiedCostPrefix, binding_for


def _session(*,arm,seed,root,source_root,config_pin,go_pin,config,modules,records,envelope):
    directory=root/"units"/f"a{ARMS.index(arm)}.s{SEEDS.index(seed)}"
    return UnitSession(arm=arm,seed=seed,unit_root=directory,
        transport_root=config["transport_root"],source_root=source_root,
        config_pin=config_pin,go_pin=go_pin,config=config,references=modules,
        records=records,envelope=envelope)


def _denied_generation(chain,session,generation_number,closed):
    state=chain.state(session.arm,session.seed)
    denial=put_json(session.root/f"GENERATION_{generation_number}_NOT_STARTED.json",{
        "schema":"hepta.learn.har.a4-not-started.v1","unit":session.identity,
        "learning_generation":generation_number,"admitted_invocation_id":None,
        "reader_calls":0,"native_calls":0,
        "reason":"prior_unknown" if state["blocked"] else "retained_prior_failure",
        "original_preceding_closure":closed["closure"],
        "automatic_retry":0,"not_a_numerical_rejection":True},65536)
    result=failure_bridge.close_not_started(chain=chain,arm=session.arm,seed=session.seed,
        generation=generation_number,original_denial_pin=denial)
    from selection_facts import retain_closure
    return {"status":"NOT_STARTED","retained":closed["retained"],
            "closure":retain_closure(session,generation_number,result)}


def _retained_states(root,arm,seed,states):
    return put_json(root/"units"/f"a{ARMS.index(arm)}.s{SEEDS.index(seed)}"/"RETAINED_STATES.json",{
        "schema":"hepta.learn.har.a4-three-retained-heads.v3",
        "unit":unit(arm,seed),"states":states,"full_head_bytes_preserved":True,
        "runtime_adoption_authority":False},1048576)


def bootstrap(*,root,source_root,config_pin,go_pin,config,modules,records,book,prepared):
    """First original V1 chunk of each frozen unit, reused once in its full V1 pass."""
    original={}
    for seed in SEEDS:
        directory=root/"units"/f"a0.s{SEEDS.index(seed)}"
        envelope=book.begin("frozen",seed,directory,"bootstrap")
        session=_session(arm="frozen",seed=seed,root=root,source_root=source_root,
            config_pin=config_pin,go_pin=go_pin,config=config,modules=modules,
            records=records,envelope=envelope)
        head=prepared["heads"][seed]
        windows=prepared["curator"].rows("V1")[:64]
        actual=session.a2(generation=1,stage="validation_parent",ordinal=0,checkpoint_slot="theta0",
            windows=windows,head={"kind":"file","artifact":head},expected_head_sha=head["sha256"],
            profile_pin=prepared["profile"],chain=None)
        original[seed]=actual
        def retain():
            put_json(directory/"ORIGINAL_INITIAL_READ.json",{
                "input":actual["input"],"cost":actual["cost"],
                "head":actual["facts"]["head"],"payload":payload_of(actual),
                "selection":selection_of(actual),"reused_only_as_frozen_V1_prefix":True},4*1048576)
        book.close(session,"bootstrap",retain)
    return original


def selections(*,root,source_root,config_pin,go_pin,config,modules,records,book,prepared,
               original,chain):
    retained={}
    for arm in ARMS:
        for seed in SEEDS:
            directory=root/"units"/f"a{ARMS.index(arm)}.s{SEEDS.index(seed)}"
            envelope=book.begin(arm,seed,directory,"two-generations")
            session=_session(arm=arm,seed=seed,root=root,source_root=source_root,
                config_pin=config_pin,go_pin=go_pin,config=config,modules=modules,
                records=records,envelope=envelope)
            first={"head":prepared["heads"][seed],"selection":None,
                   "canonical_head":original[seed]["facts"]["head"]}
            states=[first]
            kwargs={"session":session,"curator":prepared["curator"],"chain":chain,
                    "profile_pin":prepared["profile"],"schedule_pin":prepared["schedules"][seed],
                    "modules":modules,"dependencies":prepared["dependencies"],
                    "dependency_pin":prepared["dependency_pin"]}
            g1=generation(**kwargs,generation=1,parent_state=first,
                          bootstrap=[original[seed]] if arm=="frozen" else None)
            states.append(g1["retained"])
            if g1["status"]!="CLOSED":
                g2=_denied_generation(chain,session,2,g1)
            else:
                g2=generation(**kwargs,generation=2,parent_state=g1["retained"])
            states.append(g2["retained"])
            retained[(arm,seed)]=states
            book.close(session,"two-generations",
                       lambda:_retained_states(root,arm,seed,states))
    return retained


def release_and_e(*,root,source_root,config_pin,go_pin,config,modules,records,book,
                  prepared,chain,retained):
    require(chain.phase=="SELECTIONS" and all(len(state["closed"])==2
            for state in chain.states.values()),"112 original terminals before any E access")
    report=records.final_compare_with_reference()
    require(all(not row["unresolved_phases"] and all(v!="VIOLATION"
            for v in row["budget_status"].values()) for row in report["units"].values()),
            "no hidden unknown or exhausted phase before E release")
    book.capture_shared("before_unique_E_release")
    budgets=book.budget_rows()
    require(len(budgets)==56 and all(r["within"] and r["remaining_ns_after_known_shared"]>0
            for r in budgets.values()),"known whole-unit allocated budget before E unlock")
    release=put_json(root/"E_RELEASE.json",{
        "schema":"hepta.learn.har.a4-e-release.v1","closed_units":56,"closed_generations":112,
        "chain_events_sha256":modules["chain_records"].row_digest(chain.events),
        "profile_sha256":chain.profile,"actual_prior_cost_records":len(records),
        "known_shared_science_ns":book.total_shared_ns(),
        "budget_observation_clock":book.last["clock"],
        "remaining_active_ns_after_known_shared_at_sample":{
            key:row["remaining_ns_after_known_shared"] for key,row in budgets.items()},
        "no_new_selection_allowed":True},65536)
    current=measure.clock()
    require(measure.identity(current)==book.last["clock_id"],"same actual release clock")
    pending_shared=current["monotonic_ns"]-book.last["clock"]["monotonic_ns"]
    require(all(r["within"] and r["remaining_ns_after_known_shared"]>0
            for r in book.budget_rows(pending_shared).values()),
            "release-record writing also fits the original allocated budget")
    event=chain_bridge.release_e(chain,prepared["curator"],release,modules)
    put_json(root/"E_RELEASE_EVENT.json",event,65536)
    for arm in ARMS:
        for seed in SEEDS:
            directory=root/"units"/f"a{ARMS.index(arm)}.s{SEEDS.index(seed)}"
            envelope=book.begin(arm,seed,directory,"three-E-slots")
            session=_session(arm=arm,seed=seed,root=root,source_root=source_root,
                config_pin=config_pin,go_pin=go_pin,config=config,modules=modules,
                records=records,envelope=envelope)
            slots=e_slots(session=session,curator=prepared["curator"],chain=chain,
                states=retained[(arm,seed)],profile_pin=prepared["profile"],modules=modules)
            book.close(session,"three-E-slots",lambda:put_json(directory/"E_ORIGINAL_SLOTS.json",{
                "schema":"hepta.learn.har.a4-original-e-slots.v3",
                "unit":session.identity,"slots":slots,"same_heads_still_require_distinct_calls":True},65536))

def run(*,root,source_root,config_pin,go_pin,config,modules,book,asset_receipt):
    from science_gate import admit_sources
    from study_terminal import retain
    root=pathlib.Path(root)
    require(root.is_dir() and book.root==root and book.prior_shared is not None,
            "the original entry-owned prospective book; no new measurement origin")
    records=VerifiedCostPrefix.from_originals([],modules["ledger_schema"],modules["cost_ledger"],
        binding_for(root,config_pin,go_pin,config["source_manifest"],book.last))
    chain=prepared=None
    error=None
    try:
        (root/"units").mkdir()
        for arm in ARMS:
            for seed in SEEDS:
                (root/"units"/f"a{ARMS.index(arm)}.s{SEEDS.index(seed)}").mkdir()
        put_json(root/"ORIGINAL_ADMISSION.json",{
            "schema":"hepta.learn.har.a4-original-admission.v3",
            "execution_inputs":config_pin,"original_go":go_pin,
            "source_manifest":config["source_manifest"],
            "original_runtime":book.last["owner_binding"],
            "accounting_mode":config["accounting_mode"],
            "accounting_contract":config["accounting_contract"],
            "pre_admission_work":"included from the actual first prospective setup probe",
            "single_controller":True,"unit_controller_children":0,
            "historical_cost_inventory":config["historical_cost_inventory"],
            "frozen_asset_manifest":config["frozen_asset_manifest"],
            "actual_asset_admission":asset_receipt,
            "historical_total_active_ns":None,
            "raw_to_result_cost_complete":False,
            "no_prior_cost_assumed_zero":True},1048576)
        prepared=prepare(root,source_root,config,modules,config_pin=config_pin,go_pin=go_pin)
        original=bootstrap(root=root,source_root=source_root,config_pin=config_pin,go_pin=go_pin,
            config=config,modules=modules,records=records,book=book,prepared=prepared)
        chain=chain_bridge.new_chain({seed:row["facts"] for seed,row in original.items()},
                                    prepared["catalog"],prepared["curator"],modules)
        retained=selections(root=root,source_root=source_root,config_pin=config_pin,go_pin=go_pin,
            config=config,modules=modules,records=records,book=book,prepared=prepared,
            original=original,chain=chain)
        release_and_e(root=root,source_root=source_root,config_pin=config_pin,go_pin=go_pin,
            config=config,modules=modules,records=records,book=book,prepared=prepared,
            chain=chain,retained=retained)
    except BaseException:
        error=traceback.format_exc()
        if book.active is not None:
            try:
                book.fail_active(error)
            except BaseException:
                error+="\nORIGINAL_ENVELOPE_RETENTION_FAILURE\n"+traceback.format_exc()
        put_json(root/"ORIGINAL_CONTROLLER_FAILURE.json",{
            "schema":"hepta.learn.har.a4-controller-failure.v3","error":error,
            "original_cost_rows_retained":len(records),"cost_prefix_state":records.diagnostic_state(),
            "automatic_retry":0,
            "no_E_unlock_or_candidate_substitution_after_failure":True},1048576)
    try:
        admit_sources(source_root,config["source_manifest"])
        if prepared is not None:
            after=prepared["dependencies"].verify_unchanged()
            put_json(root/"ACTUAL_DEPENDENCIES_AFTER.json",after,4*1048576)
    except BaseException:
        error=(error or "")+"\nFINAL_IDENTITY_FAILURE\n"+traceback.format_exc()
        put_json(root/"FINAL_IDENTITY_FAILURE.json",{"error":error,"automatic_retry":0},1048576)
    # Malformed costs or a still-running child may prevent normalization.
    # The original BEGIN/raw records survive; the outer h result must fail.
    put_json(root/"ACCOUNTING_SCOPE_B1.json",{
        "schema":"hepta.learn.har.a4-accounting-scope.b1",
        "accounting_mode":config["accounting_mode"],
        "original_contract":config["accounting_contract"],
        "historical_cost_inventory":config["historical_cost_inventory"],
        "historical_total_active_ns":None,"historical_raw_to_result_complete":False,
        "actual_new_setup":book.prior_shared,
        "required_cost_scope":"new setup, units, E and scientific retention",
        "measurement_completion_requires_final_gross_and_h_terminal":True,
        "final_status_applies_only_to_this_explicit_conditional_estimand":True,
        "fixed_unit_denominator":56,"no_formal_outcome_used_to_choose_mode":True,
    },1048576)
    return retain(root,book=book,records=records,chain=chain,modules=modules,error=error,
                  config_pin=config_pin,go_pin=go_pin,source_manifest=config["source_manifest"])
