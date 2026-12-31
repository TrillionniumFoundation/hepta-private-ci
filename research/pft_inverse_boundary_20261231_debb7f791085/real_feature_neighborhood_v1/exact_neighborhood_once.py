"""Exact post-hoc locality audit of an existing immutable F32 capsule.
No model, training, solver, native call, archive re-decoding or fresh holdout.
"""
import base64,hashlib,json,os,resource,signal,struct,sys,time
from pathlib import Path
from fractions import Fraction
ROOT=Path(__file__).resolve().parent
S=1<<298
PAIRS=((0,-1),(1,-1),(2,-1),(1,0),(2,0),(2,1))
def need(ok,message):
    if not ok:raise ValueError(message)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path,cap):
    with path.open("rb") as f:b=f.read(cap+1)
    need(len(b)<=cap,"read cap")
    return b
def write(path,x):
    b=canonical(x)+b"\n";need(len(b)<=524288,"artifact cap")
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def rational(n,d):
    f=Fraction(n,d);return {"numerator":str(f.numerator),"denominator":str(f.denominator)}
def fixed149(word):
    e=(word>>23)&255;mant=word&((1<<23)-1)
    need(e!=255,"finite F32 input")
    if e:mant=((1<<23)|mant)<<(e-1)
    return -mant if word>>31 else mant
def decode(capsule):
    raw=base64.b64decode(capsule["data_base64"],validate=True)
    need(identity(raw)==capsule["data_identity"]=={"bytes":42008,"sha256":"77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8"},"original capsule")
    expected=[("teacher_hidden",0,12,6144),("protect_hidden",6144,32,16384),
      ("original_rows",22528,3,1536),("rows",24064,3,1536),("row_ids",25600,1,24),
      ("parent_new32_hidden",25624,32,16384)]
    need(len(capsule["segments"])==6 and capsule["row_ids"]==[0,2502,4797],"fixed roster")
    data={};words=0;row_hashes=0
    for seg,(name,offset,n,size) in zip(capsule["segments"],expected,strict=True):
        need(seg["name"]==name and seg["offset"]==offset and seg["bytes"]==size,"segment extent")
        b=raw[offset:offset+size];stride=24 if name=="row_ids" else 512
        hashes=[hashlib.sha256(b[i*stride:(i+1)*stride]).hexdigest() for i in range(n)]
        need(hashes==seg["row_payload_sha256"],"original row payload SHA");row_hashes+=n
        if name=="row_ids":
            need(struct.unpack("<3q",b)==(0,2502,4797),"original edited row IDs")
        else:
            v=[fixed149(w) for (w,) in struct.iter_unpack("<I",b)];words+=len(v)
            data[name]=[v[i*128:(i+1)*128] for i in range(n)]
    need(words==10496 and row_hashes==83,"complete finite decode count")
    return data,{"F32_words":words,"row_payload_sha_checks":row_hashes,"I64_row_ids":3}
def compute(data,emit):
    D=[[n-o for n,o in zip(new,old,strict=True)]
       for new,old in zip(data["rows"],data["original_rows"],strict=True)]
    N=sum(x*x for row in D for x in row)
    need(Fraction(N,S)==Fraction(655086278669748542289,1180591620717411303424),"independent published stored norm")
    teachers=data["teacher_hidden"]
    probes=data["protect_hidden"]+data["parent_new32_hidden"]
    def outputs(H):
        return [[sum(x*y for x,y in zip(row,h,strict=True)) for row in D] for h in H]
    T=outputs(teachers);P=outputs(probes)
    distances=[[sum((x-y)**2 for x,y in zip(t,h,strict=True)) for h in probes] for t in teachers]
    contrasts=[]
    for t in T:
        contrasts.append([t[i]-(t[j] if j>=0 else 0) for i,j in PAIRS])
    point_results=[];all_masks=[];comparisons=0;strict_hits=0;zero_distance_conflicts=0
    for hi in range(64):
        best=None;mask=[];witnesses=0
        for ti in range(12):
            pair_mask=""
            for pi,(i,j) in enumerate(PAIRS):
                l1=l2=1 if j<0 else 2
                g=5000*abs(contrasts[ti][pi])-l1*S
                q=distances[ti][hi]
                comparisons+=1
                hit=g>0 and (q==0 or g*g>25000000*l2*N*q)
                pair_mask+="1" if hit else "0"
                strict_hits+=int(hit);witnesses+=int(hit)
                if g<=0:continue
                candidate={"teacher_index":ti,"pair_index":pi,"numerator":g*g,
                           "denominator":25000000*l2*S*q,"infinite":q==0}
                if q==0:zero_distance_conflicts+=1
                if best is None or (candidate["infinite"] and not best["infinite"]) or (
                   not candidate["infinite"] and not best["infinite"] and
                   candidate["numerator"]*best["denominator"]>best["numerator"]*candidate["denominator"]):
                    best=candidate
            mask.append(pair_mask)
        all_masks.append(mask)
        record={"index":hi if hi<32 else hi-32,
                "role":"historical_fitted_protection" if hi<32 else "already_exposed_new32",
                "actual_linear_raw_gate_pass":all(5000*abs(v)<=S for v in P[hi]),
                "unavoidable_at_original_norm_budget":witnesses>0,"strict_witnesses":witnesses}
        if best is not None:
            record["strongest_pair"]={k:best[k] for k in ("teacher_index","pair_index","infinite")}
            if not best["infinite"]:
                record["strongest_pair"]["required_squared_norm_lower"]=rational(best["numerator"],best["denominator"])
        point_results.append(record)
        emit({"point":hi,"role":record["role"],"linear_raw_gate_pass":record["actual_linear_raw_gate_pass"],
              "strict_witnesses":witnesses})
    need(comparisons==4608,"all fixed pair comparisons")
    return {"stored_update_squared_norm":rational(N,S),"scale_for_all_squared_and_dot_numerators":str(S),
       "target_dot_numerators":[[str(x) for x in row] for row in T],
       "probe_dot_numerators":[[str(x) for x in row] for row in P],
       "distance_squared_numerators":[[str(x) for x in row] for row in distances],
       "pair_masks_by_probe_teacher":all_masks,"pair_roster":PAIRS,"points":point_results,
       "strict_pair_hits":strict_hits,"zero_distance_conflicts":zero_distance_conflicts,
       "comparisons":comparisons,"fixed_integer_products_for_norms_distances_and_dots":127872,
       "roles":{role:{"count":32,"linear_raw_gate_pass":sum(x["actual_linear_raw_gate_pass"] for x in point_results if x["role"]==role),
          "unavoidable_at_original_norm_budget":sum(x["unavoidable_at_original_norm_budget"] for x in point_results if x["role"]==role)}
          for role in ("historical_fitted_protection","already_exposed_new32")}}
def main(expected_protocol_sha):
    started=time.monotonic()
    limits=((resource.RLIMIT_CPU,(5,6)),(resource.RLIMIT_AS,(134217728,134217728)),
      (resource.RLIMIT_FSIZE,(2097152,2097152)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0)))
    for key,value in limits:resource.setrlimit(key,value)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.setpriority(os.PRIO_PROCESS,0,15)
    def timeout(signum,frame):raise TimeoutError("ten second wall")
    signal.signal(signal.SIGALRM,timeout);signal.alarm(10)
    protocol_raw=read(ROOT/"PROTOCOL.json",32768)
    need(hashlib.sha256(protocol_raw).hexdigest()==expected_protocol_sha,"external frozen protocol pin")
    p=json.loads(protocol_raw)
    need(p["schema"]=="pft.real-feature-neighborhood-frozen.v1" and p["python_full"]==sys.version,"frozen runtime")
    before={}
    for name,spec in p["pins"].items():
        b=read(ROOT/name,131072);need(identity(b)==spec,"frozen source/input "+name);before[name]=b
    out=ROOT/"actual_attempt1";out.mkdir(mode=0o700)
    result={"schema":"pft.real-feature-neighborhood-result.v1","status":"STARTED",
       "protocol_sha256":expected_protocol_sha,"model_calls":0,"native_calls":0,"network_calls":0,
       "optimizer_calls":0,"new_candidates":0,"original_archive_or_NPY_decodes":0,
       "fresh_holdout_count":0,"threshold_raw":"1/5000","target_contract":"Preserve all three existing candidate ideal teacher logit shifts; Frobenius norm at most the same stored candidate norm.",
       "scope":"Post-hoc exact analysis of already exposed features. No global feature-distribution or native-rounding bound is asserted."}
    events=0;code=1
    with (out/"EVENTS.jsonl").open("xb") as journal:
        def emit(row):
            nonlocal events
            b=canonical(row)+b"\n";need(len(b)<=4096 and events<66,"ledger bound")
            journal.write(b);journal.flush();os.fsync(journal.fileno());events+=1
        try:
            emit({"event":"STARTED"})
            input_data=json.loads(before["INPUT.json"])
            data,counts=decode(input_data["capsule"])
            result["decode_counts"]=counts
            result["analysis"]=compute(data,emit)
            for name,b in before.items():need(read(ROOT/name,131072)==b,"source/input bookend")
            need(read(ROOT/"PROTOCOL.json",32768)==protocol_raw,"protocol bookend")
            need(not any(n in sys.modules for n in ("numpy","torch","scipy","sympy")),"no numerical framework")
            emit({"event":"COMPLETED"})
            need(events==66,"all fixed point events")
            result.update(status="COMPLETED",source_input_bookends_match=True)
            code=0
        except BaseException as e:result.update(status="FAILED",error_type=type(e).__name__,error=str(e)[:2048])
    usage=resource.getrusage(resource.RUSAGE_SELF)
    result["cost"]={"whole_process_user_cpu_seconds":usage.ru_utime,
        "whole_process_system_cpu_seconds":usage.ru_stime,"entry_wall_seconds":time.monotonic()-started,
        "peak_rss_bytes":usage.ru_maxrss*1024}
    result["events_fsynced"]=events
    result["actual_limits"]={str(key):list(resource.getrlimit(key)) for key,_ in limits}
    result["affinity"]=sorted(os.sched_getaffinity(0));result["nice"]=os.getpriority(os.PRIO_PROCESS,0)
    write(out/"RESULT.json",result);signal.alarm(0)
    print(json.dumps({"status":result["status"],"events":events,"roles":result.get("analysis",{}).get("roles"),
                     "cost":result["cost"],"error":result.get("error")}),flush=True)
    return code
if __name__=="__main__":
    need(len(sys.argv)==2,"frozen protocol SHA required")
    raise SystemExit(main(sys.argv[1]))

