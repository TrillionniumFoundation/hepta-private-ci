import ast, pathlib, hashlib, json, difflib, tokenize, io, os, time, resource, signal
resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.alarm(10)
t0=time.monotonic();base=pathlib.Path("/dev/shm/bd719729_wsp/codespell_manual_format_candidate_v1"); rows=[];diff=[]
for name in ("check_codespell_evidence.py","test_codespell_evidence.py"):
 a=(base/"original/scripts"/name).read_bytes();b=(base/"candidate/scripts"/name).read_bytes();sa=a.decode("utf-8");sb=b.decode("utf-8")
 ta=ast.parse(sa,filename=name,type_comments=True);tb=ast.parse(sb,filename=name,type_comments=True)
 da=ast.dump(ta,annotate_fields=True,include_attributes=False);db=ast.dump(tb,annotate_fields=True,include_attributes=False);assert da==db
 comments=lambda raw:[tok.string for tok in tokenize.tokenize(io.BytesIO(raw).readline) if tok.type==tokenize.COMMENT]
 assert comments(a)==comments(b)
 desc=lambda raw:{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
 rows.append({"path":"scripts/"+name,"original":desc(a),"candidate":desc(b),"ast_equal":True,"type_comments_included":True,"comments_equal":True,"ast_sha256":hashlib.sha256(da.encode()).hexdigest(),"function_nodes":sum(isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)) for x in ast.walk(ta))})
 diff.extend(difflib.unified_diff(sa.splitlines(keepends=True),sb.splitlines(keepends=True),fromfile="a/scripts/"+name,tofile="b/scripts/"+name))
patch="".join(diff).encode();report={"schema":"hepta.codespell.manual-format-candidate.ast-review.v1","review_scope":"format-only complete-module AST and comments","files":rows,"target_imports":0,"unittest_calls":0,"business_test_reruns":0,"ruff_executions":0,"ruff_status":"NOT_RUN_LOCAL_CI_LOCKED_0_15_13_FINAL_AUTHORITY","policy_ledger_and_scan_allowances_changed":False,"ast_parse_calls":4,"elapsed_seconds_before_report_fsync":time.monotonic()-t0,"self_cpu_seconds_since_process_start":time.process_time(),"max_rss_platform_units":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"diff":{"bytes":len(patch),"sha256":hashlib.sha256(patch).hexdigest()}}
def write(name,b):
 fd=os.open(base/name,os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_WRONLY,0o600)
 try:
  off=0
  while off<len(b):off+=os.write(fd,b[off:])
  os.fsync(fd)
 finally:os.close(fd)
 assert (base/name).read_bytes()==b
write("FORMAT_ONLY.diff",patch);raw=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode();write("AST_EQUIVALENCE.json",raw)
print(raw.decode());print("---FORMAT_ONLY_DIFF---");print(patch.decode(),end="")
