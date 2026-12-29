"""Explicit terminal boundary; a provider cannot supply a different child graph."""
from fractions import Fraction
import numpy as np
from natural400_common import owned,seal
import gc_contract as C
from gc_forward import terminal_view

KINDS=("retained_hard_constant","declared_smooth_terminal","declared_hard_lower")
def validate(value,node,definitions,provider_source):
    if type(value) is not dict or set(value)!={"node_identity","definitions","provider_source_sha256","values","derivatives","kinds","hard_gradient","scope"}:
        raise ValueError("Complete five-column actual terminal result")
    if (value["node_identity"]!=node["identity"] or value["definitions"]!=definitions
        or value["provider_source_sha256"]!=provider_source or value["hard_gradient"] is not False
        or type(value["scope"]) is not str or len(value["scope"])>512):
        raise ValueError("Same actual child, declared definitions and source")
    if any(type(value[k]) is not tuple or len(value[k])!=5 for k in ("values","derivatives","kinds")):
        raise ValueError("J and exactly four explicit quality columns")
    derivatives=[]
    for x,d,kind in zip(value["values"],value["derivatives"],value["kinds"]):
        if type(x) is not Fraction or not 0<=x<=1 or max(x.numerator.bit_length(),x.denominator.bit_length())>4096:
            raise ValueError("Bounded exact retained terminal projection")
        if kind not in KINDS:raise ValueError("Explicit hard-constant or continuous proposal scope")
        if kind=="retained_hard_constant":
            if d is not None:raise ValueError("No hard-codec straight-through gradient")
            derivatives.append(None)
        else:
            derivatives.append(C.boundary(d))
    return dict(value,derivatives=tuple(derivatives))

def evaluate(row_index,row,provider,definitions,provider_source,retain):
    if type(definitions) is not tuple or len(definitions)!=5:
        raise ValueError("Five frozen objective definition identities")
    for d in definitions:C.sha(d,"terminal definition")
    C.sha(provider_source,"terminal provider source")
    values={}
    for key in C.KEYS:
        node=row["nodes"][key]
        returned=C.call(retain,"gc.terminal."+str(row_index)+"."+repr(key),
                        provider,row_index,key,terminal_view(node))
        values[key]=validate(returned,node,definitions,provider_source)
    if any(values[k]["kinds"]!=values[C.KEYS[0]]["kinds"] for k in C.KEYS):
        raise ValueError("One declared terminal meaning in every branch")
    return values

def fixed_probe(definitions,provider_source):
    """Target-free qualification only. NOT true task quality or a training terminal."""
    def provider(row,key,node):
        vals=[];local=[]
        for m,output in enumerate(node["outputs"]):
            scale=256.0 if m==0 else 1.0
            value=(1.0+float(np.mean(output))/scale)/2.0
            b=C.zeros_boundary()
            b["output"]=tuple(owned(np.full(C.SHAPES[j],1.0/(2*scale*output.size),dtype="<f8")) if j==m
                              else b["output"][j] for j in range(4))
            vals.append(Fraction.from_float(value));local.append(b)
        joint=C.zeros_boundary()
        joint["output"]=tuple(owned(local[m]["output"][m]/4.0) for m in range(4))
        return {"node_identity":node["identity"],"definitions":definitions,
            "provider_source_sha256":provider_source,
            "values":(sum(vals,Fraction())/4,*vals),"derivatives":(joint,*local),
            "kinds":("declared_smooth_terminal",)*5,"hard_gradient":False,
            "scope":"fixed affine output probes on THIS actual child; target-free diagnostic, not hard quality"}
    return provider

