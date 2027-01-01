#!/usr/bin/env python3
"""Full-byte HIA projection-frame memo controls; original typed oracle retained."""
import argparse,ctypes,gc,hashlib,importlib.util,json,os,pathlib,struct,sys,time,traceback,resource
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

CONTROL=int.from_bytes(b"HPDMAN01","little")
CACHED=int.from_bytes(b"HPDCAC01","little")
BASE=608
HEADER=128
MAX_KEY=48*1024*1024
ENTRY=56
MAX_ENTRIES=8
MAX_RETAINED=48*1024*1024
DESCRIPTORS=HEADER+MAX_KEY
GUARD=b"\xb7"*31
INVALID=0xffffffff
SHORT=0xfffffffe

def load_raw(path):
 spec=importlib.util.spec_from_file_location("complete_projection_original_raw",path)
 module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module);return module

class Cache:
 def __init__(self,library,symbol,raw,entries=8,budget=MAX_RETAINED):
  self.raw=raw;self.library=ctypes.CDLL(str(library));self.entry=getattr(self.library,symbol)
  self.entry.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;self.entry.restype=ctypes.c_uint64
  self.entries=entries;self.budget=budget;self.size=BASE+DESCRIPTORS+entries*ENTRY+budget
  assert 0<=entries<=MAX_ENTRIES and 0<=budget<=MAX_RETAINED
  assert self.size<=BASE+DESCRIPTORS+MAX_ENTRIES*ENTRY+MAX_RETAINED
  self.control_counts=Counter();self.allocations=1
  self.region=bytearray(len(GUARD)+self.size+len(GUARD));self.region[:31]=GUARD;self.region[-31:]=GUARD
  self.work=memoryview(self.region)[31:-31]
  self.array=(ctypes.c_ubyte*len(self.region)).from_buffer(self.region)
  self.pointer=ctypes.cast(ctypes.byref(self.array,31),ctypes.c_void_p)
  self.attempted=Counter();self.verified=Counter();self.cases=Counter()
  self.control(1,"create")
 def verify(self,group):self.verified[group]+=1
 def case_done(self,group):self.cases[group]+=1
 def _call(self,source,expected,group,output_size=177):
  source=bytes(source);src=bytearray(GUARD+source+GUARD);out=bytearray(GUARD+b"\xa5"*output_size+GUARD)
  sa=(ctypes.c_ubyte*len(src)).from_buffer(src);oa=(ctypes.c_ubyte*len(out)).from_buffer(out)
  before=hashlib.sha256(self.work).digest()if expected in(INVALID,SHORT)else None
  self.attempted[group]+=1
  value=self.entry(ctypes.cast(ctypes.byref(sa,31),ctypes.c_void_p),len(source),
                   ctypes.cast(ctypes.byref(oa,31),ctypes.c_void_p),output_size,self.pointer,self.size)
  assert value==expected,(group,value,expected)
  assert src==GUARD+source+GUARD and out[:31]==out[-31:]==self.region[:31]==self.region[-31:]==GUARD
  body=bytes(out[31:-31])
  if expected in(INVALID,SHORT):
   assert body==b"\xa5"*output_size and hashlib.sha256(self.work).digest()==before,group
   self.verify(group)
  else:assert body[expected:]==b"\xa5"*(output_size-expected),group
  return body[:expected]if expected<INVALID-1 else body,self.work
 def call(self,source,workspace,expected,group,output_size=177):
  packet=bytearray(source);self.raw.put(packet,0,CACHED)
  return self._call(packet,expected,group,output_size)
 def control(self,action,group):
  request=struct.pack("<8Q",CONTROL,action,BASE,self.entries if action==1 else 0,
                      self.budget if action==1 else 0,0,0,0)
  out,_=self._call(request,64,group)
  result=struct.unpack("<8Q",out);assert result[:3]==(1,action,BASE)
  self.verify(group);self.control_counts[action]+=1;return result
 def stats(self):return self.control(3,"statistics")
 def reset(self):
  self.control(2,"destroy")
  self.control(1,"create")
 def close(self):
  self.control(2,"destroy")
  # Verify every private state byte is cleared without copying a second extent.
  h=hashlib.sha256();zero=bytes(1<<20)
  for start in range(0,self.size,len(zero)):h.update(zero[:min(len(zero),self.size-start)])
  assert hashlib.sha256(self.work).digest()==h.digest()
 def exchange(self,case,group,capacity=65536):
  session=self.raw.Session(self,case,group);session.run(capacity)
  return session
 def identity(self):
  assert self.region[:31]==self.region[-31:]==GUARD
  return {"size":self.size,"entries":self.entries,"budget":self.budget}

def digest_key(raw,case):
 return b"".join(struct.pack(">Q",len(p))+p for p in raw.canonical_parts(case))

def run(library,symbol,raw_path,report_path):
 raw=load_raw(raw_path);started=time.monotonic();caches=[];cache=None
 inputs=[{"path":str(p),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}for p in(library,raw_path,pathlib.Path(__file__))]
 report={"schema":"codex.hia.memory-projection-digest-memo-raw.v3","passed":False,"native_calls":0,
         "skipped":0,"retries":0,"inputs":inputs,"rust_tests":0,"capacity_qualified":False,"symbol":symbol}
 try:
  cache=Cache(library,symbol,raw);caches.append(cache)
  # First compare all 27 fields after warming their complete, unmodified population.
  cases=((1,raw.head(7),raw.HEAD_FIELDS),(2,raw.node(7),raw.NODE_FIELDS),(3,raw.edge(7),raw.EDGE_FIELDS))
  for domain,base,schema in cases:
   original=raw.Case(1,b"memo-field",(base,))if domain==1 else raw.Case(2,b"memo-field",(base,),(raw.edge(7),))if domain==2 else raw.Case(2,b"memo-field",(raw.node(7),),(base,))
   cache.exchange(original,"field_baseline");cache.exchange(original,"field_baseline_hit",31)
   for index,kind in enumerate(schema):
    replacement=b"\0\xcf\x80:changed"if kind=="text"else raw.I64_MAX if kind=="number"else raw.I64_MAX
    changed=raw.altered(base,index,replacement);assert changed!=base
    candidate=raw.Case(1,b"memo-field",(changed,))if domain==1 else raw.Case(2,b"memo-field",(changed,),(raw.edge(7),))if domain==2 else raw.Case(2,b"memo-field",(raw.node(7),),(changed,))
    assert digest_key(raw,candidate)!=digest_key(raw,original)
    before=cache.stats();cache.exchange(candidate,"every_field",31);middle=cache.stats()
    assert middle[5]==before[5]+1 and middle[4]==before[4]
    cache.exchange(candidate,"every_field_hit",7);after=cache.stats();assert after[4]==middle[4]+1
  report["field_mutations"]=27
  # Complete original valid corpus, preserving every field and the original chunk splits.
  corpus_cases=Counter()
  for group,case,capacity in raw.semantic_cases():
   cache.exchange(case,"corpus_"+group,capacity);middle=cache.stats()
   cache.exchange(case,"warm_"+group,capacity);after=cache.stats()
   assert after[4]==middle[4]+1,(group,middle,after)
   corpus_cases[group]+=1
  report["original_valid_cases"]=dict(corpus_cases)
  # Full-key framing and word/tail differences, plus the original None/MIN equivalence.
  pairs=[
   (raw.Case(1,b"x",(raw.altered(raw.head(1),0,b"ab"),)),raw.Case(1,b"x",(raw.altered(raw.head(1),0,b"a"),))),
   (raw.Case(1,b"a"+b"b"*64,(raw.head(1),)),raw.Case(1,b"b"+b"b"*64,(raw.head(1),))),
   (raw.Case(1,b"b"*64+b"a",(raw.head(1),)),raw.Case(1,b"b"*64+b"b",(raw.head(1),))),
  ]
  for left,right in pairs:
   assert digest_key(raw,left)!=digest_key(raw,right)
   cache.exchange(left,"full_key");cache.exchange(right,"full_key")
   before=cache.stats();cache.exchange(left,"full_key_hit");after=cache.stats();assert after[4]==before[4]+1
  none=raw.Case(2,b"optional-equivalent",(raw.altered(raw.node(1),5,None),))
  minimum=raw.Case(2,b"optional-equivalent",(raw.altered(raw.node(1),5,raw.I64_MIN),))
  assert digest_key(raw,none)==digest_key(raw,minimum)
  cache.exchange(none,"none");before=cache.stats();cache.exchange(minimum,"minimum");after=cache.stats()
  assert after[4]==before[4]+1
  # Validate the complete typed frame before any hit: wrong sequence and incomplete finish.
  case=raw.Case(2,b"rejections",(raw.node(1),),(raw.edge(1),))
  session=raw.Session(cache,case,"rejection_begin")
  def packet(action,sequence=None,payload=b""):
   return struct.pack("<8Q",CACHED,action,case.domain,session.sequence if sequence is None else sequence,
                      len(case.first),len(case.second),len(payload),session.typed)+payload
  cache._call(packet(3),INVALID,"incomplete_finish")
  cache._call(packet(2,session.sequence+1,b"x"),INVALID,"sequence")
  tape=b"".join(raw.chunks(case,1<<20))
  # Node field 5 is the optional tag. Mutate only that tag in the otherwise complete typed input.
  before_tag=raw.field_bytes("text",case.scope)+b"".join(raw.field_bytes(k,v)for k,v in zip(raw.NODE_FIELDS[:5],case.first[0][:5],strict=True))
  bad=bytearray(tape);bad[len(before_tag)]=2
  cache._call(packet(2,payload=bad),INVALID,"invalid_optional_tag")
  cache._call(packet(2,payload=tape+b"x"),INVALID,"trailing_byte")
  good=packet(2,payload=tape)
  cache._call(good,SHORT,"short_output",159)
  bad_header=bytearray(good);raw.put(bad_header,16,0)
  cache._call(bad_header,INVALID,"bad_header_before_short",159)
  marker=cache.work[BASE];cache.work[BASE]^=1
  cache._call(good,SHORT,"short_before_private_state",159)
  cache._call(good,INVALID,"private_state",160);cache.work[BASE]=marker
  # The session remains valid after every atomic rejection.
  session.run(31)
  # The HIA owner releases complete or abandoned sessions without touching finalized keys.
  before=cache.stats();cache.control(4,"release_complete");after=cache.stats()
  assert before[3:]==after[3:] and cache.work[:BASE]==bytes(BASE)
  assert raw.word(cache.work,BASE+48)==raw.word(cache.work,BASE+56)==0
  abandoned=raw.Session(cache,case,"release_begin")
  abandoned.exchange(2,tape[:1])
  before=cache.stats();cache.control(4,"release_partial");after=cache.stats();assert before[3:]==after[3:]
  stale=struct.pack("<8Q",CACHED,2,case.domain,abandoned.sequence,len(case.first),len(case.second),1,abandoned.typed)+b"\0"
  cache._call(stale,INVALID,"released_session_is_not_resumable")
  cache.exchange(case,"after_release")
  # Metadata shape guards do not accept aliasing descriptors or an unbounded private extent.
  active=raw.Session(cache,case,"metadata_begin")
  good=struct.pack("<8Q",CACHED,2,case.domain,active.sequence,len(case.first),len(case.second),1,active.typed)+b"\0"
  changes=[(0,0),(8,9),(16,MAX_RETAINED+1),(24,9),(32,MAX_RETAINED+1),(40,MAX_RETAINED+1),
           (48,MAX_KEY+1),(56,2),(64,1),(96,1),(104,1),(112,1),(120,1),
           (DESCRIPTORS,1),(DESCRIPTORS+8,MAX_KEY+1),(DESCRIPTORS+16,1)]
  for offset,value in changes:
   position=BASE+offset;original=raw.word(cache.work,position);raw.put(cache.work,position,value)
   cache._call(good,INVALID,"metadata_atomic");raw.put(cache.work,position,original)
  cache.control(4,"release_after_metadata")
  # Exact entry limit, FIFO, disabled cache, and live-byte accounting.
  cache.reset()
  fifo=[raw.Case(1,f"fifo:{i}".encode(),(raw.head(i),))for i in range(9)]
  for case in fifo:cache.exchange(case,"fifo_insert")
  assert cache.stats()[3]==8
  before=cache.stats();cache.exchange(fifo[0],"fifo_evicted");after=cache.stats();assert after[5]==before[5]+1
  retained=sum(raw.word(cache.work,BASE+DESCRIPTORS+i*ENTRY+8)+ENTRY for i in range(8))
  assert cache.stats()[7]==retained<=MAX_RETAINED
  cache.close()
  report["cache_states"]=[cache.identity()]
  # Destroy/recreate is a cold state; a second live domain does not share cache state.
  cache.control(1,"recreate");before=cache.stats();cache.exchange(fifo[0],"recreate_miss");after=cache.stats()
  assert before[3:]==(0,0,0,0,0) and after[5]==1 and after[4]==0
  cache.close()
  cache=Cache(library,symbol,raw,entries=0,budget=0);caches.append(cache)
  for _ in range(2):cache.exchange(fifo[0],"disabled")
  assert cache.stats()[3:]==(0,0,2,0,0);cache.close()
  report["cache_states"].append(cache.identity())
  # The complete field frame, not a concatenated payload or short key, selects a value.
  left=raw.Case(1,b"frame",(raw.altered(raw.altered(raw.head(1),2,b"ab"),3,b"c"),))
  right=raw.Case(1,b"frame",(raw.altered(raw.altered(raw.head(1),2,b"a"),3,b"bc"),))
  assert b"".join(raw.canonical_parts(left))==b"".join(raw.canonical_parts(right))
  assert digest_key(raw,left)!=digest_key(raw,right)
  exact=len(digest_key(raw,left))+ENTRY
  for budget,retained in((exact,1),(exact-1,0)):
   cache=Cache(library,symbol,raw,entries=1,budget=budget);caches.append(cache)
   for value in(left,right,left):cache.exchange(value,"retention_exact")
   stats=cache.stats();assert stats[3]==retained and stats[5]==3 and stats[4]==0 and stats[7]<=budget
   report["cache_states"].append(cache.identity());cache.close()
  # Streaming overflow remains a complete original computation, at the exact 48 MiB boundary.
  cache=Cache(library,symbol,raw);caches.append(cache)
  overhead=raw.original_digest(raw.Case(1,b"",()))[1]
  for delta in(-1,0,1):
   scope=b"x"*(MAX_KEY-overhead+delta)
   value=raw.Case(1,scope,());assert raw.original_digest(value)[1]==MAX_KEY+delta
   before=cache.stats();cache.exchange(value,"staging_boundary",raw.CAPACITY-raw.HEADER);after=cache.stats()
   assert after[3]==0 and after[4]==before[4]
   assert after[6]==before[6]+(delta>0) and after[5]==before[5]+(delta<=0)
  for position in(0,len(scope)//2,len(scope)-1):
   changed=bytearray(scope);changed[position]=ord("z");value=raw.Case(1,changed,())
   before=cache.stats();cache.exchange(value,"overflow_every_region",raw.CAPACITY-raw.HEADER);after=cache.stats()
   assert after[6]==before[6]+1 and after[3]==0 and after[4]==before[4]
  report["cache_states"].append(cache.identity());cache.close()
  del scope,changed,value
  # Two simultaneous private owners cannot admit each other's retained bytes.
  def independent(index):
   c=Cache(library,symbol,raw,entries=2,budget=4096)
   for iteration in range(8):
    value=raw.Case(1,f"thread:{index}".encode(),(raw.head(iteration%2),))
    c.exchange(value,"parallel_private",31)
   result=c.stats();assert result[3]==2 and result[4]==6 and result[5]==2
   c.close();return c
  with ThreadPoolExecutor(max_workers=2)as pool:
   independent_states=list(pool.map(independent,range(2)))
  assert independent_states[0].pointer.value!=independent_states[1].pointer.value
  caches.extend(independent_states);report["cache_states"].extend(c.identity()for c in independent_states)
  report["passed"]=True
 except BaseException as e:
  report["failure"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
 finally:
  attempted=Counter();verified=Counter();cases=Counter()
  for c in caches:attempted.update(c.attempted);verified.update(c.verified);cases.update(c.cases)
  report["resource_observations"]={"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    "workspace_upper_bound_bytes":BASE+DESCRIPTORS+MAX_ENTRIES*ENTRY+MAX_RETAINED,
    "maximum_actual_workspace_bytes":max((c.size for c in caches),default=0),
    "allocated_contexts":sum(c.allocations for c in caches),
    "allocated_context_bytes":sum(c.size for c in caches),
    "hia_initializations":sum(c.control_counts[1]for c in caches),
    "hia_destructions":sum(c.control_counts[2]for c in caches),
    "hia_session_releases":sum(c.control_counts[4]for c in caches)}
  report.update(attempted=dict(attempted),verified=dict(verified),success_cases=dict(cases),
                native_calls=sum(verified.values()),native_attempts_observed=sum(attempted.values()),
                elapsed_seconds=time.monotonic()-started)
  report["inputs_unchanged"]=all(p["sha256"]==hashlib.sha256(pathlib.Path(p["path"]).read_bytes()).hexdigest()for p in inputs)
  report["passed"]=report["passed"] and attempted==verified and report["inputs_unchanged"]
  report_path.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
  print(json.dumps({"passed":report["passed"],"native_calls":report["native_calls"],"seconds":report["elapsed_seconds"],"failure":report.get("failure")}))
 return 0 if report["passed"]else 1

if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--library",type=pathlib.Path,required=True);parser.add_argument("--symbol",required=True)
 parser.add_argument("--raw-reference",type=pathlib.Path,required=True);parser.add_argument("--report",type=pathlib.Path,required=True);a=parser.parse_args()
 raise SystemExit(run(a.library,a.symbol,a.raw_reference,a.report))
