#!/usr/bin/env python3
"""Bounded readonly structural replay of the pinned cash restart predicate.
No runtime/module import, credentials, broker IO, service changes, or ledger writes.
Outputs only record positions/digests, predicate names and aggregate counts.
It is not a replacement for production OmsJournal parser or authority validation.
"""
import collections, hashlib, json, math, os, pathlib, resource, signal, stat, sys, time
ENV="/PRIVATE_EXECUTION_OWNER/.config/heptatrader/execution.env"
STATE="/PRIVATE_EXECUTION_OWNER/.local/state/heptatrader/execution"
PINS={
 "environment":("75380e4d6fc9496b5b8300e96f7f09d50e2baebce03739ec5232151d9db88e5a",1162),
 "checkpoint":("d8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447",192),
 "journal":("1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80",53092563)}
SOURCE_COMMIT="9682ccade08f936c1ffe48952e3036d06244a684"
MAX_BYTES=67108864
MAX_LINE=1048576
MAX_RECORDS=100000
MAX_RELEVANT=20000
ALLOW={"STATE_DIRECTORY","HEPTA_IB_PAPER_USER_SCOPE","HEPTA_IB_PAPER_OBSERVATION_ONLY","HEPTA_IB_EXECUTION_MODE","HEPTA_IB_PAPER_MAX_GROSS_POSITION","HEPTA_IB_PAPER_CLIENT_ID","HEPTA_IB_PAPER_QUOTE_CONTRACTS","HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID","HEPTA_IB_EXECUTION_DOMAIN_ID","HEPTA_IB_PAPER_ACCOUNT","HEPTA_EXECUTION_EXTERNAL_P1_CANARY_LMT_DAY","HEPTA_EXECUTION_EXTERNAL_QUALIFICATION_LMT_DAY"}
STR_FIELDS=("event","req_id","client_req_id","trace_id","account","execution_domain","instrument","side","strategy","source","venue_correlation_id","broker_service_epoch","broker_execution_id","broker_callback_type","status")
INT_FIELDS={"schema_version":(1,-2147483648,2147483647),"ts_ms":(0,-9223372036854775808,9223372036854775807),"order_id":(-1,-9223372036854775808,9223372036854775807),"broker_connection_epoch":(0,0,18446744073709551615),"broker_client_id":(-1,-2147483648,2147483647)}
DOUBLE_FIELDS=("qty","price","broker_remaining_quantity")
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok, code):
 if not ok:raise ValueError(code)
def meta(s):
 return {"dev":str(s.st_dev),"ino":str(s.st_ino),"size":s.st_size,"mtime_ns":str(s.st_mtime_ns),"ctime_ns":str(s.st_ctime_ns),"uid":s.st_uid,"mode":oct(stat.S_IMODE(s.st_mode)),"nlink":s.st_nlink}
def op(path, cap):
 fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
 s=os.fstat(fd)
 require(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and s.st_nlink==1 and stat.S_IMODE(s.st_mode)==0o600 and 0<s.st_size<=cap,"UNSAFE_INPUT")
 return fd,s
def small(path,pin,cap):
 fd,s=op(path,cap)
 try:
  data=b""
  while len(data)<=cap:
   x=os.read(fd,min(65536,cap+1-len(data)))
   if not x:break
   data+=x
  after=os.fstat(fd)
 finally:os.close(fd)
 require(meta(s)==meta(after),"SMALL_INPUT_CHANGED")
 require((sha(data),len(data))==pin,"SMALL_INPUT_PIN_MISMATCH")
 return data,meta(s)
def environment(data):
 vals={}
 for line in data.decode("utf-8").splitlines():
  line=line.strip()
  if not line or line.startswith("#"):continue
  k,sep,v=line.partition("=");require(bool(sep),"ENV_ASSIGNMENT")
  k=k.strip()
  if k not in ALLOW:continue
  v=v.strip()
  if len(v)>=2 and v[0] in ("'",'"') and v[-1]==v[0]:v=v[1:-1]
  require(not any(c in v for c in ("\n","\r","\\","$","\x00")),"ENV_VALUE_FORMAT")
  require(k not in vals,"DUPLICATE_ENV_KEY");vals[k]=v
 require(vals.get("STATE_DIRECTORY")==STATE,"STATE_DIRECTORY_BINDING")
 require(vals.get("HEPTA_IB_EXECUTION_MODE")=="PAPER" and vals.get("HEPTA_IB_PAPER_USER_SCOPE")=="1","PROFILE_SCOPE")
 require(vals.get("HEPTA_IB_PAPER_OBSERVATION_ONLY","0") in ("","0"),"OBSERVATION_SCOPE")
 contracts={}
 for row in vals["HEPTA_IB_PAPER_QUOTE_CONTRACTS"].split(";"):
  fs=row.split("|");require(len(fs)==5 and fs[0] not in contracts,"CONTRACT_SCHEMA");contracts[fs[0]]=fs[1:]
 mixed=vals["HEPTA_IB_PAPER_QUOTE_CONTRACTS"]=="BTC.USD|BTC|CRYPTO|PAXOS|USD;EUR.USD|EUR|CASH|IDEALPRO|USD"
 external=bool(vals.get("HEPTA_EXECUTION_EXTERNAL_P1_CANARY_LMT_DAY") or vals.get("HEPTA_EXECUTION_EXTERNAL_QUALIFICATION_LMT_DAY"))
 ctx={"account":vals["HEPTA_IB_PAPER_ACCOUNT"],"tool_source":"agent.tool:"+vals["HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID"],"broker_source":"agent:"+vals["HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID"],"domain":vals.get("HEPTA_IB_EXECUTION_DOMAIN_ID") or "PAPER","max_gross":float(vals["HEPTA_IB_PAPER_MAX_GROSS_POSITION"]),"client":int(vals["HEPTA_IB_PAPER_CLIENT_ID"]),"contracts":contracts,"uses_crypto":mixed and not external}
 require(ctx["account"] and math.isfinite(ctx["max_gross"]) and ctx["max_gross"]>0,"CONTEXT_VALUES")
 return ctx
def checkpoint(data,ctx):
 lines=data.decode("utf-8").splitlines();require(lines and lines[0]=="HFXR1","CHECKPOINT_MAGIC")
 records={};summary=[]
 for n,line in enumerate(lines[1:],2):
  if not line:continue
  f=line.split("|");require(len(f)==9,"CHECKPOINT_FIELD_COUNT")
  require(f[8]=="sha256:"+sha(line.rsplit("|",1)[0].encode()),"CHECKPOINT_PREFIXED_DIGEST")
  require(f[0]==ctx["account"] and f[1] in ctx["contracts"] and ctx["contracts"][f[1]][1]=="CASH" and f[2]==ctx["contracts"][f[1]][0],"CHECKPOINT_IDENTITY")
  base,observed,delta=map(float,f[3:6])
  require(all(math.isfinite(x) for x in (base,observed,delta,base+delta)) and abs(base+delta-observed)<=1e-6,"CHECKPOINT_NUMERIC_RELATION")
  require(f[6].isdigit() and 0<int(f[6])<=18446744073709551615,"CHECKPOINT_TIME")
  require(len(f[7])==71 and f[7].startswith("sha256:") and all(x in "0123456789abcdefABCDEF" for x in f[7][7:]),"CHECKPOINT_ANCHOR_PROOF_FORMAT")
  require(f[1] not in records,"CHECKPOINT_DUPLICATE")
  records[f[1]]={"base":base,"observed":observed,"delta":delta,"at":int(f[6])}
  summary.append({"line":n,"record_sha256":sha(line.encode()),"prefixed_digest_matches":True,"identity_and_numeric_relation_match":True})
 require(len(records)==sum(v[1]=="CASH" for v in ctx["contracts"].values()),"CHECKPOINT_CASH_COVERAGE")
 return records,summary
def pairs_hook(items):
 d={}
 for k,v in items:
  require(k not in d,"JSON_DUPLICATE_KEY");d[k]=v
 return d
def parse_float(text):
 v=float(text);require(math.isfinite(v),"JSON_NONFINITE")
 significand=text.lower().split("e",1)[0]
 require(v!=0.0 or not any(c in "123456789" for c in significand),"JSON_NONZERO_UNDERFLOW")
 return v
def parse_constant(_):raise ValueError("JSON_CONSTANT")
def project(obj,line_no,digest):
 require(type(obj) is dict,"JSON_NOT_OBJECT")
 e={"_line":line_no,"_sha":digest}
 for k in STR_FIELDS:
  v=obj.get(k,"");require(type(v) is str,"PROJECTED_STRING_TYPE");e[k]=v
 for k,(default,lo,hi) in INT_FIELDS.items():
  v=obj.get(k,default);require(type(v) is int and lo<=v<=hi,"PROJECTED_INTEGER_TYPE");e[k]=v
 require(1<=e["schema_version"]<=4 and e["event"] and e["broker_client_id"]>=-1,"PROJECTED_SCHEMA")
 for k in DOUBLE_FIELDS:
  v=obj.get(k,0)
  require(type(v) in (int,float),"PROJECTED_NUMBER_TYPE")
  v=float(v);require(math.isfinite(v),"PROJECTED_NUMBER_NONFINITE");e[k]=v
 if not e["req_id"]:e["req_id"]=e["client_req_id"]
 if not e["client_req_id"]:e["client_req_id"]=e["req_id"]
 return e
def ref(e):return {"line":e["_line"],"record_sha256":e["_sha"],"event_type":e["event"]}
def scan(ctx,at):
 path=STATE+"/oms-journal.jsonl";fd,before=op(path,MAX_BYTES)
 require(before.st_size==PINS["journal"][1],"JOURNAL_SIZE_CHANGED")
 h=hashlib.sha256();counts=collections.Counter();events=[];max_line=0;total=0;firstlast={}
 try:
  with os.fdopen(fd,"rb",buffering=1048576,closefd=False) as f:
   for n in range(1,MAX_RECORDS+2):
    raw=f.readline(MAX_LINE+1)
    if not raw:break
    require(n<=MAX_RECORDS,"RECORD_LIMIT")
    require(len(raw)<=MAX_LINE and raw.endswith(b"\n"),"RECORD_BYTE_OR_TORN_LIMIT")
    total+=len(raw);require(total<=MAX_BYTES,"FILE_READ_LIMIT");h.update(raw);max_line=max(max_line,len(raw))
    obj=json.loads(raw.decode("utf-8"),object_pairs_hook=pairs_hook,parse_float=parse_float,parse_constant=parse_constant)
    e=project(obj,n,sha(raw[:-1]));counts["records"]+=1
    counts["economic_fields_records"]+=int(any(k.startswith("broker_econ_") for k in obj))
    if e["ts_ms"]<=0 or e["ts_ms"]<=at:counts["at_or_before_checkpoint"]+=1;continue
    counts["after_checkpoint"]+=1
    if e["source"] not in (ctx["tool_source"],ctx["broker_source"]):counts["other_source"]+=1;continue
    c=ctx["contracts"].get(e["instrument"])
    if ctx["uses_crypto"] and c==["BTC","CRYPTO","PAXOS","USD"] and e["instrument"]=="BTC.USD":
     counts["separate_crypto"]+=1;continue
    counts["runtime_projection_events"]+=1
    if e["event"] not in ("place_sent","flatten_sent","broker_order_accepted","broker_execution","broker_order_status"):continue
    require(len(events)<MAX_RELEVANT,"RELEVANT_RECORD_LIMIT")
    events.append(e);counts["kept_"+e["event"]]+=1
  after=os.fstat(fd)
 finally:os.close(fd)
 require(meta(before)==meta(after),"JOURNAL_METADATA_CHANGED")
 require(total==PINS["journal"][1] and h.hexdigest()==PINS["journal"][0],"JOURNAL_SHA_CHANGED")
 return events,dict(counts),{"before":meta(before),"after":meta(after),"sha256":h.hexdigest(),"bytes":total,"max_line_bytes":max_line,"projection_count":len(events)}
def side(x):
 if x=="BOT":return "BUY"
 if x=="SLD":return "SELL"
 return x
def reject(code,pred,e=None,**extra):
 return {"production_reason":code,"predicate":pred,"record":ref(e) if e else None,**extra}
def evaluate(events,ctx,baselines):
 submitted={};acceptances=[];executions=[];statuses=[];c=collections.Counter()
 for e in events:
  typ=e["event"]
  if typ in ("place_sent","flatten_sent"):
   bad=[name for name,ok in [
    ("tool_source",e["source"]==ctx["tool_source"]),("nonnegative_order",e["order_id"]>=0),("session",bool(e["trace_id"])),("account",e["account"]==ctx["account"]),("domain",e["execution_domain"]==ctx["domain"]),("strategy",e["strategy"]=="agent-native"),("instrument",bool(e["instrument"])),("correlation",bool(e["venue_correlation_id"])),("positive_quantity",math.isfinite(e["qty"]) and e["qty"]>0)] if not ok]
   if bad:return reject("IB_FX_CASH_RESTART_CATCHUP_SUBMISSION_INVALID","submission_identity",e,failed_fields=bad),dict(c)
   old=submitted.get(e["order_id"])
   if old and any(old[k]!=e[k] for k in ("venue_correlation_id","ts_ms","req_id")):return reject("IB_FX_CASH_RESTART_CATCHUP_SUBMISSION_INVALID","duplicate_submission_changed",e),dict(c)
   submitted[e["order_id"]]=dict(e,accepted=False,acceptance=None)
  elif typ=="broker_order_accepted" and e["source"]==ctx["broker_source"]:acceptances.append(e)
  elif typ=="broker_execution" and e["source"]==ctx["broker_source"]:executions.append(e)
  elif typ=="broker_order_status" and e["source"]==ctx["broker_source"]:statuses.append(e)
 for e in acceptances:
  s=submitted.get(e["order_id"])
  if s is None:c["acceptance_without_submission"]+=1;continue
  tests=[("command",not e["req_id"] or not s["req_id"] or e["req_id"]==s["req_id"]),("correlation",not e["venue_correlation_id"] or e["venue_correlation_id"]==s["venue_correlation_id"]),("session",e["trace_id"]==s["trace_id"]),("account",e["account"]==ctx["account"]),("strategy",e["strategy"]=="agent-native"),("domain",e["execution_domain"]==s["execution_domain"]),("instrument",e["instrument"]==s["instrument"]),("side",e["side"]==s["side"]),("quantity",e["qty"]==s["qty"]),("service_epoch",bool(e["broker_service_epoch"])),("connection_epoch",e["broker_connection_epoch"]!=0),("acceptance_time",e["ts_ms"]<=s["ts_ms"] and s["ts_ms"]-e["ts_ms"]<=5000)]
  bad=[name for name,ok in tests if not ok]
  if bad:return reject("IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID","acceptance_identity",e,failed_fields=bad),dict(c)
  if s["accepted"] and any(s[k]!=e[k] for k in ("broker_service_epoch","broker_connection_epoch")):return reject("IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID","acceptance_epoch_conflict",e),dict(c)
  s.update(accepted=True,broker_service_epoch=e["broker_service_epoch"],broker_connection_epoch=e["broker_connection_epoch"],acceptance_req=e["req_id"],broker_client_id=e["broker_client_id"],acceptance=e)
  c["accepted_records"]+=1
 completed=set();economic=set();execution_ids=set();advanced={k:dict(v) for k,v in baselines.items()}
 for e in executions:
  s=submitted.get(e["order_id"])
  if s is None or not s["accepted"]:c["execution_without_accepted_submission"]+=1;continue
  tests=[("service_epoch",e["broker_service_epoch"]==s["broker_service_epoch"]),("connection_epoch",e["broker_connection_epoch"]==s["broker_connection_epoch"]),("session",e["trace_id"]==s["trace_id"]),("account",e["account"]==ctx["account"]),("strategy",e["strategy"]=="agent-native"),("domain",e["execution_domain"]==s["execution_domain"]),("instrument",e["instrument"]==s["instrument"]),("execution_id",bool(e["broker_execution_id"])),("quantity",0<e["qty"]<=s["qty"]),("price",e["price"]>0)]
  bad=[name for name,ok in tests if not ok]
  if bad:
   c["execution_callback_skipped"]+=1
   for name in bad:c["execution_skipped_"+name]+=1
   continue
  if e["venue_correlation_id"] and e["venue_correlation_id"]!=s["venue_correlation_id"]:return reject("IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID","execution_correlation_mismatch",e),dict(c)
  economic.add(e["order_id"])
  if e["order_id"] in completed:continue
  if e["broker_execution_id"] in execution_ids:continue
  execution_ids.add(e["broker_execution_id"]);direction=side(e["side"])
  if direction!=side(s["side"]) or direction not in ("BUY","SELL"):return reject("IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID","execution_side_mismatch",e),dict(c)
  if e["qty"]<s["qty"]:c["partial_execution"]+=1;continue
  b=advanced.get(e["instrument"])
  if b is None:return reject("IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID","missing_cash_baseline",e),dict(c)
  delta=b["delta"]+(e["qty"] if direction=="BUY" else -e["qty"])
  if not math.isfinite(delta) or abs(delta)>ctx["max_gross"]+1e-6 or not math.isfinite(b["base"]+delta):return reject("IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID","execution_delta_bound",e),dict(c)
  b.update(delta=delta,observed=b["base"]+delta,at=max(b["at"],e["ts_ms"]));completed.add(e["order_id"])
 cancelled=set()
 for e in statuses:
  s=submitted.get(e["order_id"])
  if s is None or not s["accepted"] or e["status"] not in ("Cancelled","ApiCancelled"):continue
  tests=[("command",bool(s["req_id"]) and s["acceptance_req"]==s["req_id"] and e["req_id"]==s["req_id"]),("correlation",e["venue_correlation_id"]==s["venue_correlation_id"]),("session",e["trace_id"]==s["trace_id"]),("account",e["account"]==ctx["account"]),("strategy",e["strategy"]=="agent-native"),("domain",e["execution_domain"]==s["execution_domain"]),("instrument",e["instrument"]==s["instrument"]),("side",side(e["side"])==side(s["side"])),("callback",e["broker_callback_type"]=="orderStatus"),("service_epoch",e["broker_service_epoch"]==s["broker_service_epoch"]),("connection_epoch",e["broker_connection_epoch"]==s["broker_connection_epoch"]),("client",ctx["client"]>=0 and s["broker_client_id"]==ctx["client"] and e["broker_client_id"]==ctx["client"]),("status_time",e["ts_ms"]>=s["ts_ms"]),("zero_quantity",e["qty"]==0.0),("zero_price",e["price"]==0.0),("remaining",e["broker_remaining_quantity"] in (0.0,s["qty"])),("no_execution_id",not e["broker_execution_id"])]
  bad=[name for name,ok in tests if not ok]
  if bad:return reject("IB_FX_CASH_RESTART_CATCHUP_NOFILL_IDENTITY_INVALID","zero_fill_identity",e,failed_fields=bad),dict(c)
  if any((x["venue_correlation_id"] and x["venue_correlation_id"]==s["venue_correlation_id"]) or (x["req_id"] and x["req_id"]==s["req_id"]) for x in executions):return reject("IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT","zero_fill_execution_conflict",e),dict(c)
  if e["order_id"] in economic:return reject("IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT","zero_fill_economic_conflict",e),dict(c)
  if any(x["req_id"]==s["req_id"] and x["venue_correlation_id"]==s["venue_correlation_id"] and (x["qty"]!=0.0 or x["price"]!=0.0 or x["status"]=="Filled") for x in statuses):return reject("IB_FX_CASH_RESTART_CATCHUP_NOFILL_CONFLICT","zero_fill_status_conflict",e),dict(c)
  cancelled.add(e["order_id"])
 c.update({"submitted_orders":len(submitted),"accepted_orders":sum(s["accepted"] for s in submitted.values()),"completed_orders":len(completed),"economic_evidence_orders":len(economic),"zero_fill_cancelled_orders":len(cancelled),"execution_records":len(executions),"status_records":len(statuses)})
 unclosed=[s for _,s in sorted(submitted.items()) if s["accepted"] and s["order_id"] not in completed and s["order_id"] not in cancelled]
 if unclosed:
  witnesses=[]
  for s in unclosed[:32]:
   xs=[e for e in executions if e["order_id"]==s["order_id"]];ss=[e for e in statuses if e["order_id"]==s["order_id"]]
   witnesses.append({"submission":ref(s),"acceptance":ref(s["acceptance"]),"execution_records":len(xs),"status_records":len(ss),"matching_callback_records":[ref(e) for e in (xs+ss)[:64]],"cancelled_status_candidates":sum(e["status"] in ("Cancelled","ApiCancelled") for e in ss),"filled_status_candidates":sum(e["status"]=="Filled" for e in ss)})
  return reject("IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID","accepted_and_not_completed_and_not_zero_fill_cancelled",unclosed[0],source_lines=[303,304,305,306,307,308,309],unclosed_count=len(unclosed),witnesses=witnesses),dict(c)
 return {"production_reason":"","predicate":"catchup_predicates_satisfied","post_numeric_valid":all(math.isfinite(b["base"]+b["delta"]) and abs(b["base"]+b["delta"]-b["observed"])<=1e-6 for b in advanced.values())},dict(c)
def main():
 resource.setrlimit(resource.RLIMIT_CPU,(30,35));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));signal.alarm(45)
 start=time.monotonic();cpu=time.process_time()
 env,em=small(ENV,PINS["environment"],65536);ctx=environment(env)
 cp,cm=small(STATE+"/ib-fx-cash-restart-attestation",PINS["checkpoint"],16384);baselines,cs=checkpoint(cp,ctx)
 events,scan_counts,journal=scan(ctx,max(b["at"] for b in baselines.values()))
 result,eval_counts=evaluate(events,ctx,baselines)
 env2,_=small(ENV,PINS["environment"],65536);cp2,_=small(STATE+"/ib-fx-cash-restart-attestation",PINS["checkpoint"],16384)
 require(env2==env and cp2==cp,"CONFIG_AFTER_PIN")
 output={"schema":"hepta.pocket4.cash-restart-structural-audit.v1","status":"readonly_structural_diagnosis_complete","source_commit":SOURCE_COMMIT,"observed_unix_ns":str(time.time_ns()),"source_file":"HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp","source_git_blob":"2c25816274a91aa33021b3b5a4d39cbd92aaa503","input_pins":PINS,"journal":journal,"checkpoint_rows":cs,"scan_counts":scan_counts,"evaluation_counts":eval_counts,"result":result,"observed_service_reason_matches":result["production_reason"]=="IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID","limits":{"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),"as":list(resource.getrlimit(resource.RLIMIT_AS)),"alarm_seconds":45,"max_file_bytes":MAX_BYTES,"max_line_bytes":MAX_LINE,"max_records":MAX_RECORDS,"max_relevant":MAX_RELEVANT},"resources":{"wall_seconds":time.monotonic()-start,"cpu_seconds":time.process_time()-cpu,"rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},"scope":{"production_parser_executed":False,"production_catchup_binary_executed":False,"complete_original_credential_anchor_revalidated":False,"projected_catchup_predicates_checked":True,"credential_files_opened":0,"broker_requests":0,"model_calls":0,"service_changes":0,"ledger_writes":0,"orders":0}}
 print(json.dumps(output,sort_keys=True))
if __name__=="__main__":
 try:main()
 except Exception as exc:
  print(json.dumps({"schema":"hepta.pocket4.cash-restart-structural-audit.v1","status":"failed_preserved","error_type":type(exc).__name__,"error_code":str(exc) if type(exc) is ValueError else "READONLY_DIAGNOSTIC_ERROR","no_retry_performed":True},sort_keys=True))
  raise SystemExit(1)
