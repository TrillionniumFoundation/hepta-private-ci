#!/usr/bin/env python3
"""Conformance against unchanged definitions from pinned upstream MUNI."""
import argparse
import ast
import copy
import hashlib
import itertools
import json
import math
from abc import ABC, abstractmethod
from pathlib import Path
import platform
import sys
import time
import traceback
from typing import Any
import numpy as np
import torch
import torch.nn as nn
import einops
from einops import rearrange
from flow_cursor import FlowCursor, BudgetExhausted, CursorInvalid, tensor_digest

PIN = "581bcab7921f2046342c294dc4559c806d5e301c"
BLOBS = {"flow.py":"1a159225ca2c8322f024a24d00e5d55afc52e662",
         "core.py":"b673cb78e8c74f16de1de37cadb8ce0de7a5b045",
         "ops.py":"176e72f4be47ff3f0e1bbaccae19192f581eded0",
         "LICENSE":"70b25de0fad24f73b6163614dc64a7183f25495f"}
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")
def upstream(folder):
    space = dict(torch=torch, nn=nn, math=math, Any=Any, ABC=ABC,
                 abstractmethod=abstractmethod, rearrange=rearrange)
    requested = {"core.py": ["BaseDecoder"],
                 "ops.py": ["make_sequence_grid_pos"],
                 "flow.py": ["JiTFlowScheduler", "make_timestep_schedule", "FlowSampler", "FlowDecoderAdapter"]}
    extracted = {}
    for name, blob in BLOBS.items():
        raw = (folder/name).read_bytes()
        git = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if git != blob:
            raise AssertionError("upstream Git blob binding " + name)
    for name, names in requested.items():
        tree = ast.parse((folder/name).read_text())
        nodes = [n for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef)) and n.name in names]
        if [n.name for n in nodes] != names:
            raise AssertionError("exact upstream definition order")
        selected = ast.Module(body=nodes,type_ignores=[])
        extracted[name] = hashlib.sha256(ast.dump(selected,include_attributes=False).encode()).hexdigest()
        exec(compile(ast.fix_missing_locations(selected), str(folder/name), "exec"), space)
    return space, extracted

class Fixture(nn.Module):
    token_dim, num_classes = 8, 3
    def __init__(self, dtype):
        super().__init__()
        g = torch.Generator().manual_seed(981201)
        self.register_buffer("weight", torch.randn(8,8,generator=g,dtype=dtype)*.12)
        self.register_buffer("context_weight", torch.randn(6,8,generator=g,dtype=dtype)*.09)
        self.register_buffer("time_weight", torch.randn(8,generator=g,dtype=dtype)*.05)
        self.register_buffer("class_weight", torch.randn(4,8,generator=g,dtype=dtype)*.07)
        self.calls = 0
        self.eval()
    def forward(self, raw, grid_pos, t, y, context=None):
        self.calls += 1
        result = raw @ self.weight + t[:,None,None]*self.time_weight + self.class_weight[y][:,None,:]
        if context is not None:
            result = result + (context @ self.context_weight)[:,None,:]
        return torch.tanh(result)

def build(space, dtype, *, steps=7, method="heun", cfg=4., scale=1., pred="v", phi=0., schedule="linear", model=None):
    model = Fixture(dtype) if model is None else model
    decoder = space["FlowDecoderAdapter"](model,1,noise_scale=scale,sampler_steps=steps,
               sampler_method=method,sampler_schedule=schedule,sampler_cfg_scale=cfg,
               pred_type=pred,layout="feature")
    g = torch.Generator().manual_seed(981201)
    initial = torch.randn(2,1,8,generator=g,dtype=dtype)
    context = torch.randn(2,6,generator=g,dtype=dtype)
    pos = space["make_sequence_grid_pos"](1,torch.device("cpu"))
    y = torch.ones(2,dtype=torch.long)
    null = torch.full_like(y,3)
    sampler = space["FlowSampler"](decoder.scheduler,steps=steps,cfg_scale=cfg,
               cfg_rescale_phi=phi,denom_eps=.05,method=method,schedule=schedule)
    kwargs = dict(model_id="deterministic_fixture_seed981201",context_id="fixture_context_seed981201")
    args = (sampler,model,initial,pos,y,null,context)
    cursor = FlowCursor(*args,**kwargs)
    restore_args = (sampler,model,pos,y,null,context)
    return model,decoder,cursor,args,restore_args,kwargs

def raises(kind, fn):
    try:
        fn()
    except kind:
        return True
    raise AssertionError("expected " + kind.__name__)

def main(args):
    started = time.perf_counter()
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        raise ValueError("Output must be new")
    out.mkdir(parents=True,exist_ok=True)
    report = dict(schema="hepta-muni-flow-cursor-conformance-v1",complete=False,
                  upstream_commit=PIN,upstream_blobs=BLOBS,python=platform.python_version(),
                  torch=torch.__version__,einops=einops.__version__,numpy=np.__version__,
                  checkpoint_loaded=False,training_steps=0,device="cpu",cases=[],failure_cases={},
                  source_sha256=sha(__file__),cursor_sha256=sha(Path(__file__).with_name("flow_cursor.py")),
                  protocol_sha256=sha(args.protocol))
    try:
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.set_grad_enabled(False)
        space, definitions = upstream(Path(args.upstream))
        report["executed_definition_ast_sha256"] = definitions
        finals, references, initial_states = [], [], []
        total_reference_calls = total_cursor_calls = checkpoint_count = 0
        grid = itertools.product(("float32","float64"),("x0","v"),("euler","heun"),
                                 (1.,4.),(.5,1.,2.),(0.,.5),(1,7),("linear","cosine"))
        for case_id,(dtype_name,pred,method,cfg,scale,phi,steps,schedule) in enumerate(grid):
            dtype = getattr(torch,dtype_name)
            model,decoder,cursor,initial_args,restore_args,kwargs = build(
                space,dtype,steps=steps,method=method,cfg=cfg,scale=scale,pred=pred,phi=phi,schedule=schedule)
            expected = (steps if method=="euler" else 2*steps-1)*(1 if cfg==1. else 2)
            initial,context = initial_args[2],initial_args[-1]
            reference = decoder.sample(context,init_noise=initial,cfg_rescale_phi=phi).unsqueeze(1)
            ref_calls = model.calls
            model.calls = 0
            before = cursor.value()
            raises(BudgetExhausted,lambda:cursor.advance(cursor.next_nfe()-1))
            if model.calls != 0 or cursor.nfe != 0 or cursor.index != 0 or not torch.equal(cursor.value(),before):
                raise AssertionError("rejected budget mutated execution")
            while not cursor.done:
                cursor.advance(expected)
                cursor = FlowCursor.restore(cursor.snapshot(),*restore_args,**kwargs)
                checkpoint_count += 1
            if not torch.equal(reference,cursor.value()):
                raise AssertionError("upstream/cursor final tensor mismatch")
            if ref_calls != expected or model.calls != expected or cursor.nfe != expected:
                raise AssertionError("exact denoiser accounting")
            row = dict(id=case_id,dtype=dtype_name,pred=pred,method=method,cfg=cfg,noise_scale=scale,
                       cfg_rescale_phi=phi,steps=steps,schedule=schedule,reference_nfe=ref_calls,
                       cursor_nfe=cursor.nfe,sample_nfe=2*cursor.nfe,exact_equal=True,
                       final_sha256=tensor_digest(reference),ledger=cursor.snapshot()["ledger"])
            report["cases"].append(row)
            finals.append(cursor.value().double().numpy())
            references.append(reference.double().numpy())
            initial_states.append(initial.double().numpy())
            total_reference_calls += ref_calls
            total_cursor_calls += cursor.nfe
            if time.perf_counter()-started > 180:
                raise TimeoutError("declared source bound")
        if len(finals) != 384:
            raise AssertionError("complete frozen configuration grid")

        failures = report["failure_cases"]
        model,decoder,cursor,ia,ra,kw = build(space,torch.float64)
        cursor.advance(cursor.next_nfe())
        stopped = cursor.stop()
        old_calls = model.calls
        restored = FlowCursor.restore(cursor.snapshot(),*ra,**kw)
        raises(CursorInvalid,lambda:restored.advance(1000))
        if not restored.done or not torch.equal(stopped,restored.value()) or model.calls != old_calls:
            raise AssertionError("STOP/restore semantics")
        failures["stop_is_terminal_and_preserves_intermediate_latent"] = True

        model,decoder,cursor,ia,ra,kw = build(space,torch.float64)
        cursor.advance(cursor.next_nfe())
        snap = cursor.snapshot()
        wrong = dict(kw,model_id="different_model")
        raises(CursorInvalid,lambda:FlowCursor.restore(snap,*ra,**wrong))
        failures["different_model_id_rejected"] = True
        wrong = dict(kw,context_id="different_context")
        raises(CursorInvalid,lambda:FlowCursor.restore(snap,*ra,**wrong))
        failures["different_context_id_rejected"] = True
        changed = list(ra); changed[-1] = changed[-1] + .1
        raises(CursorInvalid,lambda:FlowCursor.restore(snap,*changed,**kw))
        failures["different_context_tensor_rejected"] = True
        broken = copy.deepcopy(snap)
        broken["ledger"][0]["actual_nfe"] += 1
        raises(CursorInvalid,lambda:FlowCursor.restore(broken,*ra,**kw))
        failures["corrupt_execution_ledger_rejected"] = True

        model,decoder,cursor,ia,ra,kw = build(space,torch.float64)
        model.weight.add_(.01)
        raises(CursorInvalid,lambda:cursor.advance(1000))
        if model.calls or cursor.nfe:
            raise AssertionError("modified backbone executed")
        failures["registered_tensor_mutation_rejected_before_execute"] = True
        model,decoder,cursor,ia,ra,kw = build(space,torch.float64)
        ia[0].cfg_scale = 2.
        raises(CursorInvalid,lambda:cursor.advance(1000))
        if model.calls or cursor.nfe:
            raise AssertionError("modified plan executed")
        failures["sampler_mutation_rejected_before_execute"] = True

        class SecondSlopeFailure(Fixture):
            def __init__(self):
                super().__init__(torch.float64)
                self.attempted = 0
            def forward(self,*a,**k):
                self.attempted += 1
                if self.attempted == 2:
                    raise RuntimeError("declared fixture second-slope failure")
                return super().forward(*a,**k)
        bad = SecondSlopeFailure()
        model,decoder,cursor,ia,ra,kw = build(space,torch.float64,cfg=1.,model=bad)
        before = cursor.value()
        raises(RuntimeError,lambda:cursor.advance(2))
        if not cursor.failed or cursor.nfe != 2 or bad.attempted != 2 or cursor.index != 0 or not torch.equal(before,cursor.value()):
            raise AssertionError("failed-step charging or accepted-state retention")
        raises(CursorInvalid,lambda:cursor.advance(1000))
        raises(CursorInvalid,lambda:cursor.stop())
        failures["failed_second_slope_charged_and_terminal"] = cursor.snapshot()["ledger"]

        class Nonfinite(Fixture):
            def forward(self,raw,*a,**k):
                self.calls += 1
                return torch.full_like(raw,float("inf"))
        bad = Nonfinite(torch.float64)
        model,decoder,cursor,ia,ra,kw = build(space,torch.float64,method="euler",cfg=1.,model=bad)
        before = cursor.value()
        raises(CursorInvalid,lambda:cursor.advance(1))
        if not cursor.failed or cursor.nfe != 1 or bad.calls != 1 or not torch.equal(before,cursor.value()):
            raise AssertionError("nonfinite-step accounting")
        failures["nonfinite_successor_charged_and_terminal"] = cursor.snapshot()["ledger"]
        np.savez_compressed(out/"trajectories.npz",cursor_final=np.stack(finals),
                            upstream_final=np.stack(references),initial_latent=np.stack(initial_states))
        report.update(complete=True,configurations=384,checkpoint_restores=checkpoint_count,
            reference_nfe=total_reference_calls,cursor_nfe=total_cursor_calls,
            sample_nfe=2*total_cursor_calls,maximum_final_error=0.,seconds=time.perf_counter()-started,
            experiment_scope="Pinned upstream code with deterministic fixture weights, not a pretrained model",
            nfe_scope="Actual batch denoiser calls, not total FLOPs or GPU latency")
        save(out/"analysis.json",report)
        summary={k:v for k,v in report.items() if k!="cases"}
        summary["analysis_sha256"]=sha(out/"analysis.json")
        save(out/"summary.json",summary)
        save(out/"artifact-manifest.json",dict(schema="muni-cursor-conformance-artifacts-v1",
            files=[dict(path=n,bytes=(out/n).stat().st_size,sha256=sha(out/n))
                   for n in ("analysis.json","summary.json","trajectories.npz")]))
        print(json.dumps({k:summary[k] for k in ("complete","configurations","checkpoint_restores",
              "reference_nfe","cursor_nfe","maximum_final_error","seconds")}))
    except Exception:
        report["failure"]=traceback.format_exc()
        report["seconds"]=time.perf_counter()-started
        save(out/"analysis.json",report)
        raise

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("upstream","protocol","output"):
        p.add_argument("--"+name,required=True)
    main(p.parse_args())
