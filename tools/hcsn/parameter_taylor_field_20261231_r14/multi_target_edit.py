"""Five fixed normalized-variance inverses and thirty actual parameter fields.

No new ODE, target search, neighbor-float search, or runtime adoption. The
caller supplies an already attached result dictionary and checkpoint hook.
"""
from fractions import Fraction as Q
from pathlib import Path
import hashlib,json,math,os,struct,time
from tools.hcsn.parameter_taylor_field_20261231_r14 import jet_core as CORE
DOMAIN_BYTES=597456
DOMAIN_SHA="38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d"
NORMALIZED_TARGETS=(Q(3433,2000),Q(43,25),Q(173,100),Q(347,200),Q(1741,1000))
RATE_TARGETS=(Q(37,100),Q(21,50),Q(47,100))
FORMATS=(("F64","d",16,Q(1,10**9)),("F32","f",8,Q(1,10**7)))
ROOT_TOL=Q(1,10**10)
LIMITS={"domain_checks":1,"root_attempts":5,"root_queries":200,"roots_completed":5,
"c_encoding_attempts":10,"c_encodings_completed":10,"actual_c_query_attempts":10,
"actual_c_queries_completed":10,"clock_proposal_attempts":30,"clock_proposals_completed":30,
"clock_encoding_attempts":30,"clock_encodings_completed":30,"parameter_write_attempts":30,
"parameter_writes_completed":30,"readback_attempts":30,"readbacks_completed":30,
"observation_attempts":30,"observations_completed":30,"field_postflight_attempts":30,
"field_postflights_completed":30}
def need(value,message):
    if not value: raise ValueError(message)
def bounds(pair):
    need(type(pair) in (tuple,list) and len(pair)==2,"Interval shape")
    lo,hi=map(CORE.exact,pair);need(lo<=hi,"Ordered interval")
    return lo,hi
def maximum_error(pair,target):
    return max(abs(pair[0]-target),abs(pair[1]-target))

class Editor:
    def __init__(self,solution,domain_raw,output,result,checkpoint):
        self.solution=solution;self.domain_raw=domain_raw
        self.output=Path(output);self.result=result;self.checkpoint=checkpoint
        self.files=[]
        self.result.update(schema="hepta.hcsn.r14.fixed-target-edit.v1",status="started",accepted=False,
            checks={},cases=[],files=[],counts={key:0 for key in LIMITS},failures=[],
            runtime_adopted=False,new_ODE_solves=0,neighbor_float_searches=0,extra_Newton_steps=0,
            actual_fields_qualified=0,source_coefficient_field=CORE.record(solution))
        self.checkpoint()
    def tick(self,key,amount=1):
        need(key in LIMITS and type(amount) is int and amount>=0,"Registered edit operation")
        elapsed=time.monotonic()-self.solution["budget"].started
        if elapsed>self.solution["budget"].seconds or self.result["counts"][key]+amount>LIMITS[key]:
            self.result["failures"].append({"phase":"budget","operation":key,"amount":amount,"elapsed":elapsed})
            self.checkpoint()
            if elapsed>self.solution["budget"].seconds: raise TimeoutError("Shared R14 science time")
            raise RuntimeError("R14 editor operation cap: "+key)
        self.result["counts"][key]+=amount
    def gate(self,name,value):
        self.result["checks"][name]=bool(value);self.checkpoint();need(value,name)

    def admit(self):
        self.tick("domain_checks")
        raw=self.domain_raw
        self.gate("saved_domain_bytes",type(raw) is bytes and len(raw)==DOMAIN_BYTES
                  and hashlib.sha256(raw).hexdigest()==DOMAIN_SHA)
        source=CORE.strict_json(raw);domain=source["domain"]
        self.gate("saved_domain_premises",source["accepted"] is True and source["status"]=="completed"
            and domain["accepted"] is True and domain["status"]=="completed"
            and len(domain["gates"])==10 and all(v is True for v in domain["gates"].values())
            and CORE.exact(domain["original_c"])==CORE.CENTRE
            and CORE.exact(domain["fixed_radius"])==CORE.RADIUS
            and CORE.exact(domain["uniform_J_lower"])>0)
        clo,chi=bounds(domain["normalized_target_domain"])
        rlo,rhi=bounds(domain["rate_domain"])
        rl,rh=bounds(domain["frozen_common_rate_domain"])
        dl,dh=bounds(domain["drift_domain"])
        self.gate("fifteen_targets_in_exact_open_domain",
            (dl,dh)==(CORE.CENTRE-CORE.RADIUS,CORE.CENTRE+CORE.RADIUS)
            and bounds(domain["active_clock_domain"])==(Q(1),Q(3,2))
            and all(clo<c<chi for c in NORMALIZED_TARGETS)
            and all(max(rlo,rl)<r<min(rhi,rh) for r in RATE_TARGETS))
        self.gate("fixed_coefficient_field",
            self.solution["field"]=="financial" and self.solution["centre"]==CORE.CENTRE
            and self.solution["rho"]==CORE.RADIUS and self.solution["D"]==CORE.D
            and self.solution["reset"]==CORE.RESET and self.solution["refractory"]==CORE.REFRACTORY
            and self.solution["compact_sha256"]==CORE.COMPACT_SHA
            and self.solution["independent_verification_sha256"]==CORE.VERIFICATION_SHA
            and self.solution["prepared_panels"]==self.solution["completed_panels"]==157)
        self.result["saved_domain"]={"input_sha256":DOMAIN_SHA,"execution_id":source["execution_id"],
            "drift":(dl,dh),"normalized_target":(clo,chi),"rate":(rlo,rhi),
            "frozen_common_rate":(rl,rh),"clock":(Q(1),Q(3,2))}
        need(not self.output.exists(),"Fresh proposed-field directory; recover prior identity")
        self.output.mkdir(parents=True)
        self.checkpoint()

    def invert(self,target,row):
        self.tick("root_attempts")
        left,right=CORE.CENTRE-CORE.RADIUS,CORE.CENTRE+CORE.RADIUS
        row.update(status="root_started",trace=[],root_proposal=None)
        self.checkpoint()
        for iteration in range(40):
            midpoint=(left+right)/2
            event={"iteration":iteration,"left":left,"right":right,"c":midpoint,"status":"started"}
            row["trace"].append(event)
            self.tick("root_queries");self.checkpoint()
            values=CORE.query(self.solution,midpoint)
            pair=bounds(values["C"]);error=maximum_error(pair,target)
            event.update(status="completed",query=values,maximum_normalized_error=error)
            if error<=ROOT_TOL:
                event["action"]="accept_proposal"
                row.update(status="root_qualified",root_proposal=midpoint,
                           proposal_normalized_error=error)
                self.tick("roots_completed");self.checkpoint()
                return midpoint
            if pair[1]<target:
                event["action"]="move_left";left=midpoint
            elif pair[0]>target:
                event["action"]="move_right";right=midpoint
            else:
                event["action"]="resolution_failure"
                row["status"]="root_resolution_failure";self.checkpoint()
                return None
            self.checkpoint()
        row["status"]="root_query_budget_exhausted";self.checkpoint()
        return None

    def encoded_c(self,proposal,fmt,row):
        label,code,byte_count,tolerance=fmt
        row.update(format=label,status="c_encoding_started",proposed_c=proposal,
                   actual_query=None,fields=[])
        self.tick("c_encoding_attempts");self.checkpoint()
        native=float(proposal);need(math.isfinite(native),"Finite encoded c proposal")
        encoded=struct.pack("<"+code,native)
        actual=Q.from_float(struct.unpack("<"+code,encoded)[0])
        row.update(c_bytes_hex=encoded.hex(),actual_c=actual,status="c_encoded")
        self.tick("c_encodings_completed");self.checkpoint()
        need(abs(actual-CORE.CENTRE)<=CORE.RADIUS,"Actual c remains in proven domain")
        self.tick("actual_c_query_attempts")
        row["status"]="actual_c_query_started";self.checkpoint()
        query=CORE.query(self.solution,actual)
        row.update(actual_query=query,status="actual_c_queried")
        self.tick("actual_c_queries_completed");self.checkpoint()
        return encoded,actual,query

    def write_field(self,case_index,rate_index,target,rate_target,fmt,cbytes,cvalue,query,row):
        label,code,length,tolerance=fmt
        mean=bounds(query["m"]);normalized=bounds(query["C"])
        need(mean[0]>0 and normalized[0]>0,"Positive ideal moment intervals")
        row.update(case_index=case_index,rate_index=rate_index,format=label,status="clock_started",
                   target_normalized=target,target_rate=rate_target,
                   target_fano=target*(1-CORE.REFRACTORY*rate_target)**2,
                   mean_interval=mean,normalized_interval=normalized,actual_c=cvalue,
                   qualified_for_this_panel=False)
        self.tick("clock_proposal_attempts");self.checkpoint()
        midpoint=(mean[0]+mean[1])/2
        proposed=(1/rate_target-CORE.REFRACTORY)/midpoint
        row.update(mean_midpoint=midpoint,exact_clock_proposal=proposed,status="clock_proposed")
        self.tick("clock_proposals_completed");self.checkpoint()
        self.tick("clock_encoding_attempts")
        row["clock_encoding_attempted"]=True;self.checkpoint()
        native=float(proposed);need(math.isfinite(native),"Finite encoded clock proposal")
        clock_bytes=struct.pack("<"+code,native)
        row.update(clock_bytes_hex=clock_bytes.hex(),status="clock_encoded")
        self.tick("clock_encodings_completed");self.checkpoint()
        body=cbytes+clock_bytes
        name="C%02d_R%02d_%s.bin"%(case_index,rate_index,label)
        path=self.output/name
        write={"path":str(path),"name":name,"bytes":length,
               "sha256":hashlib.sha256(body).hexdigest(),"status":"attempted"}
        row["write"]=write;self.result["files"].append(write)
        self.tick("parameter_write_attempts");self.checkpoint()
        need(len(body)==length,"Registered binary size")
        with path.open("xb") as stream:
            write["status"]="opened"
            written=stream.write(body);write["bytes_returned_by_write"]=written
            need(written==len(body),"Complete binary write")
            write["status"]="written";stream.flush();os.fsync(stream.fileno())
            write["status"]="fsynced"
        self.tick("parameter_writes_completed");self.checkpoint()
        self.tick("readback_attempts");write["status"]="readback_started";self.checkpoint()
        observed=path.read_bytes()
        need(observed==body,"Actual field exact readback")
        read_c,read_s=struct.unpack("<2"+code,observed)
        need(math.isfinite(read_c) and math.isfinite(read_s),"Finite actual fields")
        cq,sq=Q.from_float(read_c),Q.from_float(read_s)
        need(cq==cvalue and observed[:length//2]==cbytes,"Actual c bytes reused")
        need(Q(1)<=sq<=Q(3,2),"Actual positive clock inside proven domain")
        row.update(actual_clock=sq,actual_bytes_hex=observed.hex(),status="stored")
        write["status"]="readback_verified"
        self.files.append((path,body))
        self.tick("readbacks_completed");self.checkpoint()
        self.tick("observation_attempts")
        row["status"]="observation_started";self.checkpoint()
        h=CORE.REFRACTORY
        rate=(1/(h+sq*mean[1]),1/(h+sq*mean[0]))
        need(0<rate[0]<=rate[1] and h*rate[1]<1,"Physical cycle interval")
        fano=(normalized[0]*(1-h*rate[1])**2,normalized[1]*(1-h*rate[0])**2)
        re=maximum_error(rate,rate_target);fe=maximum_error(fano,row["target_fano"])
        row.update(rate_interval=rate,fano_interval=fano,rate_error_upper=re,
                   fano_error_upper=fe,tolerance=tolerance,
                   individual_gates={"rate":re<=tolerance,"fano":fe<=tolerance,
                                     "actual_clock_domain":Q(1)<=sq<=Q(3,2),
                                     "actual_c_domain":abs(cq-CORE.CENTRE)<=CORE.RADIUS},
                   status="observed")
        row["individual_pass"]=all(row["individual_gates"].values())
        self.tick("observations_completed");self.checkpoint()

    def run(self):
        self.admit()
        for ci,target in enumerate(NORMALIZED_TARGETS):
            case={"index":ci,"target":target,"status":"started","formats":[]}
            self.result["cases"].append(case);self.checkpoint()
            proposal=self.invert(target,case)
            if proposal is None:
                self.result["failures"].append({"phase":"root","case":ci,"reason":case["status"]})
                self.checkpoint();continue
            for fmt in FORMATS:
                frow={"format":fmt[0],"status":"started","fields":[]}
                case["formats"].append(frow);self.checkpoint()
                try:
                    cbytes,cvalue,query=self.encoded_c(proposal,fmt,frow)
                    for ri,rate in enumerate(RATE_TARGETS):
                        row={"status":"started"}
                        frow["fields"].append(row);self.checkpoint()
                        self.write_field(ci,ri,target,rate,fmt,cbytes,cvalue,query,row)
                    frow["status"]="completed"
                except ValueError as error:
                    frow["status"]="failed";frow["failure"]={"type":type(error).__name__,"message":str(error)}
                    self.result["failures"].append({"phase":"format","case":ci,"format":fmt[0],
                                                   "message":str(error)})
                self.checkpoint()
            case["status"]="completed" if all(x["status"]=="completed" for x in case["formats"]) else "failed"
            self.checkpoint()
        self.result["status"]="constructed"
        self.checkpoint()

    def finish(self):
        try:
            for path,body in self.files:
                self.tick("field_postflight_attempts")
                self.result["current_postflight"]={"path":str(path),"status":"started"};self.checkpoint()
                need(path.read_bytes()==body,"Proposed field changed")
                self.tick("field_postflights_completed")
                self.result["current_postflight"]["status"]="completed";self.checkpoint()
            self.result["checks"]["all_actual_fields_unchanged"]=len(self.files)==30
        except BaseException as error:
            self.result["checks"]["all_actual_fields_unchanged"]=False
            self.result["failures"].append({"phase":"field_postflight","type":type(error).__name__,
                                           "message":str(error)})
        rows=[row for case in self.result["cases"] for fmt in case.get("formats",[])
              for row in fmt.get("fields",[])]
        self.result["checks"]["thirty_actual_format_gates"]=(
            len(rows)==30 and all(row.get("individual_pass") is True for row in rows))
        c=self.result["counts"]
        self.result["checks"]["exact_success_counts"]=(c["domain_checks"]==1
            and c["root_attempts"]==c["roots_completed"]==5 and 5<=c["root_queries"]<=200
            and all(c[k]==10 for k in ("c_encoding_attempts","c_encodings_completed",
                "actual_c_query_attempts","actual_c_queries_completed"))
            and all(c[k]==30 for k in ("clock_proposal_attempts","clock_proposals_completed",
                "clock_encoding_attempts","clock_encodings_completed","parameter_write_attempts",
                "parameter_writes_completed","readback_attempts","readbacks_completed",
                "observation_attempts","observations_completed","field_postflight_attempts",
                "field_postflights_completed"))
            and self.solution["budget"].counts["moment_query_calls"]==c["root_queries"]+c["actual_c_query_attempts"])
        self.result["accepted"]=(self.result["status"]=="constructed" and not self.result["failures"]
            and len(self.result["checks"])==7 and all(v is True for v in self.result["checks"].values()))
        self.result["status"]="completed" if self.result["accepted"] else "failed"
        if self.result["accepted"]:
            for row in rows: row["qualified_for_this_panel"]=True
            self.result["actual_fields_qualified"]=30
        self.checkpoint()
        return self.result

def compile_targets(solution,domain_raw,output,result,checkpoint):
    job=None
    try:
        job=Editor(solution,domain_raw,output,result,checkpoint)
        job.run()
    except BaseException as error:
        result["status"]="failed"
        result.setdefault("failures",[]).append({"phase":"compile","type":type(error).__name__,
                                              "message":str(error)})
        checkpoint()
    if job is None:
        result["accepted"]=False
        return result
    return job.finish()
