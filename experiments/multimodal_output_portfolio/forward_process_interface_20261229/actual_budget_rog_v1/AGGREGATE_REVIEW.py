import hashlib,json,pathlib
base=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/shared_forward_budget_v1")
p=base/"actual_rog_v1/results/QUALIFICATION.json"
b=p.read_bytes()
if hashlib.sha256(b).hexdigest()!="db8e0d0ed6872236941631356922d8c5c9c3a8c189e48e1d5b16baa30525044b": raise ValueError("qualification identity")
q=json.loads(b)
rows=[]
for case in q["cases"]:
 d=case["details"];o=d.get("owner",d);run=o["run"]
 axes=tuple(run["initial"])
 charges={a:sum(op["ticket"]["cost"][a] for op in o["operations"]) for a in axes}
 expected={a:run["initial"][a]-charges[a] for a in axes}
 assert expected==run["remaining"] and all(v>=0 for v in expected.values())
 assert run["used_operations"]==len(o["operations"])
 statuses={v:sum(op["outcome"]==v for op in o["operations"]) for v in ("pending","succeeded","failed","stopped")}
 r={"name":case["name"],"passed":case["passed"],"remaining":expected,"operations":len(o["operations"]),"outcomes":statuses}
 if "workers" in d:
  r["worker_pids"]=[w["pid"] for w in d["workers"]]
  r["accepted"]=sum(w["accepted"] for w in d["workers"])
  assert len(set(r["worker_pids"]))==2 and r["accepted"]==1
 if "injected_exit_code" in d:
  r["injected_exit_code"]=d["injected_exit_code"];assert d["injected_exit_code"]==23
 rows.append(r)
summary={"schema":"hepta.shared-budget-independent-aggregation.v1","all_passed":q["all_passed"] and len(rows)==14 and all(r["passed"] for r in rows),"qualification":{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()},"cases":rows,"source_unchanged":q["source_unchanged"],"environment":q["environment"],"elapsed_seconds":q["elapsed_seconds"],"training_steps":0,"actual_model_calls":0,"derivation":"Read-only aggregation of all original cases, no qualification rerun"}
dest=base/"actual_rog_v1/INDEPENDENT_AGGREGATE.json"
data=(json.dumps(summary,indent=2)+"\n").encode()
with dest.open("xb") as f:f.write(data)
print(json.dumps({"path":str(dest),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"summary":summary}))
