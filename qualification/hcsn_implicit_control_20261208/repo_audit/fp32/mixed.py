"""Explicit mixed-precision diagnostics, separate from sealed FP32 primal.

Every variant keeps the selected checkpoint's original FP64 center/scale.
This is inference on fixed parameters, not recalibration or training. Modes
name the expensive precision-preserved portion; none is advertised as all
FP32. The head matmul executes in FP32 after FP64 standardization.
"""
import numpy as np
from primal import FinitePrecisionPrimal,LOWER,CELLS,GRID,EDGES,SHAPES,GEOMETRY


MODES = (
    "fp32_trunk_fp64_reduction",
    "fp32_trunk_fp64_final_price",
    "fp64_law_price_fp32_controller",
    "fp64_trunk_quantized_parameters",
    "fp64_trunk_original_parameters_fp32_input",
    "fp64_original_trunk_fp32_head",
)


class CaptureControl(FinitePrecisionPrimal):
    def value_fields(self,control):
        self.last_control = np.asarray(control).copy()
        return super().value_fields(control)


class MixedPrimal:
    def __init__(self,mode,pricing="live",arm="moving_boundary",geometry_path=GEOMETRY):
        if mode not in MODES:
            raise ValueError("Unknown mixed diagnostic mode")
        self.mode,self.pricing,self.arm=mode,pricing,arm
        self.low=CaptureControl(pricing=pricing,arm=arm,dtype=np.float32,geometry_path=geometry_path)
        self.high=FinitePrecisionPrimal(pricing=pricing,arm=arm,dtype=np.float64,geometry_path=geometry_path)
        self.controller_checks=0

    def control32(self,value):
        if np.asarray(value).dtype!=np.dtype(np.float32) or not np.isfinite(value).all():
            raise ArithmeticError("Non-FP32 or nonfinite controller arithmetic")
        self.controller_checks+=1
        return value

    def hybrid_law(self,params,inputs):
        f=np.float32
        p={k:np.asarray(params[k],dtype=np.float32) for k in SHAPES}
        x=self.control32(np.asarray(inputs,dtype=np.float32))
        n,steps=x.shape[:2]
        net=self.high
        state=np.zeros((n,CELLS,GRID+net.age),dtype=np.float64)
        state[...,:GRID]=net.geo["reset"]
        s=np.broadcast_to(p["initial_boundary"],(n,CELLS)).copy()
        u=np.broadcast_to(p["initial_control"],(n,CELLS)).copy()
        matrix=np.zeros((CELLS,CELLS),dtype=np.float32)
        for value,(receiver,sender) in zip(p["level"],EDGES,strict=True):
            matrix[receiver,sender]=value
        sigmoid=f(1)/(f(1)+np.exp(-p["decay_raw"]))
        gamma=f(.2)+f(3.8)*sigmoid
        fields=net.value_fields(u.astype(np.float64))
        mass_error=0.
        minimum=0.
        for k in range(steps):
            moment64=np.sum(state[...,None]*fields,axis=-2,dtype=np.float64)
            moment=self.control32(moment64.astype(np.float32))
            drive=p["bias"]+np.sum(moment*p["direct"],axis=-1,dtype=np.float32)
            drive[:,:LOWER]+=x[:,k]@p["input"].T
            q=f(30)*np.tanh(drive/f(30))
            velocity=f(5)*np.tanh((-gamma*s+p["boundary_bias"]+np.sum(moment*p["boundary"],axis=-1,dtype=np.float32))/f(5))
            u=q+s-s@matrix.T
            if self.arm=="moving_boundary":u+=velocity
            self.control32(u)
            up,down=net.rates(u.astype(np.float64))
            active=net.solve(up,down,state[...,:GRID],net.dt)
            event=net.dt*down[...,0]*active[...,0]
            state=np.concatenate([active+net.geo["reset"]*state[...,GRID,None],state[...,GRID+1:],event[...,None]],axis=-1)
            s+=f(net.dt)*velocity
            self.control32(s)
            net.check("mixed_active_age_state",state)
            fields=net.value_fields(u.astype(np.float64))
            mass_error=max(mass_error,float(np.max(abs(state.sum(-1)-1))))
            minimum=min(minimum,float(state.min()))
        feature=np.sum(state[...,None]*fields,axis=-2)[:,LOWER:].reshape(n,2*LOWER)
        return dict(features=feature,final_state=state,final_value_fields=fields,
                    mass_error=mass_error,minimum_state=minimum)

    def forward(self,params,inputs):
        if self.mode.startswith("fp32_trunk"):
            raw=self.low.forward(params,inputs)
            state=raw["final_state"].astype(np.float64)
            if self.mode=="fp32_trunk_fp64_final_price":
                fields=self.high.value_fields(self.low.last_control.astype(np.float64))
            else:
                fields=raw["final_value_fields"].astype(np.float64)
            feature=np.sum(state[...,None]*fields,axis=-2)[:,LOWER:].reshape(len(inputs),2*LOWER)
        elif self.mode=="fp64_law_price_fp32_controller":
            raw=self.hybrid_law(params,inputs)
            feature=raw["features"]
        elif self.mode=="fp64_trunk_quantized_parameters":
            quantized={k:v.astype(np.float32).astype(np.float64) for k,v in params.items()}
            quantized["center"],quantized["scale"]=params["center"],params["scale"]
            raw=self.high.forward(quantized,np.asarray(inputs,dtype=np.float32).astype(np.float64))
            feature=raw["features"]
        elif self.mode=="fp64_trunk_original_parameters_fp32_input":
            raw=self.high.forward(params,np.asarray(inputs,dtype=np.float32).astype(np.float64))
            feature=raw["features"]
        else:
            raw=self.high.forward(params,inputs)
            feature=raw["features"]
        standardized64=(feature-params["center"])/params["scale"]
        standardized32=standardized64.astype(np.float32)
        logits=standardized32@params["readout"].astype(np.float32)+params["offset"].astype(np.float32)
        self.control32(logits)
        return dict(prediction=logits,features=feature,final_state=raw["final_state"],
                    mass_error=raw["mass_error"],minimum_state=raw["minimum_state"],
                    mode=self.mode,final_normalization_dtype="original FP64 center/scale and FP64 arithmetic",
                    head_matmul_dtype="float32",controller_dtype_checks=self.controller_checks,
                    fp32_checked_stages=self.low.audit.copy(),fp64_checked_stages=self.high.audit.copy())
