import ast,difflib,hashlib,json,os
from pathlib import Path
b=Path("/home/qian-qi/.local/state/hepta-output-portfolio-54bd")
old=b/"lp_saved_math_read_review_v1_source";out=b/"lp_saved_math_read_review_v2_source"
os.umask(0o077);out.mkdir();(out/"history").mkdir()
names=("lp_read_audit_main.py","lp_read_audit_flow.py","lp_read_audit_arithmetic.py")
pins={"lp_read_audit_main.py":"3c1be090e07ad303b59c2458b3147084a57dcd41fca9d3bc5ea0c4f80ec6be70","lp_read_audit_flow.py":"0d6d934540c1269307b088d8439322e26ed788f716c059c613c83e38b5f5920d","lp_read_audit_arithmetic.py":"4bc3c4f6276ad3e483921e4c347df9eeb929e5ed0e44086afeed598631fa1720"}
def ident(w):return {"bytes":len(w),"sha256":hashlib.sha256(w).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(w)).encode()+b"\0"+w).hexdigest()}
def put(p,w):
 with p.open("xb") as f:f.write(w);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==w
before={};after={}
for n in names:
 w=(old/n).read_bytes();assert hashlib.sha256(w).hexdigest()==pins[n];before[n]=ident(w);put(out/"history"/n,w)
 s=w.decode()
 if n=="lp_read_audit_main.py":
  t=s.replace("record.update(passed=True,groups=10","record.update(passed=False,groups=10")
  t=t.replace('need(record["source_after"]==record["source_before"],"Independent reader source unchanged")\n    except BaseException as error:','need(record["source_after"]==record["source_before"],"Independent reader source unchanged")\n        record["passed"]=True\n    except BaseException as error:\n        record["passed"]=False')
  assert t!=s and 'record["passed"]=False\n        trace=' in t
  put(out/"completion_state.diff","".join(difflib.unified_diff(s.splitlines(True),t.splitlines(True),fromfile="v1/"+n,tofile="v2/"+n)).encode())
  s=t
 ast.parse(s);put(out/n,s.encode());after[n]=ident(s.encode())
tree=ast.parse((out/"lp_read_audit_main.py").read_text())
main=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=="main")
body=next(x for x in main.body if isinstance(x,ast.Try))
assert ast.unparse(body.body[-1])=="record['passed'] = True"
assert "Independent reader source unchanged" in ast.unparse(body.body[-2])
assert ast.unparse(body.handlers[0].body[0])=="record['passed'] = False"
updates=[x for x in ast.walk(body) if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=="update"]
assert len(updates)==1
assert next(k.value.value for k in updates[0].keywords if k.arg=="passed") is False
ns={"record":{"passed":True,"prior_success":True}}
only_assignment=ast.fix_missing_locations(ast.Module(body=[body.handlers[0].body[0]],type_ignores=[]))
exec(compile(only_assignment,"<completion-state-only>","exec"),ns)
assert ns["record"]=={"passed":False,"prior_success":True}
original=(b/"lp_saved_math_read_review_first_v1/MATHEMATICAL_READ_REVIEW.private.json").read_bytes()
assert hashlib.sha256(original).hexdigest()=="781e76804c2a67a4ccfb12aa96c98f13db2a75e6a7997b68fe85328c49f610fb"
receipt={"schema":"LP-reader-completion-correction-v2","passed":True,"checks":4,
"old_source":before,"new_source":after,"old_actual_review_unchanged":ident(original),
"actual_mathematical_review_rerun":False,"candidate_or_solver_imported":False,
"only_executed_extracted_failure_assignment_not_reader_main":True,
"scope":["success marker follows all postchecks","handler first resets false","intermediate metadata stays false","injected prior-success state becomes false"],
"numeric_bounds_unchanged":{"Taylor_argument":[0,2],"negative_log_argument":["1/4","1"]},
"old_success_remains_valid_because_no_exception_and_sources_equal":True}
put(out/"COMPLETION_STATE_QUALIFICATION.json",(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps({"passed":True,"checks":4,"new_source":after,"receipt":ident((out/"COMPLETION_STATE_QUALIFICATION.json").read_bytes())},sort_keys=True))
