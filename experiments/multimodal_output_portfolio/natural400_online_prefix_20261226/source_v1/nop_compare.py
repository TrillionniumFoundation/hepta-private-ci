"""Only retained word/byte comparisons; no model, target or codec calls."""
import hashlib
import math
import numpy as np
import qvi_batch as q
import natural400_core as core
from nop_online import Inference

def word(actual,expected,label):
    if type(actual) is not np.ndarray or type(expected) is not np.ndarray:
        raise TypeError("Exact ndarray comparison: "+label)
    a,b=actual.tobytes(order="C"),expected.tobytes(order="C")
    shape=actual.shape==expected.shape;dtype=actual.dtype==expected.dtype
    finite=None;error=None
    if shape and dtype and actual.dtype.kind in "fc":
        finite=np.isfinite(actual)&np.isfinite(expected)
        if np.any(finite):
            difference=np.abs(actual[finite]-expected[finite])
            scale=np.maximum(1.,np.maximum(np.abs(actual[finite]),np.abs(expected[finite])))
            error=float(np.max(difference/scale))
    return {"label":label,"actual_shape":tuple(actual.shape),
        "expected_shape":tuple(expected.shape),"actual_dtype":actual.dtype.str,
        "expected_dtype":expected.dtype.str,"words":int(actual.size),
        "actual_c_sha256":hashlib.sha256(a).hexdigest(),
        "expected_c_sha256":hashlib.sha256(b).hexdigest(),
        "exact":shape and dtype and a==b,"max_scaled_finite_error":error}

def state_rows(actual,expected,label):
    if type(actual) is not q.State or type(expected) is not q.State:
        raise TypeError("Exact carried states")
    return [word(a,b,label+"."+name) for name,a,b in
            zip(("boundary","active","age","escape"),actual.arrays(),expected.arrays())]

def compare(actual,reference,emissions,expected_path):
    if type(actual) is not Inference or type(reference) is not core.Tree:
        raise TypeError("Exact actual prefix and fresh reference")
    if len(reference.packets)!=1 or actual.static!=reference.static:
        raise ValueError("Same N=1 static/dynamic reference")
    expected=reference.nodes[expected_path]
    rows=[word(actual.input_tape.output,reference.input_tape.output,"encoded5")]
    flags={
        "path":actual.history==expected_path,
        "owner":actual.owner_identity==reference.owner.identity,
        "kernel":actual.kernel_identity==reference.kernel.source_id,
        "packet":actual.packet_identity==reference.packets[0].identity,
        "input_tape":actual.input_tape.identity==reference.input_tape.identity,
        "visit_count":len(actual.visits)==len(expected_path)+1,
        "used_all_fixed_draws":actual.used_uniforms==len(actual.uniforms),
        "terminal_head_identity":actual.terminal.head_tape.identity==expected.head_tape.identity,
        "terminal_readout_identity":actual.terminal.readout_tape.identity==expected.readout_tape.identity}
    for ordinal,visit in enumerate(actual.visits):
        path=expected_path[:ordinal]
        node=reference.nodes[path]
        label="visit_%d"%ordinal
        flags[label+"_history"]=visit.history==path and visit.depth==ordinal
        flags[label+"_state_identity"]=visit.state_identity==node.state_identity
        rows.extend(state_rows(visit.state,node.state,label))
        original=(node.actor_features,node.actor_logits,node.soft_policy,node.policy,node.log_policy)
        rows.extend(word(a,b,label+"."+name) for name,a,b in
                    zip(("actor_features","actor_logits","soft_policy","policy","log_policy"),
                        visit.actor_return,original))
        terminal=ordinal==len(expected_path)
        flags[label+"_chosen_action"]=visit.actor_choice["selected"]==(0 if terminal else expected_path[ordinal][0])
        if terminal:
            flags[label+"_terminal_only"]=all(x is None for x in
                (visit.signal,visit.signal_choice,visit.driven,visit.trace))
            continue
        action,sign=expected_path[ordinal];edge=(action,sign)
        signal=node.signals[action];trace=node.segments[edge]
        flags[label+"_signal_owner"]=visit.signal.owner is reference.kernel
        flags[label+"_signal_action"]=visit.signal.action==action
        flags[label+"_signal_choice"]=visit.signal_choice["selected"]==(0 if sign==-1 else 1)
        rows.extend((word(visit.signal.raw,signal.raw,label+".signal_raw"),
                     word(visit.signal.probability_plus,signal.probability_plus,label+".signal_plus"),
                     word(visit.driven["offset"],reference.offsets[edge],label+".offset"),
                     word(visit.driven["driven"],node.segment_inputs[edge],label+".driven"),
                     word(visit.trace.parameters,trace.parameters,label+".trace_parameters"),
                     word(visit.trace.inputs,trace.inputs,label+".trace_inputs")))
        rows.extend(state_rows(visit.trace.initial,trace.initial,label+".trace_initial"))
        flags[label+"_sixteen_ticks"]=len(visit.trace.steps)==len(trace.steps)==16
        flags[label+"_trace_identity"]=core.trace_id(visit.trace)==node.segment_identities[edge]
        for tick,(a,b) in enumerate(zip(visit.trace.steps,trace.steps)):
            prefix=label+".tick_%02d"%tick
            rows.extend(state_rows(a.state,b.state,prefix+".state"))
            for name in ("observations","drive","target","velocity","events"):
                rows.append(word(getattr(a,name),getattr(b,name),prefix+"."+name))
    rows.append(word(actual.terminal.readout_tape.output,expected.readout_tape.output,"terminal.readout16"))
    rows.append(word(actual.terminal.head_tape.features,expected.head_tape.features,"terminal.head_features"))
    for mode,(a,b) in enumerate(zip(actual.terminal.head_tape.raws,expected.head_tape.raws)):
        rows.append(word(a,b,"terminal.raw_%d"%mode))
    for mode,(a,b) in enumerate(zip(actual.terminal.head_tape.outputs,expected.head_tape.outputs)):
        rows.append(word(a,b,"terminal.output_%d"%mode))
    original=emissions[expected_path][0];bytes_rows=[]
    for mode,(a,b) in enumerate(zip(actual.emitted["payloads"],original["payloads"])):
        bytes_rows.append({"mode":mode,"actual_bytes":len(a),"expected_bytes":len(b),
            "actual_sha256":hashlib.sha256(a).hexdigest(),"expected_sha256":hashlib.sha256(b).hexdigest(),
            "exact":a==b})
    flags["four_hard_payloads"]=len(bytes_rows)==4
    flags["decoded_integers"]=actual.emitted["decoded"]==original["decoded"]
    flags["visible_metadata"]=actual.emitted["visible"]==original["visible"]
    flags["zero_target_access"]=actual.emitted["target_accesses"]==0
    flags["four_complete_heads"]=actual.emitted["complete_heads_consumed"]==4
    flags["tariff"]=actual.declared_cost["declared_path_units"]==core.work(len(expected_path),reference.static)
    flags["ticks"]=actual.declared_cost["actual_qvi_ticks"]==16*len(expected_path)
    return {"path":expected_path,"static":actual.static,"word_comparisons":tuple(rows),
        "hard_payloads":tuple(bytes_rows),"flags":flags,
        "compared_words":sum(row["words"] for row in rows),
        "passed":all(flags.values()) and all(row["exact"] for row in rows)
                 and all(row["exact"] for row in bytes_rows),
        "comparison_is_new_N1_reference_not_retained_N8":True,
        "new_physical_or_codec_calls":0}
