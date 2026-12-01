"""Only the fixed, closed original failed prefix; never substitute a new reference."""
import io
from pathlib import Path
from qualification_io import read,checked,archive,manifest_archive,parsed,pin

PROFILE_KEYS=("schema","python","implementation","soabi","free_threaded","libc",
    "python_executable","numpy_version","numpy_extension","wheel_mapped_files",
    "dispatch","mxcsr_mode_bits","round_to_nearest","flush_to_zero",
    "denormals_are_zero","machine","byteorder","numeric_reader")

def bytes_only(directory,p,store,work):
    root=Path(directory)
    raws={n:read(root/n,q,1<<20) for n,q in p["cache_prefix"]["files"].items()}
    old_source=archive(raws["SOURCE_BUNDLE.original.zip"],count=26)
    prior=parsed(old_source["source/PROTOCOL.json"])
    checked(old_source["source/PROTOCOL.json"],p["cache_prefix"]["protocol"])
    if (prior["whole_inputs"]!=p["whole_inputs"] or prior["retained_references"]!=p["retained_references"]
            or prior["semantic_sources"]!=p["semantic_sources"]
            or prior["source_files"]!=p["prior_scientific_sources"]):
        raise ValueError("cache original source/input closure")
    for name,q in prior["source_files"].items(): checked(old_source["source/"+name],q)
    members=manifest_archive(raws["RESULTS.original.zip"],"ARTIFACT_MEMBERS.json",count=25)
    for name,q in p["cache_prefix"]["member_pins"].items(): checked(members[name],q)
    result=parsed(members["science/RESULT.json"])
    owner=parsed(raws["OWNER_FINAL.original.json"])
    outer=parsed(raws["EXTERNAL_WAIT4.original.json"])
    process=owner["process"]
    if (owner["status"]!="FAILED" or owner["scientific_status"]!="FAILED"
            or owner["archive"]!={**p["cache_prefix"]["files"]["RESULTS.original.zip"],"members":25}
            or owner["protocol_sha256"]!=p["cache_prefix"]["protocol"]["sha256"]
            or result["protocol_sha256"]!=owner["protocol_sha256"]
            or not all(process[k] for k in ("child_reaped","cleanup_certain","process_group_terminated","scientific_cost_complete"))
            or process["child_exit_code"]!=1 or process["orphan_receipts"]
            or outer["owner_final"]!=pin(raws["OWNER_FINAL.original.json"])
            or outer["request_sha256"]!=owner["request_sha256"]
            or outer["owner_exit_code"]!=1 or outer["qualified"] is not False
            or not all(outer[k] for k in ("owner_reaped","whole_cost_complete","complete_writer_cleanup"))):
        raise ValueError("closed original failed owner and complete external wait4")
    if (result["status"]!="FAILED" or result["progress"]["phase"]!="old_head_barrier"
            or result["progress"]["world"]!=48 or result["progress"]["arm"]!="KEEP"
            or result["error"]!={"message":"complete binary64 word mismatch","type":"ArithmeticError"}
            or any(result["work"].get(k)!=v for k,v in {
                "old_H_worlds_word_equal":1,"semantic_calls_returned":1,
                "semantic_rows_returned":306,"hidden_calls_returned":1,
                "hidden_rows_returned":306,"head_calls_returned":1,"head_rows_returned":306}.items())):
        raise ValueError("exact returned first-world prefix, not a passed old-score barrier")
    store.json("CACHE_ORIGINAL_CLOSED_PREFIX.json",dict(files=p["cache_prefix"]["files"],
        original_status="FAILED",original_source_protocol=p["cache_prefix"]["protocol"],
        admitted_cached_world=48,old_H_word_gate_returned=True,
        cached_raw4_returned_but_old_score_gate_failed=True,
        cached_semantic_rows=306,cached_hidden_rows=306,cached_raw4_rows=306,
        new_model_calls_by_this_admission=0))
    work["cached_prefix_archives_authenticated"]=2
    return members

def profile_gate(members,current,store):
    previous=parsed(members["science/PUBLIC_PROFILE_BEFORE_PRIVATE.json"])
    left={k:previous[k] for k in PROFILE_KEYS}
    right={k:current[k] for k in PROFILE_KEYS}
    store.json("CACHE_NUMERIC_PROFILE_COMPARISON.json",dict(previous=left,current=right,
        compared_fields=list(PROFILE_KEYS),matched=left==right,
        excluded_transport_fields=["numpy_module_path","numpy_package_path","cpu_affinity","mxcsr_hex"],
        exclusion_scope="Relocated wheel path and single CPU ordinal; status flags are not mode bits. No dispatch or numeric binary field is excluded."))
    if left!=right: raise ValueError("cached numeric contract differs; no re-execution or profile fallback")

def decode(members,worlds,heads,store,work):
    import numpy as np
    if len(worlds)!=32 or worlds[0]["index"]!=48: raise ValueError("fixed cached first world")
    binding=parsed(members["science/ORIGINAL_STATE_H_BINDINGS.json"])["worlds"][0]
    if (binding["world_index"]!=48 or binding["states"]!=306
            or binding["state_order_sha256"]!=worlds[0]["graph"]["state_order_sha256"]):
        raise ValueError("cached row order differs")
    prior_heads=parsed(members["science/FIVE_FROZEN_HEADS.json"])["heads"]
    if any(pin(heads[a].tobytes())!=prior_heads[a] for a in heads):
        raise ValueError("cached head196/nonhead input lineage")
    out={}
    for name,member,key,shape in (
        ("X","science/X_48.npz","X",(306,85)),
        ("H","science/H_48.npz","H",(306,49)),
        ("raw4","science/HEAD_48_KEEP.npz","logits",(306,4))):
        bundle=archive(members[member],count=3 if name=="raw4" else 1,total_cap=1<<20,member_cap=1<<20)
        expected={key+".npy"} if name!="raw4" else {"logits.npy","scores.npy","belief.npy"}
        if set(bundle)!=expected: raise ValueError("cached original NPZ member layout")
        work["cached_array_decodes_attempted"]=work.get("cached_array_decodes_attempted",0)+1
        value=np.load(io.BytesIO(bundle[key+".npy"]),allow_pickle=False)
        work["cached_array_decodes_returned"]=work.get("cached_array_decodes_returned",0)+1
        if (type(value) is not np.ndarray or value.dtype!=np.dtype("<f8")
                or value.shape!=shape or not value.flags.c_contiguous or not np.isfinite(value).all()):
            raise ValueError("finite complete cached words")
        out[name]=value
    if (out["H"].tobytes()!=worlds[0]["H"].tobytes()
            or pin(out["H"].tobytes())!=binding["selected_H_words"]):
        raise ArithmeticError("cached H differs from authenticated old H slice")
    store.json("CACHE_WORD_BINDING.json",dict(world=48,rows=306,
        X=pin(out["X"].tobytes()),H=pin(out["H"].tobytes()),raw4=pin(out["raw4"].tobytes()),
        complete_H_word_equal=True,old_scores_accepted=False,
        exp_or_head_reexecution=0,cache_scope="One prior actual returned prefix; no missing-world inference."))
    return out
