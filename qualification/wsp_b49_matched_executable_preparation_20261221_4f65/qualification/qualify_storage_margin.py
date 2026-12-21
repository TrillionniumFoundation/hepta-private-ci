"""Fixed exact synthetic margin checks; no scientific inputs or optimizers."""
from fractions import Fraction as F
import json
import math
from pathlib import Path
import sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"source"))
import storage_margin as margin
import f32_box_projection as grid
import matched_io as io

raw=(ROOT/"qualification/STORAGE_MARGIN_PROTOCOL_FROZEN.json").read_bytes();protocol=json.loads(raw)
io.need(io.pin(Path(__file__).read_bytes())==protocol["test_source"],"fixed margin test source")
for name,item in protocol["source_pins"].items():io.checked({"path":str(ROOT/"source"/name),**item})
out=ROOT/"qualification/storage_margin_execution_v1";out.mkdir()
io.save(out/"CLAIM.json",{"key":protocol["key"],"protocol_sha256":io.pin(raw)["sha256"]})
checks=[]
for value in (F(0),F(2),F(49,1<<50),F(1,1<<300)):
    upper=margin.upward_sqrt64(value)
    io.need(F.from_float(upper)**2>=value,"upward sqrt exact upper")
    if value:io.need(F.from_float(math.nextafter(upper,-math.inf))**2<value,"smallest enclosing F64 sqrt")
    checks.append({"radicand":str(value),"upper_exact":str(F.from_float(upper))})
r,certificate=margin.common_radius([F(0)]*49,F(1,2),F(16))
io.need(certificate["epsilon49_exact"]==["1/33554432"]*49
        and certificate["rho_upper_exact"]=="7/33554432","49-coordinate exact dyadic norm allowance")
rho=F(certificate["rho_upper_exact"])
io.need((F.from_float(r)+rho)**2<=16<(F.from_float(math.nextafter(r,math.inf))+rho)**2,
        "largest storage-safe F64 radius for fixed upper rho")
query=F(1,2)-F(1,1<<26)
words=[grid.project_coordinate(0,F(1,2),query) for _ in range(49)]
error2=sum(((x["stored"]-query)**2 for x in words),F(0))
stored_norm2=sum((x["stored"]**2 for x in words),F(0))
io.need(error2<=rho**2 and stored_norm2<=16,"actual synthetic RN32 midpoint errors obey fixed L2 allowance")
zero,zero_cert=margin.common_radius([F(0)]*49,F(0),F(0))
io.need(zero==0 and zero_cert["rho_upper_exact"]=="0","zero-domain case")
try:margin.common_radius([F(0)]*49,F(1,2),F(1,1<<100))
except ValueError:empty=True
else:empty=False
io.need(empty,"conservative inner domain rejected without original-domain infeasibility claim")
result={"key":protocol["key"],"status":"PASS","sqrt_checks":checks,"margin_certificate":certificate,
        "synthetic_RN32_queries":49,"synthetic_quantization_error_squared":str(error2),
        "synthetic_stored_squared_norm":str(stored_norm2),"conservative_empty_rejected":True,
        "original_F32_infeasibility_claimed":False,"scientific_inputs_read":0,
        "solver_model_gradient_calls":0,"real_weight_candidates":0}
io.save(out/"RESULT.json",result);print(json.dumps(result,sort_keys=True))
