"""Unexecuted V2 scientific core. Saved B-only data; no I/O, model, Owner,
RNG, exp/log or native execution. Three permanent domains, one candidate.
The caller must verify source/runtime/input identity and supply durable freeze.
This wire version is deliberately incompatible with PNPDS001 / PNPDY001.
"""
import hashlib
import math
import struct
from fractions import Fraction
import numpy as np
import pen_stop_readout as parent
from pen_constrained_backoff import gate

CONTRACT_SHA = "bae8472683abdc87c982daa567adc42b10c2b6abeaf640e32d6e310d2d386685"
MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
HEAD_SHA = "6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27"
DATA_SHA = "8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85"
TARGET_WORDS = ("000000000000f03f","25f494c08503b53f","76530de03f997b3f")
ATOMS = tuple(Fraction.from_float(struct.unpack("<d",bytes.fromhex(w))[0])
              for w in TARGET_WORDS)
Q = 1 << 52
STAGES = (44,64,46)
PARAMETERS, STAGE_BYTES, BUNDLE_BYTES = 2248, 18152, 54112
INPUT_PINS = {
    "features": {
        "44": {"bytes":458752,"sha256":"8df5e6743f3172722db8a18b4580ce80ffccfbbeae46a5d30a5fb0c8c0272851"},
        "46": {"bytes":458752,"sha256":"aa5fc63b9c619b4a2be496a42b0cd91d5a7f9b3564bef3b7182bb84975f24b4f"},
        "64": {"bytes":458752,"sha256":"365dc16f7309be6d0a36fd7395edce68a948783fd4116199cbb7f73073bea71e"}},
    "train_classes":{"bytes":1152,"sha256":"13ce9c876a202c796c50b3937cc1bdc482ded51e9b96e7281be9f68e253264ef"},
    "train_labels":{"bytes":384,"sha256":"1e6e5c187cd3c86554ebc2cfc3f9b2b99e7d3cb24891f94582c877196b0bcd49"},
    "validation_classes":{"bytes":384,"sha256":"064a2180c3ed6c7cfdbfa0fb28d5acf9954021ede7caacfc120df86cebcf28fd"},
    "validation_labels":{"bytes":128,"sha256":"e883f5cd113c52325494b8d936788bd2460dc105729680e3ce3d6bc676b6e1f4"}}
CAPS = dict(predictions=512, prediction_returns=512,
    subtractions=114688, divisions=114688, multiplies=917504, additions=917504,
    simplex_attempts=1024, simplex_returns=1024, fraction_conversions=4096,
    fraction_ops=100000, fraction_comparisons=80000, q52_assignments=4096,
    integer_increments=3072, stage_loads=24, parameter_words_checked=53952,
    artifact_bytes_checked=500000, decision_calls=512)
need = parent.need

def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def fresh_work():
    out={k:0 for k in CAPS}
    out.update(prediction_prefix=None,projection_prefix=None)
    return out

def charge(work,key,n=1):
    need(type(n) is int and n>=0 and key in CAPS and
         type(work.get(key)) is int and 0<=work[key]<=CAPS[key]-n,
         "joint_v2_operation_cap:"+key)
    work[key]+=n

def bounded(x):
    need(type(x) is Fraction and x.denominator>0 and
         abs(x.numerator).bit_length()<=1200 and x.denominator.bit_length()<=1200,
         "joint_v2_exact_fraction_bits")
    return x

def add(a,b,w):
    charge(w,"fraction_ops");return bounded(bounded(a)+bounded(b))

def sub(a,b,w):
    charge(w,"fraction_ops");return bounded(bounded(a)-bounded(b))

def mul(a,b,w):
    charge(w,"fraction_ops");return bounded(bounded(a)*bounded(b))

def div(a,b,w):
    charge(w,"fraction_ops")
    need(type(b) is Fraction and b.numerator!=0,"nonzero_joint_divisor")
    return bounded(bounded(a)/bounded(b))

def compare(a,b,w):
    charge(w,"fraction_comparisons");bounded(a);bounded(b)
    # Intermediate products are at most2400 bits; subtraction at most2401.
    x=a.numerator*b.denominator-b.numerator*a.denominator
    return (x>0)-(x<0)

def descending(values,w):
    """Four elements maximum. Stable cell order is the tie rule."""
    need(len(values)==4,"four_cells")
    answer=[]
    for index,value in enumerate(values):
        j=len(answer)
        while j:
            relation=compare(value,answer[j-1][1],w)
            if relation<=0:
                break
            j-=1
        answer.insert(j,(index,value))
    return answer

def simplex_q52(scores,work):
    """Exact Euclidean projection of supplied F64 numbers, then largest
    remainder integer quantization. No independently clipped marginals.
    """
    need(type(scores) in (list,tuple) and len(scores)==4 and
         all(type(v) is float and math.isfinite(v) and abs(v)<=2.0**64 for v in scores),
         "four_bounded_finite_F64_scores")
    prefix=dict(raw_words=[struct.pack("<d",v).hex() for v in scores],
                masses=None,complete=False)
    work["projection_prefix"]=prefix;charge(work,"simplex_attempts")
    values=[]
    for v in scores:
        charge(work,"fraction_conversions")
        values.append(bounded(Fraction.from_float(v)))
    ordered=descending(values,work)
    total=Fraction(0);theta=None
    for rank,(_,value) in enumerate(ordered,1):
        total=add(total,value,work)
        proposed=div(sub(total,Fraction(1),work),Fraction(rank),work)
        if compare(value,proposed,work)>0:
            theta=proposed
    need(theta is not None,"nonempty_simplex_active_set")
    projected=[]
    for value in values:
        candidate=sub(value,theta,work)
        projected.append(candidate if compare(candidate,Fraction(0),work)>0 else Fraction(0))
    total=Fraction(0)
    for value in projected:
        total=add(total,value,work)
    need(compare(total,Fraction(1),work)==0,"exact_projected_unit_mass")
    masses=[];remainders=[]
    for value in projected:
        scaled=mul(value,Fraction(Q),work)
        count=scaled.numerator//scaled.denominator
        charge(work,"q52_assignments")
        masses.append(count)
        remainders.append(sub(scaled,Fraction(count),work))
    remaining=Q-sum(masses)
    need(0<=remaining<=3,"bounded_largest_remainder")
    order=descending(remainders,work)
    for j in range(remaining):
        charge(work,"integer_increments");masses[order[j][0]]+=1
    need(all(type(n) is int and 0<=n<=Q for n in masses) and sum(masses)==Q,
         "nonnegative_exact_Q52_mass")
    for value,n in zip(projected,masses):
        need(compare(abs(sub(Fraction(n,Q),value,work)),Fraction(1,Q),work)<0,
             "strict_coordinate_quantization_bound")
    prefix.update(masses=masses,complete=True);charge(work,"simplex_returns")
    return tuple(masses)

def law_values(masses,work):
    need(type(masses) in (tuple,list) and len(masses)==4 and
         all(type(n) is int and 0<=n<=Q for n in masses) and sum(masses)==Q,
         "one_actual_quantized_joint_law")
    p=[Fraction(n,Q) for n in masses] # order00,10,01,11
    moment=add(add(mul(ATOMS[2],p[0],work),
                   mul(ATOMS[1],add(p[1],p[2],work),work),work),p[3],work)
    return moment,add(p[1],p[3],work),add(p[2],p[3],work)

def choose(left,right,work):
    charge(work,"decision_calls")
    lv=law_values(left,work);rv=law_values(right,work)
    safe_left=(compare(lv[1],rv[1],work)<=0 and compare(lv[2],rv[2],work)<=0)
    side=0 if safe_left and compare(lv[0],rv[0],work)<0 else 1
    return side,lv,rv

def route(first,second):
    need(type(first) is type(second) is int and first in (0,1) and second in (0,1),
         "fixed_two_binary_actions")
    return second if first==0 else 1+second

def header(magic):
    need(magic in (b"PNPJS002",b"PNPJY002"),"new_joint_wire_magic")
    return (magic+bytes.fromhex(MODEL_SHA)+bytes.fromhex(HEAD_SHA)+
            bytes.fromhex(DATA_SHA)+bytes.fromhex(CONTRACT_SHA)+
            b"".join(bytes.fromhex(w) for w in TARGET_WORDS))

class Stage:
    def __init__(self,raw,expected_stage,work):
        need(type(raw) is bytes and type(expected_stage) is int,"typed_joint_stage_input")
        charge(work,"stage_loads");charge(work,"artifact_bytes_checked",len(raw))
        need(len(raw)==STAGE_BYTES and expected_stage in STAGES
             and raw[:160]==header(b"PNPJS002") and
             struct.unpack("<Q",raw[160:168])[0]==expected_stage,"exact_joint_stage_identity")
        values=struct.unpack("<2248d",raw[168:])
        charge(work,"parameter_words_checked",2248)
        need(all(math.isfinite(x) for x in values) and
             all(x>=parent.FLOOR for x in values[224:448]),"finite_joint_stage_parameters")
        self.stage=expected_stage;self.raw=raw;self.identity=pin(raw)
        self.mean=values[:224];self.scale=values[224:448];self.weights=values[448:]

    def predict(self,x,work):
        need(type(x) in (list,tuple) and len(x)==224 and
             all(type(v) is float and math.isfinite(v) for v in x),"224_current_observable_features")
        prefix=dict(stage=self.stage,stage_pin=self.identity,raw_words=[],
                    joint_masses=[],side=None,complete=False)
        work["prediction_prefix"]=prefix;charge(work,"predictions")
        charge(work,"subtractions",224);charge(work,"divisions",224)
        z=[(x[i]-self.mean[i])/self.scale[i] for i in range(224)]
        need(all(math.isfinite(v) for v in z),"finite_joint_normalization")
        scores=[]
        for a in range(8):
            row=self.weights[225*a:225*(a+1)];value=row[224]
            for j in range(224):
                charge(work,"multiplies");term=row[j]*z[j]
                charge(work,"additions");value+=term
            prefix["raw_words"].append(struct.pack("<d",value).hex())
            need(math.isfinite(value),"finite_joint_affine_row")
            scores.append(value)
        left=simplex_q52(scores[:4],work);prefix["joint_masses"].append(left)
        right=simplex_q52(scores[4:],work);prefix["joint_masses"].append(right)
        side,lv,rv=choose(left,right,work)
        prefix.update(side=side,proposal_values=(lv,rv),complete=True)
        charge(work,"prediction_returns");return prefix

class Dynamic:
    def __init__(self,raw,work):
        need(type(raw) is bytes and len(raw)==BUNDLE_BYTES and
             raw[:160]==header(b"PNPJY002"),"new_joint_bundle_identity")
        charge(work,"artifact_bytes_checked",160)
        self.raw=raw;self.identity=pin(raw);self.stages={}
        for i,stage in enumerate(STAGES):
            body=raw[160+i*17984:160+(i+1)*17984]
            self.stages[stage]=Stage(header(b"PNPJS002")+struct.pack("<Q",stage)+body,stage,work)

    def decide_saved(self,features,index,work):
        first=self.stages[44].predict(features[44][index].tolist(),work)
        stage=64 if first["side"]==0 else 46
        second=self.stages[stage].predict(features[stage][index].tolist(),work)
        return dict(arm=route(first["side"],second["side"]),decisions=[first,second])

def check_features(features):
    need(type(features) is dict and set(features)==set(STAGES),"three_bound_B_feature_matrices")
    for stage in STAGES:
        value=features[stage];parent.array(value,(256,224),"<f8")
        need(bool(np.isfinite(value).all()) and pin(value.tobytes())==INPUT_PINS["features"][str(stage)],
             "complete_original_B_feature_identity:"+str(stage))

def check_array(value,shape,key):
    parent.array(value,shape,"u1")
    need(bool((value<=9).all()) and pin(value.tobytes())==INPUT_PINS[key],"fixed_B_array:"+key)

def joint_targets(classes,labels,work):
    parent.array(classes,(192,3,2),"u1");parent.array(labels,(192,2),"u1")
    need(bool((classes<=9).all()) and bool((labels<=9).all()),"true_training_digit_range")
    work["one_hot_zero_cells"]=192*3*4;work["label_comparisons"]=192*3*2
    out=np.zeros((192,3,4),dtype="<f8")
    for i in range(192):
        for a in range(3):
            e0=int(classes[i,a,0]!=labels[i,0]);e1=int(classes[i,a,1]!=labels[i,1])
            out[i,a,e0+2*e1]=1.0
    work["one_hot_assignments"]=192*3
    return out

def encode(stage,mean,scale,weights):
    parent.array(mean,(224,),"<f8");parent.array(scale,(224,),"<f8")
    parent.array(weights,(8,225),"<f8")
    need(bool(np.isfinite(mean).all()) and bool(np.isfinite(scale).all()) and
         bool(np.isfinite(weights).all()) and bool((scale>=parent.FLOOR).all()),"finite_joint_export")
    raw=header(b"PNPJS002")+struct.pack("<Q",stage)+mean.tobytes()+scale.tobytes()+weights.tobytes()
    need(len(raw)==STAGE_BYTES,"exact_new_stage_length");return raw

def fit_once(features,train_classes,train_labels,checkpoint,freeze,work):
    """Exactly suffix128, suffix128, root64. No validation labels accepted.
    Each freeze must create-only write, fsync, full readback and return pin.
    """
    need(type(work) is dict and not work and callable(checkpoint) and callable(freeze),
         "fresh_one_joint_training")
    work.update(completed=False,first_error=None,phase="admission",fits=[],freezes=[],
                arithmetic=fresh_work(),root_target_predictions=[],
                new_model_calls=0,new_head_calls=0,new_exp_calls=0,new_log_calls=0)
    def save(name,raw):
        checkpoint();r=dict(name=name,pin=pin(raw),returned=False);work["freezes"].append(r)
        need(freeze(name,raw)==r["pin"],"durable_full_readback:"+name)
        r["returned"]=True;checkpoint()
    try:
        check_features(features)
        check_array(train_classes,(192,3,2),"train_classes")
        check_array(train_labels,(192,2),"train_labels")
        terminal=joint_targets(train_classes,train_labels,work)
        stages={}
        for stage,arms in ((64,(0,1)),(46,(1,2))):
            work["phase"]="suffix_fit_"+str(stage);checkpoint()
            x=np.ascontiguousarray(features[stage][:128],dtype="<f8")
            target=np.ascontiguousarray(terminal[:128,arms,:].reshape(128,8),dtype="<f8")
            item=dict(stage=stage,global_pairs=[256,384],ridge={});work["fits"].append(item)
            mean,scale,weights,residual=parent._ridge(x,target,checkpoint,item["ridge"])
            raw=encode(stage,mean,scale,weights)
            save("J_STAGE"+str(stage)+".bin",raw)
            stages[stage]=Stage(raw,stage,work["arithmetic"])
            item.update(features=pin(x.tobytes()),targets=pin(target.tobytes()),
                        normal_equation_residual=residual,artifact=pin(raw))
        need([r["name"] for r in work["freezes"]]==["J_STAGE64.bin","J_STAGE46.bin"]
             and all(r["returned"] for r in work["freezes"]),"both_final_suffixes_frozen")
        work["phase"]="same_frozen_suffix_root_targets"
        root_target=np.empty((64,8),dtype="<f8")
        for local in range(64):
            i=128+local;checkpoint()
            left=stages[64].predict(features[64][i].tolist(),work["arithmetic"])
            right=stages[46].predict(features[46][i].tolist(),work["arithmetic"])
            root_target[local,:4]=terminal[i,left["side"]]
            root_target[local,4:]=terminal[i,1+right["side"]]
            work["root_target_predictions"].append(dict(global_pair=256+i,at64=left,at46=right))
        work["phase"]="root_fit_64";checkpoint()
        x=np.ascontiguousarray(features[44][128:192],dtype="<f8")
        item=dict(stage=44,global_pairs=[384,448],ridge={});work["fits"].append(item)
        mean,scale,weights,residual=parent._ridge(x,root_target,checkpoint,item["ridge"])
        raw=encode(44,mean,scale,weights);save("J_STAGE44.bin",raw)
        stages[44]=Stage(raw,44,work["arithmetic"])
        item.update(features=pin(x.tobytes()),targets=pin(root_target.tobytes()),
                    normal_equation_residual=residual,artifact=pin(raw))
        bundle=header(b"PNPJY002")+b"".join(stages[s].raw[168:] for s in STAGES)
        loaded=Dynamic(bundle,work["arithmetic"])
        need(all(loaded.stages[s].raw==stages[s].raw for s in STAGES),"whole_new_wire_reimport")
        save("JOINT_DYNAMIC.bin",bundle)
        need(len(work["fits"])==3 and all(v["ridge"]["attempts"]==v["ridge"]["returns"]==1
             for v in work["fits"]) and work["arithmetic"]["predictions"]==128
             and work["arithmetic"]["prediction_returns"]==128,"exact_three_solves_and_root_targets")
        report=dict(schema="hepta.pen-dynamic.joint-disjoint-fit.v2",
                    artifact=pin(bundle),contract_sha256=CONTRACT_SHA,
                    input_pins=INPUT_PINS,split=dict(suffix=[256,384],root=[384,448],validation=[448,512]),
                    deployment_suffixes={str(s):stages[s].identity for s in (64,46)},
                    targets_use_deployed_suffix=True,refit_after_root=False,validation_used_to_fit=False,
                    calibrated_risk_bounds=False,native_actual=None,population_confidence=None)
        check_features(features)
        check_array(train_classes,(192,3,2),"train_classes")
        check_array(train_labels,(192,2),"train_labels")
        work["phase"]="frozen";work["completed"]=True
        return bundle,report
    except BaseException as exc:
        if work["first_error"] is None:
            work["first_error"]=dict(phase=work["phase"],type=type(exc).__name__,message=str(exc)[:2000])
        raise

def screen_internal(features,classes,read_validation_labels,bundle,accepted_frozen_pin,
                    lower,upper,checkpoint,freeze,work):
    """One B-internal screen. No refit or threshold argument; label callback only
    after all64 two-stage decisions. This is not a new population test.
    """
    need(type(work) is dict and not work and callable(checkpoint) and callable(freeze)
         and callable(read_validation_labels),"fresh_internal_screen")
    work.update(phase="frozen_admission",completed=False,first_error=None,
                arithmetic=fresh_work(),predictions=[],label_calls=0,
                quality=dict(vertex_rows=0,coefficient_terms=0,error_terms=0),
                validation_freeze=None,new_model_calls=0,new_head_calls=0)
    try:
        need(pin(bundle)==accepted_frozen_pin,"accepted_full_frozen_candidate")
        check_features(features);check_array(classes,(64,3,2),"validation_classes")
        weights=Dynamic(bundle,work["arithmetic"]);arms=[]
        work["phase"]="all_validation_decisions"
        for i in range(192,256):
            checkpoint();row=weights.decide_saved(features,i,work["arithmetic"])
            arms.append(row["arm"]);work["predictions"].append(dict(global_pair=256+i,**row))
        need(len(arms)==64 and work["arithmetic"]["predictions"]==
             work["arithmetic"]["prediction_returns"]==128,"whole_fixed_validation_routing")
        work["phase"]="labels_after_candidate_predictions";work["label_calls"]+=1
        labels=read_validation_labels()
        check_array(labels,(64,2),"validation_labels")
        def errors(which):
            return [[int(classes[i,a,j]!=labels[i,j]) for j in range(2)] for i,a in enumerate(which)]
        work["phase"]="original_same_mu_gate"
        quality=gate(errors([2]*64),errors(arms),lower,upper,checkpoint,work["quality"])
        result=dict(schema="hepta.pen-dynamic.joint-internal-screen.v2",
                    candidate=pin(bundle),contract_sha256=CONTRACT_SHA,global_pairs=[448,512],
                    arms=arms,baseline=2,gate=quality,passed=quality["quality_passed"],
                    status="eligible_for_one_frozen_CAL_check" if quality["quality_passed"]
                           else "internal_rejected_parked",
                    candidate_count=1,threshold_search=False,refit_allowed=False,
                    CAL_actual=None,UJI_actual=None,statistical_confidence=None)
        from pen_constrained_backoff import canonical
        raw=canonical(result)
        need(0<len(raw)<=524288,"bounded_internal_screen_output")
        item=dict(name="INTERNAL_VALIDATION.json",pin=pin(raw),returned=False)
        work["validation_freeze"]=item;checkpoint()
        need(freeze(item["name"],raw)==item["pin"],"durable_validation_result")
        item["returned"]=True
        check_features(features);check_array(classes,(64,3,2),"validation_classes")
        check_array(labels,(64,2),"validation_labels")
        work["phase"]="finished";work["completed"]=True
        return result
    except BaseException as exc:
        if work["first_error"] is None:
            work["first_error"]=dict(phase=work["phase"],type=type(exc).__name__,message=str(exc)[:2000])
        raise
