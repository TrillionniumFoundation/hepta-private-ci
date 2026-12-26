"""Fixed nine head directions, four actual codecs, and twelve interface refusals."""
from contextlib import contextmanager
from dataclasses import replace
import numpy as np
import natural400_heads as h
import natural400_media as media
import memory_codec as memory
import neural_media_codecs as codec
from natural400_common import owned
from head400_fixtures import H,ATOL,RTOL,observed_integer_values

MODALITIES=("text","image","audio","video")
DIRECTION_NAMES=tuple("head_"+kind+"_"+str(m) for m in range(4) for kind in ("weight","bias"))+("head_features",)
CODEC_NAMES=tuple("codec_visible_"+m for m in MODALITIES)
REFUSAL_NAMES=("feature_f32","feature_shape","feature_nonfinite","feature_range",
 "head_box","different_owner","changed_tape","head_target_keyword",
 "packet_type","changed_memory","head_row_f32","compose_target_keyword")
CASE_NAMES=DIRECTION_NAMES+CODEC_NAMES+REFUSAL_NAMES

@contextmanager
def observed_codecs(meter):
    functions=((memory,"serialize_integers","codec_serialize"),
               (memory,"admit","memory_admit"),(codec,"decode","codec_decode"),
               (memory,"assert_visible","visible_assert"))
    originals=[]
    def wrap(operation,original):
        def call(*args,**kwargs):return meter.call(operation,original,*args,**kwargs)
        return call
    for module,name,operation in functions:
        original=getattr(module,name);originals.append((module,name,original))
        setattr(module,name,wrap(operation,original))
    try:yield
    finally:
        for module,name,original in originals:setattr(module,name,original)

def owner(meter,weights,biases):
    return meter.call("head_owner",h.make_owner,weights,biases)

def objective(meter,tape,cotangents):
    return sum(meter.dot(a,b,"objective") for a,b in zip(tape.outputs,cotangents))

def comparison(meter,rows,name,plus,minus,analytic):
    fd=(plus-minus)/(2*H);error=abs(fd-analytic)
    tolerance=ATOL+RTOL*max(abs(fd),abs(analytic))
    raw=np.array([plus,minus,analytic,fd,error,tolerance],dtype="<f8")
    saved=meter.store.snapshot("direction_return",raw)
    finite=bool(np.isfinite(raw).all());passed=finite and error<=tolerance
    row={"name":name,"kind":"head_vjp_central_difference","h":H,"atol":ATOL,"rtol":RTOL,
         "scale":"max(abs(analytic),abs(finite_difference))",
         "returned_scalars":saved,"finite":finite,"passed":bool(passed)}
    if finite:row.update(plus=plus,minus=minus,analytic=analytic,
                        finite_difference=fd,error=error,tolerance=tolerance)
    meter.store.event("comparison_before_assert",row);rows.append(row)
    if not passed:raise AssertionError("Fixed head derivative failed: "+name)

def positives(meter,f):
    rows=[];meter.case="head_base"
    base=owner(meter,f["weights"],f["biases"])
    tape=meter.call("head_forward",h.forward,base,f["features"])
    bars=meter.call("head_pullback",h.pullback,base,tape,f["cotangents"])
    for m in range(4):
        for kind in ("weight","bias"):
            meter.case="head_"+kind+"_"+str(m)
            key="weights" if kind=="weight" else "biases"
            direction=f["weight_directions" if kind=="weight" else "bias_directions"][m]
            analytic=meter.dot(bars[key][m],direction,"analytic")
            values=[]
            for sign in (1.,-1.):
                weights=list(f["weights"]);biases=list(f["biases"])
                target=weights if kind=="weight" else biases
                target[m]=target[m]+sign*H*direction
                changed=owner(meter,tuple(weights),tuple(biases))
                returned=meter.call("head_forward",h.forward,changed,f["features"])
                values.append(objective(meter,returned,f["cotangents"]))
            comparison(meter,rows,meter.case,*values,analytic)
    meter.case="head_features"
    analytic=meter.dot(bars["features"],f["feature_direction"],"analytic")
    values=[]
    for sign in (1.,-1.):
        returned=meter.call("head_forward",h.forward,base,
                           f["features"]+sign*H*f["feature_direction"])
        values.append(objective(meter,returned,f["cotangents"]))
    comparison(meter,rows,meter.case,*values,analytic)
    return rows,base,tape

def codec_cases(meter,rows,tape):
    meter.phase="codec_input";meter.case="construct_observed"
    values=observed_integer_values()
    meter.store.snapshot("observed_integer_values",values)
    raws=tuple(memory.serialize_integers(m,values[m]) for m in range(4))
    meter.phase="codec_admission";meter.case="admit_observed_packet"
    packet=meter.call("media_admit",media.admit_packet,raws)
    head_rows=tuple(tape.outputs[m][0] for m in range(4))
    meter.phase="codec_composition";meter.case="compose_original_baseline_row0"
    emitted=meter.call("media_compose",media.compose,packet,head_rows)
    meter.store.event("actual_media_return_index",{
        "input":[meter.store.blob(raw) for raw in raws],
        "output":[meter.store.blob(raw) for raw in emitted["payloads"]],
        "extensions":[".utf8.txt",".png",".wav",".avi"],
        "new_serializations_by_this_index":0})
    for m in range(4):
        meter.case=CODEC_NAMES[m]
        current=packet.memories[m];decoded=emitted["decoded"][m]
        valid,actual,message=decoded
        wanted=list(current.values);expected_hidden={}
        for offset in current.missing:
            if m==0:
                # Ordinary Python first-max over the fixed ASCII slice.
                replacement=max(range(33,127),key=lambda i:float(head_rows[m][offset,i]))
            else:
                word=float(head_rows[m][offset])
                replacement=round(32767*word if m==2 else 127.5*(word+1))
            wanted[offset]=replacement;expected_hidden[str(offset)]=replacement
        hidden=set(current.missing)
        checked_visible=sum(1 for i in range(len(current.values)) if i not in hidden)
        visible_ok=valid and len(actual)==len(current.values) and all(
            actual[i]==current.values[i] for i in range(len(current.values)) if i not in hidden)
        generated_ok=valid and tuple(wanted)==actual
        pcm_ok=(m!=2 or (0 not in hidden and current.values[0]==actual[0]==-32768
                         and 1 not in hidden and current.values[1]==actual[1]==32767))
        row={"name":meter.case,"kind":"actual_codec_visible_and_generated_words",
            "mode":m,"valid":valid,"decoder_message":message,
            "visible_compared":checked_visible,"missing_compared":len(current.missing),
            "visible_equal":bool(visible_ok),"complete_generated_words_equal":bool(generated_ok),
            "pcm_extreme_visible_words_preserved":bool(pcm_ok),
            "payload_bytes":len(emitted["payloads"][m]),
            "retained_composition_case":"compose_original_baseline_row0",
            "passed":bool(visible_ok and generated_ok and pcm_ok)}
        meter.store.snapshot("expected_complete_codec_words",tuple(wanted))
        meter.store.event("codec_comparison_before_assert",row);rows.append(row)
        if not row["passed"]:raise AssertionError("Fixed codec check failed: "+meter.case)
    return packet,raws,head_rows

def refusal(meter,rows,name,operation,function,args,kwargs,error_type,message):
    meter.phase="rejection";meter.case=name;captured=None
    try:meter.call(operation,function,*args,**kwargs)
    except BaseException as error:captured=error
    passed=type(captured) is error_type and message in str(captured)
    row={"name":name,"kind":"explicit_interface_refusal",
        "expected_type":error_type.__name__,"expected_message_substring":message,
        "actual_error":None if captured is None else
          {"type":type(captured).__name__,"message":str(captured)},"passed":bool(passed)}
    meter.store.event("refusal_before_assert",row);rows.append(row)
    if not passed:raise AssertionError("Fixed refusal failed: "+name) from captured
    if meter.logging_errors:raise OSError("An actual refusal return was not preserved")

def negatives(meter,f,rows,base,tape,packet,raws,head_rows):
    x=f["features"];cot=f["cotangents"]
    refusal(meter,rows,"feature_f32","head_forward",h.forward,
        (base,x.astype("<f4")),{},ValueError,"full400 readout features requires")
    refusal(meter,rows,"feature_shape","head_forward",h.forward,
        (base,x[:,:15]),{},ValueError,"full400 readout features requires")
    bad=x.copy();bad[0,0]=np.nan
    refusal(meter,rows,"feature_nonfinite","head_forward",h.forward,
        (base,bad),{},ValueError,"full400 readout features requires")
    bad=x.copy();bad[0,0]=1.125
    refusal(meter,rows,"feature_range","head_forward",h.forward,
        (base,bad),{},ValueError,"Complete-state readout range exceeded")
    weights=list(f["weights"]);weights[0]=weights[0].copy();weights[0][0,0]=4.25
    refusal(meter,rows,"head_box","head_owner",h.make_owner,
        (tuple(weights),f["biases"]),{},ValueError,"Head parameter box exceeded")
    meter.phase="rejection_setup";meter.case="different_owner_setup"
    biases=list(f["biases"]);biases[0]=biases[0].copy();biases[0][0]+=.001
    other=owner(meter,f["weights"],tuple(biases))
    refusal(meter,rows,"different_owner","head_pullback",h.pullback,
        (other,tape,cot),{},ValueError,"Head tape owner differs")
    outputs=list(tape.outputs);outputs[1]=outputs[1].copy();outputs[1][0,0]+=.001
    damaged=replace(tape,outputs=tuple(owned(a) for a in outputs))
    refusal(meter,rows,"changed_tape","head_pullback",h.pullback,
        (base,damaged,cot),{},ValueError,"Head tape words changed")
    refusal(meter,rows,"head_target_keyword","head_forward",h.forward,
        (base,x),{"target":None},TypeError,"unexpected keyword argument 'target'")
    refusal(meter,rows,"packet_type","media_admit",media.admit_packet,
        (list(raws),),{},ValueError,"Four explicit observed payloads required")
    memories=list(packet.memories);changed=list(memories[1].values)
    changed[0]=(changed[0]+1)%256
    memories[1]=replace(memories[1],values=tuple(changed))
    broken=replace(packet,memories=tuple(memories))
    refusal(meter,rows,"changed_memory","media_compose",media.compose,
        (broken,head_rows),{},ValueError,"Input packet words changed")
    bad_rows=(head_rows[0].astype("<f4"),)+head_rows[1:]
    refusal(meter,rows,"head_row_f32","media_compose",media.compose,
        (packet,bad_rows),{},ValueError,"complete head row requires")
    refusal(meter,rows,"compose_target_keyword","media_compose",media.compose,
        (packet,head_rows),{"target":None},TypeError,"unexpected keyword argument 'target'")

EXPECTED={
 "positive":{"head_owner":17,"head_forward":19,"head_pullback":1},
 "codec_input":{"codec_serialize":4},
 "codec_admission":{"media_admit":1,"memory_admit":4,"codec_decode":4},
 "codec_composition":{"media_compose":1,"codec_serialize":4,"codec_decode":4,"visible_assert":4},
 "rejection_setup":{"head_owner":1},
 "rejection":{"head_forward":5,"head_owner":1,"head_pullback":2,"media_admit":1,"media_compose":3}}

def run(meter,fixture):
    rows,base,tape=positives(meter,fixture)
    with observed_codecs(meter):
        packet,raws,head_rows=codec_cases(meter,rows,tape)
        negatives(meter,fixture,rows,base,tape,packet,raws,head_rows)
    expected={}
    for phase,operations in EXPECTED.items():
        for name,n in operations.items():
            expected[phase+":"+name]={"requested":n,"attempted":n,
                "returned":0 if phase=="rejection" else n,
                "failed":n if phase=="rejection" else 0}
    arithmetic={"objective_dot_attempted":72,"objective_dot_completed":72,
                "analytic_dot_attempted":9,"analytic_dot_completed":9}
    actual=meter.record()
    meter.store.event("all_counts_before_assert",{"actual":actual,"expected_calls":expected,
        "expected_arithmetic":arithmetic,"case_names":[r["name"] for r in rows],
        "expected_case_names":list(CASE_NAMES)})
    if actual["calls"]!=expected or actual["arithmetic"]!=arithmetic or actual["logging_errors"]:
        raise AssertionError("Actual fixed head/codec/refusal accounting differs")
    if [r["name"] for r in rows]!=list(CASE_NAMES) or not all(r["passed"] for r in rows):
        raise AssertionError("Fixed 25-case order/outcome differs")
    return {"schema":"hepta.natural400.head-codec-qualification.v1","passed":True,
        "fixed_cases":25,"directional_checks":9,"codec_checks":4,"explicit_refusals":12,
        "case_names":list(CASE_NAMES),"cases":rows,"actual_counts":actual,
        "head_parameter_words":812736,"head_batch":2,"codec_observed_packets":1,
        "codec_head_row":0,"actual_complete_head_forward_returns":19,
        "actual_head_pullback_returns":1,"actual_media_compose_returns":1,
        "actual_serialize_returns":8,"actual_decode_returns":8,
        "actual_supervised_target_reads":0,"old_bank_reads":0,"foundation_encoder_calls":0,
        "parameter_updates":0,"qvi_rollouts":0,"rust_executions":0,"hia_calls":0,
        "actual_reward_calls":0,"soft_codec_derivative_claimed":False,
        "scope":"Fixed synthetic heads plus one target-free observed four-modality packet. This is not natural-data training, a CE/NDU objective result, or a codec derivative theorem.",
        "identity_scope":"Content seals, not instance uniqueness or secret authentication.",
        "timing_scope":"Actual instrumented qualification CPU/wall including complete originals; no latency claim."}
