"""Complete typed return readback and plain human-facing result projections.

Nothing in this module replays a head, codec, score, LP, C0 or derivative.
The complete scientific result remains a typed capture, including every array.
"""
from collections import Counter
from fractions import Fraction
import io
import json
import struct
import numpy as np
from actor72_io import save, write, record
from a72g_typed import decode_capture
from n4_return_reader import read_captures, read_events
from mth_meter import EXPECTED


def exact_equal(a,b):
    count=0
    def check(x,y,depth=0):
        nonlocal count
        count+=1
        if count>2_000_000 or depth>128 or type(x) is not type(y):
            raise ValueError("Returned graph type/depth bound")
        if type(x) is np.ndarray:
            ok=x.dtype==y.dtype and x.shape==y.shape and x.tobytes(order="C")==y.tobytes(order="C")
        elif isinstance(x,np.generic):
            ok=x.dtype==y.dtype and x.tobytes()==y.tobytes()
        elif type(x) is float:
            ok=struct.pack("<d",x)==struct.pack("<d",y)
        elif type(x) in (tuple,list):
            if len(x)!=len(y): raise ValueError("Returned sequence length")
            for u,v in zip(x,y): check(u,v,depth+1)
            return
        elif type(x) is dict:
            if len(x)!=len(y): raise ValueError("Returned mapping length")
            for (k,v),(a0,b0) in zip(x.items(),y.items()):
                check(k,a0,depth+1); check(v,b0,depth+1)
            return
        elif x is None or type(x) in (str,bytes,bool,int,Fraction): ok=x==y
        else: raise TypeError("No opaque type in the complete result projection")
        if not ok: raise ValueError("Complete returned words differ on independent readback")
    check(a,b)
    return count


def save_owners(candidates,out):
    from adaptive_actor_parameters import from_owner, NAMES, PARAMETER_WORDS
    rows={}
    for name,candidate in candidates.items():
        owner=candidate["owner"]
        arrays=from_owner(owner)
        buffer=io.BytesIO(); np.savez(buffer,**arrays)
        raw=buffer.getvalue()
        if len(raw)>16<<20: raise ValueError("Bounded complete candidate owner archive")
        path=out/("OWNER_"+name+".npz")
        pin=write(path,raw)
        with np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=65536) as saved:
            if set(saved.files)!=set(NAMES): raise ValueError("All23 candidate parameter blocks")
            for key in NAMES: exact_equal(saved[key],arrays[key])
        rows[name]={"file":path.name,**pin,"owner_identity":owner.identity,
            "words":PARAMETER_WORDS,"block_names":list(NAMES),
            "initial_mode":owner.initial_weights.mode,
            "all_words_read_back":True,"automatic_adoption":False}
    save(out/"OWNER_ARCHIVE_IDENTITIES.json",rows)
    return rows


def readback(store,meter,result,result_name,close,out):
    names=tuple(sorted(store.names))
    callbacks=meter.callbacks
    if (set(callbacks)!={"pure_DP_stage","reference_original","alignment_stage","native_original"}
            or len(callbacks["pure_DP_stage"])!=10 or len(callbacks["reference_original"])!=1
            or len(callbacks["native_original"])!=167 or len(meter.major)!=19):
        raise ValueError("Fixed callback/major inventory")
    # Alignment callback lengths depend only on the two original input lengths.
    # These are bound by the admitted original observed packets, never by a new
    # candidate or a selected endpoint result.
    expected_alignment=len(callbacks["alignment_stage"])
    if not 6<=expected_alignment<=132:
        raise ValueError("Two finite input-byte DP row sequences")
    expected_captures=2*sum(EXPECTED.values())+19+10+1+167+expected_alignment
    if (len(names)!=expected_captures or len(set(names))!=len(names)
            or close["status"]!="ACKNOWLEDGED_COMPLETE" or close["error"] is not None
            or close["storage_failed"] is not False
            or any(close[k]!=expected_captures for k in ("captures_recorded","captures_durable"))
            or any(close[k]!=2 for k in ("events_recorded","events_durable"))
            or any(close["frontier"][k]!=expected_captures+2 for k in ("completed_frames","durable_frames"))
            or close["pending_capture_names"] or close["pending_content_records"]
            or close["pending_array_cache_entries"] or close["failed_frames_recorded"] or close["failed_frames_durable"]):
        raise ValueError("Complete group ACK/frontier/expected finite capture matrix")
    counts=Counter(); pins={}; original=None; alignment_rows=[]; native_rows=[]
    before_target=None; scoring_target=None; final_comparison=None
    for name,cap in read_captures(store.root,names):
        m=cap["manifest"]
        pins[name]={"manifest_sha256":m["frame"]["manifest_sha256"],
            "frame_sequence":m["frame_sequence"],"capture_sequence":m["capture_sequence"]}
        called=m["computation_returned"]
        if called is not None and called.get("role")=="actual_return_before_any_assert":
            if called["phase"]!="missing_text": raise ValueError("Only the fixed scientific phase")
            counts[called["operation"]]+=1
            if called["operation"]=="generation_seal": before_target=m["frame_sequence"]
            if called["operation"]=="scoring_target_release": scoring_target=m["frame_sequence"]
            if called["operation"]=="acceptance_summary": final_comparison=m["frame_sequence"]
        if name==result_name: original=decode_capture(cap)
        if name in callbacks["alignment_stage"]: alignment_rows.append(decode_capture(cap))
        if name in callbacks["native_original"]: native_rows.append(decode_capture(cap))
    save(out/"ALL_CAPTURE_IDENTITIES.json",pins)
    if dict(counts)!=EXPECTED or original is None:
        raise ValueError("Every requested operation's original returned graph must be present")
    returned_nodes=exact_equal(original,result)
    requests=[x for x in alignment_rows if x.get("operation")=="alignment" and x.get("phase")=="request"]
    returns=[x for x in alignment_rows if x.get("operation")=="alignment" and x.get("phase")=="returned"]
    if len(requests)!=2 or len(returns)!=2 or expected_alignment!=sum(len(x["observed"])+3 for x in requests):
        raise ValueError("All DP requests/each completed row/full traceback returned")
    event_rows=list(read_events(store.root))
    save(out/"COMPLETE_ORIGINAL_EVENTS.json",event_rows)
    if len(event_rows)!=2 or not (before_target is not None and scoring_target is not None
            and final_comparison is not None and before_target<scoring_target<final_comparison):
        raise ValueError("All184 new payloads sealed/read back before scoring-target release")
    commands=[x["command"] for x in native_rows if x.get("operation")=="native_numeric" and x.get("phase")=="request"]
    terminal=[x for x in native_rows if x.get("operation")=="native_worker_terminal"]
    if commands!=["HELLO"]+["LINEARIZE"]*40+["QUIT"] or len(terminal)!=1 or terminal[0]["exit_code"]!=0 or terminal[0]["failed"]:
        raise ValueError("Fresh complete primal-only native session")
    report={"schema":"ndu.missing-text.complete-readback.v1","passed":True,
        "capture_count":expected_captures,"events":2,"frames":expected_captures+2,
        "actual_return_roles":dict(counts),"actual_return_count":sum(counts.values()),
        "complete_result_capture":dict(name=result_name,**pins[result_name]),
        "complete_result_exact_graph_nodes_compared":returned_nodes,
        "generation_seal_frame":before_target,"scoring_target_release_frame":scoring_target,
        "acceptance_summary_frame":final_comparison,"native_commands":commands,
        "native_terminal":terminal[0],"original_G_status":"FAILED",
        "new_candidate_replay_calls":0,"all_readback_is_existing_returned_words":True}
    save(out/"COMPLETE_RETURN_READBACK.json",report)
    return report


def _human(value):
    if type(value) is np.ndarray: return _human(value.tolist())
    if isinstance(value,np.generic): return _human(value.item())
    if type(value) is bytes: return {"bytes_hex":value.hex(),"length":len(value)}
    if value is None or type(value) in (str,int,float,bool,Fraction): return value
    if type(value) in (tuple,list): return [_human(x) for x in value]
    if type(value) is dict:
        if all(type(k) is str for k in value): return {k:_human(v) for k,v in value.items()}
        return [{"key":_human(k),"value":_human(v)} for k,v in value.items()]
    raise TypeError("Explicit human report projection")


def summary(result,owners,readback,source_sha,executor_sha,commit,seconds):
    objectives={}
    for name,o in result["actual_objectives"].items():
        keep=("owner_identity","objective_binding","static","recursive_ndu","external_ce",
            "context_values","external_context","base_setup_copy_fee","extra_root_fee","row_fixed_fee",
            "emit_fee_f64","refine_fee_f64","ndu_context_posterior","external_context_posterior",
            "new_native_forward_scalars","old_factors_reused","whole_box_diagnostics","path_mass_residual")
        objectives[name]={k:_human(o[k]) for k in keep}
    proposal={}
    for name,row in result["proposals"].items():
        raw=row["solver_return"]["all_mapping_fields"]
        proposal[name]={"reason":row["reason"],"proposal_supported":row["proposal_supported"],
            "certificate":_human(row["certificate"]),"texts":_human(row["texts"]),
            "solver_status":int(raw["status"]),"solver_success":bool(raw["success"]),
            "solver_message":str(raw.get("message","")),
            "changed_words":result["changed_words"][name],"owner_archive":owners[name]}
    hard={name:_human(row["exact_hard_scores"]) for name,row in result["hard_scores"].items()}
    return {"schema":"ndu.missing-text.actual.v1","passed":True,
        "published_commit":commit,"source_manifest_sha256":source_sha,"executor_manifest_sha256":executor_sha,
        "original_G_status":"FAILED","original_G_job":result["original_G_job"],
        "successful_readonly_job":result["successful_readonly_job"],
        "work_wall_seconds":seconds,"pure4_cases":list(result["pure4"]["cases"]),
        "pure4_all_passed":result["pure4"]["all_passed"],"proposals":proposal,
        "complete_generation_seal":_human(result["generation_seal"]),"hard_scores":hard,
        "actual_objectives":objectives,"comparison":_human(result["comparison"]),
        "actual_named_counts":result["actual_named_counts"],
        "planned_semantic_counts":result["planned_semantic_counts"],
        "complete_return_readback":readback,"fee_contract":_human(result["fee_contract"]),
        "training_rows_only":[8,9],"new_target_source_reads":0,"new_QVI_encoder_VJP_FD_compile":0,
        "complete_numeric_graph_in_typed_return":True,"automatic_adoption":False,
        "ordinary_F64_CE_NDU_not_outward_interval":True}
