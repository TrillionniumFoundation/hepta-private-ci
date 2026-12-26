"""Source-only two-decision PEN allocation proposal; never invokes a model or Owner.
The caller must admit saved teacher bytes and freeze source/input provenance.
Original paid heads and saved teacher work are retained. No RNG, exp or log.
This module is NOT a native live controller or a complete executable outer.
"""
import hashlib
import math
import struct
from fractions import Fraction
import numpy as np
import pen_stop_readout as parent
from pen_constrained_backoff import gate

CONTRACT_SHA = "32bbbb944d24bdf17050dd7d3b71c931c21a71e109e41cd9d5076885dd8216fd"
MODEL_SHA = parent.MODEL_SHA
DATA_SHA = "8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85"
HEAD_SHA = "6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27"
TARGET_WORDS = ("000000000000f03f", "25f494c08503b53f", "76530de03f997b3f")
STAGES = (44, 64, 46)
MENU = ((8, 4), (6, 6), (4, 8))
SIDE_STOP = ((2, 0), (1, 1), (0, 2))
FEATURES, ROWS, STAGE_BYTES, BUNDLE_BYTES = 224, 6, 14552, 43312
PARAMETERS = 1798
CAPS = dict(feature_calls=1024, raw_u8_to_F64=32768, state_F32_to_F64=196608,
    predictions=768, prediction_returns=768, subtractions=172032,
    divisions=172032, multiplies=1032192, additions=1032192,
    clip_slots=9216, risk_comparisons=1536, moment_comparisons=768)
need = parent.need

def pin(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}

def fresh_work():
    out={key:0 for key in CAPS};out["prediction_prefix"]=None
    return out

def charge(work,key,n):
    need(type(work) is dict and type(n) is int and n>=0 and key in CAPS and
         type(work.get(key)) is int and 0<=work[key]<=CAPS[key]-n,
         "bounded_dynamic_arithmetic:"+key)
    work[key]+=n

def _array(value,shape,dtype):
    parent.array(value,shape,dtype)
    return value

def _header(magic):
    need(magic in (b"PNPDS001",b"PNPDY001"),"dynamic_magic")
    return (magic+bytes.fromhex(MODEL_SHA)+bytes.fromhex(HEAD_SHA)+
            bytes.fromhex(DATA_SHA)+bytes.fromhex(CONTRACT_SHA)+
            b"".join(bytes.fromhex(w) for w in TARGET_WORDS))

def route(first,second):
    need(type(first) is int and type(second) is int and first in (0,1) and
         second in (0,1),"two_binary_allocation_decisions")
    return (0 if second==0 else 1) if first==0 else (1 if second==0 else 2)

def macro(stage,side):
    """Only legal real Refine calls; caller must inspect the view after EACH call."""
    need(type(stage) is int and stage in STAGES and type(side) is int and
         side in (0,1),"adjacent_dynamic_stage_and_side")
    next_stage = (64 if side==0 else 46) if stage==44 else (
        84 if side==0 else 66) if stage==64 else (66 if side==0 else 48)
    return (("Refine",side),("Refine",side)),next_stage

def feature(raw,words,work):
    need(type(raw) in (list,tuple) and len(raw)==32 and
         all(type(x) is int and 0<=x<=100 for x in raw),"observed_32_coordinates")
    need(type(words) in (list,tuple) and len(words)==192 and
         all(type(x) is int and 0<=x<2**32 and ((x>>23)&255)!=255 for x in words),
         "observed_192_finite_F32_words")
    charge(work,"feature_calls",1)
    charge(work,"raw_u8_to_F64",32);charge(work,"state_F32_to_F64",192)
    result=[float(x) for x in raw]+list(struct.unpack("<192f",struct.pack("<192I",*words)))
    need(all(math.isfinite(x) for x in result),"finite_dynamic_features")
    return result

def _features(raw,states,stage,work):
    need(stage in STAGES,"bound_stage_feature")
    left,right={44:(0,0),64:(1,0),46:(0,1)}[stage]
    return feature(raw.reshape(32).tolist(),
        states[0,left].tolist()+states[1,right].tolist(),work)

def choose(scores,work):
    need(type(scores) in (tuple,list) and len(scores)==6 and
         all(type(x) is float and math.isfinite(x) for x in scores),
         "six_finite_dynamic_scores")
    minimum=struct.unpack("<d",bytes.fromhex(TARGET_WORDS[2]))[0]
    charge(work,"clip_slots",12)
    clipped=[]
    for i,x in enumerate(scores):
        low=minimum if i%3==0 else 0.0
        clipped.append(low if x<low else 1.0 if x>1.0 else x)
    charge(work,"risk_comparisons",2);charge(work,"moment_comparisons",1)
    left_ok=clipped[1]<=clipped[4] and clipped[2]<=clipped[5]
    side=0 if left_ok and clipped[0]<clipped[3] else 1
    return side,clipped

def _payload(mean,scale,weights):
    _array(mean,(224,),"<f8");_array(scale,(224,),"<f8")
    _array(weights,(6,225),"<f8")
    need(bool(np.isfinite(mean).all()) and bool(np.isfinite(scale).all()) and
         bool(np.isfinite(weights).all()) and bool((scale>=parent.FLOOR).all()),
         "finite_dynamic_export_parameters")
    return mean.tobytes()+scale.tobytes()+weights.tobytes()

class Stage:
    def __init__(self,raw,expected_stage):
        need(type(expected_stage) is int and expected_stage in STAGES and
             type(raw) is bytes and len(raw)==STAGE_BYTES and
             raw[:160]==_header(b"PNPDS001") and
             struct.unpack("<Q",raw[160:168])[0]==expected_stage,
             "complete_dynamic_stage_wire_identity")
        values=struct.unpack("<1798d",raw[168:])
        need(all(math.isfinite(x) for x in values) and
             all(x>=parent.FLOOR for x in values[224:448]),
             "finite_dynamic_stage_parameters")
        self.stage=expected_stage;self.raw=raw;self.identity=pin(raw)
        self.mean=values[:224];self.scale=values[224:448];self.weights=values[448:]

    def predict(self,x,work):
        need(type(x) in (list,tuple) and len(x)==224 and
             all(type(v) is float and math.isfinite(v) for v in x),
             "finite_bound_dynamic_prediction_features")
        prefix=dict(stage=self.stage,raw_words=[],clipped_words=None,side=None,
                    stage_pin=self.identity,complete=False)
        work["prediction_prefix"]=prefix
        charge(work,"predictions",1)
        charge(work,"subtractions",224);charge(work,"divisions",224)
        z=[(x[i]-self.mean[i])/self.scale[i] for i in range(224)]
        need(all(math.isfinite(v) for v in z),"finite_dynamic_normalization")
        scores=[]
        for a in range(6):
            row=self.weights[225*a:225*(a+1)];value=row[224]
            for j in range(224):
                charge(work,"multiplies",1);term=row[j]*z[j]
                charge(work,"additions",1);value+=term
            prefix["raw_words"].append(struct.pack("<d",value).hex())
            need(math.isfinite(value),"finite_dynamic_affine_row")
            scores.append(value)
        side,clipped=choose(scores,work)
        prefix["clipped_words"]=[struct.pack("<d",v).hex() for v in clipped]
        prefix["side"]=side
        charge(work,"prediction_returns",1);prefix["complete"]=True
        return prefix

class Dynamic:
    def __init__(self,raw):
        need(type(raw) is bytes and len(raw)==BUNDLE_BYTES and
             raw[:160]==_header(b"PNPDY001"),"complete_dynamic_bundle_identity")
        self.raw=raw;self.identity=pin(raw);self.stages={}
        for i,stage in enumerate(STAGES):
            body=raw[160+i*14384:160+(i+1)*14384]
            stage_raw=_header(b"PNPDS001")+struct.pack("<Q",stage)+body
            self.stages[stage]=Stage(stage_raw,stage)

    def decide_saved(self,raw_pair,state_pair,work):
        """A saved assessment only. Native must read the ACTUAL reached view."""
        first=self.stages[44].predict(_features(raw_pair,state_pair,44,work),work)
        stage=64 if first["side"]==0 else 46
        second=self.stages[stage].predict(_features(raw_pair,state_pair,stage,work),work)
        return dict(arm=route(first["side"],second["side"]),decisions=[first,second])

def _domain(raw,states,old,n):
    _array(raw,(n,2,16),"u1");_array(states,(n,2,3,96),"<u4")
    _array(old,(n,2,3),"u1")
    need(bool((raw<=100).all()) and bool((old<=9).all()) and
         bool((((states>>23)&255)!=255).all()),"finite_complete_saved_state_domain")

def hybrid_classes(heads,states,old,checkpoint,head_work):
    n=states.shape[0];need(n in (128,256),"fixed_hybrid_pair_count")
    classes=np.empty((n,3,2),dtype="u1");records=[]
    for i in range(n):
        decoded=[]
        for side in range(2):
            one=[]
            for a,stop in enumerate((4,6)):
                checkpoint()
                cls,words=heads.predict(stop,states[i,side,a,48:96].tolist(),head_work)
                records.append(dict(pair=i,side=side,stop=stop,selected=cls,score_words=words))
                one.append(cls)
            one.append(int(old[i,side,2]));decoded.append(one)
        for arm,(left,right) in enumerate(SIDE_STOP):
            classes[i,arm]=[decoded[0][left],decoded[1][right]]
    return classes,records

def terminal_targets(classes,labels):
    _array(classes,(256,3,2),"u1");_array(labels,(256,2),"u1")
    need(bool((classes<=9).all()) and bool((labels<=9).all()),"fixed_B_target_labels")
    atoms=parent.target_values(list(TARGET_WORDS));out=np.empty((256,3,3),dtype="<f8")
    for i in range(256):
        for arm in range(3):
            left=int(classes[i,arm,0]!=labels[i,0]);right=int(classes[i,arm,1]!=labels[i,1])
            out[i,arm]=[atoms[2-left-right],float(left),float(right)]
    return out

def root_targets(terminal,left_choices,right_choices):
    _array(terminal,(256,3,3),"<f8")
    need(type(left_choices) is list and type(right_choices) is list and
         len(left_choices)==len(right_choices)==256 and
         all(type(a) is int and a in (0,1) for a in left_choices+right_choices),
         "frozen_suffix_choice_vectors")
    out=np.empty((256,6),dtype="<f8")
    for i in range(256):
        out[i,:3]=terminal[i,left_choices[i]]
        out[i,3:]=terminal[i,1+right_choices[i]]
    return out

def fit_dynamic(raw,states,old,labels,head_raw,checkpoint,freeze,work):
    """B only: exactly original fit pairs [256,512). No cal/test parameter.
    freeze(name,raw) MUST create-only write, fsync, reread full bytes and return pin.
    This callback obligation is verified by the outer, not proved by this module.
    """
    need(type(work) is dict and not work and callable(checkpoint) and callable(freeze),
         "fresh_dynamic_fit")
    work.update(completed=False,first_error=None,arithmetic=fresh_work(),
        head_arithmetic=parent.fresh_work(),fits=[],freezes=[],suffix_predictions=[],
        head_records=[],new_model_calls=0,new_Owner_calls=0,new_exp_calls=0,new_log_calls=0)
    def save(name,data):
        checkpoint();entry=dict(name=name,pin=pin(data),returned=False)
        work["freezes"].append(entry)
        need(freeze(name,data)==entry["pin"],"full_durable_dynamic_freeze:"+name)
        entry["returned"]=True;checkpoint()
        return entry["pin"]
    try:
        _domain(raw,states,old,256);_array(labels,(256,2),"u1")
        need(type(head_raw) is bytes and pin(head_raw)=={"bytes":14168,"sha256":HEAD_SHA},
             "permanently_frozen_actual_HEADS")
        heads=parent.StopHeads(head_raw,DATA_SHA)
        classes,records=hybrid_classes(heads,states,old,checkpoint,work["head_arithmetic"])
        work["head_records"]=records
        terminal=terminal_targets(classes,labels)
        x={}
        for stage in STAGES:
            x[stage]=np.asarray([_features(raw[i],states[i],stage,work["arithmetic"])
                                for i in range(256)],dtype="<f8")
        fitted={}
        for stage,arms in ((64,(0,1)),(46,(1,2))):
            target=np.ascontiguousarray(terminal[:,arms,:].reshape(256,6),dtype="<f8")
            entry=dict(stage=stage,ridge={});work["fits"].append(entry)
            mean,scale,weights,residual=parent._ridge(x[stage],target,checkpoint,entry["ridge"])
            encoded=_header(b"PNPDS001")+struct.pack("<Q",stage)+_payload(mean,scale,weights)
            save("STAGE"+str(stage)+".bin",encoded)
            fitted[stage]=Stage(encoded,stage)
            entry.update(residual=residual,features=pin(x[stage].tobytes()),
                         targets=pin(target.tobytes()),export=fitted[stage].identity)
        left=[];right=[]
        for i in range(256):
            checkpoint()
            a=fitted[64].predict(x[64][i].tolist(),work["arithmetic"])
            b=fitted[46].predict(x[46][i].tolist(),work["arithmetic"])
            left.append(a["side"]);right.append(b["side"])
            work["suffix_predictions"].append(dict(pair=i,at64=a,at46=b))
        target=root_targets(terminal,left,right)
        entry=dict(stage=44,ridge={});work["fits"].append(entry)
        mean,scale,weights,residual=parent._ridge(x[44],target,checkpoint,entry["ridge"])
        encoded=_header(b"PNPDS001")+struct.pack("<Q",44)+_payload(mean,scale,weights)
        save("STAGE44.bin",encoded);fitted[44]=Stage(encoded,44)
        entry.update(residual=residual,features=pin(x[44].tobytes()),
                     targets=pin(target.tobytes()),export=fitted[44].identity)
        bundle=_header(b"PNPDY001")+b"".join(fitted[s].raw[168:] for s in STAGES)
        loaded=Dynamic(bundle)
        need(all(loaded.stages[s].raw==fitted[s].raw for s in STAGES),
             "full_export_reimport_and_suffix_block_join")
        save("DYNAMIC.bin",bundle)
        report=dict(schema="hepta.pen-dynamic-two-stage.fit.v1",contract_sha256=CONTRACT_SHA,
            artifact=loaded.identity,fit_pairs=[256,512],classes=classes.tolist(),
            labels_payload=pin(labels.tobytes()),raw_inputs_payload=pin(raw.tobytes()),
            states_payload=pin(states.tobytes()),terminal_targets=pin(terminal.tobytes()),
            suffix64_choices=left,suffix46_choices=right,fit_count=3,
            target_words=list(TARGET_WORDS),target_decoder="hybrid46-new/8-old",
            suffix_refit_after_root=False,training_error_is_uniform_bound=False,
            head_refits=0,calibration_or_UJI_used=False)
        work["completed"]=True
        return bundle,report
    except Exception as exc:
        work["first_error"]=type(exc).__name__+":"+str(exc)
        raise

def _errors(classes,labels,arms):
    return [[int(classes[i,a,j]!=labels[i,j]) for j in range(2)] for i,a in enumerate(arms)]

def _upper_moment(errors,upper):
    n=len(errors);values=[upper[2-sum(e)] for e in errors]
    return (511*sum(values)+n*max(values))/(512*n)

def evaluate_cal(raw,states,old,labels,head_raw,bundle,lower,upper,checkpoint,work):
    """Fixed 128 original calibration pairs, already historically exposed.
    Weights must have been durably frozen by the outer before admission.
    No UJI inputs are accepted; counts alone do not establish provenance.
    """
    need(type(work) is dict and not work and callable(checkpoint),"fresh_dynamic_cal")
    work.update(completed=False,first_error=None,arithmetic=fresh_work(),
        head_arithmetic=parent.fresh_work(),quality=dict(vertex_rows=0,coefficient_terms=0,error_terms=0),
        predictions=[],head_records=[],static_gates=[],new_model_calls=0)
    try:
        _domain(raw,states,old,128)
        need(type(head_raw) is bytes and pin(head_raw)=={"bytes":14168,"sha256":HEAD_SHA},
             "same_actual_HEADS_for_cal")
        weights=Dynamic(bundle);heads=parent.StopHeads(head_raw,DATA_SHA)
        classes,records=hybrid_classes(heads,states,old,checkpoint,work["head_arithmetic"])
        work["head_records"]=records;arms=[]
        for i in range(128):
            checkpoint();row=weights.decide_saved(raw[i],states[i],work["arithmetic"])
            arms.append(row["arm"]);work["predictions"].append(row)
        # Only after all predictions: labels enter external assessment, never choose().
        _array(labels,(128,2),"u1");need(bool((labels<=9).all()),"fixed_cal_labels")
        anchor=_errors(classes,labels,[2]*128);eligible=[2];statics={}
        for a in range(3):
            errors=_errors(classes,labels,[a]*128);statics[a]=errors
            if a!=2:
                checked=gate(anchor,errors,lower,upper,checkpoint,work["quality"])
                work["static_gates"].append(dict(arm=a,gate=checked))
                if checked["errors_nonincrease"]:eligible.append(a)
        comparator=min(eligible,key=lambda a:(_upper_moment(statics[a],upper),a))
        candidate=_errors(classes,labels,arms)
        against_static=gate(statics[comparator],candidate,lower,upper,checkpoint,work["quality"])
        against_anchor=gate(anchor,candidate,lower,upper,checkpoint,work["quality"])
        result=dict(schema="hepta.pen-dynamic-two-stage.calibration.v1",
            artifact=weights.identity,contract_sha256=CONTRACT_SHA,
            static_comparator=comparator,eligible_static=sorted(eligible),
            static_selection="minimum robust moment interval upper, then arm; not certified true-best",
            candidate_arms=arms,candidate_vs_static=against_static,candidate_vs_anchor48=against_anchor,
            adopted=against_static["quality_passed"] and against_anchor["quality_passed"],
            frozen_candidate_count=1,threshold_search=False,calibration_already_exposed=True,
            UJI_labels_read=0,population_confidence=None,complete_resource_acceptance=None)
        work["completed"]=True
        return result
    except Exception as exc:
        work["first_error"]=type(exc).__name__+":"+str(exc)
        raise
