"""Validate actual serialized native receipts; no model or logarithm evaluation."""
import struct
import numpy as np
from pen_pair_critic import MENU, predict_words
from pen_pair_transport import bio, MODEL_SHA256

FULL = (16,1,192,384,384,192,192,192,192,480,24,192,192,8,768)
PAIR = (24,2,288,576,576,288,288,288,288,960,48,288,288,12,1152)
CRITIC = (192,192,192,576,576,2)

def words(values,n):
    bio.require(type(values) is list and len(values)==n and
        all(type(x) is int and 0<=x<2**32 and ((x>>23)&255)!=255 for x in values),
        "finite_exact_F32_words")
    return values

def winner(raw,work):
    words(raw,10)
    values=struct.unpack("<10f",struct.pack("<10I",*raw))
    best=0
    for i in range(1,10):
        work["saved_class_comparisons"]+=1
        if values[i]>values[best]: best=i
    return best

def point(row,raw,stop,logits,work):
    s=row["state"]
    bio.require(s["raw_points"]==raw and s["completed_points"]==stop and
        s["mode"]==s["stage"]=="Emitted" and s["active_cell"] is None and
        row["last_error"] is None and row["attempted_logits"]==logits,"paid_native_point_terminal")
    for key in ("voltage","filtered","sum","last"): words(s[key],24)
    bio.require(row["model_delta_word"]==1045220557,"original_model_delta_word")
    hit=row["spike_count"]
    bio.require(type(hit) is int and 0<=hit<=24*stop,"native_hit_bound")
    used=[2*stop,1,24*stop,48*stop,48*stop,24*stop,hit,hit,hit,480,24,24*stop,24*stop,stop,96*stop]
    bio.require(row["used"]==used and row["remaining"]==[a-b for a,b in zip(FULL,used)],
                "full_native_point_operation_vector")
    return used,winner(logits,work)

class Teacher:
    def __init__(self,inputs):
        self.inputs=inputs; self.words=np.empty((1280,96),dtype="<u4")
        self.classes=np.empty((1280,3),dtype="u1")
        self.work=dict(rows=0,used=[0]*15,saved_class_comparisons=0,native_class_comparisons=0)
    def __call__(self,row):
        i=self.work["rows"]; r=row["receipt"]
        bio.require(i<1280 and row["index"]==i and row["input"]==self.inputs[i] and
            r["done"] is True and r["first_error"] is None and r["begin_attempts"]==3 and
            r["class_comparisons"]==27 and len(r["completed"])==3,"complete_three_paid_prefixes")
        common=None
        for a,(saved,k) in enumerate(zip(r["completed"],(4,6,8))):
            bio.require(saved["stop"]==k,"fixed_prefix_order")
            observed=words(saved["common_four"],96)
            if common is None: common=observed
            bio.require(observed==common,"same_real_common_four_across_fresh_sessions")
            used,cls=point(saved["final_view"],self.inputs[i],k,saved["logits"],self.work)
            bio.require(cls==saved["predicted_class"],"native_class_words")
            self.classes[i,a]=cls
            self.work["used"]=[x+y for x,y in zip(self.work["used"],used)]
        bio.require(r["current"]==r["completed"][-1]["final_view"],"last_actual_prefix_retained")
        self.words[i]=common; self.work["rows"]+=1
        self.work["native_class_comparisons"]+=27
    def arrays(self):
        bio.require(self.work["rows"]==1280,"all_teacher_rows_before_fit")
        features=np.ascontiguousarray(self.words.reshape(640,192),dtype="<u4")
        pair=self.classes.reshape(640,2,3)
        classes=np.empty((640,3,2),dtype="u1")
        for a,(left,right) in enumerate(((2,0),(1,1),(0,2))):
            classes[:,a,0]=pair[:,0,left]; classes[:,a,1]=pair[:,1,right]
        return features,classes

class Test:
    def __init__(self,inputs,critic):
        self.inputs,self.critic=inputs,critic
        self.classes=np.empty((256,4,2),dtype="u1")
        self.operations=np.empty((256,4,15),dtype="<u8")
        self.current=[]; self.common=None; self.reference=[]
        self.work=dict(rows=0,used=[0]*15,critic_work=[0]*6,saved_class_comparisons=0,
                       native_class_comparisons=0,sequential_reference_calls=0)
    def __call__(self,row):
        count=self.work["rows"]; i,a=divmod(count,4); r=row["receipt"]
        bio.require(i<256 and row["index"]==i and row["arm"]==a and row["input"]==self.inputs[i]
            and r["started"] is True and r["done"] is True and r["first_error"] is None and
            r["start_failure"] is r["start_used"] is r["start_held"] is None,
            "complete_actual_pair_in_fixed_order")
        w=words(r["common_words"],192)
        if a==0: self.common=w; self.current=[]
        bio.require(w==self.common,"all_four_arms_share_actual_predecision_words")
        choice=r["selected"]
        bio.require(type(choice) is int and 0<=choice<3,"real_selected_menu_entry")
        if a<3:
            bio.require(choice==a and r["estimated_moment_words"] is None and
                        r["critic_work"]==[0]*6,"unchanged_fixed_arm")
        else:
            self.work["sequential_reference_calls"]+=1
            selected,scores=predict_words(self.critic,w)
            bio.require(selected==choice and r["estimated_moment_words"]==
                [int.from_bytes(bytes.fromhex(s),"little") for s in scores] and
                r["critic_work"]==list(CRITIC),"Rust_sequential_F64_critic_exact")
            self.reference.append(dict(pair=i,selected=choice,score_words=scores))
        v=r["latest"]
        bio.require(v["mode"]=="Complete" and v["paid_mask"]==3 and v["held"]==[0]*15
            and v["last_error"] is None and v["limit"]==list(PAIR),"one_shared_budget_two_paid_outputs")
        total=[0]*15; out=[]
        for j in range(2):
            used,cls=point(v["children"][j],self.inputs[i][j],MENU[choice][j],
                           v["output_words"][j],self.work)
            total=[x+y for x,y in zip(total,used)];out.append(cls)
            bio.require(v["output_spikes"][j]==v["children"][j]["spike_count"],"paid_spike_join")
        bio.require(v["used"]==total and v["remaining"]==[x-y for x,y in zip(PAIR,total)]
            and r["output_classes"]==out and r["class_comparisons"]==18,"paired_actual_cost_and_classes")
        if a<3: self.current.append(v)
        else: bio.require(v==self.current[choice],"learned_chosen_continuation_matches_paid_fixed_arm")
        self.classes[i,a]=out; self.operations[i,a]=total
        self.work["used"]=[x+y for x,y in zip(self.work["used"],total)]
        self.work["critic_work"]=[x+y for x,y in zip(self.work["critic_work"],r["critic_work"])]
        self.work["native_class_comparisons"]+=18
        self.work["rows"]+=1

def footer(sink,checker,data_sha):
    row=sink.footer
    bio.require(sink.finished and row["data_sha256"]==data_sha and
        row["model_sha256"]==MODEL_SHA256 and row["no_label_fields_in_request"] is True and
        row["used"]==checker.work["used"] and
        row["class_comparisons"]==checker.work["native_class_comparisons"] and
        row["critic_work"]==checker.work.get("critic_work",[0]*6) and
        row["model_load_calls"]==1 and row["model_load_gain_checks"]==48 and
        0<=row["model_load_softplus_exp"]==row["model_load_softplus_ln1p"]<=48 and
        row["physical_price"] is None,"complete_stream_counter_join")
