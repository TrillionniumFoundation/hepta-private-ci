"""Bounded source/input evidence for the persistent-context qualification."""
import hashlib
import json
import math
import os
from pathlib import Path
import time
import torch
from qualification_io import Evidence, identity, json_bytes

def same_tensor(a, b):
    return isinstance(a,torch.Tensor) and isinstance(b,torch.Tensor) and a.shape==b.shape and a.dtype==b.dtype and a.device==b.device and torch.equal(a,b)

def tensor_digest(value):
    v=value.detach().contiguous().cpu()
    h=hashlib.sha256()
    h.update(json.dumps([str(v.dtype),list(v.shape)],separators=(',',':')).encode())
    h.update(v.view(torch.uint8).numpy().tobytes())
    return h.hexdigest()

def all_parameters(model, head):
    return sorted(list(model.named_parameters())+[('context_head.'+n,p) for n,p in head.named_parameters()])

def snapshot(model, head):
    return dict(model={n:t.detach().clone() for n,t in model.state_dict().items()},
                head={n:t.detach().clone() for n,t in head.state_dict().items()},
                flags={n:p.requires_grad for n,p in all_parameters(model,head)},
                gradients={n:None if p.grad is None else p.grad.detach().clone() for n,p in all_parameters(model,head)},
                training=[model.training,head.training],rng=torch.get_rng_state().clone())

def restore(model, head, saved):
    model.double();head.double()
    model.load_state_dict(saved['model'],strict=True);head.load_state_dict(saved['head'],strict=True)
    for n,p in all_parameters(model,head):
        p.requires_grad_(saved['flags'][n]);p.grad=None if saved['gradients'][n] is None else saved['gradients'][n].clone()
    model.train(saved['training'][0]);head.train(saved['training'][1])
    torch.set_rng_state(saved['rng'])

def snapshot_equal(model, head, saved):
    return (all(same_tensor(t,saved['model'][n]) for n,t in model.state_dict().items())
        and all(same_tensor(t,saved['head'][n]) for n,t in head.state_dict().items())
        and {n:p.requires_grad for n,p in all_parameters(model,head)}==saved['flags']
        and all((p.grad is None and saved['gradients'][n] is None) or same_tensor(p.grad,saved['gradients'][n]) for n,p in all_parameters(model,head))
        and [model.training,head.training]==saved['training']
        and same_tensor(torch.get_rng_state(),saved['rng']))

def generation(model, head, kind, source_freeze_sha256):
    rows=[dict(name=n,dtype=str(p.dtype),shape=list(p.shape),active=p.requires_grad,sha256=tensor_digest(p))
          for n,p in all_parameters(model,head)]
    value=dict(schema='hepta.persistent-context-actual-generation.v1',kind=kind,head_seed=head.seed,
               model_configuration=model.configuration,parameters=rows,source_freeze_sha256=source_freeze_sha256,
               context_contract='persistent-context-qualification-v1')
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest(),value

def norm(value):
    flat=value.detach().abs().reshape(-1)
    if not bool(torch.isfinite(flat).all()):return None
    scale=float(flat.max()) if flat.numel() else 0.
    result=0. if scale==0 else scale*math.sqrt(float((flat/scale).square().sum()))
    return result if math.isfinite(result) else None

def source_snapshot(repo, path, expected_sha256):
    repo=Path(repo).resolve();path=Path(path)
    if path.is_symlink() or path.stat().st_size>65536:raise ValueError('bounded source freeze')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError('source freeze identity')
    declaration=json.loads(raw)
    if declaration['schema']!='hepta.persistent-context-qualification-source-freeze.v1':raise ValueError('source schema')
    rows=declaration['files']
    if not 15<=len(rows)<=40:raise ValueError('bounded exact source inventory')
    result={}
    for row in rows:
        relative=row['relative_path'];p=Path(relative)
        if p.is_absolute() or '..' in p.parts or relative in result:raise ValueError('source path')
        target=repo/p
        if target.is_symlink() or not target.is_file() or target.stat().st_size>65536:raise ValueError('source file')
        actual=identity(target)
        if actual!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('source identity '+relative)
        result[relative]=actual
    return result

class ContextEvidence(Evidence):
    def __init__(self, output):
        super().__init__(output)
        self.host_phases={}
        self.episode_traces=[]
        self.explicit_chain_backward_calls=0

    def write_json(self,name,value):
        if Path(name).name!=name:raise ValueError('one evidence basename')
        raw=json_bytes(value)
        if len(raw)>8*1024*1024:raise ValueError('ROG proposed local single-file bound')
        with (self.output/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        return identity(self.output/name)

    def emit(self,stage,detail=None):
        if self.meter is not None:self.meter.flush()
        super().emit(stage,detail)

    def save_tensors(self,name,value):
        if Path(name).name!=name or not name.endswith('.pt'):raise ValueError('private tensor basename')
        available=min(8*1024*1024,128*1024*1024-sum(x['bytes'] for x in self.private_files.values()))
        def size(item,depth=0):
            if depth>12:raise ValueError('bounded private tree')
            if isinstance(item,torch.Tensor):return item.numel()*item.element_size()+4096
            if isinstance(item,dict):
                if any(type(k) is not str for k in item):raise ValueError('private string keys')
                return 4096+sum(len(k.encode())+size(v,depth+1) for k,v in item.items())
            if isinstance(item,(list,tuple)):return 4096+sum(size(v,depth+1) for v in item)
            if item is None or type(item) in (str,int,bool):return len(str(item).encode())+128
            raise ValueError('private tensors/basic metadata only')
        estimate=size(value)+65536
        if estimate>available:raise ValueError('private pre-write conservative capacity check')
        def copy(item):
            if isinstance(item,torch.Tensor):return item.detach().cpu().clone()
            if isinstance(item,dict):return {k:copy(v) for k,v in item.items()}
            if isinstance(item,(list,tuple)):return [copy(v) for v in item]
            return item
        path=self.private/name
        class Bounded:
            def __init__(self,file):self.file=file;self.written=0;self.bound_failed=False
            def write(self,data):
                size=memoryview(data).nbytes
                if self.written+size>available:
                    self.bound_failed=True
                    raise ValueError('actual private write byte cap')
                count=self.file.write(data);self.written+=count
                if count!=size:raise OSError('short private artifact write')
                return count
            def flush(self):self.file.flush()
            def tell(self):return self.file.tell()
        writer=None
        try:
            with path.open('xb') as raw:
                writer=Bounded(raw);torch.save(copy(value),writer);raw.flush();os.fsync(raw.fileno())
        except BaseException as error:
            if path.exists():self.private_files[name]=identity(path)
            self.retention_errors.append(dict(type=type(error).__name__,error=str(error)[:512],
                partial_private_file=name,actual_write_bound_exceeded=writer.bound_failed if writer is not None else False))
            raise
        result=identity(path);self.private_files[name]=result
        if result['bytes']>available:raise AssertionError('bounded writer byte accounting')
        return result

    def keep_episode(self,label,stream,extra=None):
        record=dict(label=label,generation=stream.generation,slot=stream.slot,
                    encoded=stream.encoded,poisoned=stream.poisoned,attempts=stream.events,
                    extra=extra)
        self.episode_traces.append(record)
        self.live['last_episode']=record
        return record

    def preserve_failure(self,error):
        import traceback
        if self.meter is not None:self.meter.flush()
        try:
            self.write_json('FAILURE.json',dict(schema='hepta.persistent-context-qualification-failure.v1',
                error_type=type(error).__name__,error=str(error)[:1024],traceback=traceback.format_exc()[-8192:],
                evidence=self.snapshot(),episodes=self.episode_traces,
                new_training_updates=0,hard_kill_restore_or_unobserved_cost_not_claimed=True))
        except BaseException as e:self.retention_errors.append(dict(type=type(e).__name__,error=str(e)[:512]))
