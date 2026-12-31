"""Bind an entire admitted alpha archive to a numeric bank and native scorer."""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
from types import MappingProxyType

from ..ndu_alpha_20261231 import compiler, model as head_model
from ..numeric_bank_native_20261231 import binding as bank_binding
from . import raw


def digest(value):return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def runtime_identity(native):
    dependencies=(compiler,head_model,bank_binding,bank_binding.floating,
        bank_binding.hia_loader,bank_binding.native_f32_patch_adapter,
        bank_binding.native_regime,raw)
    record=dict(schema="hepta.ndu-alpha-native-runtime.v1",source=native.receipt["source"],
        native_image=native.receipt["native_image"],installation=native.receipt["installation"],
        dependencies={m.__name__:digest(Path(m.__file__).read_bytes()) for m in dependencies},
        binding_sha256=digest(Path(__file__).read_bytes()),
        coefficient_contract="exact Q24, abs<=8, common +8 bias; no rounding",
        posterior_contract="original numeric-bank Q30 checkpoint; normalize actual integer mass",
        selection="actual HIA unsigned64 row scores and first maximum")
    return digest(canonical(record)),record


@dataclass(frozen=True)
class BoundNDUHead:
    weights:bytes
    bank:bank_binding.BoundNumericBank
    runtime_id:str

    def __post_init__(self):
        if (type(self.weights) is not bytes or type(self.bank) is not bank_binding.BoundNumericBank
                or not bank_binding.valid_identity(self.runtime_id)):
            raise ValueError("immutable complete NDU weights, numeric bank and runtime required")
        head=head_model.NDUHead(self.weights,self.bank.model)
        configs={}
        for phase in ("genesis","ordinary"):
            for horizon in range(head.horizon+1):
                key=phase+"_"+str(horizon)
                matrix=head.weights[key]
                if not 1<=len(matrix)<=2047:raise ValueError("native alpha row budget exceeded")
                rows=[]
                for row in matrix:
                    values=[]
                    for word in row:
                        scaled=float(word)*raw.Q24
                        if abs(float(word))>8 or scaled!=int(scaled):
                            raise ValueError("every alpha word must be exact Q24 and bounded by eight")
                        values.append(int(scaled))
                    rows.append(values)
                configs[key]=raw.config(rows,0 if phase=="genesis" else 1)
        for name,value in dict(head=head,head_id=head.identity,weights_id=digest(self.weights),
                model_id=self.bank.model_id,bank_weights_id=self.bank.weights_id,
                configs=MappingProxyType(configs)).items():object.__setattr__(self,name,value)

    def query(self,native,state,horizon=None):
        self.bank.validate(state)
        if runtime_identity(native)[0]!=self.runtime_id:
            raise ValueError("native scorer runtime mismatch")
        horizon=self.head.horizon if horizon is None else horizon
        if type(horizon) is not int or not 0<=horizon<=self.head.horizon:
            raise ValueError("remaining observation horizon outside compiled head")
        k,cursor=struct.unpack_from("<II",state.payload,4)
        words=struct.unpack_from("<"+"I"*(2*k),state.payload,12)
        table=("genesis" if cursor==0 else "ordinary")+"_"+str(horizon)
        matrix=self.head.weights[table]
        rows=len(matrix)
        envelope=raw.state(words,rows,cursor)
        status,after,receipt=native.query(self.configs[table],envelope)
        if status:raise RuntimeError("admitted NDU query rejected by native scorer: "+str(status))
        prefix=16+8*k
        if after[:prefix]!=envelope[:prefix]:raise RuntimeError("native query modified original posterior or clock")
        scores=struct.unpack_from("<"+"Q"*rows,after,prefix)
        selected=struct.unpack_from("<I",after,len(after)-4)[0]
        if selected!=max(range(rows),key=lambda r:scores[r]):raise RuntimeError("native row selection does not match returned scores")
        mass=sum(words)
        values=[F(s-raw.BIAS*mass,raw.Q24*mass) for s in scores]
        delta=[F.from_float(float(x)) for x in self.head.weights[table+"_rounding"]]
        low,high=[v-e for v,e in zip(values,delta)],[v+e for v,e in zip(values,delta)]
        policies=self.head.weights[table+"_policy"]
        action=int(policies[selected,0])
        action_low=max(low[i] for i in range(rows) if int(policies[i,0])==action)
        other_high=max(high[i] for i in range(rows) if int(policies[i,0])!=action)
        result=dict(schema="hepta.ndu-native-decision.v1",head_id=self.head_id,head_archive=self.weights_id,
            model_id=self.model_id,bank_archive=self.bank_weights_id,bank_runtime=state.runtime_id,
            scorer_runtime=self.runtime_id,bank_config=state.config_id,
            state_payload_sha256=digest(state.payload),cursor=cursor,remaining_horizon=horizon,
            table=table,selected_row=selected,action=action,
            kind="observe" if action==self.head.actions else "terminal",
            child_rows=policies[selected,1:].tolist(),posterior_mass_units=mass,
            posterior_mass_deficit=raw.Q30-mass,value_fraction=str(values[selected]),
            optimal_value_interval_fractions=[str(max(low)),str(max(high))],
            selected_policy_regret_bound_fraction=str(max(F(0),max(high)-low[selected])),
            action_stable_to_weight_rounding_at_same_q30_belief=action_low>other_high,
            largest_coefficient_abs=max(abs(float(x)) for x in matrix.ravel()),
            state_was_modified=False,external_action_executed=False,
            scope="numerical decision only; external owner authority and full filtering error are separate")
        return result,receipt
