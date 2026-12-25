"""The existing bounded writer, with this diagnostic's fixed names and tighter record caps."""
import hashlib
from exact_cost import need
from npz_cheap_io import Outputs as PriorOutputs,encoded
from external_ce_rows import TRIALS

PREFIXES=[str(seed)+"_k"+str(k) for seed,k in TRIALS]
EXPECTED_STREAMS={p+suffix for p in PREFIXES for suffix in
                  ("_MOMENT_ROWS.jsonl","_KEYS.jsonl","_VERTICES.jsonl")}
EXPECTED_STREAMS|={"NPZ_MEMBERS.jsonl","PROGRESS.jsonl"}
JSON_CAPS={p+"_DECOMPOSITION.json":1<<14 for p in PREFIXES}
JSON_CAPS.update({"ORACLES.json":1<<16,"INPUT_ADMISSION.json":1<<16,
    "MOMENT_WORK.json":2<<20,"RUNTIME_BEFORE.json":1<<16,"RUNTIME_AFTER.json":1<<16,
    "RESULT.json":2<<20,"MANIFEST.json":1<<16})
COUNTS={"keys":43008,"rows":1536,"vertices":1536,"npz":48,"progress":50}
LINE_LIMITS={"keys":384,"rows":4096,"vertices":2048,"npz":8192,"progress":8192}


class Outputs(PriorOutputs):
    def __init__(self,root,reads,checkpoint):
        super().__init__(root,reads,checkpoint)
        self.kind_records=dict.fromkeys(COUNTS,0)

    def open_rows(self,name):
        need(name in EXPECTED_STREAMS and name not in self.active and name not in self.files,
             "unique_fixed_moment_stream")
        self.active[name]=dict(stream=(self.root/name).open("xb",buffering=0),bytes=0,records=0,
                               hash=hashlib.sha256(),close_attempted=False)

    def append_row(self,name,record):
        kind=("keys" if name.endswith("_KEYS.jsonl") else "rows" if name.endswith("_MOMENT_ROWS.jsonl")
              else "vertices" if name.endswith("_VERTICES.jsonl")
              else "npz" if name=="NPZ_MEMBERS.jsonl" else "progress")
        raw=encoded(record)
        need(name in EXPECTED_STREAMS and len(raw)<=LINE_LIMITS[kind]
             and self.kind_records[kind]<COUNTS[kind],"bounded_moment_record_before_write")
        self.write(name,raw)
        self.active[name]["records"]+=1;self.records+=1;self.kind_records[kind]+=1

    def save(self,name,value):
        need(name in JSON_CAPS and len(encoded(value))<=JSON_CAPS[name],"fixed_bounded_moment_JSON")
        return super().save(name,value)

    def checkpoint_progress(self):
        if "PROGRESS.jsonl" not in self.active:self.open_rows("PROGRESS.jsonl")
        value=dict(schema="ndu.external-moment-decomposition.progress.v1",
            active_trial=self.state.get("active_trial"),completed_trials=self.state.get("completed_trials",[]),
            oracle_complete=self.state.get("oracle_complete",False),
            new_moment_work={key:value for key,value in self.state_getters["new_moment_work"]().items()
                             if key!="pair_events"},pair_events_retained_in_RESULT=True,
            new_payload_work=self.state_getters["new_payload_work"](),
            input_pins_and_natural_metadata_retained_in_final_RESULT=True)
        self.append_row("PROGRESS.jsonl",value);self.finish_volume("PROGRESS.jsonl")

    def report(self):
        value=super().report()
        value.update(record_counts=dict(self.kind_records),record_caps=COUNTS,record_byte_caps=LINE_LIMITS,
                     JSON_byte_caps=JSON_CAPS)
        return value
