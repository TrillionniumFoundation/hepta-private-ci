"""Frozen algebra and protocol qualification; no natural tasks or native calls."""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parents[2]/"tools/hcsn/clock_memory_20261231/model.py"
PROFILES = [(2,2),(5,2),(33,2)]
REJECTIONS = ["boolean-tick","float-value","mutable-values","wrong-clock","wrong-frontier",
              "repeat-tick","skip-tick","word-overflow","word-underflow","bad-event",
              "expired-read","future-read","zero-interpolation-denominator","future-interpolation",
              "boolean-restore-cursor","wrong-gene-restore","stale-snapshot",
              "changed-weight","boolean-snapshot-tick","too-few-slots","uncanonical-step",
              "too-many-channels","word-budget","extra-state-key","extra-gene-key","uncanonical-gene"]

def digest(data):return hashlib.sha256(data).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:f.write(data)
def put(path,value):save(path,canonical(value)+b"\n")
def identity(data):return dict(bytes=len(data),sha256=digest(data))

def module(path):
    spec=importlib.util.spec_from_file_location("_hcsn_frozen_clock_memory",path)
    value=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=value
    spec.loader.exec_module(value)
    return value

def prepare(destination):
    destination.mkdir(parents=True,exist_ok=False)
    source=SOURCE.read_bytes()
    save(destination/"model.py",source)
    save(destination/"qualify.py",Path(__file__).read_bytes())
    save(destination/"THEORY_ZH.md",(Path(__file__).parent/"THEORY_ZH.md").read_bytes())
    m=module(destination/"model.py")
    genes=[]
    for slots,channels in PROFILES:
        g=m.Gene(slots,channels,"qms-grid-reference",1,64,"synthetic-i32-coordinate")
        name=f"gene-s{slots}-c{channels}.json"
        save(destination/name,g.dumps())
        genes.append(dict(path=name,slots=slots,channels=channels,identity=g.identity,steps=slots+5))
    protocol=dict(schema="hepta.clock-memory-finite-qualification.v1",
        status="frozen-before-state-execution",genes=genes,rejections=REJECTIONS,
        actual_expected=dict(cpu_ingests=55,midpoint_interpolations=52,
            canonical_restores=3,capacity_edits=2,summary_witness_ingests=10),
        theta_pin="0861c7e2a8384715b422b12a51ae9fee0462e32a",
        inputs="fixed integer algebra fixtures; no natural or sampled task data",
        stop="first failed equality or missing expected rejection",
        native_calls=0,gpu_calls=0,gradient_steps=0,production_adoption=False)
    put(destination/"PROTOCOL.json",protocol)
    put(destination/"FROZEN.json",{p.name:identity(p.read_bytes()) for p in sorted(destination.iterdir())})
    print(json.dumps(dict(prepared=True,protocol=identity((destination/"PROTOCOL.json").read_bytes()),
                         genes=genes,model_state_executions=0)))

def qualify(root,out):
    out.mkdir(parents=True,exist_ok=False)
    frozen=json.loads((root/"FROZEN.json").read_bytes())
    for name,expected in frozen.items():assert identity((root/name).read_bytes())==expected,name
    protocol=json.loads((root/"PROTOCOL.json").read_bytes())
    assert protocol["rejections"]==REJECTIONS
    m=module(root/"model.py")
    records=[];counters=dict(cpu_ingests=0,midpoint_interpolations=0,canonical_restores=0,capacity_edits=0,summary_witness_ingests=0)
    chosen=None;old_chosen=None
    for description in protocol["genes"]:
        g=m.restore_gene((root/description["path"]).read_bytes(),expected_identity=description["identity"])
        document=g.document();n=g.slots*g.channels;c=g.channels
        dense=[[0]*n for _ in range(n)]
        for dst,src,w in document["state_weights"]["entries"]:dense[dst][src]=w
        assert dense==[[int(i>=c and j==i-c) for j in range(n)] for i in range(n)]
        for col in range(n):
            v=[int(i==col) for i in range(n)]
            for _ in range(g.slots):
                v=[sum(a*b for a,b in zip(row,v)) for row in dense]
            assert v==[0]*n
        state=m.Memory(g);history=[];previous_values=None
        for tick in range(description["steps"]):
            values=(-(2**31),2**31-1) if tick==0 else ((13*tick)%97-48,(-1)**tick*(tick+7))
            event=digest(canonical(dict(profile=g.slots,tick=tick,values=values)))
            prior=state.dumps()
            state=state.ingest(tick,values,event,clock=g.clock,expected_state=digest(prior))
            counters["cpu_ingests"]+=1
            history.append((tick,values,event))
            assert [(r.tick,r.values,r.event) for r in state.rows]==list(reversed(history[-g.slots:]))
            if tick:
                got=state.interpolate(2*tick-1,2)
                expected=tuple(Fraction(a+b,2) for a,b in zip(previous_values,values))
                assert got==expected
                counters["midpoint_interpolations"]+=1
            if g.slots==5 and tick==1:old_chosen=state
            records.append(dict(slots=g.slots,tick=tick,state=state.identity,available=len(state.rows)))
            previous_values=values
        restored=m.restore(g,state.dumps(),expected_state=state.identity,expected_cursor=state.cursor)
        assert restored==state
        counters["canonical_restores"]+=1
        if g.slots==5:chosen=state
    assert chosen is not None and old_chosen is not None
    g=chosen.gene
    small=m.Gene(2,g.channels,g.clock,g.step_numerator,g.step_denominator,g.unit)
    large=m.Gene(7,g.channels,g.clock,g.step_numerator,g.step_denominator,g.unit)
    shrunk,first=chosen.resize(small);expanded,second=shrunk.resize(large)
    counters["capacity_edits"]+=2
    assert [r.tick for r in shrunk.rows]==[9,8] and first["dropped_ticks"]==[7,6,5]
    assert expanded.rows==shrunk.rows and len(expanded.rows)==2 and not second["history_backfilled"]
    witness_gene=m.Gene(5,1,g.clock,1,64,g.unit)
    witness=[]
    for direction in (1,-1):
        state=m.Memory(witness_gene)
        values=[direction*v for v in (-1,3,-3,1,0)]
        for tick,value in enumerate(values):
            state=state.ingest(tick,(value,),digest(canonical([direction,tick,value])),
                clock=state.gene.clock,expected_state=state.identity)
            counters["summary_witness_ingests"]+=1
        chronological=[r.values[0] for r in state.rows]
        moments=[sum((age**k)*value for age,value in enumerate(chronological)) for k in range(3)]
        assert chronological[0]==0 and moments==[0,0,0]
        witness.append(dict(state=state.identity,endpoint=chronological[0],moments=moments,
                            one_step_past=state.read(3).values[0]))
    assert [x["one_step_past"] for x in witness]==[1,-1]
    changed_gene=g.document();changed_gene["state_weights"]["entries"][0][2]=2
    extra_gene=g.document();extra_gene["extra"]=0
    bad_snapshot=json.loads(chosen.dumps());bad_snapshot["rows"][0]["tick"]=True
    extra_snapshot=json.loads(chosen.dumps());extra_snapshot["extra"]=0
    wrong_gene=m.Gene(5,2,g.clock,1,64,"different-unit")
    event=digest(b"new-event")
    def ingest(tick=10,values=(1,2),event_id=event,clock=g.clock,frontier=chosen.identity):
        return chosen.ingest(tick,values,event_id,clock=clock,expected_state=frontier)
    def restore_bytes(data):
        return m.restore(g,data,expected_state=digest(data),expected_cursor=chosen.cursor)
    def restore_gene(data):
        return m.restore_gene(data,expected_identity=digest(data))
    cases=[
        lambda:ingest(tick=True),lambda:ingest(values=(1.0,2)),lambda:ingest(values=[1,2]),
        lambda:ingest(clock="another-clock"),lambda:ingest(frontier="0"*64),
        lambda:ingest(tick=9),lambda:ingest(tick=11),lambda:ingest(values=(2**31,0)),
        lambda:ingest(values=(-(2**31)-1,0)),lambda:ingest(event_id="abc"),
        lambda:chosen.read(4),lambda:chosen.read(10),lambda:chosen.interpolate(1,0),
        lambda:chosen.interpolate(19,2),
        lambda:m.restore(g,chosen.dumps(),expected_state=chosen.identity,expected_cursor=True),
        lambda:m.restore(wrong_gene,chosen.dumps(),expected_state=chosen.identity,expected_cursor=9),
        lambda:m.restore(g,old_chosen.dumps(),expected_state=chosen.identity,expected_cursor=9),
        lambda:restore_gene(canonical(changed_gene)),lambda:restore_bytes(canonical(bad_snapshot)),
        lambda:m.Gene(1,2,g.clock,1,64,g.unit),lambda:m.Gene(5,2,g.clock,2,128,g.unit),
        lambda:m.Gene(5,1025,g.clock,1,64,g.unit),lambda:m.Gene(4096,1024,g.clock,1,64,g.unit),
        lambda:restore_bytes(canonical(extra_snapshot)),lambda:restore_gene(canonical(extra_gene)),
        lambda:restore_gene(json.dumps(g.document(),indent=2).encode())]
    assert len(cases)==len(REJECTIONS)
    rejected=[]
    for name,call in zip(REJECTIONS,cases):
        before=chosen.dumps()
        try:call()
        except ValueError:rejected.append(name)
        else:raise AssertionError("missing rejection: "+name)
        assert chosen.dumps()==before
    try:expanded.read(7)
    except ValueError:expanded_unavailable=True
    else:raise AssertionError("capacity expansion fabricated discarded history")
    assert counters==protocol["actual_expected"]
    result=dict(schema="hepta.clock-memory-finite-qualification-result.v1",passed=True,
        protocol=identity((root/"PROTOCOL.json").read_bytes()),source=identity((root/"model.py").read_bytes()),
        counters=counters,rejections=rejected,capacity_edits=[first,second],
        expanded_history_still_unavailable=expanded_unavailable,summary_alias_witness=witness,
        records=records,encoded_payload_bytes_at_full_window=33*2*4,
        original_theta_proofs_rerun=False,ou_trajectories_sampled=0,native_calls=0,
        new_natural_samples=0,gpu_calls=0,training_examples=0,production_adoption=False)
    put(out/"RESULT.json",result)
    print(json.dumps({k:result[k] for k in ("passed","counters","encoded_payload_bytes_at_full_window","native_calls","new_natural_samples")}))

def main():
    p=argparse.ArgumentParser();p.add_argument("command",choices=("prepare","qualify"))
    p.add_argument("root",type=Path);p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.command=="prepare":prepare(a.root)
    else:
        if a.output is None:p.error("--output required")
        try:qualify(a.root,a.output)
        except BaseException as e:
            if a.output.is_dir():
                put(a.output/"FAILURE.json",dict(type=type(e).__name__,error=str(e),native_calls=0))
            raise
if __name__=="__main__":main()

