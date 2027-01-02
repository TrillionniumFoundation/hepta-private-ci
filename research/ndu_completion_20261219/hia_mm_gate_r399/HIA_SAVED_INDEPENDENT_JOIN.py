"""Validate frozen HIA requests and independently join the exact saved payoff law."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import resource
import signal
import sys
import time
import jsonschema

ROOT = Path("/home/agent/ndu-r399-root-v5")
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (20, 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
signal.alarm(25)
started = time.monotonic_ns()
raw = (ROOT / "HIA_RECOVERY_INPUTS.json").read_bytes()
assert len(raw) < 2 << 20
bundle = json.loads(raw)
discovery = json.loads(bundle["discovery_packet"])
catalog_raw = discovery["tool_catalog"].encode()
assert hashlib.sha256(catalog_raw).hexdigest() == "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9"
catalog = json.loads(catalog_raw)
schema = next(t["inputSchema"] for t in catalog["tools"] if t["name"] == "hia_artifact")
rows = []
for item in bundle["artifact_requests"]:
    jsonschema.Draft202012Validator(schema).validate(item["request"])
    rows.append(item["name"])
files = {f["path"]: f["content"] for f in json.loads(bundle["source_packet"])["files"]}
assert hashlib.sha256(files["MM_RESULT.original.json"].encode()).hexdigest() == "746d212a0dc747b5017009f56ff41312f57b83ec7899575c36c4c7f4f4efc4ff"
work_schema = json.loads(json.loads(discovery["workload_recovered"]["stdout"]["text"])["response"]["result"]["content"])
cost_schema = json.loads(json.loads(discovery["cost_recovered"]["stdout"]["text"])["response"]["result"]["content"])
objective_schema = json.loads((ROOT / "HIA_OBJECTIVE_SCHEMA.json").read_text())
for name, definition in (("WORKLOAD.json", work_schema), ("COST_POLICY.json", cost_schema), ("OBJECTIVE.json", objective_schema)):
    jsonschema.Draft202012Validator(definition).validate(json.loads(files[name]))
workload = json.loads(files["WORKLOAD.json"])
assert len(workload["cases"]) == 12
assert workload["cases"][8]["arguments"][0] == (1 << 64) - 1
actual = json.loads(files["MM_RESULT.original.json"])["saved_evaluation"]
def read(x):
    return F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16))
old = tuple(map(read, actual["moments"]["copy"]["payoffs"]))
new = tuple(map(read, actual["moments"]["delivered"]["payoffs"]))
assert len(old) == len(new) == 34
b, eta, n = F(1, 4), F(-1, 4), len(old)
dg = sum((1-b*(a-eta))*(c-a)-b*(c-a)**2/2 for a,c in zip(old,new))/n
mean = sum(old)/n
var = sum((a-mean)**2 for a in old)/n
root_hi = read(actual["cases"][0]["inputs"]["baseline_root"][1])
assert root_hi >= 1 and root_hi**2 >= 1+var
anchor = ((mean-eta)**2+(root_hi-1)**2)/8
binding = json.loads(files["BINDING.json"])["fixed_video"]
def read_decimal(x):
    return F(int(x["numerator"]), int(x["denominator"]))
assert dg == read_decimal(binding["delta_G"])
assert anchor == read_decimal(binding["anchor_upper"])
assert dg-anchor == read_decimal(binding["prequantization_gain_lower"])
a,q,c,r,d = map(int,binding["arguments"])
integer = 15*a+2*q-15*c-2*r-d
assert integer == 2825674077
lower = F(integer,16*(1<<40))
assert lower == read_decimal(binding["quantized_gain_lower"])
assert 0 <= dg-anchor-lower < F(35,16*(1<<40))
assert (ROOT / "HIA_RECOVERY_INPUTS.json").read_bytes() == raw
result = dict(schema="hepta.ndu.hia-saved-independent-join.v1",status="PASS",
    tool_requests_validated=rows,data_schemas_validated=3,paired_atoms=34,
    u64_max_literal_preserved=True,delta_G_exact=str(dg),anchor_upper_exact=str(anchor),
    quantized_gain_lower=str(lower),integer_surplus=integer,
    new_HIA_calls=0,new_model_calls=0,source_execution=False,Core_admission=False,
    native_build=False,native_execution=False,policy_activation=False,
    loaded_jsonschema_origin=jsonschema.__file__,complete_package_closure_pinned=False,
    input_sha256=hashlib.sha256(raw).hexdigest(),elapsed_ns=time.monotonic_ns()-started)
with (ROOT / "HIA_SAVED_INDEPENDENT_JOIN.json").open("x") as out:
    out.write(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps(result,sort_keys=True))
