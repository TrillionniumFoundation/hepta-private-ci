"""Original sixteen-row bank: observed bytes and exact F32-to-F64 promotion.

Reward targets are read only after a matching complete target-free generation.
Ordinary retained-content provenance, not adversarial authentication.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import numpy as np
import neural_media_codecs as codec
import memory_codec as memory
import natural400_media as media
from natural400_common import owned, checked, seal

BANK_SHA="c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
MODEL_REVISION="f9972ac22e696a105c482202646979e33e4b5a1e"
PROFILE="natural400.original16-bank.f32-promoted.v1"

def _fingerprint(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def _read_regular(path,cap):
    if any(p.is_symlink() for p in (path,*path.parents)):
        raise ValueError("Canonical nonsymlink bank path required")
    with path.open("rb") as handle:
        before=os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>cap:
            raise ValueError("Bounded singly linked regular bank file required")
        raw=handle.read(cap+1)
        after=os.fstat(handle.fileno())
    if _fingerprint(before)!=_fingerprint(after) or len(raw)!=before.st_size:
        raise ValueError("Bank file changed during read")
    return raw

@dataclass(frozen=True)
class Observations:
    indices:tuple
    split:str
    groups:tuple
    packets:tuple
    embedding:np.ndarray
    missing:np.ndarray
    identity:str
    def validate(self):
        n=len(self.indices)
        expected=tuple(range(8,16)) if self.split=="train" else tuple(range(8))
        if self.split not in ("train","eval") or self.indices!=expected or len(self.packets)!=n:
            raise ValueError("Complete original development split required")
        if len(self.groups)!=n:raise ValueError("Original source groups required")
        checked(self.embedding,(n,4,768),"bank embedding")
        checked(self.missing,(n,4),"bank missing fractions")
        for row,packet in enumerate(self.packets):
            media.validate_packet(packet)
            if not np.array_equal(media.missing_fraction(packet).view(np.uint64),
                                  self.missing[row].view(np.uint64)):
                raise ValueError("Missing fractions must come from observed bytes")
        if np.max(np.abs(np.sum(self.embedding*self.embedding,axis=2)-1))>1e-4:
            raise ValueError("Original per-modality unit features required")
        if self.identity!=_batch_identity(self):
            raise ValueError("Retained bank observations changed")
        return self

def _batch_identity(batch):
    meta=(batch.indices,batch.split,batch.groups,tuple(p.identity for p in batch.packets),BANK_SHA)
    return seal(PROFILE+":"+repr(meta),(("embedding",batch.embedding),("missing",batch.missing)))

class Bank:
    def __init__(self,root,*,retain):
        if not callable(retain):raise TypeError("Explicit immediate retention callback required")
        self.retain=retain
        self.root=Path(root)
        if not self.root.is_absolute() or str(self.root)!=str(root):
            raise ValueError("Canonical absolute original-bank root required")
        self.reads,self.identities,self.target_reads=[],{},0
        retain({"operation":"bank_manifest_read","phase":"request","root":str(self.root)})
        raw=_read_regular(self.root/"BANK_MANIFEST.json",65536)
        retain({"operation":"bank_manifest_read","phase":"returned","raw":raw})
        if sha256(raw).hexdigest()!=BANK_SHA:
            raise ValueError("Exact original completed bank manifest required")
        self.manifest=json.loads(raw)
        mf=self.manifest
        if (mf["schema"]!="epic16-neural-media-bank-v1" or mf["actual_forward_count"]!=64
            or mf["first12_synthetic_rows_used"]!=0 or mf["model_parameters_changed"] is not False
            or mf["model_revision"]!=MODEL_REVISION or len(mf["packets"])!=16):
            raise ValueError("Original sixteen-row frozen four-modality bank contract")
        self._manifest_words=json.dumps(mf,sort_keys=True,separators=(",",":"))

    def _unchanged(self):
        if json.dumps(self.manifest,sort_keys=True,separators=(",",":"))!=self._manifest_words:
            raise ValueError("In-memory bank manifest changed")

    def _take(self,descriptor,cap,kind,index):
        self._unchanged()
        if type(descriptor) is not dict or set(descriptor)!={"name","bytes","sha256"}:
            raise ValueError("Exact bank descriptor fields required")
        name,size,digest=descriptor["name"],descriptor["bytes"],descriptor["sha256"]
        if type(name) is not str or type(size) is not int or not 0<=size<=cap:
            raise ValueError("Bounded original bank descriptor required")
        relative=Path(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative)!=name:
            raise ValueError("Canonical relative bank descriptor required")
        if type(digest) is not str or len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Exact original descriptor digest required")
        self.retain({"operation":"bank_read","phase":"request","kind":kind,
                     "index":index,"descriptor":dict(descriptor)})
        raw=_read_regular(self.root/relative,cap)
        self.retain({"operation":"bank_read","phase":"returned","kind":kind,
                     "index":index,"name":name,"raw":raw})
        if len(raw)!=size or sha256(raw).hexdigest()!=digest:
            raise ValueError("Original bank bytes changed")
        self.identities[name]=dict(descriptor)
        self.reads.append({"kind":kind,"index":index,"name":name,"sha256":digest})
        if kind=="reward-target":self.target_reads+=1
        return raw

    def selected(self,split):
        self._unchanged()
        if split not in ("train","eval"):raise ValueError("Original development split required")
        rows=tuple((i,p) for i,p in enumerate(self.manifest["packets"]) if p["split"]==split)
        expected=tuple(range(8,16)) if split=="train" else tuple(range(8))
        if tuple(i for i,_ in rows)!=expected:
            raise ValueError("Complete original split without exclusions required")
        return rows

    def observations(self,split):
        indices,groups,packets,embeddings,missing=[],[],[],[],[]
        for index,descriptor in self.selected(split):
            if (descriptor["mask"]!=[1,1,1,1] or len(descriptor["inputs"])!=4
                or len(descriptor["encoder_rows"])!=4):
                raise ValueError("Four original observed modalities required")
            raws=tuple(self._take(d,codec.PAYLOAD_CAP,"observation",index) for d in descriptor["inputs"])
            memories=[]
            for mode,raw in enumerate(raws):
                self.retain({"operation":"memory_admit","phase":"request","index":index,"mode":mode,"raw":raw})
                item=memory.admit(mode,raw)
                self.retain({"operation":"memory_admit","phase":"returned","index":index,"mode":mode,
                    "memory":{"mode":item.mode,"raw":item.raw,"values":item.values,
                              "missing":item.missing,"sha256":item.sha256}})
                memories.append(item)
            packet=media.ObservedPacket(tuple(memories),media._seal(tuple(memories)))
            media.validate_packet(packet)
            raw=self._take(descriptor["embedding"],12288,"embedding",index)
            if len(raw)!=12288:raise ValueError("Exact original 4 by 768 F32LE layout required")
            embedding=np.frombuffer(raw,dtype="<f4").astype("<f8").reshape(4,768)
            if not np.isfinite(embedding).all() or np.max(np.abs(np.sum(embedding**2,axis=1)-1))>1e-4:
                raise ValueError("Finite original unit-F32 words required")
            for mode,row in enumerate(descriptor["encoder_rows"]):
                unit=raw[3072*mode:3072*(mode+1)]
                forward_raw=self._take(row["forward_record"],16384,"encoder-record",index)
                forward=json.loads(forward_raw)
                vectors=self._take(row["raw_and_unit_vectors"],6144,"encoder-vectors",index)
                if (len(vectors)!=6144 or vectors[3072:]!=unit
                    or row["forward_record_sha256"]!=sha256(forward_raw).hexdigest()
                    or row["modality"]!=codec.MODES[mode]
                    or row["input_sha256"]!=memories[mode].sha256
                    or row["unit_f32_sha256"]!=sha256(unit).hexdigest()
                    or forward["input"]!=descriptor["inputs"][mode]
                    or forward["input_sha256"]!=memories[mode].sha256
                    or forward["vectors"]!=row["raw_and_unit_vectors"]
                    or forward["raw_f32_sha256"]!=sha256(vectors[:3072]).hexdigest()
                    or forward["unit_f32_sha256"]!=sha256(unit).hexdigest()
                    or forward["modality"]!=codec.MODES[mode]
                    or forward["packet_index"]!=index or forward["index"]!=4*index+mode
                    or forward["model_revision"]!=MODEL_REVISION
                    or forward["runtime_lock_sha256"]!=self.manifest["runtime_lock_sha256"]):
                    raise ValueError("Encoder return is not bound to observed input")
            indices.append(index);groups.append((descriptor["participant_id"],descriptor["video_id"]))
            packets.append(packet);embeddings.append(embedding);missing.append(media.missing_fraction(packet))
        batch=Observations(tuple(indices),split,tuple(groups),tuple(packets),
                           owned(np.stack(embeddings)),owned(np.stack(missing)),"")
        object.__setattr__(batch,"identity",_batch_identity(batch));batch.validate()
        self.retain({"operation":"bank_observations","phase":"returned","identity":batch.identity,
                     "indices":batch.indices,"split":split,"groups":batch.groups,
                     "embedding":batch.embedding,"missing":batch.missing,
                     "packet_identities":tuple(p.identity for p in batch.packets),
                     "new_foundation_forwards":0,"historical_bank_forward_count":64,
                     "eval_is_already_exposed":True})
        return batch

    def reward_targets(self,batch,*,generation_tree,emissions):
        """After matching target-free generation; later scoring may reuse targets."""
        from natural400_core import Tree
        if type(batch) is not Observations or type(generation_tree) is not Tree:
            raise TypeError("Exact observations and actual generated tree required")
        batch.validate();generation_tree.validate();self._unchanged()
        tree=generation_tree
        if (tuple(p.identity for p in tree.packets)!=tuple(p.identity for p in batch.packets)
            or not np.array_equal(tree.input_tape.embedding.view(np.uint64),batch.embedding.view(np.uint64))
            or not np.array_equal(tree.input_tape.missing.view(np.uint64),batch.missing.view(np.uint64))
            or type(emissions) is not dict or set(emissions)!=set(tree.nodes)):
            raise ValueError("Complete target-free generation for these observations required")
        for path,rows in emissions.items():
            if type(rows) is not tuple or len(rows)!=len(batch.indices):
                raise ValueError("Complete generated rows required")
            for row,packet in zip(rows,batch.packets):
                if (row.get("observation_identity")!=packet.identity
                    or type(row.get("payloads")) is not tuple or len(row["payloads"])!=4
                    or any(type(raw) is not bytes for raw in row["payloads"])
                    or row.get("target_accesses")!=0):
                    raise ValueError("Actual target-free four-modality emission required")
        result=[]
        for index,descriptor in self.selected(batch.split):
            if len(descriptor["targets"])!=4:raise ValueError("Four exact original reward targets required")
            targets=[]
            for mode,desc in enumerate(descriptor["targets"]):
                raw=self._take(desc,codec.PAYLOAD_CAP,"reward-target",index)
                self.retain({"operation":"target_decode","phase":"request","index":index,"mode":mode,"raw":raw})
                target=codec.decode(mode,raw)
                self.retain({"operation":"target_decode","phase":"returned","index":index,"mode":mode,"decoded":target})
                targets.append(target)
            target_tuple=tuple(targets)
            memory.reward_corruption_check(batch.packets[len(result)].memories,target_tuple)
            result.append(target_tuple)
        return tuple(result)

    def postcheck(self):
        self._unchanged()
        self.retain({"operation":"bank_postcheck","phase":"request","name":"BANK_MANIFEST.json"})
        raw=_read_regular(self.root/"BANK_MANIFEST.json",65536)
        self.retain({"operation":"bank_postcheck","phase":"returned","name":"BANK_MANIFEST.json","raw":raw})
        if sha256(raw).hexdigest()!=BANK_SHA:raise ValueError("Original manifest changed after use")
        for name,descriptor in self.identities.items():
            self.retain({"operation":"bank_postcheck","phase":"request","name":name})
            raw=_read_regular(self.root/name,descriptor["bytes"])
            self.retain({"operation":"bank_postcheck","phase":"returned","name":name,"raw":raw})
            if len(raw)!=descriptor["bytes"] or sha256(raw).hexdigest()!=descriptor["sha256"]:
                raise ValueError("Used original bank payload changed after use")
        return {"manifest_sha256":BANK_SHA,"used_files":len(self.identities),
                "reads":tuple(self.reads),"target_reads":self.target_reads,
                "new_foundation_forwards":0,"observed16_previously_exposed":True}
