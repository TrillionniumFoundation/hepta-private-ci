"""Create-only scientific originals, including rejected proposals and prefixes."""
import hashlib
import json
from pathlib import Path
import os
import time
import traceback
import numpy as np
from anchor import parameters_digest,body_words_digest
from counting import public_counts


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()


def write_json(path,value):
    path=Path(path)
    if path.exists():
        raise ValueError("Create-only record already exists: "+str(path))
    path.write_bytes(canonical(value))


class Store:
    def __init__(self,directory):
        self.root=Path(directory)
        self.root.mkdir(parents=True,exist_ok=False)
        self.started=time.perf_counter()
        self.serial=0

    def journal(self,phase,**fields):
        row={"index":self.serial,"elapsed_seconds":time.perf_counter()-self.started,"phase":phase,**fields}
        self.serial+=1
        with (self.root/"journal.jsonl").open("ab") as stream:
            stream.write(canonical(row));stream.flush();os.fsync(stream.fileno())

    def assessment(self,name,value,anchor,reference,*,full=False):
        directory=self.root/name
        directory.mkdir(parents=True,exist_ok=False)
        np.save(directory/"free_parameters.npy",anchor.free_vector(value.parameters),allow_pickle=False)
        write_json(directory/"metrics.json",value.metrics)
        write_json(directory/"path_law.json",value.paths)
        write_json(directory/"call_counts.json",value.calls)
        if value.free_gradient is not None:
            np.savez_compressed(directory/"gradient.npz",free_gradient=value.free_gradient,
                input_bar=value.input_bar,**{"full_"+k:v for k,v in value.full_gradient.items()})
            write_json(directory/"gradient_diagnostics.json",value.gradient_diagnostics)
        if full:
            arrays={}
            reference.support.retain_model(arrays,"candidate",value.parameters,value.tree,value.objective)
            np.savez_compressed(directory/"full_tree.npz",**arrays)
        return {"directory":name,"metrics":value.metrics,
                "free_parameters":identity(directory/"free_parameters.npy")}

    def emit(self,value,observed):
        directory=self.root/"emit3"
        directory.mkdir()
        np.savez_compressed(directory/"originals.npz",observed=observed,
            initial_state=value.state.flat(),encoded=value.prepared.encoded,
            readout=value.readout,outputs=value.outputs,image=value.leaf.image,
            token_probabilities=value.leaf.probabilities,target_probability=value.law.probabilities,
            target_labels=value.law.labels,target_images=value.law.images,terminal_ce=value.leaf.value)
        write_json(directory/"metrics.json",value.metrics)
        write_json(directory/"call_counts.json",value.calls)

    def failure(self,name,error,parameters=None):
        directory=self.root/name
        directory.mkdir(parents=True,exist_ok=False)
        record={"error":repr(error),"traceback":traceback.format_exc()}
        if parameters is not None:
            np.savez_compressed(directory/"parameters.npz",**parameters)
            record.update(parameters_sha256=parameters_digest(parameters),body76_words_sha256=body_words_digest(parameters))
        trace=getattr(error,"trace",None)
        if trace is not None:
            record["call_prefix"]=public_counts(trace)
            state=trace.get("last_completed_state")
            if state is not None:
                np.save(directory/"last_completed_state.npy",state.flat(),allow_pickle=False)
        tree=getattr(error,"tree",None)
        if tree is not None:
            arrays={}
            for index,node in enumerate(tree.nodes.values()):
                arrays[str(index)+"_state"]=node.state.flat()
                arrays[str(index)+"_outputs"]=node.outputs
                arrays[str(index)+"_policy"]=node.policy
            np.savez_compressed(directory/"returned_tree_prefix.npz",**arrays)
        write_json(directory/"failure.json",record)

    def manifest(self):
        value={str(path.relative_to(self.root)):identity(path) for path in sorted(self.root.rglob("*"))
               if path.is_file() and path.name!="FILE_MANIFEST.json"}
        write_json(self.root/"FILE_MANIFEST.json",{"files":value})
        return identity(self.root/"FILE_MANIFEST.json")


def verify_manifest(root,expected=None):
    root=Path(root).resolve()
    path=root/"FILE_MANIFEST.json"
    if expected is not None and identity(path)["sha256"]!=expected:
        raise ValueError("The sealed phase manifest differs")
    rows=json.loads(path.read_bytes())["files"]
    actual={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual!=set(rows)|{"FILE_MANIFEST.json"}:
        raise ValueError("A sealed phase has missing or undeclared files")
    for name,expected_row in rows.items():
        member=root/name
        if (member.is_symlink() or not member.resolve().is_relative_to(root)
                or identity(member)!=expected_row):
            raise ValueError("A sealed original changed: "+name)
    return rows
