"""Fixed fit-only stop-conditioned readouts and a nine-target risk critic.
No filesystem, model, native Owner, RNG, exp or log. F64 is a proposal profile.
The old paid point/head work is neither replaced nor discounted here.
"""
import hashlib
import math
import struct
import numpy as np

MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
CONTRACT_SHA = "98ad135805ef847217c1343af8138694aa6c438fb91f610b13d4ee4fff319479"
STOPS = (4, 6, 8)
MENU = ((8, 4), (6, 6), (4, 8))
STOP_INDEX = ((2, 0), (1, 1), (0, 2))
HEAD_MAGIC, HEAD_BYTES = b"PNPSH001", 14168
RISK_MAGIC, RISK_BYTES = b"PNPSR001", 17104
FLOOR = 1e-6
CAPS = dict(feature_calls=5376, feature_F32_divisions=129024,
    feature_F32_to_F64=258048, head_predictions=3840, head_prediction_returns=3840,
    head_standardization_subtractions=184320, head_standardization_divisions=184320,
    head_multiplies=1843200, head_additions=1843200, head_class_comparisons=34560,
    risk_predictions=384, risk_prediction_returns=384, risk_F32_to_F64=73728,
    risk_standardization_subtractions=73728,
    risk_standardization_divisions=73728, risk_multiplies=663552,
    risk_additions=663552, controller_calls=384,
    controller_clip_bound_checks=6912, controller_risk_comparisons=2304,
    controller_moment_comparisons=768)

def need(ok, name):
    if not ok:
        raise ValueError(name)

def fresh_work():
    return {k: 0 for k in CAPS}

def charge(work, key, count):
    """Reserve before arithmetic; successful predictions have separate return counts.
    Clip checks reserve two comparison slots even when a branch uses only one.
    """
    need(type(work) is dict and key in CAPS and
         type(count) is int and count >= 0 and
         type(work.get(key)) is int and 0 <= work[key] <= CAPS[key]-count,
         "bounded_readout_arithmetic:"+key)
    work[key] += count

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def digest(value):
    need(type(value) is str and len(value)==64 and
         all(c in "0123456789abcdef" for c in value) and int(value,16)!=0,
         "complete_nonzero_digest")
    return bytes.fromhex(value)

def array(value, shape, dtype):
    need(type(value) is np.ndarray and value.shape==shape and
         value.dtype==np.dtype(dtype) and value.flags.c_contiguous,
         "fixed_readout_array_shape_dtype")
    return value

def state_feature(raw_words, work):
    """Exact original feature definition: binary32(sum/8), then binary32 last.
    Division by eight is exact in binary64 before one binary32 rounding, including
    subnormal ties. This does not change the denominator to the stopping time.
    """
    need(type(raw_words) in (list,tuple) and len(raw_words)==48 and
         all(type(w) is int and 0<=w<2**32 and ((w>>23)&255)!=255 for w in raw_words),
         "48_finite_sum_last_F32_words")
    charge(work,"feature_calls",1)
    charge(work,"feature_F32_divisions",24)
    charge(work,"feature_F32_to_F64",48)
    values=struct.unpack("<48f",struct.pack("<48I",*raw_words))
    sums=[float(struct.unpack("<f",struct.pack("<f",x/8.0))[0]) for x in values[:24]]
    result=sums+[float(x) for x in values[24:]]
    need(all(math.isfinite(x) for x in result),"finite_original_feature")
    return result

def _ridge(x, target, checkpoint, work):
    """One fixed lambda=1 normal-equation solve, intercept unpenalized.
    Logical dot-product terms are reservations, not measured BLAS instructions.
    """
    need(callable(checkpoint) and type(work) is dict and not work,
         "one_fresh_ridge_work")
    n,p=x.shape; outputs=target.shape[1];d=p+1
    need(x.dtype==target.dtype==np.dtype("<f8") and target.shape[0]==n and
         n>0 and p>0 and bool(np.isfinite(x).all()) and
         bool(np.isfinite(target).all()),"finite_ridge_inputs")
    work.update(rows=n,features=p,targets=outputs,attempts=0,returns=0,
        mean_calls=0,std_calls=0,normal_equation_dot_terms_reserved=0,
        residual_dot_terms_reserved=0,completed=False)
    checkpoint()
    work["mean_calls"]+=1;mean=x.mean(axis=0)
    work["std_calls"]+=1;scale=np.maximum(x.std(axis=0,ddof=0),FLOOR)
    z=(x-mean)/scale
    design=np.concatenate((z,np.ones((n,1),dtype="<f8")),axis=1)
    work["normal_equation_dot_terms_reserved"]=n*d*d+n*d*outputs
    gram=design.T@design
    gram[np.arange(p),np.arange(p)]+=1.0
    rhs=design.T@target
    need(bool(np.isfinite(gram).all()) and bool(np.isfinite(rhs).all()),
         "finite_readout_normal_equations")
    checkpoint();work["attempts"]+=1
    solution=np.linalg.solve(gram,rhs)
    work["returns"]+=1
    need(solution.shape==(d,outputs) and bool(np.isfinite(solution).all()),
         "finite_readout_solution")
    work["residual_dot_terms_reserved"]=d*d*outputs
    residual=float(np.max(np.abs(gram@solution-rhs)))
    need(math.isfinite(residual),"finite_readout_residual")
    checkpoint();work["completed"]=True
    return (np.ascontiguousarray(mean,dtype="<f8"),
            np.ascontiguousarray(scale,dtype="<f8"),
            np.ascontiguousarray(solution.T,dtype="<f8"),residual)

def fit_heads(state_words, labels, data_sha, checkpoint, arithmetic, work):
    """Only original fit digits 0..511. No calibration/test argument or search."""
    array(state_words,(512,3,48),"<u4");array(labels,(512,),"u1")
    need(bool((labels<=9).all()) and type(work) is dict and not work,
         "fixed_512_decoder_training_digits")
    data=digest(data_sha);work.update(stops=[],completed=False)
    target=np.zeros((512,10),dtype="<f8")
    target[np.arange(512),labels]=1.0
    payload=[];reports=[]
    for a,k in enumerate(STOPS):
        checkpoint();entry=dict(stop=k,ridge={});work["stops"].append(entry)
        x=np.asarray([state_feature(state_words[i,a].tolist(),arithmetic)
                      for i in range(512)],dtype="<f8")
        mean,scale,weights,residual=_ridge(x,target,checkpoint,entry["ridge"])
        payload.extend((mean.tobytes(),scale.tobytes(),weights.tobytes()))
        reports.append(dict(stop=k,training_digits=512,feature_width=48,
            feature="F32(sum/8), last; then binary64 normalization",
            residual_max=residual,normalization_min_scale=float(scale.min()),
            training_state_words=pin(state_words[:,a].copy(order="C").tobytes())))
    raw=HEAD_MAGIC+digest(MODEL_SHA)+data+digest(CONTRACT_SHA)+b"".join(payload)
    need(len(raw)==HEAD_BYTES,"fixed_three_head_wire_bytes")
    report=dict(schema="hepta.pen-pair.stop-readout-fit.v1",artifact=pin(raw),
        model_sha256=MODEL_SHA,data_receipt_sha256=data_sha,contract_sha256=CONTRACT_SHA,
        original_fit_pair_range=[0,256],train_digits=512,stops=reports,
        labels_payload=pin(labels.tobytes()),lambda_value=1,
        intercept_penalized=False,head_refit_after_freeze=False,
        score_dtype="binary64 separate multiply/add; lowest-index argmax",
        original_F32_model_head_changed=False,calibration_or_test_used_to_fit=False,
        residual_is_quality_certificate=False)
    work["completed"]=True
    return raw,report

class StopHeads:
    def __init__(self,raw,data_sha):
        need(type(raw) is bytes and len(raw)==HEAD_BYTES and raw[:8]==HEAD_MAGIC and
             raw[8:40]==digest(MODEL_SHA) and raw[40:72]==digest(data_sha) and
             raw[72:104]==digest(CONTRACT_SHA),"bound_three_head_artifact")
        self.pin=pin(raw);self.data_sha=data_sha
        values=struct.unpack("<1758d",raw[104:])
        need(all(math.isfinite(x) for x in values),"finite_three_head_parameters")
        self.blocks=[]
        for a in range(3):
            b=values[a*586:(a+1)*586]
            need(all(x>=FLOOR for x in b[48:96]),"positive_head_scales")
            self.blocks.append((b[:48],b[48:96],b[96:]))

    def predict(self,stop,words,work):
        need(type(stop) is int and stop in STOPS,"one_fixed_stop_head")
        charge(work,"head_predictions",1)
        x=state_feature(words,work);mean,scale,weights=self.blocks[STOPS.index(stop)]
        charge(work,"head_standardization_subtractions",48)
        charge(work,"head_standardization_divisions",48)
        z=[(x[i]-mean[i])/scale[i] for i in range(48)]
        need(all(math.isfinite(v) for v in z),"finite_head_normalized_features")
        scores=[]
        for c in range(10):
            w=weights[c*49:(c+1)*49];value=w[48]
            for j in range(48):
                charge(work,"head_multiplies",1);term=w[j]*z[j]
                charge(work,"head_additions",1);value+=term
            need(math.isfinite(value),"finite_new_head_score")
            scores.append(value)
        best=0
        for c in range(1,10):
            charge(work,"head_class_comparisons",1)
            if scores[c]>scores[best]:best=c
        charge(work,"head_prediction_returns",1)
        return best,[struct.pack("<d",v).hex() for v in scores]

def target_values(words):
    need(type(words) is list and len(words)==3 and
         all(type(w) is str and len(w)==16 and
             all(c in "0123456789abcdef" for c in w) for w in words),
         "three_original_F64_target_words")
    values=[struct.unpack("<d",bytes.fromhex(w))[0] for w in words]
    need(all(math.isfinite(x) for x in values) and values[0]==1.0 and
         0<values[2]<values[1]<1,"ordered_original_training_atoms")
    return values

def risk_targets(classes, labels, target_words):
    """Targets use the permanently frozen heads, not a cross-fit surrogate."""
    array(classes,(256,3,2),"u1");array(labels,(256,2),"u1")
    need(bool((classes<=9).all()) and bool((labels<=9).all()),"risk_target_class_range")
    values=target_values(target_words);target=np.empty((256,9),dtype="<f8")
    for i in range(256):
        for a in range(3):
            left=int(classes[i,a,0]!=labels[i,0]);right=int(classes[i,a,1]!=labels[i,1])
            target[i,a*3:a*3+3]=[values[2-left-right],float(left),float(right)]
    return target

def fit_risk(common_words, classes, labels, target_words, head_pin, data_sha,
             checkpoint, work):
    array(common_words,(256,192),"<u4")
    need(type(work) is dict and not work and type(head_pin) is dict and
         set(head_pin)=={"bytes","sha256"} and head_pin["bytes"]==HEAD_BYTES,
         "one_frozen_head_and_risk_fit")
    work.update(ridge={},feature_F32_to_F64_reserved=256*192,
        target_class_comparisons_reserved=256*3*2,target_assignments_reserved=256*9,
        completed=False)
    target=risk_targets(classes,labels,target_words)
    x=common_words.view("<f4").astype("<f8")
    mean,scale,weights,residual=_ridge(x,target,checkpoint,work["ridge"])
    raw=(RISK_MAGIC+digest(MODEL_SHA)+digest(data_sha)+digest(head_pin["sha256"])+
         digest(CONTRACT_SHA)+mean.tobytes()+scale.tobytes()+weights.tobytes())
    need(len(raw)==RISK_BYTES,"fixed_risk_wire_bytes")
    report=dict(schema="hepta.pen-pair.frozen-head-risk-fit.v1",artifact=pin(raw),
        head=head_pin,model_sha256=MODEL_SHA,data_receipt_sha256=data_sha,
        contract_sha256=CONTRACT_SHA,original_fit_pair_range=[256,512],
        pairs=256,feature_width=192,output_width=9,lambda_value=1,
        intercept_penalized=False,targets_by_action=["joint_moment","left_error","right_error"],
        target_words=target_words,target_payload=pin(target.tobytes()),
        features_payload=pin(common_words.tobytes()),labels_payload=pin(labels.tobytes()),
        residual_max=residual,calibration_or_test_used_to_fit=False,
        target_decoder_refit=False,risk_is_confidence_upper_bound=False)
    work["completed"]=True
    return raw,report

class RiskCritic:
    def __init__(self,raw,head_pin,data_sha,target_words):
        need(type(head_pin) is dict and set(head_pin)=={"bytes","sha256"} and
             head_pin["bytes"]==HEAD_BYTES,"complete_frozen_head_pin")
        need(type(raw) is bytes and len(raw)==RISK_BYTES and raw[:8]==RISK_MAGIC and
             raw[8:40]==digest(MODEL_SHA) and raw[40:72]==digest(data_sha) and
             raw[72:104]==digest(head_pin["sha256"]) and raw[104:136]==digest(CONTRACT_SHA),
             "same_final_head_risk_artifact")
        values=struct.unpack("<2121d",raw[136:])
        need(all(math.isfinite(x) for x in values) and
             all(x>=FLOOR for x in values[192:384]),"finite_risk_parameters")
        self.mean,self.scale,self.weights=values[:192],values[192:384],values[384:]
        self.minimum=target_values(target_words)[2];self.pin=pin(raw)

    def predict(self,common_words,work):
        need(type(common_words) in (list,tuple) and len(common_words)==192 and
             all(type(w) is int and 0<=w<2**32 and ((w>>23)&255)!=255
                 for w in common_words),"finite_observed_common4_state")
        charge(work,"risk_predictions",1)
        charge(work,"risk_F32_to_F64",192)
        charge(work,"risk_standardization_subtractions",192)
        charge(work,"risk_standardization_divisions",192)
        x=struct.unpack("<192f",struct.pack("<192I",*common_words))
        z=[(float(x[i])-self.mean[i])/self.scale[i] for i in range(192)]
        need(all(math.isfinite(v) for v in z),"finite_risk_normalized_features")
        scores=[]
        for a in range(9):
            w=self.weights[a*193:(a+1)*193];value=w[192]
            for j in range(192):
                charge(work,"risk_multiplies",1);term=w[j]*z[j]
                charge(work,"risk_additions",1);value+=term
            need(math.isfinite(value),"finite_risk_prediction")
            scores.append(value)
        selected,clipped,feasible=choose(scores,self.minimum,work)
        charge(work,"risk_prediction_returns",1)
        return dict(selected=selected,raw_score_words=[struct.pack("<d",x).hex() for x in scores],
            clipped_score_words=[struct.pack("<d",x).hex() for x in clipped],
            estimated_feasible_actions=feasible,certified_risk=False)

def choose(scores,minimum,work):
    need(type(scores) in (list,tuple) and len(scores)==9 and
         all(type(x) is float and math.isfinite(x) for x in scores) and
         type(minimum) is float and 0<minimum<1,"finite_nine_risk_scores")
    charge(work,"controller_calls",1)
    clipped=[]
    for i,value in enumerate(scores):
        low=minimum if i%3==0 else 0.0
        charge(work,"controller_clip_bound_checks",2)
        clipped.append(low if value<low else 1.0 if value>1.0 else value)
    feasible=[]
    for a in range(3):
        charge(work,"controller_risk_comparisons",2)
        left=clipped[3*a+1]<=clipped[7]
        right=clipped[3*a+2]<=clipped[8]
        if left and right:feasible.append(a)
    need(2 in feasible,"estimated_baseline_self_feasible")
    best=feasible[0]
    for a in feasible[1:]:
        charge(work,"controller_moment_comparisons",1)
        if clipped[3*a]<clipped[3*best]:best=a
    return best,clipped,feasible

def paired_classes(digit_classes):
    need(type(digit_classes) is np.ndarray and digit_classes.ndim==2 and
         digit_classes.shape[1]==3 and digit_classes.shape[0]%2==0 and
         digit_classes.dtype==np.dtype("u1") and bool((digit_classes<=9).all()),
         "three_stop_digit_classes")
    n=digit_classes.shape[0]//2;paired=digit_classes.reshape(n,2,3)
    out=np.empty((n,3,2),dtype="u1")
    for a,(left,right) in enumerate(STOP_INDEX):
        out[:,a,0]=paired[:,0,left];out[:,a,1]=paired[:,1,right]
    return out
