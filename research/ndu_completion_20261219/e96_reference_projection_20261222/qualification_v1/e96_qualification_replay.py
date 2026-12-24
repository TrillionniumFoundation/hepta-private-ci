"""Nine synthetic byte replay regressions; never constructs a model."""
import copy
import hashlib
import numpy as np
from e96_arithmetic import need
from e96_arrays import LEAVES, NAMES, Replay, raw


def fixture():
    ids = np.arange(700,1212,dtype=np.int64)
    source = dict(ids=ids.copy(),moments=np.tile(np.array([1.0,0.0,0.0]),(512,1)),
                  gradients=np.zeros((512,3,64),dtype=np.float64))
    source.update({n:np.zeros((512,320),dtype=np.float64) for n in LEAVES})
    source["probability"].fill(1/320)
    values = dict(moment=1.0,quality=0.0,pixel_error=0.0)
    gradients = {n:[0.0]*96 for n in NAMES}
    arrays = {n:source[n][0:1].copy() for n in LEAVES}
    hidden = np.zeros((10,32),dtype=np.float64)
    digest = hashlib.sha256(raw(hidden)).hexdigest()
    tag = dict(seed=7103,input_index=0,identifier=700)
    calls = []
    for i in range(15):
        calls.append(dict(index=i,tag=dict(tag),kind="generator",name="synthetic_"+str(i),
            input_shape=[1,1],weight_shape=[1,1],bias_shape=[1],input_sha256="0"*64,
            rows=1,macs=1,operation_returned=True,returned=True,cumulative_before=i,
            cumulative_after=i+1,output_shape=[1,1],output_sha256="0"*64))
    calls[7].update(name="image_refiner.2",input_shape=[1,10,32],input_sha256=digest)
    old = dict(schema="hepta.root-law-bias.reference-row.v1",complete=True,completed=True,
        observer_restored=True,tag=dict(tag),**tag,input_sha256="1"*64,
        moment_values_hex={n:values[n].hex() for n in NAMES},
        gradient_values_hex={n:[v.hex() for v in gradients[n][:64]] for n in NAMES},
        forward=dict(calls=copy.deepcopy(calls)))
    new = dict(completed=True,observer_restored=True,tag=dict(tag),input_sha256="1"*64,
               forward=dict(calls=calls),hidden_source=dict(sha256=digest))
    return Replay(7103,source,ids),old,new,values,gradients,arrays,hidden


def run(h):
    def example(kind):
        replay,old,new,values,gradients,arrays,hidden = fixture()
        if kind == "moment":
            values["moment"] = float(np.nextafter(1.0,2.0))
        elif kind == "signed_zero":
            gradients["moment"][0] = -0.0
        elif kind == "leaf":
            arrays["quality"][0,0] = 0.5
        elif kind == "hidden":
            hidden[0,0] = 0.5
        elif kind == "typed_tag":
            old["tag"]["input_index"] = False
        elif kind == "forward":
            old["forward"]["calls"][0]["output_sha256"] = "f"*64
        elif kind == "incomplete":
            old["complete"] = False
        elif kind == "identifier":
            old["identifier"] = 701
        result = replay.row(0,old,new,values,gradients,arrays,hidden)
        need(replay.rows == 1 and result["exact"] is True,"one_complete_word_replay")
        return dict(check=result,model_calls=0,scope="Synthetic metadata tests word comparison, not physical graph validity.")
    h.case("R01_equal_saved_words",lambda:example("equal"))
    for name,kind,error in (
        ("R02_changed_moment_word","moment","exact_each_old_moment_and_64_gradient_word"),
        ("R03_negative_zero_gradient","signed_zero","exact_each_old_moment_and_64_gradient_word"),
        ("R04_changed_leaf_word","leaf","exact_each_old_leaf_word:quality"),
        ("R05_changed_hidden_word","hidden","same_actual_I_hidden_word_array"),
        ("R06_bool_integer_alias","typed_tag","same_complete_reference_context"),
        ("R07_changed_forward_SHA","forward","same_fifteen_forward_inputs_outputs"),
        ("R08_incomplete_old_record","incomplete","same_complete_reference_context"),
        ("R09_wrong_old_ID","identifier","same_complete_reference_context")):
        h.case(name,lambda kind=kind:example(kind),error)
