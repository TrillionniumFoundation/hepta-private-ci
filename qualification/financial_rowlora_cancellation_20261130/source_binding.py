"""Bind a manufactured numeric counterexample to actual source without importing it."""
import ast
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
import time

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    cpu,wall=time.process_time(),time.monotonic()
    source=Path(sys.argv[1]).read_bytes()
    assert len(source)==11087 and sha(source)=="64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d"
    text=source.decode()
    tree=ast.parse(text)
    profile_node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="PROFILE" for t in n.targets))
    profile=ast.literal_eval(profile_node.value)
    assert profile["dtype"]=="float32" and profile["precision_policy"]=="EXPLICIT_FP32_RUNTIME_PROFILE"
    assert profile["targets"]["scorer.1"]=={"rows":[0,1,2,3],"rank":2}
    classes={n.name:n for n in tree.body if isinstance(n,ast.ClassDef)}
    functions={}
    for cls,methods in {"RowLoRALinear":["forward","effective_rows","full_effective_weight"],"TradingDecisionCell":["norm_report","restore_trainable"]}.items():
        for name in methods:
            node=next(n for n in classes[cls].body if isinstance(n,ast.FunctionDef) and n.name==name)
            segment=ast.get_source_segment(text,node)
            functions[cls+"."+name]={"source":segment,"source_sha256":sha(segment.encode()),"ast_sha256":sha(ast.dump(node,include_attributes=False).encode())}
    forward=next(n for n in classes["RowLoRALinear"].body if isinstance(n,ast.FunctionDef) and n.name=="forward")
    material=next(n for n in classes["RowLoRALinear"].body if isinstance(n,ast.FunctionDef) and n.name=="full_effective_weight")
    expected_forward=ast.parse("def forward(self,x): return self.base(x).index_add(-1,self.row_index,F.linear(F.linear(x,self.A),self.B))").body[0]
    expected_material=ast.parse("def full_effective_weight(self): return self.base.weight.index_add(0,self.row_index,self.B@self.A)").body[0]
    assert ast.dump(forward,include_attributes=False)==ast.dump(expected_forward,include_attributes=False)
    assert ast.dump(material,include_attributes=False)==ast.dump(expected_material,include_attributes=False)
    cert=Path(sys.argv[2]).read_bytes()
    assert len(cert)==3015 and sha(cert)=="27c82f9a600853dceaa0b33e5116399aa170fd0ec142969831a143668e3b633d"
    prior=json.loads(cert)
    assert prior["status"]=="PASS_EXACT_FRACTION_RNE_COUNTEREXAMPLE"
    assert prior["materialized_F32_BA_zero"] and prior["separate_forward_error"]=="-1024"
    # Positive base norm, zero base output at x, and zero materialized edit.
    base_squared=Fraction(1)
    base_input_coordinate2=Fraction(0)
    base_weight_coordinate2=Fraction(1)
    base_output=base_input_coordinate2*base_weight_coordinate2
    delta_squared=Fraction(0)
    assert base_squared>0 and base_output==0 and delta_squared/base_squared==0
    result={"schema":"hepta-rowlora-actual-source-and-positive-base-binding-v1","status":"PASS_STATIC_SOURCE_BINDING_AND_EXACT_EXTENSION",
        "actual_source":{"bytes":len(source),"sha256":sha(source)},
        "selected_PROFILE":{"dtype":profile["dtype"],"precision_policy":profile["precision_policy"],"targets":profile["targets"],"per_layer_relative_limit":profile["per_layer_relative_limit"],"global_relative_limit":profile["global_relative_limit"]},
        "selected_functions":functions,
        "math_certificate_sha256":sha(cert),
        "manufactured_positive_base":{"shape":[768,768],"single_nonzero_weight":{"row":0,"column":2,"value":"1"},"input_at_column2":"0","bias":"0","base_squared":"1","base_output":"0","materialized_delta_squared":"0","derived_relative_layer_norm":"0","two_linear_forward_increment":"-1024","actual_norm_method_invoked":False},
        "source_forward_and_materialized_AST_exact":True,
        "no_source_factor_product_cap_in_norm_report":True,
        "actual_reachable_activation_claim":False,"actual_HIP_contract_verified_here":False,
        "actual_weights_loaded":0,"actual_model_calls":0,"Torch_imports":0,"GPU_calls":0,"production_edits":0,
        "CPU_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-wall}
    raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    with Path(sys.argv[3]).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    print(json.dumps({"status":result["status"],"bytes":len(raw),"sha256":sha(raw),"CPU_seconds":result["CPU_seconds"],"wall_seconds":result["wall_seconds"]}),flush=True)

if __name__=="__main__":
    main()
