import ast,difflib,hashlib,json,os,pathlib,stat,sys
p=json.loads(sys.stdin.buffer.read())
out=pathlib.Path(p["root"])
expected="/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/natural_inputs/finite_census_interval_source_review_v2"
if str(out)!=expected: raise ValueError("fixed new independent review directory")
def identity(path):
 q=pathlib.Path(path);s=q.lstat()
 if q.is_symlink() or not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or not 0<s.st_size<=131072: raise ValueError("bounded regular source")
 raw=q.read_bytes()
 return {"path":str(q),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def verify():
 result=[]
 for row in p["pins"]:
  got=identity(row["path"])
  if got!=row: raise ValueError("source pin changed: "+row["path"])
  result.append(got)
 return result
def text(path): return pathlib.Path(path).read_text()
def tree(path): return ast.parse(text(path),filename=str(path))
def dump(node): return ast.dump(node,include_attributes=False)
def named(t,name):
 for n in t.body:
  if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==name:return n
 raise ValueError("missing AST name "+name)
def literal(t,name):
 for n in t.body:
  if isinstance(n,ast.Assign) and any(isinstance(a,ast.Name) and a.id==name for a in n.targets):return ast.literal_eval(n.value)
 raise ValueError("missing literal "+name)
before=verify()
old=pathlib.Path(p["old_root"]);new=pathlib.Path(p["new_root"])
freeze=json.loads(text(new/"SOURCE_FREEZE_V2.json"))
locations=json.loads(text(new/"SOURCE_LOCATIONS_V2.json"))
if freeze["files"]!=locations["files"] or len(freeze["files"])!=13:raise ValueError("same 13 source locations")
for row in freeze["files"]:
 r=pathlib.PurePosixPath(row["relative_path"])
 if r.is_absolute() or ".." in r.parts or new/r!=pathlib.Path(row["path"]):raise ValueError("fixed relative source origin")
 got=identity(new/r)
 if got!={k:row[k] for k in ("path","bytes","sha256")}:raise ValueError("freeze row")
revision=json.loads(text(new/"SOURCE_REVISION_V2.json"))
patch=""
for row in revision["changed_sources"]:
 a,b=row["old"],row["new"]
 if identity(a["path"])!=a or identity(b["path"])!=b:raise ValueError("revision identity")
 patch+="".join(difflib.unified_diff(text(a["path"]).splitlines(True),text(b["path"]).splitlines(True),fromfile="v1/"+pathlib.Path(a["path"]).name,tofile="v2/"+pathlib.Path(b["path"]).name))
if patch.encode()!=(new/"REVISION_V2.patch").read_bytes():raise ValueError("exact patch mismatch")
o=old/"science_repo/finite_census_interval_v1";n=new/"science_repo/finite_census_interval_v2"
primitive_names=[x.name for x in tree(o/"interval_fixed.py").body if isinstance(x,(ast.FunctionDef,ast.ClassDef))]
for name in primitive_names:
 if dump(named(tree(o/"interval_fixed.py"),name))!=dump(named(tree(n/"interval_fixed.py"),name)):raise ValueError("primitive changed "+name)
for name in ("cosh_point","log_cosh_point","inverse"):
 if dump(named(tree(o/"elementary.py"),name))!=dump(named(tree(n/"elementary.py"),name)):raise ValueError("unchanged kernel differs "+name)
for name in ("_unit_loss","payoff","moments","deterministic_fees","value","regret","record_moments"):
 if dump(named(tree(o/"census.py"),name))!=dump(named(tree(n/"census.py"),name)):raise ValueError("unchanged census function "+name)
old_suite=named(tree(o/"qualify.py"),"run_suite");new_suite=named(tree(n/"qualify.py"),"run_suite")
def suite_without_record(t):
 return ast.Module(body=[x for x in t.body if not (isinstance(x,ast.FunctionDef) and x.name=="record")],type_ignores=[])
if dump(suite_without_record(old_suite))!=dump(suite_without_record(new_suite)):raise ValueError("qualification cases changed")
for name in ("COSH_TERMS","LOG_TERMS","ROOT_BITS","MAX_ROOT_STEPS"):
 if literal(tree(o/"elementary.py"),name)!=literal(tree(n/"elementary.py"),name):raise ValueError("threshold changed")
for name in ("EXPECTED_RECORDS","EXPECTED_REJECTIONS"):
 if literal(tree(o/"qualify.py"),name)!=literal(tree(n/"qualify.py"),name):raise ValueError("case count changed")
words=literal(tree(n/"interval_fixed.py"),"PROFILE_WORDS")
original=literal(tree(p["profile_source"]),"PROFILE_WORDS")
order=("delta","rho","lambda","beta","M","rate")
if tuple(words[k] for k in order)!=original:raise ValueError("original six words differ")
asts=[]
for row in p["pins"]:
 if row["path"].endswith(".py"):
  t=tree(row["path"])
  asts.append({"path":row["path"],"AST_passed":True})
after=verify()
if before!=after:raise ValueError("source changed during review")
mechanical={"schema":"hepta.independent-finite-census-interval-mechanical.v2","state":"SOURCE_ONLY","passed":True,"pins_before":before,"pins_after":after,"pins_count":len(before),"frozen_files":len(freeze["files"]),"AST_files":asts,"patch_identity":identity(new/"REVISION_V2.patch"),"revision_pairs":len(revision["changed_sources"]),"unchanged_primitive_AST_definitions":primitive_names,"unchanged_elementary_AST":["cosh_point","log_cosh_point","inverse"],"unchanged_census_AST":["_unit_loss","payoff","moments","deterministic_fees","value","regret","record_moments"],"run_suite_case_AST_unchanged_except_record_helper":True,"original_profile_words_equal":True,"original_profile_source":identity(p["profile_source"]),"profile_word_order":list(order),"candidate_imports":0,"numeric_evaluations":0,"candidate_calls":0,"qualification_cases_executed":0}
os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
def save(name,value):
 b=(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 if len(b)>131072:raise ValueError("bounded review file")
 q=out/name
 with q.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return identity(q)
rows=[save(name,value) for name,value in p["documents"].items()]
rows.append(save("AUDIT_AND_WRITE_V2.py",p["writer_source"]))
rows.append(save("MECHANICAL_IDENTITY_REVIEW_V2.json",mechanical))
manifest={"schema":"hepta.independent-finite-census-review-manifest.v2","state":"SOURCE_ONLY","result":"PASS_SOURCE_DELTA","files":rows,"candidate_imports":0,"numeric_evaluations":0,"source_pin_count":len(before),"manual_checks":12}
m=save("REVIEW_MANIFEST_V2.json",manifest)
print(json.dumps({"files":rows,"manifest":m,"pins":len(before),"AST_count":len(asts),"candidate_imports":0,"numeric_evaluations":0},sort_keys=True))
