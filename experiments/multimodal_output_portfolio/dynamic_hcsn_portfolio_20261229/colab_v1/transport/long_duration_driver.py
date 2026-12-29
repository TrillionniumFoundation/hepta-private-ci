import sys,json,torch
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from qualify_affine_precision import qualified_grid,hcsn_types
torch.set_num_threads(2)
_,model=hcsn_types(sys.argv[2]);module=sys.modules[model.__module__]
rows=[qualified_grid(module,dtype,1e4,1e4) for dtype in (torch.float64,torch.float32)]
result={"schema":"hepta.hcsn-long-duration-grid.v1","grids":rows,"passed":all(r["passed"] for r in rows),"scope":"Specific long-duration stability regression; not universal floating-point proof"}
Path(sys.argv[3]).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
print(json.dumps(result,allow_nan=False))
assert result["passed"]
