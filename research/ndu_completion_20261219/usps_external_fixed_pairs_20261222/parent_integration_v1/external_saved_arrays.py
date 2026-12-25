"""Saved external arrays and integer MAC; fresh baseline hashes do not claim an old origin."""
import gzip
import hashlib
import json
import math
import os
import struct
import time
from bounded_npz import integers
from baseline_io import Reads, close_preserving
from exact_cost import need,number
from hard_mac_actual import FAMILIES,LEAF_MACS,from_tables,trace
from staged_payload_saved import from_saved_tables
from external_saved_baseline import PHYSICAL, FRESH, SELECTED

BASE={"physical_p0":(10,),"physical_pt":(10,10),"physical_pit":(10,10),
      "actor_0":(10,3),"actor_1":(10,10,3),"actor_2":(10,3)}
KEYS={name+"_"+kind for name in BASE for kind in ("probability","counts")}
KEYS|={name+"_logits" for name in ("actor_0","actor_1","actor_2")}
KEYS|={"feature_0","feature_1","feature_2","images","leaf_token","leaf_macs",
       "leaf_image_index","leaf_route","h","text0_logits","image0_logits",
       "quality","reward","correct","pixel_error","qplus_numerators_u64"}
INVENTORY={"input_index.npy","ids.npy"}|{role+"_"+name+".npy" for role in ("baseline","candidate") for name in KEYS}
LAYOUTS={"input_index.npy":("<i8",(32,)),"ids.npy":("<i8",(32,))}
for role in ("baseline","candidate"):
    LAYOUTS[role+"_reward.npy"]=("<f8",(32,320))
    LAYOUTS[role+"_leaf_macs.npy"]=("<i8",(32,320))
    for name,shape in BASE.items():
        LAYOUTS[role+"_"+name+"_counts.npy"]=("<i8",(32,)+shape)
LAYOUTS.update({"baseline_"+name+".npy":(dtype,(32,)+shape)
                for name,(dtype,shape) in PHYSICAL.items()})
CAPS=dict(input_file_read_attempts=48,input_file_read_returned=48,input_bytes_read=1<<32,
    NPZ_open_attempts=48,NPZ_open_returned=48,NPY_member_read_attempts=1776,
    NPY_member_read_returned=1776,NPY_uncompressed_bytes_read=3<<30,
    baseline_physical_arrays_hashed=39936,baseline_physical_bytes_hashed=264118272,
    saved_CE_payloads_checked=3072,saved_law_integer_products=1443840)


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def keys(payload):
    need(len(payload)==2560,"one_saved_reward_row")
    result=set()
    for (word,) in struct.iter_unpack("<Q",payload):
        need(word&0x7ff0000000000000!=0x7ff0000000000000,"finite_reward_word")
        result.add(0 if word&0x7fffffffffffffff==0 else word)
    return result


class Checker:
    def __init__(self,boot,output,inner,trials,ids,files,checkpoint,baseline):
        self.boot,self.output,self.inner,self.ids,self.files,self.checkpoint=boot,output,inner,ids,files,checkpoint
        self.baseline=baseline
        self.expected=[(t["seed"],t["k"],start) for t in trials for start in range(0,512,32)]
        need(len(self.expected)==48 and [(t["seed"],t["k"]) for t in trials]==list(SELECTED)
             and ids==list(range(4000000,4000512)),"fixed_external_saved_array_plan")
        self.reads=Reads(checkpoint,CAPS)
        self.actual=self.reads.actual
        self.active=None
        self.volumes=[]
        self.pair_rows=self.total_keys=self.raw_bytes=0
        self.raw_hash=hashlib.sha256()
        self.started=(time.perf_counter_ns(),time.process_time_ns())
        self.closed=False
        self.finished=False
        self.path=output/"PARENT_ARRAY_CHECKS.jsonl.gz"
        self.base=self.path.open("xb")
        self.stream=gzip.GzipFile(filename="",mode="wb",fileobj=self.base,mtime=0)
        boot.save(output/"PARENT_ARRAY_PLAN.json",dict(schema="hepta.hard-mac.saved-array-plan.v1",
            volume_order=[dict(seed=s,k=k,start=i) for s,k,i in self.expected],maximum_volumes=48,
            selected_members=sorted(LAYOUTS),inventory=sorted(INVENTORY),registered_caps=CAPS,
            before_any_array_decode=True,model_calls=0,reverse_API_calls=0,new_exp_log_calls=0))

    def bump(self,key,value):
        self.reads.bump(key,value)

    def load_volume(self,seed,k,start):
        self.checkpoint()
        need(self.active is None and len(self.volumes)<len(self.expected)
             and (seed,k,start)==self.expected[len(self.volumes)],"saved_array_volume_order")
        name=str(seed)+"/k"+str(k)+"/ARRAYS_"+str(start).zfill(3)+".npz"
        raw,_=self.reads.read(self.inner/name,self.files[name])
        values,members=self.reads.selected(raw,INVENTORY,LAYOUTS,self.checkpoint)
        self.baseline.volume_members(seed,k,start,members)
        need(integers(values["input_index.npy"])==list(range(start,start+32))
             and integers(values["ids.npy"])==self.ids[start:start+32],"complete_saved_array_volume_IDs")
        full=[]
        count_words={name:integers(payload) for name,payload in values.items() if name.endswith("_counts.npy")}
        for role in ("baseline","candidate"):
            need(integers(values[role+"_leaf_macs.npy"])==LEAF_MACS*32,"all_saved_registered_leaf_MACs")
        for local in range(32):
            tables={}
            for role in ("baseline","candidate"):
                table={}
                for family,(length,width) in FAMILIES.items():
                    words=count_words[role+"_"+family+"_counts.npy"]
                    offset=local*length*width
                    table[family]=[words[offset+j*width:offset+(j+1)*width] for j in range(length)]
                tables[role]=table
            proof=from_tables(start+local,self.ids[start+local],tables["baseline"],tables["candidate"])
            lo,hi=local*2560,(local+1)*2560
            before=keys(values["baseline_reward.npy"][lo:hi])
            after=keys(values["candidate_reward.npy"][lo:hi])
            union=before|after
            payloads={role:from_saved_tables(tables[role],values[role+"_reward.npy"][lo:hi],self)
                      for role in ("baseline","candidate")}
            full.append(dict(tables=tables,proof=proof,CE_payloads=payloads,baseline_new_keys=len(before),
                candidate_new_keys=len(after-before),pair_keys=len(union),
                canonical_key_sha256=hashlib.sha256(b"".join(struct.pack("<Q",v) for v in sorted(union))).hexdigest()))
        self.active=dict(seed=seed,k=k,start=start,relative=name,archive_identity=self.files[name],
            members=members,rows=full,checked=[],
            baseline_payloads={name:values["baseline_"+name+".npy"] for name in PHYSICAL})
        self.checkpoint()

    def row(self,record):
        need(self.active is not None,"one_active_saved_array_volume")
        item=self.active
        offset=len(item["checked"])
        need(offset<32 and record["seed"]==item["seed"]
             and record["input_index"]==item["start"]+offset
             and record["identifier"]==self.ids[item["start"]+offset],"saved_trace_array_row_order")
        expected=item["rows"][offset]
        physical={}
        for name,(dtype,shape) in PHYSICAL.items():
            length=8*math.prod(shape)
            raw=item["baseline_payloads"][name][offset*length:(offset+1)*length]
            need(len(raw)==length,"whole_baseline_physical_row_extent")
            self.bump("baseline_physical_arrays_hashed",1)
            self.bump("baseline_physical_bytes_hashed",length)
            physical[name]=dict(dtype=dtype,shape=list(shape),bytes=length,sha256=hashlib.sha256(raw).hexdigest())
        need(record["endpoints"]["baseline"]["baseline_evaluation"]==FRESH,
             "actual_fresh_baseline_has_no_invented_origin")
        tables={role:trace(record["endpoints"][role]) for role in ("baseline","candidate")}
        need(tables==expected["tables"] and record["integer_MAC_identity"]==expected["proof"],
             "all_trace_count_words_equal_saved_arrays_and_MAC_identity")
        need(record["staged_CE_payload"]==expected["CE_payloads"],
             "actual_staged_reward_and_joint_count_words")
        delta=number(record["endpoints"]["candidate"]["metrics"]["expected"]["macs"])-number(
                     record["endpoints"]["baseline"]["metrics"]["expected"]["macs"])
        need(delta==number(expected["proof"]["expected_MAC_delta"]),"saved_full_law_integer_MAC_delta")
        public={key:expected[key] for key in ("baseline_new_keys","candidate_new_keys","pair_keys","canonical_key_sha256")}
        public.update(input_index=record["input_index"],identifier=record["identifier"],
            expected_MAC_delta=expected["proof"]["expected_MAC_delta"],
            MAC_identity_sha256=hashlib.sha256(encoded(expected["proof"])).hexdigest(),
            all_count_words_and_MAC_identity_equal=True,CE_payloads=expected["CE_payloads"],
            fresh_baseline_physical_arrays_hashed=True,baseline_physical_pins=physical,
            baseline_physical_pins_sha256=hashlib.sha256(encoded(physical)).hexdigest())
        item["checked"].append(public)
        self.checkpoint()
        return expected["CE_payloads"]

    def finish_volume(self):
        need(self.active is not None and len(self.active["checked"])==32,"all_volume_trace_rows_checked")
        item=self.active
        result={key:item[key] for key in ("seed","k","start","relative","archive_identity","members")}
        result["rows"]=item["checked"]
        raw=encoded(result)
        need(len(raw)<=1<<20 and self.raw_bytes+len(raw)<=16<<20,"saved_array_evidence_raw_cap")
        self.stream.write(raw);self.stream.flush();self.base.flush();os.fsync(self.base.fileno())
        self.raw_hash.update(raw);self.raw_bytes+=len(raw)
        subtotal=sum(row["pair_keys"] for row in item["checked"])
        self.total_keys+=subtotal;self.pair_rows+=32
        self.volumes.append(dict(relative=item["relative"],keys=subtotal,archive_identity=item["archive_identity"]))
        self.active=None
        self.checkpoint()

    def report(self):
        return dict(schema="ndu.external-fixed-pair.saved-array-refold.v1",complete=self.finished,
            total_keys=self.total_keys,pair_rows=self.pair_rows,volumes=self.volumes,
            selected_members_per_volume=sorted(LAYOUTS),registered_work=dict(self.actual),
            registered_caps=CAPS,raw_evidence_bytes=self.raw_bytes,evidence_IO=self.reads.report(),
            active=None if self.active is None else dict(seed=self.active["seed"],k=self.active["k"],
                start=self.active["start"],checked_rows=len(self.active["checked"])),
            new_exp_calls=0,new_log_calls=0,new_reward_evaluations=0,new_model_calls=0,
            wall_ns=time.perf_counter_ns()-self.started[0],cpu_ns=time.process_time_ns()-self.started[1],
            scope="Original37 selected members; all26 current fresh baseline array hashes retained. No origin comparison. Count words, integer MAC and staged joint reward payloads still match each trace. No model, scoring, F64 probability compiler or exp/log.")

    def finish(self):
        need(self.active is None and len(self.volumes)==len(self.expected)
             and self.pair_rows==32*len(self.expected),"complete_saved_array_refold")
        count=len(self.expected)
        need(all(self.actual[key]==count for key in
             ("input_file_read_attempts","input_file_read_returned","NPZ_open_attempts","NPZ_open_returned"))
             and self.actual["NPY_member_read_attempts"]==self.actual["NPY_member_read_returned"]==37*count
             and self.actual["baseline_physical_arrays_hashed"]==26*32*count
             and self.actual["baseline_physical_bytes_hashed"]==171952*32*count
             and self.actual["saved_CE_payloads_checked"]==64*count
             and self.actual["saved_law_integer_products"]==470*64*count,
             "all_saved_array_parser_work")
        self.reads.require_closed()
        self.finished=True
        return self.report()

    def close(self):
        if self.closed:
            return
        failures=[];first=None
        def remember(error,stage):
            nonlocal first
            failures.append(dict(stage=stage,type=type(error).__name__,message=str(error)))
            if first is None:first=error
        for stage,action in (("array_gzip_close",self.stream.close),("array_base_flush",self.base.flush),
                             ("array_base_fsync",lambda:os.fsync(self.base.fileno()))):
            try:action()
            except BaseException as error:remember(error,stage)
        error=close_preserving(self.base,failures,"array_base_close")
        if first is None and error is not None:first=error
        reader=None
        if first is None:
            try:
                check=hashlib.sha256();total=0;count=0
                reader=gzip.open(self.path,"rb")
                while True:
                    self.checkpoint()
                    raw=reader.readline((1<<20)+1)
                    if not raw:
                        break
                    need(len(raw)<=1<<20 and raw.endswith(b"\n"),"bounded_parent_array_readback")
                    total+=len(raw);count+=1;check.update(raw)
                need(total==self.raw_bytes and check.digest()==self.raw_hash.digest()
                     and count==len(self.volumes),"whole_saved_array_evidence_EOF")
            except BaseException as error:remember(error,"array_evidence_readback")
            finally:
                error=close_preserving(reader,failures,"array_evidence_readback_close")
                if first is None and error is not None:first=error
        if first is not None:self.finished=False
        self.closed=True
        evidence=None
        try:evidence=self.boot.identity(self.path)
        except BaseException as error:remember(error,"array_evidence_identity")
        if first is not None:self.finished=False
        try:
            self.boot.save(self.output/"PARENT_ARRAY_RESULT.json",dict(self.report(),
                close_error=None if first is None else dict(type=type(first).__name__,message=str(first)),
                cleanup_failures=failures,evidence_file=evidence))
        except BaseException as error:remember(error,"array_result_save")
        if first is not None:
            self.finished=False
            first.add_note("saved_array_cleanup:"+json.dumps(failures,sort_keys=True,separators=(",",":")))
            raise first
