"""Read all512 retained worlds from original complete frame groups; no science replay."""
import base64
import struct
import cloud_collection as C
import frame_groups as F
import world_journal as J
import retained_world as W


class RetainedBatch:
    """Trusted read-only callback; supplied job/rows require original owned assembly binding."""
    def __init__(self,job,protocol_raw,rows_raw,base_sha,work,budget=lambda:None):
        self.job,self.work,self.budget,self.base_sha=job,work,budget,base_sha
        self.header=job["header"];self.protocol=C.decode(protocol_raw);part=self.header["partition"]
        if (C.pin(protocol_raw)["sha256"]!=self.header["protocol_sha256"]
                or self.protocol["status"]!="FROZEN_FOR_ONE_STUDY"
                or C.pin(rows_raw)!={"bytes":part["schedule_rows_bytes"],"sha256":part["schedule_rows_sha256"]}):
            raise ValueError("original protocol and512 global-partition bytes")
        self.rows=C.decode(rows_raw)
        if len(self.rows)!=512 or any((r["fit"],r["domain"],r["index"])!=(job["fit"],job["domain"],i)
                for i,r in enumerate(self.rows)):raise ValueError("original ordered512 partition")
        case=self.protocol["cases"][str(job["fit"])]
        self.heads={a:case["parent_head_sha256"] if a=="KEEP" else case[a]["sha256"] for a in W.ARMS}
        self.metadata={};self.worlds=[];self.groups_seen=0;self.states=0;self.setup=None;self.record=None
        self.manifest=None;self.pin_by_name={};self.failed=False;self.completed=False

    def __call__(self,name,raw):
        if self.failed or self.completed:raise ValueError("single complete readback; no resume")
        try:self.accept(name,raw)
        except BaseException:self.failed=True;raise

    def accept(self,name,raw):
        if name in self.pin_by_name:raise ValueError("original artifact exactly once")
        self.pin_by_name[name]=C.pin(raw)
        if name in C.NAMES[29:]:
            expected=C.NAMES[29+len(self.metadata)]
            if name!=expected:raise ValueError("metadata before frame consumption")
            self.metadata[name]=raw
            if name.endswith("CURRENT_WORLD.bin") and raw:raise ValueError("completed batch has empty CURRENT")
            if name.endswith("LEDGER.jsonl"):self.open_metadata()
            return
        if self.record is None or name!=C.NAMES[self.groups_seen]:raise ValueError("ordered complete29 groups")
        group=self.manifest["groups"][self.groups_seen]
        if (name!="retained/"+group["name"] or len(raw)!=group["committed_end"]
                or not raw.startswith(F.MAGIC) or J.digest(raw)!=group["sha256"] or len(raw)>F.GROUP_CAP):
            raise ValueError("complete original group including no uncommitted tail")
        position=len(F.MAGIC)
        for item in (x for x in self.manifest["worlds"] if x["group"]==group["name"]):
            W.tick(self.work,self.budget,"retained_group_members_attempted")
            if item["index"]!=len(self.worlds) or item["start"]!=position or not position<item["end"]<=len(raw):
                raise ValueError("original gap-free ordered group membership")
            frame=raw[position:item["end"]];index,world=F.decode(frame,self.work,self.budget)
            if index!=item["index"] or C.pin(world)!={k:item[k] for k in ("bytes","sha256")} or J.digest(frame)!=item["frame_sha256"]:
                raise ValueError("whole original member words")
            result=W.verify_world(world,self.rows[index],self.heads,self.work,self.budget)
            self.states+=result["states"]
            if self.states>312500:raise ValueError("original stratum state cap")
            self.worlds.append(result);position=item["end"]
            W.tick(self.work,self.budget,"retained_group_members_completed")
        if position!=len(raw):raise ValueError("no undeclared group payload")
        self.groups_seen+=1;W.tick(self.work,self.budget,"retained_groups_completed")

    def open_metadata(self):
        self.manifest=C.decode(self.metadata["retained/MANIFEST.json"]);m=self.manifest
        if (m["schema"]!="hepta-append-world-groups-v1" or m["complete"] is not True
                or len(m["groups"])!=29 or [g["name"] for g in m["groups"]]!=[x[9:] for x in C.NAMES[:29]]
                or len(m["worlds"])!=512 or [x["index"] for x in m["worlds"]]!=list(range(512))):
            raise ValueError("original complete512 manifest")
        events=[C.decode(line) for line in self.metadata["retained/LEDGER.jsonl"].splitlines()]
        names=["GROUPS_INITIALIZED","MODEL_CONTEXT_STARTED","MODEL_CONTEXT_COMPLETED"]
        names += [v for _ in range(512) for v in ("WORLD_APPEND_STARTED","WORLD_GROUPED")]
        names += ["BATCH_COMPLETED"]
        if [x["event"] for x in events]!=names:raise ValueError("complete scientific/commit ledger")
        if events[1]["head_sha256"]!=self.heads or events[1]["base_canonical_sha256"]!=self.base_sha:
            raise ValueError("original parent/cohort context")
        for i,item in enumerate(m["worlds"]):
            if events[3+2*i]["member"]!=item or events[4+2*i]["member"]!=item:
                raise ValueError("manifest and durable world commits differ")
        r=events[-1]["record"];self.record=r;setup=m["cloud_setup"];self.setup=setup
        if (r["schema"]!="hepta-fixed-upper-batch-v1" or r["fit"]!=self.job["fit"] or r["domain"]!=self.job["domain"]
                or r["complete_worlds"]!=512 or r["partition"]!=self.header["partition"] or r["head_sha256"]!=self.heads
                or r["base_canonical_sha256"]!=self.base_sha or set(r["radius"])!=set(W.ARMS)
                or any(x["within_shared_ball"] is not True for x in r["radius"].values())
                or r["cloud_setup"]!={"manifest_field":"cloud_setup",**C.pin(J.canonical(setup))}):
            raise ValueError("complete original final batch/cohort/source setup")
        if (setup["schema"]!="hepta-upper-cloud-execution-v1" or setup["stage"]!="ALL512_SCIENTIFIC_CALLS_COMPLETED"
                or setup["job_header"]!=self.header or setup["protocol_sha256"]!=self.header["protocol_sha256"]
                or setup["source_imports_complete"] is not True or setup["input_pins"]!=self.job["complete_private_inputs"]):
            raise ValueError("original full program/private input identity")
        a,b=setup["numeric_before"],setup["numeric_after"]
        if (not W.same({k:v for k,v in a.items() if k!="mxcsr_hex"},{k:v for k,v in b.items() if k!="mxcsr_hex"})
                or a["numpy_version"]!="2.3.5" or a["round_to_nearest"] is not True
                or a["flush_to_zero"] is not False or a["denormals_are_zero"] is not False
                or a["mxcsr_mode_bits"]!=0 or len(a["cpu_affinity"])!=1):
            raise ValueError("same-job observed numerical contract")
        compile_record=setup["compilation"];outputs=setup["compiler_outputs"]
        if (compile_record["error"] is not None or compile_record["leader_returncode"]!=0
                or compile_record["source"]["sha256"]!=self.protocol["files"]["mxcsr_reader.c"]["sha256"]
                or a["numeric_reader"]!=compile_record["binary"]
                or a["numpy_extension"]["sha256"]!=setup["dependency_preparation"]["record"]["numpy_extension"]["sha256"]):
            raise ValueError("original compiled reader/prepared dependency")
        for suffix in (".so",".stdout",".stderr",".json"):
            item=outputs[suffix];data=base64.b64decode(item["base64"],validate=True)
            if C.pin(data)!={k:item[k] for k in ("bytes","sha256")}:raise ValueError("complete public compiler evidence")
            if suffix==".json" and not W.same(C.decode(data),compile_record):raise ValueError("original compiler record")
            if suffix==".so" and C.pin(data)!={k:compile_record["binary"][k] for k in ("bytes","sha256")}:
                raise ValueError("original compiled reader bytes")
        W.tick(self.work,self.budget,"retained_metadata_completed")

    def finish(self,collection):
        try:return self._finish(collection)
        except BaseException:self.failed=True;raise

    def _finish(self,collection):
        if self.failed or self.completed or self.groups_seen!=29 or len(self.worlds)!=512:
            raise ValueError("all original32 artifacts/512 worlds required")
        r=self.record;body=collection["body"];n=self.states
        observed={a:[w["differences_f64_le_hex"][a] for w in self.worlds] for a in W.ARMS[1:]}
        expected=dict(own_graphs=512,own_optimal_DPs=512,hidden_forward_calls=512,
            hidden_forward_rows=n,semantic_complete_rows=n,readout_forward_calls=1536,
            readout_forward_rows=3*n,complete_policy_DPs=1536)
        if (collection["local_consistency_complete"] is not True or collection["artifacts"]!=self.pin_by_name
                or r["complete_states"]!=n or body["complete_states"]!=n or r["differences_f64_le_hex"]!=observed
                or not W.same(body["original_work"],r["original_work_delta"])
                or any(type(r["original_work_delta"][k]) is not int or r["original_work_delta"][k]!=v for k,v in expected.items())
                or body["retention"]["manifest_sha256"]!=self.pin_by_name["retained/MANIFEST.json"]["sha256"]
                or body["retention"]["ledger_sha256"]!=self.pin_by_name["retained/LEDGER.jsonl"]["sha256"]):
            raise ValueError("original whole batch/cost/observation record differs")
        result=dict(schema="hepta-upper-retained-stratum-v1",fit=self.job["fit"],domain=self.job["domain"],
            complete_worlds=512,complete_states=n,original_collection_receipt_sha256=collection["record_sha256"],
            original_code=self.job["code"],original_job_header=self.header,artifacts=dict(self.pin_by_name),
            world_readbacks=self.worlds,differences_f64_le_hex=observed,
            original_science_work=r["original_work_delta"],original_science_final_cost=collection["bootstrap_exit"],
            numerical_capsule=self.setup["numeric_after"],readback_work_prefix=dict(self.work),
            actual_new_model_calls=0,actual_new_policy_DPs=0,actual_new_entropy=0,
            provider_and_owned_source_authority_checked_here=False,statistical_claim_eligible=False)
        raw=J.canonical(result)
        if len(raw)>1<<20:raise ValueError("complete bounded stratum result")
        self.budget();self.completed=True
        self.work["retained_strata_completed"]=self.work.get("retained_strata_completed",0)+1
        return result
