"""Read original mixed96 scalar rows; no model, NPZ decoder, law compiler or exp/log."""
import gzip
import hashlib
import io
import json
from baseline_io import trace_line,trace_eof,close_preserving
from exact_cost import need,record
from npz_cheap_math import Arithmetic,Fold,METRICS,CHEAP_FLAGS
from npz_ce_robust import endpoints

FRACTION_CAP=100000
GZIP_CAP=48*((1<<27)+1)+48*((1<<20)+1)


def parse(raw):
    def unique(items):
        out={}
        for key,value in items:
            need(key not in out,"unique_saved_JSON_key");out[key]=value
        return out
    def reject(word):raise ValueError("nonfinite_saved_JSON:"+word)
    return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)


class SavedArithmetic(Arithmetic):
    def call(self,label,action):
        if self.attempted>=FRACTION_CAP:
            self.refused+=1
            if self.first_error is None:self.first_error=dict(operation=label,type="ValueError",
                message="mixed96_new_fraction_cap")
            raise ValueError("mixed96_new_fraction_cap")
        return super().call(label,action)

    def report(self):
        return dict(super().report(),attempt_cap=FRACTION_CAP,inherited_unused_ceiling=20000000,
            scope="All new checked Fraction returns in saved scalar verification and fixed robust support; no legacy cost-gradient functions called.")


def interval(value,positive=False):
    if positive:return endpoints(value)
    need(type(value) is dict and set(value)=={"lo","hi","denominator_power"}
         and type(value["denominator_power"]) is int and value["denominator_power"]==160,
         "original_160_bit_interval_record")
    pair=[]
    for name in ("lo","hi"):
        word=value[name]
        need(type(word) is str and 0<len(word)<=1300,"bounded_interval_word")
        integer=int(word)
        need(str(integer)==word and abs(integer).bit_length()<=4096,"canonical_interval_integer")
        pair.append(integer)
    need(pair[0]<=pair[1],"ordered_saved_interval")
    return tuple(pair)


def interval_record(pair):
    return dict(lo=str(pair[0]),hi=str(pair[1]),denominator_power=160)


class GzipRows:
    def __init__(self,checkpoint):
        self.checkpoint=checkpoint
        self.events=[];self.cleanup_failures=[];self.reserved=0
        self.kind_counts={"TRACE":0,"CE_TRACE":0}

    def rows(self,raw,path,kind):
        need(kind in self.kind_counts and self.kind_counts[kind]<48,"fixed_96_gzip_volumes")
        limit=(1<<27) if kind=="TRACE" else (1<<20)
        need(self.reserved+limit+1<=GZIP_CAP,"gzip_return_capacity_reserved_before_decode")
        self.reserved+=limit+1;self.kind_counts[kind]+=1
        event=dict(path=path,kind=kind,reserved_return_bytes=limit+1,data_bytes=0,bytes_read=0,
            sentinel_bytes=0,line_read_calls=0,eof_read_calls=0,lines=0,eof_checked=False,complete=False)
        self.events.append(event)
        base=stream=primary=None
        try:
            self.checkpoint()
            base=io.BytesIO(raw);stream=gzip.GzipFile(fileobj=base,mode="rb")
            for unused in range(32):
                self.checkpoint()
                line=trace_line(stream,event,(1<<24) if kind=="TRACE" else (1<<16),limit)
                value=parse(line)
                need(type(value) is dict,"saved_row_object")
                yield value,dict(bytes=len(line),sha256=hashlib.sha256(line).hexdigest())
            trace_eof(stream,event,limit)
            event["complete"]=True
        except BaseException as error:
            primary=error;event["failure"]=dict(type=type(error).__name__,message=str(error));raise
        finally:
            first=None
            for obj,stage in ((stream,"gzip"),(base,"compressed_buffer")):
                cleanup=close_preserving(obj,self.cleanup_failures,stage+":"+path)
                if cleanup is not None:
                    event["complete"]=False
                    if first is None:first=cleanup
                    if primary is not None:primary.add_note(str(self.cleanup_failures[-1]))
            if primary is None and first is not None:raise first

    def report(self):
        return dict(kind_counts=dict(self.kind_counts),events=self.events,
            bytes_returned=sum(e["bytes_read"] for e in self.events),reserved_bytes=self.reserved,
            aggregate_return_cap=GZIP_CAP,cleanup_failures=self.cleanup_failures,
            scope="Bytes returned by gzip readline/read to this process, including any overflow/EOF sentinel; decoder internal work is covered by actual CPU/wall, not claimed as these returned bytes.")


def payload(value):
    need(type(value) is dict and set(value)=={"reward","numerators"},"two_original_CE_payloads")
    for key,size in (("reward",2560),("numerators",10240)):
        pin=value[key]
        need(type(pin) is dict and set(pin)=={"bytes","sha256"} and type(pin["bytes"]) is int
             and pin["bytes"]==size and type(pin["sha256"]) is str and len(pin["sha256"])==64
             and all(c in "0123456789abcdef" for c in pin["sha256"]),"complete_original_payload_identity")


def extract(seed,k,index,identifier,trace,ce_row,fold):
    a=fold.a
    for item in (trace,ce_row):
        need(type(item.get("seed")) is type(item.get("input_index")) is type(item.get("identifier")) is int
             and item["seed"]==seed and item["input_index"]==index and item["identifier"]==identifier
             and item.get("complete") is True and "failure" not in item
             and set(item["endpoints"])=={"baseline","candidate"},"same_complete_original_pair")
    need(trace["CE_evaluation_status"]=="not_evaluated" and trace["root_mixture_row_moments"] is None
         and ce_row["CE_evaluation_status"]=="evaluated","original_staged_scalar_sources")
    means={};moments={};ces={}
    for role in ("baseline","candidate"):
        physical=trace["endpoints"][role];numeric=ce_row["endpoints"][role]
        need(physical["complete"] is True and physical["baseline_restored"] is True
             and physical["spec"]==dict(seed=seed,weight_role=role,input_index=index,identifier=identifier),
             "original_endpoint_closed_identity")
        metric=physical["metrics"]
        need(metric["readiness"]=="cheap_ready" and metric["CE_evaluation_status"]=="not_evaluated"
             and metric["qplus_CE"] is None and type(metric["expected"]) is dict
             and set(metric["expected"])==set(METRICS),"complete_original_cheap_values")
        means[role]={name:a.saved(metric["expected"][name]) for name in METRICS}
        payload(trace["staged_CE_payload"][role]);payload(numeric["payload"])
        need(trace["staged_CE_payload"][role]==numeric["payload"],"same_saved_reward_and_qplus_words")
        moments[role]=numeric["root_mixture_row_moment"];interval(moments[role],True)
        ces[role]=interval(numeric["qplus_CE"])
    paired=trace["paired"]
    need(paired["CE_evaluation_status"]=="not_evaluated" and paired["paired_CE_gain"] is None
         and set(paired["expected_deltas"])==set(METRICS),"complete_saved_pair_deltas")
    for name in METRICS:
        need(a.saved(paired["expected_deltas"][name])==a.sub(means["candidate"][name],means["baseline"][name]),
             "same_saved_pair_minus_endpoints")
    row=fold.add(index,identifier,means,trace["integer_MAC_identity"])
    flags=paired["negative_or_unresolved"]
    need(set(flags)==set(CHEAP_FLAGS)|{"CE_upper_negative","CE_lower_nonpositive"}
         and all(type(flags[key]) is bool and flags[key]==row["negative_flags"][key] for key in CHEAP_FLAGS)
         and flags["CE_upper_negative"] is flags["CE_lower_nonpositive"] is None,"all_original_cheap_negative_rows")
    gain=(ces["candidate"][0]-ces["baseline"][1],ces["candidate"][1]-ces["baseline"][0])
    need(interval(ce_row["paired_CE_gain"])==gain
         and ce_row["negative_or_unresolved"]==dict(CE_upper_negative=gain[1]<0,CE_lower_nonpositive=gain[0]<=0)
         and all(type(v) is bool for v in ce_row["negative_or_unresolved"].values()),
         "saved_conditional_CE_difference_and_all_negative_rows")
    row["schema"]="hepta.mixed96.original-scalar-extraction.v1"
    moment=dict(input_index=index,identifier=identifier,baseline=moments["baseline"],candidate=moments["candidate"])
    row.update(original_CE=dict(endpoints={r:ce_row["endpoints"][r] for r in ("baseline","candidate")},
        paired_gain=ce_row["paired_CE_gain"],negative_or_unresolved=ce_row["negative_or_unresolved"]),
        source_kind="original mixed96 TRACE plus CE_TRACE; no new score or exp/log",
        new_model_calls=0,new_exp_log_calls=0,original_selection_changed=False)
    return row,moment,gain
