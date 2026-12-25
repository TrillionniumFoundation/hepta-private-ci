"""Pinned model/IO and physical weight execution; contains no optimization."""
import contextlib
import hashlib
import json
import math
import os
import pathlib
import platform
import time
import numpy as np
from natural_protocol import (BATCH,CONTEXT,COUNTS,PARTITIONS,PINS,PROFILE,
 PROTOCOL_GIT_BLOB,SEED,SOURCE_FILES,THREADS)

def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as handle:
        for chunk in iter(lambda:handle.read(1<<20),b""):
            h.update(chunk)
    return h.hexdigest()

def array_sha(value):
    value=np.ascontiguousarray(value)
    h=hashlib.sha256(str(value.dtype).encode()+b":"+repr(value.shape).encode()+b"\n")
    h.update(value.tobytes())
    return h.hexdigest()

def create_json(path,value):
    with open(path,"x",encoding="utf-8") as handle:
        def finite_json(item):
            if isinstance(item,float) and not math.isfinite(item):
                return {"nonfinite_float":repr(item)}
            if isinstance(item,dict):
                return {key:finite_json(val) for key,val in item.items()}
            if isinstance(item,(list,tuple)):
                return [finite_json(val) for val in item]
            return item
        json.dump(finite_json(value),handle,sort_keys=True,indent=2,allow_nan=False)
        handle.write("\n")

def save_npz(path,**arrays):
    with open(path,"xb") as handle:
        np.savez_compressed(handle,**arrays)
    return sha(path)

def verify_sources(manifest_path):
    manifest=json.loads(pathlib.Path(manifest_path).read_text())
    if manifest["profile"]!=PROFILE or manifest["protocol_blob"]!=PROTOCOL_GIT_BLOB:
        raise ValueError("source profile mismatch")
    if set(manifest["files"])!=set(SOURCE_FILES):
        raise ValueError("incomplete source freeze")
    root=pathlib.Path(__file__).resolve().parent
    actual={name:sha(root/name) for name in SOURCE_FILES}
    for name,digest in actual.items():
        if digest!=manifest["files"][name]["sha256"]:
            raise ValueError("source pin mismatch: "+name)
    import importlib.metadata
    packages=manifest.get("packages",{})
    if not {"torch","numpy","transformers","safetensors","tokenizers"}.issubset(packages):
        raise ValueError("source freeze omits runtime package pins")
    for name,version in packages.items():
        if importlib.metadata.version(name)!=version:
            raise ValueError("runtime package version mismatch: "+name)
    return {"manifest_sha256":sha(manifest_path),"files":actual}

def load_split(root,manifest,name):
    if name not in manifest["splits"]:
        raise ValueError("unknown split")
    info=manifest["splits"][name]
    if info["file"]!=name+".npz":
        raise ValueError("unexpected input path")
    path=pathlib.Path(root)/info["file"]
    if sha(path)!=info["sha256"]:
        raise ValueError("split pin mismatch")
    with np.load(path,allow_pickle=False) as data:
        result={key:data[key].copy() for key in data.files}
    x,y=result["contexts"],result["labels"]
    if x.shape!=(info["rows"],CONTEXT) or y.shape!=(info["rows"],):
        raise ValueError("split shape mismatch")
    return result

def input_manifest(root,expected):
    path=pathlib.Path(root)/"INPUT_MANIFEST.json"
    if sha(path)!=expected:
        raise ValueError("input manifest pin mismatch")
    value=json.loads(path.read_text())
    if value["profile"]!=PROFILE or value["protocol_blob"]!=PROTOCOL_GIT_BLOB:
        raise ValueError("input profile mismatch")
    expected_names={role+"_"+part for role in COUNTS for part in PARTITIONS}
    if set(value["splits"])!=expected_names:
        raise ValueError("input split set mismatch")
    for role in COUNTS:
        for part,count in zip(PARTITIONS,COUNTS[role]):
            if value["splits"][role+"_"+part]["rows"]!=count:
                raise ValueError("frozen input count mismatch")
    return value

def set_threads():
    for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"):
        if os.environ.get(name)!=str(THREADS):
            raise ValueError(name+" must be set before Python starts")
    import torch
    torch.set_num_threads(THREADS)
    torch.set_num_interop_threads(1)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    if hasattr(torch.backends,"cuda"):
        torch.backends.cuda.matmul.allow_tf32=False
    if hasattr(torch.backends,"cudnn"):
        torch.backends.cudnn.allow_tf32=False

def tensor_sha(value):
    return array_sha(value.detach().cpu().contiguous().numpy())

def parameter_sha(model,exclude_head=False):
    h=hashlib.sha256()
    for name,value in sorted(model.named_parameters()):
        if exclude_head and name=="embed_out.weight":
            continue
        h.update(name.encode()+b"\0"+tensor_sha(value).encode()+b"\n")
    return h.hexdigest()

def load_model(args):
    import torch
    import transformers
    import safetensors
    from safetensors.torch import load_file
    from transformers import GPTNeoXConfig,GPTNeoXForCausalLM
    if transformers.__version__!="4.57.3":
        raise ValueError("Transformers version mismatch")
    for key,path in (("model.safetensors",args.model),("config.json",args.config)):
        if sha(path)!=PINS[key]:
            raise ValueError("model input pin mismatch: "+key)
    started=time.perf_counter()
    config=GPTNeoXConfig.from_json_file(args.config)
    if (config.hidden_size,config.num_hidden_layers,config.num_attention_heads)!=(128,6,4):
        raise ValueError("unexpected model configuration")
    config._attn_implementation="eager"
    config.use_cache=False
    model=GPTNeoXForCausalLM(config).to(device="cpu",dtype=torch.float32)
    model.load_state_dict(load_file(args.model,device="cpu"),strict=True)
    model.eval()
    for parameter in model.parameters():
        parameter.requires_grad_(False)
        if not torch.isfinite(parameter).all():
            raise ValueError("nonfinite model parameter")
    head=model.get_output_embeddings()
    if head.bias is not None or head.weight.data_ptr()==model.get_input_embeddings().weight.data_ptr():
        raise ValueError("profile requires untied bias-free readout")
    if "embed_out.weight" not in dict(model.named_parameters()):
        raise ValueError("unexpected output parameter name")

    probe=torch.arange(1,17,dtype=torch.long).reshape(2,8)%config.vocab_size
    with torch.inference_mode():
        canonical=model(input_ids=probe,use_cache=False,return_dict=True).logits[:,-1,:]
        hidden=model.gpt_neox(input_ids=probe,use_cache=False,return_dict=True).last_hidden_state[:,-1,:]
        observed=head(hidden)
    error=float(torch.max(torch.abs(canonical-observed)))
    relative=float(torch.linalg.vector_norm(canonical-observed))/max(1.0,float(torch.linalg.vector_norm(canonical)))
    if relative>1e-6 or not torch.equal(canonical.argmax(1),observed.argmax(1)):
        raise ValueError("canonical full-model last-readout parity failed")
    meta={"python":platform.python_version(),"torch":torch.__version__,"numpy":np.__version__,
      "transformers":transformers.__version__,"safetensors":safetensors.__version__,
      "device":"cpu","dtype":"float32","threads":torch.get_num_threads(),"interop_threads":torch.get_num_interop_threads(),
      "attention":"eager","parent_parameter_sha256":parameter_sha(model),
      "parent_head_sha256":tensor_sha(head.weight),"immutable_parameters_sha256":parameter_sha(model,True),
      "stored_model_sha256":PINS["model.safetensors"],"head_shape":list(head.weight.shape),
      "canonical_last_readout_parity":{"maximum_abs_error":error,"relative_frobenius":relative,
       "top1_equal":True,"backbone_calls":2,"input_token_visits":32,"synthetic_loader_probe_only":True},
      "load_hash_qualification_seconds":time.perf_counter()-started}
    return model,meta

class Observer:
    def __init__(self,model):
        self.model=model
        self.counts={}
    def batches(self,contexts,stage,batch_size=BATCH):
        import torch
        contexts=np.asarray(contexts,dtype=np.int64)
        if contexts.ndim!=2 or not len(contexts) or contexts.shape[1]<1:
            raise ValueError("invalid inference contexts")
        if contexts.min()<0 or contexts.max()>=self.model.config.vocab_size:
            raise ValueError("out-of-vocabulary input token")
        record=self.counts.setdefault(stage,{"batches":0,"prompts":0,"input_token_visits":0,"seconds":0.0})
        for start in range(0,len(contexts),batch_size):
            x=torch.from_numpy(contexts[start:start+batch_size].copy())
            started=time.perf_counter()
            with torch.inference_mode():
                h=self.model.gpt_neox(input_ids=x,use_cache=False,return_dict=True).last_hidden_state[:,-1,:]
                z=self.model.get_output_embeddings()(h)
            if not torch.isfinite(h).all() or not torch.isfinite(z).all():
                raise ValueError("nonfinite model observation")
            hidden=h.numpy().copy(); logits=z.numpy().copy()
            record["batches"]+=1; record["prompts"]+=len(x)
            record["input_token_visits"]+=x.numel(); record["seconds"]+=time.perf_counter()-started
            yield start,hidden,logits
    def collect(self,contexts,stage,batch_size=BATCH):
        hs=[]; zs=[]
        for _,h,z in self.batches(contexts,stage,batch_size):
            hs.append(h); zs.append(z)
        return np.concatenate(hs),np.concatenate(zs)

class ParentIdentity:
    def __init__(self,model,classes):
        import torch
        self.model=model
        self.head=model.get_output_embeddings()
        self.classes=np.asarray(classes,dtype=np.int64)
        if self.classes.ndim!=1 or not len(self.classes) or not np.array_equal(self.classes,np.unique(self.classes)):
            raise ValueError("noncanonical writable classes")
        if self.classes[0]<0 or self.classes[-1]>=len(self.head.weight):
            raise ValueError("writable row out of range")
        self.index=torch.from_numpy(self.classes.copy())
        self.mask=torch.ones(len(self.head.weight),dtype=torch.bool)
        self.mask[self.index]=False
        if not self.mask.any():
            raise ValueError("no immutable vocabulary complement")
        self.rows=self.head.weight.detach().index_select(0,self.index).clone()
        self.head_hash=tensor_sha(self.head.weight)
        self.complement_hash=tensor_sha(self.head.weight[self.mask])
        self.immutable_hash=parameter_sha(model,True)
        self.records=[]
    def check_parent(self):
        if tensor_sha(self.head.weight)!=self.head_hash or parameter_sha(self.model,True)!=self.immutable_hash:
            raise ValueError("parent restoration or immutable parameter failure")
        if tensor_sha(self.head.weight[self.mask])!=self.complement_hash:
            raise ValueError("immutable head complement failure")
    @contextlib.contextmanager
    def install(self,delta):
        import torch
        started=time.perf_counter()
        self.check_parent()
        delta=np.asarray(delta,dtype=np.float64)
        if delta.shape!=(self.rows.shape[1],self.rows.shape[0]) or not np.isfinite(delta).all():
            raise ValueError("invalid physical update")
        expected=np.asarray(self.rows.numpy().astype(np.float64)+delta.T,dtype=np.float32)
        if not np.isfinite(expected).all():
            raise ValueError("FP32 installation overflow")
        record={"parent_head_sha256":self.head_hash,"immutable_head_complement_sha256":self.complement_hash,
                "immutable_parameters_sha256":self.immutable_hash}
        try:
            with torch.no_grad():
                self.head.weight.index_copy_(0,self.index,torch.from_numpy(expected))
            actual=self.head.weight.detach().index_select(0,self.index).numpy().copy()
            if not np.array_equal(actual.view(np.uint32),expected.view(np.uint32)):
                raise ValueError("installed FP32 word readback mismatch")
            if tensor_sha(self.head.weight[self.mask])!=self.complement_hash or parameter_sha(self.model,True)!=self.immutable_hash:
                raise ValueError("installation touched immutable parameters")
            installed=(actual.astype(np.float64)-self.rows.numpy().astype(np.float64)).T.copy()
            record.update({"installed_rows_sha256":array_sha(actual),"installed_delta_sha256":array_sha(installed),
                           "installed_delta_frobenius":float(np.linalg.norm(installed)),
                           "installation_verification_seconds":time.perf_counter()-started})
            yield installed,record
        finally:
            restoring=time.perf_counter()
            with torch.no_grad():
                self.head.weight.index_copy_(0,self.index,self.rows)
            self.check_parent()
            record["restored_parent_head_sha256"]=self.head_hash
            record["restoration_verification_seconds"]=time.perf_counter()-restoring
            self.records.append(record)

def readout(model,hidden):
    import torch
    chunks=[]
    started=time.perf_counter()
    with torch.inference_mode():
        for start in range(0,len(hidden),BATCH):
            x=torch.from_numpy(np.asarray(hidden[start:start+BATCH],dtype=np.float32).copy())
            chunks.append(model.get_output_embeddings()(x).numpy().copy())
    return np.concatenate(chunks),time.perf_counter()-started

def logsumexp(logits):
    logits=np.asarray(logits,dtype=np.float64)
    maximum=np.max(logits,axis=1)
    return maximum+np.log(np.exp(logits-maximum[:,None]).sum(axis=1))

def measures(logits,labels,reference=None):
    z=np.asarray(logits,dtype=np.float64)
    labels=np.asarray(labels,dtype=np.int64)
    if z.ndim!=2 or labels.shape!=(len(z),) or not np.isfinite(z).all():
        raise ValueError("invalid scoring input")
    normalizer=logsumexp(z)
    nll=normalizer-z[np.arange(len(z)),labels]
    top1=np.argmax(z,axis=1)
    mean=float(np.mean(nll))
    summary={"nll":mean,"perplexity":math.exp(mean) if mean<700 else None,
             "top1_accuracy":float(np.mean(top1==labels)),"rows":len(z),
             "full_vocabulary_size":z.shape[1],"logits_sha256":array_sha(logits)}
    arrays={"nll":nll,"top1":top1}
    if reference is not None:
        parent=np.asarray(reference,dtype=np.float64)
        if parent.shape!=z.shape:
            raise ValueError("reference shape mismatch")
        parent_lse=logsumexp(parent)
        lp=parent-parent_lse[:,None]
        kl=np.sum(np.exp(lp)*(lp-(z-normalizer[:,None])),axis=1)
        changes=top1!=np.argmax(parent,axis=1)
        summary.update({"mean_kl_parent_to_candidate":float(np.mean(kl)),
          "maximum_abs_logit_change":float(np.max(np.abs(z-parent))),
          "top1_changes":int(np.sum(changes)),
          "nll_increase":mean-float(np.mean(parent_lse-parent[np.arange(len(z)),labels]))})
        arrays.update({"kl_parent_to_candidate":kl,"top1_changed":changes})
    return summary,arrays

def common_parser(description):
    import argparse
    parser=argparse.ArgumentParser(description=description)
    for name in ("model","config","inputs","input-manifest-sha256","source-manifest","out"):
        parser.add_argument("--"+name,required=True)
    return parser
