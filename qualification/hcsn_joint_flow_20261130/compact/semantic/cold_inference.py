"""Cold-loadable candidate-dependent semantic reranker; no gallery labels in its public API."""
import argparse
import json
import sys
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from study import HERE,document_codes,gate,lexical_active,npread,semantic_hits,sha,subsample

class ProtectedSemanticRetrieval:
    """The enrollment images/tokens come in the original bilateral installation order."""
    def __init__(self,compact,seed,kind,K,enrolled_images,supplied_tokens):
        sys.path.insert(0,str(compact))
        sys.path.insert(0,str(compact.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs"))
        from deploy import load_bilateral
        from views import key_bank
        self.key_bank=key_bank
        self.net=load_bilateral(seed)
        raw=npread(HERE/"semantic_state.npz")
        self.idf,self.svd,self.reg=raw["idf"],raw["svd"],raw[f"reg{seed}"]
        seal=json.loads((HERE/"local_calibration_seal.json").read_text())
        old=json.loads((HERE/"calibration_seal.json").read_text())
        assert sha(HERE/"semantic_state.npz")==old["semantic_state_sha"]
        assert seal["parent_seal"]==sha(HERE/"calibration_seal.json")
        self.policy=seal["seeds"][str(seed)]["chosen"][f"{kind}_k{K}"]
        self.curve=npread(compact/"compact_weights.npz")["curve"]
        self.K,self.kind=K,kind
        self.req=np.asarray(supplied_tokens,dtype=np.int64)
        self.reqlex,self.reqz=document_codes(self.req,self.idf,self.svd)
        k,self.anchors=key_bank(self.net.img,enrolled_images)
        read=self.net.img.readout
        self.valid=(read.assignment@read.enabled.float())>0
        check=read.cells.cells.center[:len(self.req)]
        if len(k)!=len(self.req) or not torch.allclose(k,check,atol=2e-6,rtol=2e-6):
            raise ValueError("enrollment images must be in persisted request order")
        raw_vision=torch.nn.functional.normalize(read.cells.cells.parent(k)).numpy()
        self.vision=normalize(np.c_[raw_vision,np.ones(len(k))]@self.reg)

    def build_text_bank(self,candidate_tokens):
        t=torch.as_tensor(candidate_tokens,dtype=torch.long)
        return torch.cat([self.net.txt(x) for x in t.split(64)])

    def prepare_reranker(self,tokens,encoded_text):
        # Token/feature arrays only. This function never receives image/caption owners.
        self.docs=encoded_text
        x,z=document_codes(np.asarray(tokens),self.idf,self.svd)
        strength=(self.reqlex@x.T).toarray()
        if self.policy["strength"]=="paired":
            strength=.5*strength+.35*(self.reqz@z.T)+.15*(self.vision@z.T)
        flags=np.broadcast_to(lexical_active(tokens,self.req),strength.shape).ravel()
        q=gate(strength.ravel(),flags,self.policy["threshold"],self.kind,self.curve)
        self.promotion=(self.policy["amp"]*q).reshape(strength.shape)
        sim=(self.anchors@self.docs.T).numpy()
        self.tau=np.partition(sim,-self.K,axis=0)[-self.K]
        self.guard=np.nextafter(self.tau,np.float32(-np.inf))

    def encode_image_queries(self,images):
        return self.key_bank(self.net.img,images)

    def base_scores(self,img):
        return (img@self.docs.T).numpy()

    def rerank(self,base,keys,return_diagnostics=False):
        read=self.net.img.readout
        gates=(read.cells.gates(keys)*self.valid).numpy()
        active=np.flatnonzero(gates.max(1)>0)
        if not len(active): return base.copy()
        if np.any((gates[active]>0).sum(1)>1):raise ValueError("address regions overlap")
        own=gates[active].argmax(1);w=gates[active].max(1).astype(float)
        room=np.maximum(self.tau[None,:].astype(float)-base[active].astype(float),0.)
        strength=w[:,None]*self.promotion[own]
        add=.99*room*(-np.expm1(-strength/np.where(room>0,room,1.)))
        out=base.copy()
        out[active]=np.where(room>0,np.minimum(base[active]+add,self.guard[None,:]),base[active]).astype(np.float32)
        if return_diagnostics:return out,len(active)
        return out

    def scores(self,images):
        keys,enc=self.encode_image_queries(images)
        return self.rerank(self.base_scores(enc),keys)


def full_replay(root,compact):
    p1=npread(root/"working/cohort.npz");p2=npread(root/"working/external_512.npz")
    first=subsample(p1,np.arange(2304,len(p1["images"]))); second=subsample(p2,np.arange(len(p2["images"])))
    images=torch.cat((first["img"],second["img"]));tokens=np.concatenate((first["tok"],second["tok"]))
    ids=first["ids"].tolist()+second["ids"].tolist(); capids=first["capids"].tolist()+second["capids"].tolist()
    owners=np.r_[first["owner"],len(first["ids"])+second["owner"]]
    supplied=json.loads((compact/"view_results.json").read_text())["rows"]
    reference=json.loads((HERE/"local_held_results.json").read_text())
    rec={}
    for seed in (17,41,73):
        spec=supplied[str(seed)]
        req=[ids.index(z) for z in spec["ordered_image_ids"]]
        target=[capids.index(z) for z in spec["target_caption_ids"]]
        runs={}
        for K in (1,5):
            for kind in ("equity","square","smoothstep"):
                start=perf_counter()
                op=ProtectedSemanticRetrieval(compact,seed,kind,K,images[req],tokens[target])
                init=perf_counter()-start
                start=perf_counter();docs=op.build_text_bank(tokens);text_s=perf_counter()-start
                preps=[]
                for _ in range(3):
                    st=perf_counter();op.prepare_reranker(tokens,docs);preps.append(perf_counter()-st)
                start=perf_counter();keys,im=op.encode_image_queries(images);image_s=perf_counter()-start
                baseline_times=[];patch_times=[]
                for _ in range(5):
                    start=perf_counter();base=op.base_scores(im);baseline_times.append(perf_counter()-start)
                    start=perf_counter();out,nactive=op.rerank(base,keys,True);patch_times.append(perf_counter()-start)
                rows=out[req].copy()
                hits=semantic_hits(rows,req,target,owners)
                s=rows[np.arange(len(rows)),target].copy();rows[np.arange(len(rows)),target]=-np.inf
                strict=int((s>rows.max(1)).sum())
                actual=np.partition(base,-K,axis=0)[-K]
                top=base>=actual
                cols=int(np.sum(np.any(((out>=actual)!=top)|(top&(out!=base)),axis=0)))
                old=np.setdiff1d(np.arange(len(base)),req)
                flips=int(np.sum(base[old].argmax(1)!=out[old].argmax(1)))
                name=f"{kind}_k{K}"
                orig=reference["seeds"][str(seed)]["rows"][name]
                assert np.array_equal(hits,np.array(orig["per_image"]))
                assert strict==orig["strict"] and flips==orig["old_image_flips"] and cols==0
                # Same K guarantee checked on an alternate gallery containing only
                # anchors plus the 512 second-panel images (new to the edit).
                subset=np.r_[req,np.arange(len(first["ids"]),len(images))]
                for idx in (req,subset):
                    alt=np.partition(base[idx],-K,axis=0)[-K]
                    keep=base[idx]>=alt
                    assert np.array_equal(keep,out[idx]>=alt) and np.all(base[idx][keep]==out[idx][keep])
                runs[name]={"other_r5":float(hits.mean()),"strict":strict,"non_request_image_flips":flips,
                  "full_gallery_columns_with_changed_boundary":cols,"distinct_added_image_panel":len(second["ids"]),
                  "active_image_rows":nactive,"total_rows":len(base),"candidates":len(docs),
                  "cached_promotion_bytes":op.promotion.nbytes,"cached_tau_guard_bytes":op.tau.nbytes+op.guard.nbytes,
                  "load_plus_enrollment_s":init,"baseline_caption_encoding_s":text_s,"baseline_image_encoding_s":image_s,
                  "extra_gallery_preparation_s_median":float(np.median(preps)),
                  "baseline_dense_score_s_median":float(np.median(baseline_times)),
                  "extra_rerank_s_median":float(np.median(patch_times)),"score_bytes":out.nbytes}
        rec[str(seed)]=runs
        print(seed,"cold",runs["equity_k5"],flush=True)
    result={"source_sha256":sha(Path(__file__)),"local_held_sha256":sha(HERE/"local_held_results.json"),
            "description":"one BLAS and Torch thread, timings include allocations and FP32 output copy",
            "seeds":rec}
    (HERE/"cold_results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("compact",type=Path)
    a=p.parse_args();torch.set_num_threads(1)
    with torch.inference_mode(),threadpool_limits(limits=1):full_replay(a.root.resolve(),a.compact.resolve())
