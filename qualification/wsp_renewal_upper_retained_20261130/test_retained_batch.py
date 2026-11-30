"""Manufactured journals/groups only; no scientific source, entropy or provider."""
import base64
import copy
from pathlib import Path
import tempfile
import unittest
import numpy as np
import cloud_collection as C
import frame_groups as F
import retained_batch as R
import retained_world as W
import world_journal as J


def fixture_world(root,row,heads,mutate=None):
    n=2;H=np.zeros((n,49));H[:,48]=1;X=np.zeros((n,85))
    graph=dict(states=[dict(tick=0),dict(tick=1)],public=row["public"],
        masks=[[True]*6 for _ in range(n)],initial=0)
    prefix=dict(schema="hepta-paired-world-prefix-v1",graph=graph,hidden=H,head_sha256=heads,
        raw={},reports={},differences={},exact_certificates={},result=None,error=None,
        checkpoint=dict(stage="WORLD_COMPLETED"))
    for i,arm in enumerate(W.ARMS):
        scores=np.zeros((n,6));scores[:,5]=1;actions=np.full(n,5,dtype=np.int64)
        value=(.25,.375,.125)[i];values=np.full(n,value);occupancy=np.array([1.,0.])
        arrays=dict(scores=scores,actions=actions,values=values,occupancy=occupancy,raw_gap=np.zeros(n))
        pins={k:J.digest(W.words(v,"<i8" if k=="actions" else "<f8")) for k,v in arrays.items()}
        prefix["raw"][arm]=arrays;prefix["reports"][arm]=dict(utility=value,
            action_sha256=pins["actions"],occupancy_sha256=pins["occupancy"],
            complete_state_count=n,reached_state_count=1)
        if i:
            d=value-.25;pair=dict(numerator=str(1 if i==1 else -1),denominator="8")
            prefix["differences"][arm]=dict(value=d,f64_le_hex=W.scalar(d),
                exact_initial_delta=pair,f64_minus_exact_delta=dict(numerator="0",denominator="1"))
            prefix["exact_certificates"][arm]=dict(initial_delta=pair,fixture_only=True)
    result=dict(schema="hepta-fixed-upper-paired-world-pure-v1",arms=list(W.ARMS),domain=row["domain"],
        graph_canonical_sha256=J.digest(J.canonical(graph)),hidden_f64_sha256=J.digest(W.words(H)),
        head_sha256=heads,contract=dict(states=n),reports=prefix["reports"],
        differences=prefix["differences"],exact_certificates=prefix["exact_certificates"],
        original_work_delta=dict(readout_forward_calls=3,readout_forward_rows=6,complete_policy_DPs=3,
            hidden_forward_calls=0,hidden_forward_rows=0,own_graphs=0,own_optimal_DPs=0),
        raw_array_pins={a:{k:J.digest(W.words(v,"<i8" if k=="actions" else "<f8"))
            for k,v in data.items()} for a,data in prefix["raw"].items()})
    prefix["result"]=result
    if mutate:mutate(prefix)
    path=root/"CURRENT";path.unlink(missing_ok=True)
    journal=J.Journal(path,row["index"],row["public"],{})
    try:
        for k,v in dict(schedule=row,original_build_return=dict(graph,masks=np.asarray(graph["masks"])),
                graph=graph,features=X,feature_report={"fixture":True},hidden=H).items():journal.register(k,v)
        journal.checkpoint("WORLD_COMPLETED",prefix)
    finally:journal.close()
    return path.read_bytes()


def batch_fixture(root):
    rows=[dict(index=i,fit=11,domain="IID",public=dict(id=str(i))) for i in range(512)]
    rows_raw=J.canonical(rows)+b"\n";part=dict(fit=11,domain="IID",n=512,
        schedule_rows_bytes=len(rows_raw),schedule_rows_sha256=J.digest(rows_raw))
    case=dict(parent_head_sha256="a"*64,SEALED_DIRECT=dict(sha256="b"*64),
        SEALED_BP_RAW_DESCRIPTIVE=dict(sha256="c"*64))
    protocol=dict(status="FROZEN_FOR_ONE_STUDY",cases={"11":case},
        files={"mxcsr_reader.c":dict(sha256="e"*64)})
    protocol_raw=J.canonical(protocol)
    header=dict(partition=part,protocol_sha256=J.digest(protocol_raw))
    job=dict(fit=11,domain="IID",header=header,code=dict(bytes=1,sha256="d"*64),complete_private_inputs={})
    heads={a:case["parent_head_sha256"] if a=="KEEP" else case[a]["sha256"] for a in W.ARMS}
    groups=[dict(name=f"GROUP_{i:02}.frames",committed_end=len(F.MAGIC),sha256=J.digest(F.MAGIC)) for i in range(29)]
    raw_groups={g["name"]:bytearray(F.MAGIC) for g in groups};members=[];deltas={a:[] for a in W.ARMS[1:]}
    for row in rows:
        raw=fixture_world(root,row,heads);frame=F.encode(row["index"],raw,{},lambda:None);g=groups[row["index"]//32]
        target=raw_groups[g["name"]];start=len(target);target.extend(frame)
        members.append(dict(index=row["index"],group=g["name"],start=start,end=len(target),
            **C.pin(raw),frame_sha256=J.digest(frame)))
        for a,d in zip(W.ARMS[1:],(.125,-.125)):deltas[a].append(W.scalar(d))
    for g in groups:g.update(committed_end=len(raw_groups[g["name"]]),sha256=J.digest(raw_groups[g["name"]]))
    compiled=dict(source=dict(sha256="e"*64),binary=C.pin(b"reader"),error=None,leader_returncode=0)
    public={".so":b"reader",".stdout":b"",".stderr":b"",".json":J.canonical(compiled)}
    outputs={k:dict(C.pin(v),base64=base64.b64encode(v).decode()) for k,v in public.items()}
    capsule=dict(numpy_version="2.3.5",round_to_nearest=True,flush_to_zero=False,
        denormals_are_zero=False,mxcsr_mode_bits=0,cpu_affinity=[0],numeric_reader=compiled["binary"],
        numpy_extension=dict(sha256="f"*64),mxcsr_hex="0x1f80")
    setup=dict(schema="hepta-upper-cloud-execution-v1",stage="ALL512_SCIENTIFIC_CALLS_COMPLETED",
        protocol_sha256=header["protocol_sha256"],job_header=header,source_imports_complete=True,input_pins={},
        numeric_before=capsule,numeric_after=dict(capsule,mxcsr_hex="0x1fa0"),compilation=compiled,
        compiler_outputs=outputs,dependency_preparation=dict(record=dict(numpy_extension=capsule["numpy_extension"])))
    original=dict(own_graphs=512,own_optimal_DPs=512,hidden_forward_calls=512,hidden_forward_rows=1024,
        semantic_complete_rows=1024,readout_forward_calls=1536,readout_forward_rows=3072,complete_policy_DPs=1536)
    record=dict(schema="hepta-fixed-upper-batch-v1",fit=11,domain="IID",complete_worlds=512,complete_states=1024,
        partition=part,base_canonical_sha256="9"*64,head_sha256=heads,
        radius={a:dict(within_shared_ball=True) for a in W.ARMS},differences_f64_le_hex=deltas,
        original_work_delta=original,cloud_setup=dict(manifest_field="cloud_setup",**C.pin(J.canonical(setup))))
    manifest=dict(schema="hepta-append-world-groups-v1",complete=True,groups=groups,worlds=members,cloud_setup=setup)
    events=[dict(event="GROUPS_INITIALIZED"),dict(event="MODEL_CONTEXT_STARTED",base_canonical_sha256="9"*64,
        head_sha256=heads),dict(event="MODEL_CONTEXT_COMPLETED")]
    for m in members:events.extend([dict(event=e,member=m) for e in ("WORLD_APPEND_STARTED","WORLD_GROUPED")])
    events.append(dict(event="BATCH_COMPLETED",record=record))
    artifacts={"retained/"+k:bytes(v) for k,v in raw_groups.items()}
    artifacts.update({"retained/CURRENT_WORLD.bin":b"","retained/MANIFEST.json":J.canonical(manifest),
        "retained/LEDGER.jsonl":b"".join(J.canonical(e)+b"\n" for e in events)})
    collection=dict(local_consistency_complete=True,record_sha256="8"*64,
        artifacts={k:C.pin(v) for k,v in artifacts.items()},bootstrap_exit=dict(cpu_seconds=1.,wall_seconds=2.),
        body=dict(complete_states=1024,original_work=original,retention=dict(
            manifest_sha256=J.digest(artifacts["retained/MANIFEST.json"]),ledger_sha256=J.digest(artifacts["retained/LEDGER.jsonl"]))))
    return job,protocol_raw,rows_raw,artifacts,collection


class RetainedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        cls.parts=batch_fixture(cls.root)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def reader(self,work=None,budget=lambda:None):
        job,p,rows,_,_=self.parts
        return R.RetainedBatch(job,p,rows,"9"*64,{} if work is None else work,budget)
    def consume(self,reader,artifacts):
        for name in C.NAMES[29:]+C.NAMES[:29]:reader(name,artifacts[name])
    def test_all512_original_journals_29groups_and_f64_words(self):
        reader=self.reader();self.consume(reader,self.parts[3]);out=reader.finish(self.parts[4])
        self.assertEqual((out["complete_worlds"],out["complete_states"]),(512,1024))
        self.assertEqual(reader.work["saved_score_argmax_rows_completed"],3072)
        self.assertFalse(out["statistical_claim_eligible"]);self.assertEqual(out["actual_new_policy_DPs"],0)
    def test_semantic_array_and_signed_zero_delta_mismatch(self):
        row=C.decode(self.parts[2])[0];heads=self.reader().heads
        def wrong_action(p):
            p["raw"]["KEEP"]["actions"][0]=4
            h=J.digest(W.words(p["raw"]["KEEP"]["actions"],"<i8"))
            p["reports"]["KEEP"]["action_sha256"]=h;p["result"]["raw_array_pins"]["KEEP"]["actions"]=h
        def wrong_zero(p):
            a="SEALED_DIRECT";p["raw"][a]["values"][:]=.25;p["reports"][a]["utility"]=.25
            zero=dict(numerator="0",denominator="1")
            p["differences"][a].update(value=0.,f64_le_hex="0000000000000080",exact_initial_delta=zero)
            p["exact_certificates"][a]["initial_delta"]=zero
            p["result"]["raw_array_pins"][a]["values"]=J.digest(W.words(p["raw"][a]["values"]))
        for mutate in (wrong_action,wrong_zero):
            raw=fixture_world(self.root,row,heads,mutate);work={}
            with self.assertRaises(ValueError):W.verify_world(raw,row,heads,work)
            self.assertEqual(work.get("scientific_world_readbacks_completed",0),0)
    def test_missing_terminal_ledger_and_wrong_schedule_rejected(self):
        artifacts=copy.deepcopy(self.parts[3]);lines=artifacts["retained/LEDGER.jsonl"].splitlines()
        artifacts["retained/LEDGER.jsonl"]=b"\n".join(lines[:-1])+b"\n";reader=self.reader()
        with self.assertRaises(ValueError):self.consume(reader,artifacts)
        self.assertTrue(reader.failed);self.assertEqual(reader.worlds,[])
        job,p,rows,_,_=self.parts
        with self.assertRaises(ValueError):R.RetainedBatch(job,p,rows+b" ","9"*64,{})
    def test_budget_prefix_and_false_final_collection_never_complete(self):
        work={}
        def budget():
            if work.get("scientific_world_readbacks_completed",0)>=2:raise TimeoutError("fixed budget")
        reader=self.reader(work,budget)
        with self.assertRaises(TimeoutError):self.consume(reader,self.parts[3])
        self.assertTrue(reader.failed);self.assertGreaterEqual(len(reader.worlds),1);self.assertFalse(reader.completed)
        reader=self.reader();self.consume(reader,self.parts[3]);bad=copy.deepcopy(self.parts[4])
        bad["body"]["complete_states"]-=1
        with self.assertRaises(ValueError):reader.finish(bad)
        self.assertFalse(reader.completed);self.assertTrue(reader.failed)


if __name__=="__main__":unittest.main()
