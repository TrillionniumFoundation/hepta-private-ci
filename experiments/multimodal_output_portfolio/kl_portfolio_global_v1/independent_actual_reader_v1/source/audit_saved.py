"""Read-only audit of frozen KL solver originals. No candidate import or exp/log.

All mathematical operations below are rational algebra on saved endpoints.
No optimizer, series, finite grid, model, target, native, H or Git is called.
"""
import argparse
import ast
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from math import isqrt
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile
import zlib

SOURCE_PIN = {"bytes":63457,"sha256":"89c0c229ce064242f06ff9100d3e4df8719c73ae4f058f51e3bbae6c5eed1344"}
SCHEMA = "ndu.kl-portfolio.interval-global.v1"
S = 1 << 192

@dataclass(frozen=True)
class Span:
    lo: F
    hi: F
    def __post_init__(self):
        if type(self.lo) is not F or type(self.hi) is not F or self.lo>self.hi:
            raise ValueError("Invalid saved rational interval")

@dataclass(frozen=True)
class RejectedFloat:
    word: str

def no_duplicates(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError("Duplicate JSON key")
        result[key]=value
    return result

def parse(data):
    return json.loads(data,object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def restore(value,depth=0,budget=None):
    if budget is None: budget=[2000000]
    budget[0]-=1
    if budget[0]<0 or depth>96: raise ValueError("Bounded typed graph")
    if type(value) is dict:
        if set(value)=={"$fraction"}:
            words=value["$fraction"]
            if type(words) is not list or len(words)!=2 or any(type(x)is not str or len(x)>11000 for x in words):
                raise ValueError("Fraction descriptor")
            n,d=map(int,words)
            x=F(n,d)
            if d<=0 or (x.numerator,x.denominator)!=(n,d): raise ValueError("Noncanonical Fraction")
            return x
        if set(value)=={"$interval"}:
            words=value["$interval"]
            if type(words)is not list or len(words)!=2: raise ValueError("Interval descriptor")
            return Span(*(restore(x,depth+1,budget) for x in words))
        if set(value) in ({"$tuple"},{"$list"}):
            tag=next(iter(value))
            if type(value[tag])is not list: raise ValueError("Sequence descriptor")
            result=[restore(x,depth+1,budget) for x in value[tag]]
            return tuple(result) if tag=="$tuple" else result
        if set(value)=={"$rejected_float_hex"}:
            if value["$rejected_float_hex"]!="0x0.0p+0": raise ValueError("Only declared rejected float token")
            return RejectedFloat(value["$rejected_float_hex"])
        return {k:restore(v,depth+1,budget) for k,v in value.items()}
    if value is None or type(value) in (str,int,bool): return value
    raise ValueError("Untagged scientific value")

def project(value):
    if type(value)is F: return {"$fraction":[str(value.numerator),str(value.denominator)]}
    if type(value)is Span: return {"$interval":[project(value.lo),project(value.hi)]}
    if type(value)is RejectedFloat:return {"$rejected_float_hex":value.word}
    if type(value)is tuple:return {"$tuple":[project(x)for x in value]}
    if type(value)is list:return {"$list":[project(x)for x in value]}
    if type(value)is dict:return {k:project(v)for k,v in value.items()}
    if value is None or type(value)in(str,int,bool):return value
    raise TypeError("Unretained audit type")

def control_words(value):
    """Lossless diagnostic JSON projection; never a scientific rational input."""
    if type(value)is float:
        word=value.hex()
        if word in("inf","-inf","nan"):raise ValueError("Nonfinite diagnostic control")
        return {"$control_f64_hex":word}
    if type(value)is dict:return {k:control_words(v)for k,v in value.items()}
    if type(value)is list:return [control_words(v)for v in value]
    if value is None or type(value)in(str,int,bool):return value
    raise TypeError("Unexpected diagnostic control type")

def file_identity(path):
    h=hashlib.sha256();size=0
    with path.open("rb")as stream:
        for data in iter(lambda:stream.read(1048576),b""):h.update(data);size+=len(data)
    return {"bytes":size,"sha256":h.hexdigest()}

def pinned_file(pin,cap):
    if (type(pin)is not dict or type(pin.get("path"))is not str or not Path(pin["path"]).is_absolute()
            or type(pin.get("bytes"))is not int or not 0<=pin["bytes"]<=cap
            or type(pin.get("sha256"))is not str or len(pin["sha256"])!=64
            or any(x not in "0123456789abcdef"for x in pin["sha256"])):
        raise ValueError("Complete absolute actual file pin required")
    path=Path(pin["path"])
    info=path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size>cap:raise ValueError("Input bound")
    identity=file_identity(path)
    if identity!={k:pin[k]for k in("bytes","sha256")}:raise ValueError("Actual input identity mismatch")
    return path

class Checks:
    def __init__(self):self.rows=[]
    def require(self,name,condition,evidence=None):
        if len(self.rows)>=150000:raise ValueError("Audit check cap")
        self.rows.append({"name":name,"passed":bool(condition),"evidence":project(evidence)})
        if not condition:raise AssertionError(name)

class Evidence:
    def __init__(self,archive_pin,check):
        self.path=pinned_file(archive_pin,29360128);self.check=check
        self.archive=zipfile.ZipFile(self.path,"r");self.members={};self.total=0
        infos=self.archive.infolist()
        check.require("zip.member_count",len(infos)<=64)
        for info in infos:
            p=PurePosixPath(info.filename)
            check.require("zip.safe_unique_regular_name",not p.is_absolute() and ".."not in p.parts
                          and info.filename not in self.members and not info.is_dir()
                          and stat.S_ISREG(info.external_attr>>16),info.filename)
            h=hashlib.sha256();size=0;crc=0
            with self.archive.open(info)as stream:
                for data in iter(lambda:stream.read(1048576),b""):
                    h.update(data);size+=len(data);crc=zlib.crc32(data,crc)
                    if size>26214400:raise ValueError("Member uncompressed cap")
                check.require("zip.member_EOF",stream.read(1)==b"",info.filename)
            self.total+=size
            check.require("zip.size_crc",size==info.file_size and (crc&0xffffffff)==info.CRC,info.filename)
            self.members[info.filename]={"name":info.filename,"bytes":size,"sha256":h.hexdigest(),"crc32":crc&0xffffffff}
        check.require("zip.total_raw_cap",self.total<=26214400,self.total)

    def raw(self,name,cap=8388608):
        row=self.members[name]
        if row["bytes"]>cap:raise ValueError("Read member cap")
        data=self.archive.read(name)
        if len(data)!=row["bytes"]or hashlib.sha256(data).hexdigest()!=row["sha256"]:raise ValueError("Second member read changed")
        return data

    def json(self,name):return parse(self.raw(name))
    def typed(self,name):
        data=self.json(name);value=restore(data)
        self.check.require("typed.member_roundtrip",project(value)==data,name)
        return value

def pt(x):return Span(x,x)
def iv(x):return x if type(x)is Span else pt(x)
def out(lo,hi):
    if lo==hi:return Span(lo,hi)
    a,b=lo*S,hi*S
    return Span(F(a.numerator//a.denominator,S),F(-((-b.numerator)//b.denominator),S))
def plus(a,b):
    a,b=iv(a),iv(b);return out(a.lo+b.lo,a.hi+b.hi)
def minus(a,b):
    b=iv(b);return plus(a,Span(-b.hi,-b.lo))
def times(a,b):
    a,b=iv(a),iv(b);x=[a.lo*b.lo,a.lo*b.hi,a.hi*b.lo,a.hi*b.hi];return out(min(x),max(x))
def divide(a,b):
    b=iv(b)
    if b.lo<=0<=b.hi:raise ValueError("Saved arithmetic denominator")
    return times(a,out(1/b.hi,1/b.lo))
def isum(values):
    x=pt(F())
    for value in values:x=plus(x,value)
    return x
def clip(a,lo,hi):return Span(max(a.lo,lo),min(a.hi,hi))

class Journal:
    def __init__(self,evidence,check):
        self.check=check;self.raw=evidence.raw("child/TRACE.jsonl",16777216)
        index=evidence.json("child/RECORD_INDEX.json")
        self.index=index["records"];self.calls=evidence.json("child/CALLS.json")
        self.by_event=Counter();self.metadata=[];offset=0
        check.require("journal.record_cap",len(self.index)<=20000)
        for number,pin in enumerate(self.index,1):
            size=pin["bytes"];data=self.raw[offset:offset+size]
            check.require("journal.record_pin",pin["sequence"]==number and pin["offset"]==offset
                          and 0<size<=1048576 and len(data)==size
                          and hashlib.sha256(data).hexdigest()==pin["sha256"],number)
            record=parse(data);value=restore(record["value"])
            check.require("journal.full_typed_original",canonical(dict(record,value=project(value)))==data
                          and record["sequence"]==number and all(record[k]==pin[k]for k in("event","role","case")),number)
            self.by_event[record["event"]]+=1
            self.metadata.append({k:v for k,v in record.items()if k!="value"})
            offset+=size
            del value,record,data
        check.require("journal.EOF_and_frontier",offset==len(self.raw)==index["acknowledged_bytes"],offset)
        referenced=set();self.counts=Counter();self.backend=[];self.top=[]
        for number,call in enumerate(self.calls,1):
            check.require("call.id_and_attempt",type(call["id"])is int and call["id"]==number
                          and call["attempted"]is True and type(call["returned"])is bool
                          and type(call["retained"])is bool and call["level"]in("top","component","backend"),number)
            self.counts[call["level"]]+=1;self.counts["role."+call["role"]]+=1
            if call["role"]=="point":self.counts["point"]+=1
            if call["level"]=="backend":self.backend.append(call)
            if call["level"]=="top":self.top.append(call)
            for key,event in (("request","request"),("return","return"),("failure","exception")):
                if key not in call:continue
                pin=call[key];seq=pin["sequence"];meta=self.metadata[seq-1]
                check.require("call.original_reference",pin==self.index[seq-1] and meta["event"]==event
                              and meta["call_id"]==number and meta["case"]==call["case"]
                              and meta["role"]==call["role"] and seq not in referenced,seq)
                referenced.add(seq)
            if call["returned"]:
                check.require("call.returned_retained",call["retained"]is True and "return"in call and "exception"not in call
                              and call["return"]["sequence"]>call["request"]["sequence"],number)
            else:
                check.require("call.expected_failure",call.get("expected_exception_retained")is True
                              and call["retained"]is False and "return"not in call
                              and call["expected_exception"]==call["exception"]["type"]
                              and call["failure"]["sequence"]>call["request"]["sequence"]
                              and call["exception"]["operator_returned_before_error"]is False
                              and self.value(call["failure"])==call["exception"],number)
        pairs={m["sequence"]for m in self.metadata if m["event"]in("request","return","exception")}
        check.require("journal.all_boundary_records_bound",pairs==referenced)
        self.backend_starts=[c["request"]["sequence"]for c in self.backend]
        for call in self.backend:
            request=self.value(call["request"]);value=self.value(call["return"])
            check.require("backend.saved_domain",type(value)is Span and type(request["x"])is F
                          and ((call["role"]=="strict_exp" and abs(request["x"])<=64 and value.lo>0)
                               or(call["role"]=="strict_log" and request["x"]>0)),call["id"])
            if call["role"]=="strict_exp" and request["x"]==0:
                check.require("backend.exact_exp0_identity",value==pt(F(1)),call["id"])
            if call["role"]=="strict_log" and request["x"]==1:
                check.require("backend.exact_log1_identity",value==pt(F()),call["id"])

    def value(self,pin):
        n=pin["sequence"]
        if pin!=self.index[n-1]:raise ValueError("Unrecognized record reference")
        return restore(parse(self.raw[pin["offset"]:pin["offset"]+pin["bytes"]])["value"])

    def named(self,case,role,level=None):
        return [c for c in self.calls if c["case"]==case and c["role"]==role and(level is None or c["level"]==level)]

    def events(self,case,event,role=None):
        return [(self.index[m["sequence"]-1],self.value(self.index[m["sequence"]-1]))for m in self.metadata
                if m["case"]==case and m["event"]==event and(role is None or m["role"]==role)]

class SavedBackend:
    """Consumes saved primitive returns only; contains no exp/log implementation."""
    def __init__(self,journal,outer):
        self.j=journal;self.used=0
        start,end=outer["request"]["sequence"],outer["return"]["sequence"]
        l=bisect_right(journal.backend_starts,start);r=bisect_left(journal.backend_starts,end)
        self.calls=journal.backend[l:r]

    def take(self,role,x):
        if self.used>=len(self.calls):raise ValueError("Missing saved primitive")
        call=self.calls[self.used];self.used+=1
        self.j.check.require("backend.argument_binding",call["role"]==role
                             and self.j.value(call["request"])=={"x":x},call["id"])
        return self.j.value(call["return"])

    def endpoints(self,role,x):
        first=self.take(role,x.lo)
        if x.lo==x.hi:return first
        last=self.take(role,x.hi)
        return Span(first.lo,last.hi)

    def finish(self):self.j.check.require("backend.all_saved_calls_consumed",self.used==len(self.calls),self.used)

def audit_context(context,call,journal):
    check=journal.check;request=journal.value(call["request"]);p=context["problem"]
    check.require("context.request",request=={"problem":p}and journal.value(call["return"])==context)
    n=len(p["Q"])
    check.require("context.domain",type(p["Q"])is tuple and type(p["prior"])is tuple
                  and all(type(x)is F for x in (*p["Q"],*p["prior"],p["eta"],p["tau"]))
                  and 1<=n<=5 and len(p["prior"])==n and sum(p["prior"],F())==1
                  and min(p["prior"])>=F(1,8) and max(abs(x)for x in p["Q"])<=1
                  and max(p["Q"])-min(p["Q"])<=F(1,2) and F(1)<=p["eta"]<=4 and F(1,8)<=p["tau"]<=1)
    b=SavedBackend(journal,call);q=min(p["Q"])
    a=tuple(b.take("strict_exp",-p["eta"]*(x-q))for x in p["Q"])
    logs=tuple(b.take("strict_log",x)for x in p["prior"])
    kl_upper=b.take("strict_log",1/min(p["prior"])).hi;b.finish()
    lower=min(x.lo for x in a)
    check.require("context.exp_log_and_domain_binding",context["shift"]==q and context["a"]==a
                  and context["m_lower"]==lower>0 and context["t_domain"]==(F(1),1/lower)
                  and context["prior_logs"]==logs and context["kl_upper"]==kl_upper
                  and all(x.hi<=1 for x in a) and context["schema"]==SCHEMA
                  and context["a_are_intervals_not_midpoints"]is True
                  and context["t_domain"][1]/(p["eta"]*p["tau"])<=64)

def audit_saved_point(context,call,journal):
    saved=journal.value(call["return"]);req=journal.value(call["request"]);t=saved["t"]
    journal.check.require("point.request_binding",type(t)is F and req=={"context":context,"t":t}
                          and context["t_domain"][0]<=t<=context["t_domain"][1])
    p=context["problem"];eta,tau=p["eta"],p["tau"];b=SavedBackend(journal,call)
    g=tuple(b.endpoints("strict_exp",times(-t/(eta*tau),a))for a in context["a"])
    weights=tuple(times(prior,x)for prior,x in zip(p["prior"],g));partition=isum(weights)
    logz=b.endpoints("strict_log",partition);logt=b.take("strict_log",t);b.finish()
    value=plus(context["shift"],plus(divide(plus(F(1),logt),eta),times(tau,logz)))
    mean=clip(divide(isum(times(a,w)for a,w in zip(context["a"],weights)),partition),context["m_lower"],F(1))
    derivative=divide(minus(1/t,mean),eta)
    probabilities=tuple(clip(divide(w,partition),F(),F(1))for w in weights)
    expected={"g":g,"weighted_g":weights,"partition":partition,"log_partition":logz,
              "log_t":logt,"value":value,"mean_a":mean,"derivative":derivative,
              "gibbs_probability_intervals":probabilities}
    journal.check.require("point.saved_arithmetic",all(saved[k]==v for k,v in expected.items()),call["id"])
    return saved

def audit_saved_primal(context,call,journal,index=None):
    saved=journal.value(call["return"]);p=saved["portfolio"];problem=context["problem"]
    expected_request={"context":context,"portfolio":p}
    if index is not None:expected_request["index"]=index
    journal.check.require("primal.request_and_probability",journal.value(call["request"])==expected_request
                          and type(p)is tuple and all(type(x)is F for x in p)
                          and len(p)==len(context["a"]) and min(p)>=0 and sum(p,F())==1)
    b=SavedBackend(journal,call);weighted=isum(times(x,a)for x,a in zip(p,context["a"]))
    log_mean=b.endpoints("strict_log",weighted)
    ce=clip(minus(context["shift"],divide(log_mean,problem["eta"])),min(problem["Q"]),max(problem["Q"]))
    terms=tuple(pt(F())if x==0 else times(x,b.take("strict_log",x/p0))for x,p0 in zip(p,problem["prior"]))
    b.finish();kl=clip(isum(terms),F(),context["kl_upper"]);objective=minus(ce,times(problem["tau"],kl))
    expected={"weighted_exp":weighted,"log_mean":log_mean,"ce":ce,"kl_terms":terms,"kl":kl,"objective":objective}
    journal.check.require("primal.saved_arithmetic",all(saved[k]==v for k,v in expected.items()),call["id"])
    return saved

def audit_cover(case,solution,journal):
    check=journal.check;context=solution["context"];problem=context["problem"]
    preparations=journal.named(case,"prepare");points=journal.named(case,"point");primals=journal.named(case,"primal_objective")
    check.require("solve.required_actual_calls",len(preparations)==1 and len(primals)==2 and len(points)>=1,case)
    audit_context(context,preparations[0],journal)
    point_values={c["return"]["sequence"]:audit_saved_point(context,c,journal)for c in points}
    primal_values=[audit_saved_primal(context,c,journal)for c in primals]
    check.require("solve.prior_primal_binding",solution["prior_primal"]==primal_values[0]
                  and primal_values[0]["portfolio"]==problem["prior"],case)
    candidate=primal_values[0]if primal_values[0]["objective"].lo>=primal_values[1]["objective"].lo else primal_values[1]
    check.require("solve.returned_primal_binding",solution["candidate"]==candidate,case)
    best=max(enumerate(point_values.values()),key=lambda pair:(pair[1]["value"].lo,-pair[0]))[1]
    weights=tuple((w.lo+w.hi)/2 for w in best["weighted_g"]);den=sum(weights,F())
    check.require("solve.explicit_rational_policy",solution["best_dual_point"]==best
                  and primal_values[1]["portfolio"]==tuple(w/den for w in weights),case)
    domain=context["t_domain"];cover={0:domain};seen={0};events=journal.events(case,"cover_replacement")
    check.require("cover.split_events",[v for _,v in events]==solution["splits"],case)
    for (event_pin,event),split in zip(events,solution["splits"]):
        parent=split["parent"];l,r=cover[parent];mid=(l+r)/2
        check.require("cover.actual_replacement",split["parent_interval"]==(l,r) and split["midpoint"]==mid
                      and split["left"]not in seen and split["right"]not in seen and split["left"]!=split["right"]
                      and split["left_return"]["sequence"]<event_pin["sequence"]
                      and split["right_return"]["sequence"]<event_pin["sequence"],split["parent"])
        left=point_values[split["left_return"]["sequence"]];right=point_values[split["right_return"]["sequence"]]
        check.require("cover.both_acknowledged_child_points",journal.value(split["left_return"])==left
                      and journal.value(split["right_return"])==right
                      and left["t"]==(l+mid)/2 and right["t"]==(mid+r)/2,parent)
        del cover[parent];cover[split["left"]]=(l,mid);cover[split["right"]]=(mid,r)
        seen.update((split["left"],split["right"]))
    leaves=solution["leaves"];check.require("cover.final_ids",set(cover)=={x["id"]for x in leaves},case)
    last=domain[0];upper_values=[];details=[]
    for leaf in leaves:
        l,r=cover[leaf["id"]];mid=(l+r)/2;h=(r-l)/2
        saved=point_values[leaf["point_return"]["sequence"]]
        check.require("cover.contiguous_and_bound_original",leaf["lo"]==l==last and leaf["hi"]==r
                      and saved==journal.value(leaf["point_return"]) and saved["t"]==mid==leaf["center"]
                      and leaf["point_value"]==saved["value"]and leaf["point_derivative"]==saved["derivative"],leaf["id"])
        last=r;eta,tau=problem["eta"],problem["tau"]
        k=-1/(eta*r*r)+(1-context["m_lower"])**2/(4*eta*eta*tau)
        d=max(abs(saved["derivative"].lo),abs(saved["derivative"].hi))
        candidates=[(F(),F()),(h,d*h+k*h*h/2)]
        if k<0 and 0<=-d/k<=h:
            u=-d/k;candidates.append((u,d*u+k*u*u/2))
        extra=max(v for _,v in candidates);upper=min(max(problem["Q"]),saved["value"].hi+extra)
        u=leaf["radius_argmax"]
        check.require("cover.exact_Taylor_upper",leaf["K_upper"]==k and leaf["absolute_derivative_upper"]==d
                      and 0<=u<=h and d*u+k*u*u/2==extra and leaf["upper"]==upper
                      and upper>=saved["value"].lo,leaf["id"])
        upper_values.append(upper);details.append({"id":leaf["id"],"interval":(l,r),"upper":upper,"quadratic_candidates":candidates})
    upper=max(upper_values);gap=upper-candidate["objective"].lo
    check.require("cover.domain_complete",last==domain[1],case)
    check.require("cover.global_gap",upper==solution["global_upper"]and gap==solution["objective_gap_upper"]
                  and 0<=gap<=solution["requested_tolerance"]==F(1,4096)
                  and solution["global_objective_interval"]==Span(candidate["objective"].lo,upper),case)
    check.require("cover.actual_stop_and_counts",upper-max(best["value"].lo,primal_values[0]["objective"].lo)<=F(1,16384)
                  and len(points)==solution["point_evaluations"]==1+2*len(solution["splits"])
                  and len(leaves)==1+len(solution["splits"]),case)
    return {"case":case,"actions":len(problem["Q"]),"leaves":details,"point_evaluations":len(points),
            "explicit_portfolio":candidate["portfolio"],"primal":candidate["objective"],"global_upper":upper,
            "gap":gap,"tau":problem["tau"],"saved_KL":candidate["kl"]}

def upward_sqrt(value):
    """Exact integer arithmetic on a saved-bound expression, no floating sqrt."""
    if type(value)is not F or value<0:raise ValueError("Nonnegative rational square-root bound")
    scale=1<<64;scaled=value*scale*scale
    n=-((-scaled.numerator)//scaled.denominator);k=isqrt(n)
    if k*k<n:k+=1
    upper=F(k,scale)
    if upper*upper<value:raise AssertionError("Directed square-root bound")
    return upper

def saved_gradient_bound(solution,check):
    """New readonly theorem application, not a new solver or scientific case."""
    context=solution["context"];problem=context["problem"];a=context["a"]
    p=solution["candidate"]["portfolio"];delta=solution["objective_gap_upper"]
    lower=min(x.lo for x in a);upper=max(x.hi for x in a)
    eta,tau=problem["eta"],problem["tau"]
    threshold=(upper-lower)**2/(4*eta*lower*upper);gamma=tau-threshold
    s_lo=sum((x*v.lo for x,v in zip(p,a)),F());s_hi=sum((x*v.hi for x,v in zip(p,a)),F())
    risk=tuple(Span(max(F(),x*v.lo/s_hi),min(F(1),x*v.hi/s_lo))for x,v in zip(p,a))
    check.require("gradient.saved_positive_enclosures",0<lower<=upper and s_lo>0
                  and sum((x.lo for x in risk),F())<=1<=sum((x.hi for x in risk),F()))
    result={"a_min_lower":lower,"a_max_upper":upper,"sufficient_tau_threshold_upper":threshold,
            "gamma_lower":gamma,"actual_gap_upper":delta,"risk_tilt_of_returned_portfolio":risk,
            "unique_optimizer_and_gradient_certificate":gamma>0,
            "KL_p_hat_to_p_star_upper":None,"distribution_l1_upper":None,"gradient_l1_upper":None,
            "gradient_l1_bound_uses_exact_rational_upward_sqrt":False,
            "scope":"fixed prior/eta/tau/support; saved shifted a has same ratios as unshifted a; no critic, IEEE, parameter-gradient or codec error included"}
    if gamma>0:
        kl=delta/gamma;distance=min(F(2),upward_sqrt(2*kl))
        risk_bound=min(F(2),2*upper/lower*distance)
        check.require("gradient.directed_bound",distance>=0 and risk_bound>=0
                      and(distance==2 or distance*distance>=2*kl))
        result.update({"KL_p_hat_to_p_star_upper":kl,"distribution_l1_upper":distance,
                       "gradient_l1_upper":risk_bound,"gradient_l1_bound_uses_exact_rational_upward_sqrt":True})
    return result

def fixed_inputs():
    """Independent literal input contract, not a numerical-case execution."""
    q=(F(),F(1,4),F(1,2));prior=(F(1,3),)*3
    return {
      "C01":{"Q":(F(1,4),)*3,"prior":(F(1,2),F(1,3),F(1,6)),"eta":F(4),"tau":F(1,2)},
      "C02":{"Q":q,"prior":prior,"eta":F(4),"tau":F(1,8)},
      "C03":{"Q":q,"prior":prior,"eta":F(4),"tau":F(1,2)},
      "C04":{"Q":q,"prior":prior,"eta":F(4),"tau":F(1)},
      "C05":{"Q":(F(-1,4),F(-1,8),F(),F(1,8),F(1,4)),
             "prior":(F(1,4),F(1,4),F(1,6),F(1,6),F(1,6)),"eta":F(2),"tau":F(1,4)}}

def audit_matrix(body,journal):
    check=journal.check
    expected_inputs=fixed_inputs()
    factory=journal.named("SETUP","fixed_public_matrix","top")
    check.require("matrix.sole_input_factory",len(factory)==1 and journal.value(factory[0]["request"])=={})
    inputs=journal.value(factory[0]["return"])
    check.require("matrix.fixed_public_values",inputs["cases"]==list(expected_inputs.items())
                  and inputs["tolerance"]==F(1,4096) and inputs["declared_top_counts"]==(54,47,7)
                  and inputs["private_inputs"]is False and inputs["fixed_before_execution"]is True
                  and inputs["shift"]==F(1,8) and inputs["shift_base"]=="C05"
                  and inputs["grid_cases"]==("C02","C04")
                  and inputs["cap_case"]==expected_inputs["C02"] and inputs["cap_points"]==1
                  and inputs["cap_tolerance"]==F(1,1048576))
    grid_inputs=inputs["grid"]
    check.require("matrix.fixed_simplex_grid_inputs",type(grid_inputs)is tuple and len(grid_inputs)==15
                  and len(set(grid_inputs))==15 and list(grid_inputs)==sorted(grid_inputs)
                  and all(type(p)is tuple and len(p)==3 and all(type(x)is F and x>=0 and (4*x).denominator==1 for x in p)
                          and sum(p,F())==1 for p in grid_inputs))
    top_counts=(len(journal.top),sum(c["returned"]for c in journal.top),sum(c.get("expected_exception_retained",False)for c in journal.top))
    check.require("matrix.top54_47_7",top_counts==(54,47,7)==body["top_actual_counts"],top_counts)
    check.require("matrix.five_optimizations",len([c for c in journal.top if c["role"]=="global_optimizer"])==5)
    reports=[];shapes={"C01":3,"C02":3,"C03":3,"C04":3,"C05":5}
    for case,shape in shapes.items():
        calls=journal.named(case,"global_optimizer","top")
        check.require("matrix.exact_solver_case",len(calls)==1,case)
        solution=journal.value(calls[0]["return"])
        check.require("matrix.aggregate_binding",solution==body["case_results"][case]
                      and len(solution["context"]["a"])==shape
                      and solution["context"]["problem"]==expected_inputs[case]
                      and journal.value(calls[0]["request"])=={"problem":expected_inputs[case],"tolerance":F(1,4096),"max_points":257},case)
        report=audit_cover(case,solution,journal)
        report["fixed_prior_value_gradient_bound"]=saved_gradient_bound(solution,check)
        reports.append(report)
        comparison=body["comparisons"][case]
        for key,role in (("heuristic","heuristic_softmax"),("direct_vertices","direct_vertices")):
            controls=journal.named(case,role,"top")
            check.require("matrix.comparison_binding",len(controls)==1 and comparison[key]==journal.value(controls[0]["return"]),case+":"+key)
        check.require("matrix.comparison_optimized",comparison["optimized"]==solution["candidate"]
                      and comparison["global_objective"]==solution["global_objective_interval"],case)
        if case=="C01":
            check.require("oracle.exact_common_value",solution["candidate"]["portfolio"]==solution["context"]["problem"]["prior"]
                          and solution["candidate"]["objective"]==pt(F(1,4))and solution["global_upper"]==F(1,4))
        if case in("C02","C04"):
            check.require("oracle.actual_heuristic_gap",solution["candidate"]["objective"].lo>comparison["heuristic"]["objective"].hi,case)
            grid=journal.named(case,"simplex_grid_primal","top")
            check.require("oracle.saved_finite_grid_count",len(grid)==15==len(comparison["finite_grid"]),case)
            for index,call in enumerate(grid):
                value=audit_saved_primal(solution["context"],call,journal,index)
                check.require("oracle.saved_grid_binding",value==comparison["finite_grid"][index]
                              and value["portfolio"]==grid_inputs[index]
                              and value["objective"].lo<=solution["global_upper"],index)
    cap=journal.named("C07","intentional_point_cap","top");point_calls=journal.named("C07","point")
    prefixes=journal.events("C07","failure_prefix","solver_point_cap")
    check.require("failure.cap_boundary",len(cap)==len(point_calls)==len(prefixes)==1
                  and cap[0]["exception"]["type"]=="SolverBudgetExceeded"and not cap[0]["returned"]
                  and journal.value(cap[0]["request"])=={"problem":expected_inputs["C02"],"tolerance":F(1,1048576),"max_points":1})
    prefix_pin,prefix=prefixes[0]
    check.require("failure.complete_first_point_precedes_exception",point_calls[0]["retained"]is True
                  and prefix["first_point_return"]==point_calls[0]["return"]
                  and point_calls[0]["return"]["sequence"]<prefix_pin["sequence"]<cap[0]["failure"]["sequence"]
                  and prefix["points_returned"]==1 and prefix["splits"]==[]
                  and len(prefix["complete_cover"])==1 and prefix["tolerance"]==F(1,1048576))
    cap_prepares=journal.named("C07","prepare");check.require("failure.prepare_count",len(cap_prepares)==1)
    audit_context(prefix["context"],cap_prepares[0],journal)
    check.require("failure.first_point_original",audit_saved_point(prefix["context"],point_calls[0],journal)==prefix["best_point"])
    cap_primals=journal.named("C07","primal_objective");check.require("failure.sole_prior_primal",len(cap_primals)==1)
    cap_prior=audit_saved_primal(prefix["context"],cap_primals[0],journal)
    leaf=prefix["complete_cover"][0];l,r=prefix["context"]["t_domain"];h=(r-l)/2
    saved=prefix["best_point"];p=prefix["context"]["problem"]
    k=-1/(p["eta"]*r*r)+(1-prefix["context"]["m_lower"])**2/(4*p["eta"]**2*p["tau"])
    d=max(abs(saved["derivative"].lo),abs(saved["derivative"].hi))
    us=[F(),h]
    if k<0 and 0<=-d/k<=h:us.append(-d/k)
    upper=min(max(p["Q"]),saved["value"].hi+max(d*u+k*u*u/2 for u in us))
    check.require("failure.complete_unsplit_cover",leaf["id"]==0 and leaf["lo"]==l and leaf["hi"]==r
                  and leaf["center"]==saved["t"]==(l+r)/2 and leaf["point_return"]==prefix["first_point_return"]
                  and leaf["point_value"]==saved["value"]and leaf["point_derivative"]==saved["derivative"]
                  and leaf["K_upper"]==k and leaf["absolute_derivative_upper"]==d and leaf["upper"]==upper==prefix["upper"]
                  and cap_prior["portfolio"]==p["prior"]
                  and prefix["lower"]==max(cap_prior["objective"].lo,saved["value"].lo)
                  and prefix["upper"]-prefix["lower"]>prefix["tolerance"]/4)
    expected=[("eta_zero","ValueError"),("tau_zero","ValueError"),("six_action_shape","ValueError"),
              ("unnormalized_prior","ValueError"),("unsupported_span","ValueError"),("float_Q","TypeError")]
    rejects=[c for c in journal.top if c["case"]=="C08"]
    check.require("reject.declared_cases",[(c["role"],c["exception"]["type"])for c in rejects]==[("input_reject."+n,t)for n,t in expected])
    base=expected_inputs["C02"]
    bad=[dict(base,eta=F()),dict(base,tau=F()),dict(base,Q=(F(),)*6,prior=(F(1,6),)*6),
         dict(base,prior=(F(1,3),F(1,3),F(1,2))),dict(base,Q=(F(),F(1,4),F(3,4))),
         dict(base,Q=(RejectedFloat("0x0.0p+0"),F(1,4),F(1,2)))]
    check.require("reject.original_exact_inputs",[journal.value(c["request"])["problem"]for c in rejects]==bad
                  and inputs["rejects"]==[(name,p,error)for (name,error),p in zip(expected,bad)])
    check.require("reject.actual_error_returns",body["input_rejects"]==[
        {"expected_exception":c["exception"],"call_id":c["id"]}for c in rejects]
        and body["expected_point_cap_failure"]=={"expected_exception":cap[0]["exception"],"call_id":cap[0]["id"]})
    shift=journal.named("C06","cash_shift_same_explicit_portfolio","top")
    check.require("cash_shift.saved_binding",len(shift)==1 and journal.value(shift[0]["return"])==body["shift_result"])
    initial=body["case_results"]["C05"]["candidate"];shifted=body["shift_result"]
    check.require("cash_shift.actual_input",journal.value(shift[0]["request"])=={
        "problem":expected_inputs["C05"],"portfolio":initial["portfolio"],"shift":F(1,8)})
    expected_shift=plus(initial["objective"],F(1,8))
    check.require("cash_shift.same_policy_and_KL",shifted["portfolio"]==initial["portfolio"]and shifted["kl"]==initial["kl"]
                  and shifted["objective"].lo<=expected_shift.hi and shifted["objective"].hi>=expected_shift.lo)
    tau_rows=[]
    for a,b in(("C02","C03"),("C03","C04")):
        left,right=body["case_results"][a],body["case_results"][b]
        delta_tau=expected_inputs[b]["tau"]-expected_inputs[a]["tau"]
        difference=times(delta_tau,minus(left["candidate"]["kl"],right["candidate"]["kl"]))
        gap_sum=left["objective_gap_upper"]+right["objective_gap_upper"]
        tau_rows.append({"left":a,"right":b,"left_optimum":left["global_objective_interval"],
                         "right_optimum":right["global_objective_interval"],
                         "tau_difference_times_KL_difference":difference,
                         "allowed_approximate_optimality_error":gap_sum,
                         "observed_KL_monotonicity_certified":difference.lo>=0})
        check.require("tau.saved_gap_relation",difference.hi>=-gap_sum
                      and left["global_upper"]>=right["candidate"]["objective"].lo,(a,b))
    check.require("tau.full_original_comparison",body["tau_comparisons"]==tau_rows)
    return {"cases":reports,"top_counts":top_counts,"cap_prefix":prefix_pin,
            "scope":"saved rational algebra and identities only; no exp/log/optimizer recomputation"}

def protocol_literal(source):
    tree=ast.parse(source)
    constants={n.targets[0].id:n.value.value for n in tree.body if isinstance(n,ast.Assign)
               and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and isinstance(n.value,ast.Constant)}
    node=next(n.value for n in tree.body if isinstance(n,ast.Assign)
              and any(isinstance(t,ast.Name)and t.id=="PROTOCOL"for t in n.targets))
    class LiteralNames(ast.NodeTransformer):
        def visit_Name(self,value):
            if value.id not in constants:raise ValueError("Unexpected protocol expression")
            return ast.Constant(constants[value.id])
    return ast.literal_eval(LiteralNames().visit(node))

def audit(binding,check):
    if binding.get("schema")!="ndu.kl-portfolio.actual-readonly-binding.v1":raise ValueError("Readonly binding schema")
    if binding["expected_source"]!=SOURCE_PIN:raise ValueError("Wrong frozen producer binding")
    e=Evidence(binding["archive"],check)
    try:
        source=e.raw("SOURCE.original.py",262144)
        check.require("source.complete_original",len(source)==SOURCE_PIN["bytes"]
                      and hashlib.sha256(source).hexdigest()==SOURCE_PIN["sha256"])
        check.require("source.protocol_literal",e.json("PROTOCOL.json")==protocol_literal(source))
        for name in("SOURCE_BEFORE.json","SOURCE_AFTER.json","child/SOURCE_BEFORE.json","child/SOURCE_AFTER.json"):
            check.require("source.before_after",e.json(name)==SOURCE_PIN,name)
        manifest=e.json("FILE_MANIFEST.json");expected=set(e.members)-{"FILE_MANIFEST.json"}
        check.require("manifest.complete_member_set",{x["name"]for x in manifest["members"]}==expected
                      and len(manifest["members"])==len(expected))
        for row in manifest["members"]:
            check.require("manifest.original_bytes",all(row[k]==e.members[row["name"]][k]for k in("name","bytes","sha256")),row["name"])
        check.require("manifest.total",manifest["bytes"]==sum(e.members[x]["bytes"]for x in expected))
        result=e.json("child/RESULT.json");outer=e.json("OUTER_STATUS.json")
        check.require("producer.body_success",result["passed"]is True and result["body_returned"]is True
                      and result["failure"]is None and result["finalization_errors"]==[])
        check.require("producer.outer_before_archive",outer["child_exit_code"]==0 and outer["failure"]is None
                      and outer["child_passed"]is True and outer["finalization_errors_before_archive"]==[])
        full_pin=result["full_return"];member=e.members["child/FULL_RETURN.json"]
        check.require("producer.full_return_pin",full_pin["name"]=="FULL_RETURN.json"
                      and all(full_pin[k]==member[k]for k in("bytes","sha256")))
        body=e.typed("child/FULL_RETURN.json");check.require("producer.aggregate_passed",body["passed"]is True and body["schema"]==SCHEMA)
        j=Journal(e,check);report=audit_matrix(body,j)
        factory=j.named("SETUP","fixed_public_matrix","top")
        check.require("matrix.original_input_factory",len(factory)==1 and j.value(factory[0]["return"])==e.typed("child/INPUT_MATRIX.json"))
        ordinary=[]
        for meta in j.metadata:
            if meta["event"]=="check":
                value=j.value(j.index[meta["sequence"]-1]);ordinary.append(meta["sequence"])
                check.require("producer.ordinary_check_original",value["passed"]is True,meta["sequence"])
        counts=result["counts"];readback=e.json("child/READBACK.json")
        returned=sum(c["returned"]for c in j.calls);retained=sum(c["retained"]for c in j.calls)
        check.require("counts.actual_calls",counts["requests"]==len(j.calls)==counts["attempted"]
                      and counts["returned"]==returned==retained==counts["retained_returns"]
                      and counts["expected_exceptions"]==7 and counts["by_boundary"]==dict(j.counts))
        check.require("counts.actual_records_and_checks",counts["records"]==len(j.index)
                      and counts["journal_bytes"]==len(j.raw) and counts["checks"]==len(ordinary)==body["ordinary_check_count"])
        check.require("counts.full_readback_frontier",readback==result["readback"] and readback["complete_typed_readback"]is True
                      and readback["records"]==len(j.index) and readback["bytes"]==len(j.raw)
                      and readback["actual_returned"]==returned and readback["durably_retained_returns"]==retained
                      and readback["file"]=={k:e.members["child/TRACE.jsonl"][k]for k in("bytes","sha256")})
        check.require("counts.component_backend",body["backend_calls"]==j.counts["backend"]
                      and body["component_calls"]==j.counts["component"]and body["point_evaluations"]==j.counts["point"])
        for name,pin in result["controls"].items():
            check.require("producer.small_control_pin",pin["name"]==name
                          and all(pin[k]==e.members["child/"+name][k]for k in("bytes","sha256")),name)
        child_stdout=parse(e.raw("CHILD.stdout",1048576))
        check.require("producer.child_stdout",child_stdout["passed"]is True and child_stdout["counts"]==counts
                      and child_stdout["result"]=={k:e.members["child/RESULT.json"][k]for k in("bytes","sha256")})
        stdout_path=pinned_file(binding["script_stdout"],1048576);stderr_path=pinned_file(binding["script_stderr"],1048576)
        receipt=parse(stdout_path.read_bytes())
        check.require("producer.final_stdout_receipt",receipt["schema"]==SCHEMA and receipt["passed"]is True
                      and receipt["child_exit_code"]==0 and receipt["failure"]is None and receipt["finalization_errors"]==[])
        check.require("producer.receipt_archive",receipt["archive"]["file"]=={"name":"KL_PORTFOLIO_ACTUAL_V1.zip",**{k:binding["archive"][k]for k in("bytes","sha256")}}
                      and receipt["archive"]["full_sha_crc_eof"]is True
                      and {x["name"]:x for x in receipt["archive"]["members"]}==e.members)
        for key,name in(("stdout","CHILD.stdout"),("stderr","CHILD.stderr")):
            check.require("producer.actual_full_child_stream",receipt["streams"][key]==outer["streams"][key]
                          =={k:e.members[name][k]for k in("bytes","sha256")},key)
        check.require("producer.final_source_identity",receipt["source_before"]==receipt["source_after"]==SOURCE_PIN)
        original_controls=[]
        if len(binding.get("normal_originals",[]))>8:raise ValueError("Normal original count cap")
        for pin in binding.get("normal_originals",[]):
            path=pinned_file(pin,8388608);original_controls.append({"path":str(path),**file_identity(path)})
        report.update({"archive_members":list(e.members.values()),"actual_counts":counts,
                       "actual_script_receipt":control_words(receipt),"normal_original_pins":original_controls,
                       "normal_terminal_semantics":"root independently admits formal provider terminal and full streams",
                       "producer_check_count":len(ordinary),"complete_typed_records":len(j.index),
                       "script_stderr_original":file_identity(stderr_path),
                       "actual_child_timing":control_words(result["timing"]),
                       "actual_parent_and_child_cpu":control_words({k:receipt[k]for k in("parent_cpu_seconds","child_cpu_seconds","cpu_budget_scope")}),
                       "no_new_numerical_primitive_calls":True})
        check.require("input.archive_unchanged",file_identity(e.path)=={k:binding["archive"][k]for k in("bytes","sha256")})
        check.require("input.script_stdout_unchanged",file_identity(stdout_path)=={k:binding["script_stdout"][k]for k in("bytes","sha256")})
        check.require("input.script_stderr_unchanged",file_identity(stderr_path)=={k:binding["script_stderr"][k]for k in("bytes","sha256")})
        return report
    finally:e.archive.close()

def write_original(path,value,cap=16777216):
    data=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    if len(data)>cap:raise ValueError("Audit report byte cap")
    with path.open("xb")as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    if path.read_bytes()!=data:raise IOError("Audit report readback")
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return {"path":path.name,**file_identity(path)}

def timed_out(_signal,_frame):
    raise TimeoutError("Read-only audit120s wall cap")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if hasattr(sys,"set_int_max_str_digits"):sys.set_int_max_str_digits(12000)
    args.output.mkdir(exist_ok=False)
    if not stat.S_ISREG(args.binding.stat().st_mode)or args.binding.stat().st_size>65536:
        raise ValueError("Binding regular-file/byte bound")
    source_before=file_identity(Path(__file__));binding_before=file_identity(args.binding)
    binding_raw=args.binding.read_bytes()
    if len(binding_raw)>65536:raise ValueError("Binding bound")
    binding=parse(binding_raw);check=Checks();report=None;error=None;started=time.monotonic()
    write_original(args.output/"REQUEST.json",{"argv":sys.argv,"binding":binding,"binding_pin":binding_before,
                   "source":source_before,"budget":{"read_wall":120,"finalize_grace":15,"total_wall_upper":135,
                   "cpu_soft":90,"cpu_hard":100,"AS":536870912,"checks_cap":150000},
                   "scope":"saved original audit only","candidate_calls":0})
    finalization_errors=[];result_pin=None
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(90,100));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
        signal.signal(signal.SIGALRM,timed_out);signal.alarm(120)
        report=audit(binding,check)
    except BaseException as exc:error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        signal.alarm(0)
        # Audit failures never authorize a producer rerun. Failure in a final
        # identity/output check is separate and cannot erase the first error.
        signal.signal(signal.SIGALRM,lambda _s,_f:os._exit(124));signal.alarm(15)
        for label,path,pin in(("source",Path(__file__),source_before),("binding",args.binding,binding_before)):
            try:check.require("audit."+label+"_unchanged",pin==file_identity(path))
            except BaseException as exc:finalization_errors.append({"stage":label,"type":type(exc).__name__,"message":str(exc)})
        controls={}
        for name,value in(("CHECKS.json",check.rows),("SAVED_ARITHMETIC_REPORT.json",project(report))):
            try:controls[name]=write_original(args.output/name,value)
            except BaseException as exc:finalization_errors.append({"stage":name,"type":type(exc).__name__,"message":str(exc)})
        usage=resource.getrusage(resource.RUSAGE_SELF)
        result={"schema":"ndu.kl-portfolio.actual-readonly-audit.v1",
                "passed":error is None and not finalization_errors and all(x["passed"]for x in check.rows),
                "error":error,"finalization_errors":finalization_errors,"ordinary_audit_checks":len(check.rows),"source":source_before,
                "binding":binding_before,"controls":controls,
                "wall_seconds":time.monotonic()-started,"candidate_imports":0,"new_exp_log_calls":0,
                "process_cpu_seconds":{"user":usage.ru_utime,"system":usage.ru_stime},"max_rss_kib_linux":usage.ru_maxrss,
                "optimizer_reruns":0,"scientific_case_replays":0,
                "formal_normal_terminal":"root independently admits provider terminal;not inferred from artifact existence"}
        try:result_pin=write_original(args.output/"RESULT.json",result)
        except BaseException as exc:
            result["passed"]=False
            finalization_errors.append({"stage":"RESULT.json","type":type(exc).__name__,"message":str(exc)})
        signal.alarm(0)
    print(json.dumps({"passed":result["passed"],"checks":len(check.rows),"result":result_pin,
                      "error":error,"finalization_errors":finalization_errors},sort_keys=True))
    return 0 if result["passed"]else 1

if __name__=="__main__":raise SystemExit(main())
