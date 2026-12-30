import json,hashlib
from pathlib import Path
source=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/finite_state_jump_actual_colab_v1/public_review/results/NUMERICAL_COMPARISONS.json")
raw=source.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="831c9e74ac5c8e774edc3fb50230fd67aa93459dc9460997001fe562d3ec99ad"
data=json.loads(raw)
fields=("model","N","observed_error","reference_truncation_bound","target_exact_arithmetic_bound","comparison_limit","observed_refinement_ratio","passed","roundoff_bound")
rows=[{k:r[k] for k in fields} for r in data["comparisons"] if r["N"]==64]
assert len(rows)==8
out={"schema":"hepta.finite-jump-stored-n64-readout.v1","source":{"path":str(source),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},"rows":rows,"reference_summaries":[{k:r[k] for k in ("model","kind","reference_steps","exact_arithmetic_truncation_bound","roundoff_bound")} for r in data["reference_summaries"]],"field_values_copied_as_original_strings":True,"new_scientific_executions":0,"new_roots_or_reference_flows":0}
assert source.read_bytes()==raw
target=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/finite_jump_publication_inventory_v1/N64_OBSERVATION_V1.json")
blob=(json.dumps(out,indent=2,sort_keys=True)+"\n").encode()
with target.open("xb") as f:f.write(blob)
print(json.dumps({"path":str(target),"bytes":len(blob),"sha256":hashlib.sha256(blob).hexdigest(),"rows":rows}))
