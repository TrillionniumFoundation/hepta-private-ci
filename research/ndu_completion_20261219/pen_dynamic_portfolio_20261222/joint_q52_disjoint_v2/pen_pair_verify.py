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
