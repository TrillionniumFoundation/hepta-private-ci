"""Read-only observers around original NumPy calls. No numerical work on import."""
import math, struct
from value_io import need

class ObservingNumpy:
    def __init__(self,np,cost):
        self._np=np;self.cost=cost;self.hidden=None;self.z_words=None
        self.active=None
    def __getattr__(self,name):
        return getattr(self._np,name)
    def _call(self,name,counter_name,*args,**kwargs):
        self.cost[counter_name+"_started"]+=1
        answer=getattr(self._np,name)(*args,**kwargs)
        self.cost[counter_name+"_completed"]+=1
        return answer
    def argmin(self,*args,**kwargs):
        return self._call("argmin","prior_argmin",*args,**kwargs)
    def linspace(self,*args,**kwargs):
        return self._call("linspace","prior_linspace",*args,**kwargs)
    def clip(self,*args,**kwargs):
        return self._call("clip","clip",*args,**kwargs)
    def exp(self,*args,**kwargs):
        return self._call("exp","exp",*args,**kwargs)
    def begin_row(self,identity):
        need(self.active is None,"previous observed row ended")
        self.active=identity;self.hidden=None;self.z_words=None
    def tanh(self,z):
        need(self.active is not None and self.hidden is None,
             "one original analytic hidden tanh per fixed row")
        need(type(z) is self._np.ndarray and z.shape==(48,)
             and z.dtype==self._np.dtype("<f8") and z.flags.c_contiguous,
             "original hidden preactivation ABI")
        # No altered input, reconstruction, cast, in-place operation, or second tanh.
        self.cost["hidden_tanh_started"]+=1
        h=self._np.tanh(z)
        self.cost["hidden_tanh_completed"]+=1
        need(type(h) is self._np.ndarray and h.shape==(48,)
             and h.dtype==self._np.dtype("<f8") and h.flags.c_contiguous,
             "original tanh result ABI")
        self.z_words=z.tobytes(order="C")
        self.hidden=h
        return h
    def finish_row(self):
        need(self.active is not None and self.hidden is not None
             and len(self.z_words)==384,"observed complete original hidden")
        h=self.hidden
        result=(self.z_words,h.tobytes(order="C"))
        self.active=None;self.hidden=None;self.z_words=None
        return h,result

def original_native_head_only(policy_class,network,h,cost,capture):
    """The original two head statements and q/Belief/logit serialization.
    Reuses the newly captured unchanged body h; does not call represent/predict.
    """
    cost["native_head_only_started"]+=1
    cost["native_head_dot_started"]+=1
    out=network["w2"] @ h+network["b2"]
    cost["native_head_dot_completed"]+=1
    capture["out4_words"]=out.tobytes(order="C")
    p=float(policy_class.sigmoid(out[3]))
    result={"q":[0.,*out[:3].tolist(),1-2*p,2*p-1],
            "belief":p,"logit":float(out[3])}
    cost["native_head_only_completed"]+=1
    return result,out.tobytes(order="C")

def original50_words(pred):
    need(set(pred)=={"q","belief","logit","mass","bank"},
         "complete original50 output fields")
    v=list(pred["q"])+[pred["belief"],pred["logit"]]+list(pred["mass"])+list(pred["bank"])
    need(len(v)==50 and all(math.isfinite(x) for x in v),
         "complete finite original output")
    return struct.pack("<50d",*v)

def exact_array_binding(np,array,values,shape,cost,label):
    need(array.shape==shape and array.dtype==np.dtype("<f8")
         and array.flags.c_contiguous,"actual original array layout "+label)
    flat=[x for row in values for x in row] if len(shape)==2 else values
    need(all(math.isfinite(x) for x in flat),"finite original parameter words "+label)
    expected=b"".join(struct.pack("<d",x) for x in flat)
    need(array.tobytes(order="C")==expected,"original JSON words survived construction "+label)
    cost["actual_parameter_F64_word_bindings"]+=len(flat)
