"""Two real events through all 98 matrix sites of the 0.1B PERC child.

Native HIA R50 lifted 2x128 GEMM and scalar add/multiply own the full affine
maps, then Q38 renewal and Q24 field kernels supply their actual outputs.
Host owns norms, nonlinear coefficient functions, quantizers, and edge path.
"""
import argparse
from collections import Counter
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

import numpy as np
from scipy.special import expit
from sklearn.datasets import load_digits
from hepta import hia_binary64_sse2 as scalar
from tools.hcsn.renewal_organ_20261229 import hia_joint as joint, hia_readout as head
from tools.hcsn.renewal_organ_20261229 import batched, field_edit as fe, forge, forward, ink, ink_alt


check = head.check
now = time.perf_counter_ns
S, Q = joint.S, joint.Q
SCALAR_OBJ = "bc35433be291ba8120807b6f71c2a7425cd90388898541da57ad2888c8e36cdb"


def scalar_library(directory):
    p = scalar.reference_program()
    m = head.native.emit_program_machine(p, binary64_sse2=scalar.SELECTION)
    check(m.sha256 == SCALAR_OBJ, "scalar object changed")
    path = directory / "scalar.so"
    receipt = head.native.compile_program_machine(
        m,program=p,output=path,linker="ld",binary64_sse2=scalar.SELECTION)
    scalar.verify_binary64_library(p,library=path,receipt=receipt,binary64_sse2=scalar.SELECTION)
    lib = ct.CDLL(str(path))
    for sym in scalar.EXPORTS:
        fn = getattr(lib,sym)
        fn.argtypes = [ct.c_uint64,ct.c_uint64]
        fn.restype = ct.c_uint64
    return lib, dict(profile=m.profile,source_sha256=scalar.REFERENCE_SHA256,
                     core_sha256=p.sha256,object_sha256=m.sha256,compiler_sha256=m.implementation_sha256,
                     shared_sha256=forge.sha(path),elf_rebuild_equal=True)


def maxabs(x):
    return float(np.abs(x).max())


class Project:
    def __init__(self, directory):
        self.parts = Counter()
        self.count = Counter()
        self.sites = {}
        self.scalar_trace = sha256()
        self.partial_trace = sha256()
        self.layer_trace = sha256()
        self.engine, self.q24, self.builds = joint.build(directory)
        self.gemm, self.builds["r50"] = head.build(directory,"r50")
        self.scalar, self.builds["scalar"] = scalar_library(directory)

    def op(self, name, a, b, purpose):
        # Treat binary64 operands as u64 IEEE bit patterns. Host ref is never
        # returned. A Python call is made to the checked ELF for each element.
        start = now()
        a,b = np.broadcast_arrays(np.asarray(a,dtype="<f8"),np.asarray(b,dtype="<f8"))
        check(np.isfinite(a).all() and np.isfinite(b).all(),"bad scalar input")
        f = getattr(self.scalar,name)
        aa,bb = a.view("<u8").ravel().tolist(), b.view("<u8").ravel().tolist()
        result = np.fromiter(map(f,aa,bb),dtype="<u8",count=a.size).view("<f8").reshape(a.shape)
        self.parts["scalar_dispatch_packing_inclusive"] += now()-start
        expected = np.add(a,b) if name == "add64" else np.multiply(a,b)
        check(np.isfinite(result).all() and result.tobytes()==expected.tobytes(),"scalar bit mismatch")
        self.count[purpose+"_"+name] += int(a.size)
        self.scalar_trace.update(result.tobytes())
        return result

    def add(self,a,b,purpose):
        return self.op("add64",a,b,purpose)

    def mul(self,a,b,purpose):
        return self.op("mul64",a,b,purpose)

    def project(self, site, x, weight, bias=None):
        check(site not in self.sites and weight.dtype=="<f4" and x.dtype=="<f8", "matrix type")
        n,k = weight.shape
        check(x.shape==(2,k) and np.isfinite(x).all() and np.isfinite(weight).all(), "matrix input")
        check(bias is None or (bias.shape==(n,) and bias.dtype=="<f4"),"bias layout")
        # The R50 selection only admits exact binary32 lifts, even though its
        # ABI transports binary64. Round observations once per matrix input.
        lifted = x.astype("<f4").astype("<f8")
        check(np.isfinite(lifted).all(), "binary32 conversion overflow")
        pad = (-k)%128
        rows = np.pad(lifted,((0,0),(0,pad)))
        bank = np.pad(weight.astype("<f8"),((0,0),(0,pad)))
        out = np.empty((2,n),dtype="<f8")
        independent = np.empty_like(out)
        site_ns = calls = partials = 0
        for j in range(0,n,512):
            z = ref = None
            for t in range(0,k,128):
                a = np.ascontiguousarray(rows[:,t:t+128])
                b = np.ascontiguousarray(bank[j:j+512,t:t+128])
                y = np.empty((2,len(b)),dtype="<f8")
                start = now()
                head.invoke(self.gemm.r17_gemm2x128,a,b,y,n=len(b))
                site_ns += now()-start
                check(np.isfinite(y).all(), "nonfinite R50 return")
                # Independent ordered products and additions, no BLAS/FMA.
                oracle = np.zeros_like(y)
                for r in range(128):
                    oracle += a[:,r,None]*b[None,:,r]
                check(y.tobytes()==oracle.tobytes(),"tile bit mismatch at "+site)
                self.partial_trace.update(y.tobytes())
                calls += 1
                partials += y.size
                if z is None:
                    z,ref = y,oracle
                else:
                    z = self.add(z,y,"partial_sum")
                    ref += oracle
            if bias is not None:
                tail = bias[j:j+512].astype("<f8")
                z = self.add(z,tail,"bias")
                ref += tail
            out[:,j:j+512] = z
            independent[:,j:j+512] = ref
        check(out.tobytes()==independent.tobytes(),"site bit mismatch at "+site)
        self.parts["gemm_dispatch_check_inclusive"] += site_ns
        # Compare both with and without lifting at the very same input.
        b64 = bias.astype("<f8") if bias is not None else 0.
        dense_lifted = lifted @ bank[:,:k].T + b64
        dense_original = x @ bank[:,:k].T + b64
        cast_error = maxabs(x-lifted)
        self.sites[site] = dict(n=n,k=k,bias=bias is not None,calls=calls,exact_partials=partials,
                                exact_affine_outputs=int(out.size),useful_macs=2*n*k,
                                scheduled_macs=partials*128,gemm_dispatch_ns=site_ns,
                                max_input_rounding=cast_error,inputs_rounded=int((x!=lifted).sum()),
                                local_cast_term_l1=cast_error*float(np.abs(bank).sum(1).max()),
                                max_abs_vs_same_lift_blas=maxabs(out-dense_lifted),
                                max_abs_vs_unrounded_blas=maxabs(out-dense_original),
                                input_sha256=fe.sha(x),lifted_sha256=fe.sha(lifted),output_sha256=fe.sha(out))
        return out

    def layer(self, i, x, w, cfg):
        # Norms, sigmoid and the analytic functions are still host operators.
        norm = x / np.sqrt(np.mean(x*x,-1,keepdims=True)+cfg.rms_eps)
        def fc(z,name):
            return self.project(f"blocks.{i}.{name}",z,w[name+".weight"],w[name+".bias"])
        drive,time_in = fc(norm,"drive"),fc(norm,"time")
        gate = fc(norm,"gate")
        raw = np.stack(forward.coefficients(drive,time_in,cfg))
        check(raw.shape==(5,2,cfg.width) and np.isfinite(raw).all()
              and raw.min()>=0 and raw.max()<=1, "raw coefficients")
        check(cfg.initial_boundary == cfg.initial_ready == .5, "initial conditions")
        previous = np.full((1,2,cfg.width),Q//2,dtype="<i8")
        carry = np.zeros_like(previous)
        states = np.empty((2,2,cfg.width),dtype="<f8")
        for t in range(2):
            c = np.rint(raw[:,t:t+1]*S).astype("<i8")
            start = now()
            previous,carry = joint.native_step(self.engine,c,previous,carry)
            self.parts["q38_packing_and_oracle_inclusive"] += now()-start
            for a in (c,previous,carry):
                self.layer_trace.update(a.tobytes())
            states[t] = previous[0]/Q
        boundary = self.mul(self.add(states[:,0],-.375,"center"),6.,"rescale")
        z = fc(self.mul(boundary,expit(gate),"gate"),"out")
        return self.add(x,self.mul(z,cfg.effective_residual_scale,"residual"),"residual"),states

    def summary(self):
        info = self.sites.values()
        stats = {k:sum(s[k] for s in info) for k in
                 ("calls","exact_partials","exact_affine_outputs","useful_macs","scheduled_macs","inputs_rounded")}
        stats.update({k:max(s[k] for s in info) for k in
                      ("max_input_rounding","max_abs_vs_same_lift_blas","max_abs_vs_unrounded_blas")})
        stats.update(matrix_sites=len(info),scalar_counts=dict(self.count),scalar_total=sum(self.count.values()),
                     partial_sha256=self.partial_trace.hexdigest(),scalar_sha256=self.scalar_trace.hexdigest(),
                     state_trace_sha256=self.layer_trace.hexdigest())
        return stats


def run(root, child, index, directory):
    started = now()
    cpu = time.process_time_ns()
    cfg = forge.program.config_for(joint.SIZE)
    folder = root/joint.SIZE
    manifest = folder/"manifest.json"
    check(forge.sha(manifest)==joint.PARENT, "manifest mismatch")
    m = json.loads(manifest.read_text())
    check(m["source"]==forge.pin() and m["preset"]==joint.SIZE, "parent mismatch")
    seen = {}
    def read(name):
        p = folder/(name+".npy")
        spec = m["tensors"][name]
        check(name not in seen and forge.sha(p)==spec["sha256"] and p.stat().st_size==spec["bytes"],
              "unexpected tensor "+name)
        a = np.load(p,allow_pickle=False)
        check(a.dtype=="<f4" and list(a.shape)==spec["shape"] and a.size==spec["count"]
              and np.isfinite(a).all(),"weight layout")
        seen[name] = spec["sha256"]
        return a

    dataset = load_digits()
    check(0<=index<len(dataset.images), "sample index")
    images = dataset.images[index:index+1]/16.
    events = ink.features(images)
    check(events.shape==(1,2,32), "two events required")
    u,b = read("input_projection.weight"),read("input_projection.bias")
    with np.load(child,allow_pickle=False) as z:
        check(z["parent"].item()==joint.PARENT and z["generation"].item()==1,"child mismatch")
        bank,decoder = z["field"],z["decoder"]
    check(bank.shape==(8640,320) and bank.dtype=="<f4" and fe.sha(bank)==head.perception.EXPECTED,
          "field mismatch")
    check(decoder.shape==(32,cfg.width) and decoder.dtype=="<f4"
          and np.array_equal(decoder,(64./cfg.width)*u.T),"decoder mismatch")
    before = now()
    core = Project(directory)
    core.parts["build_and_verification"] = now()-before
    x = core.project("input_projection",events[0].astype("<f8"),u,b)
    ref = events.astype("<f8") @ u.astype("<f8").T + b.astype("<f8")
    fp32 = batched.linear(events,u,b)
    layers = []
    for i in range(cfg.layers):
        w = {s+"."+t:read(f"blocks.{i}.{s}.{t}") for s in ("drive","time","gate","out")
             for t in ("weight","bias")}
        x,states = core.layer(i,x,w,cfg)
        w64 = {k:v.astype("<f8") for k,v in w.items()}
        ref,ref_states,_ = joint.step64(ref,w64,cfg,None,True)
        fp32 = batched.layer(fp32,w,cfg)
        layers.append(dict(layer=i,state_abs_vs_fp64=maxabs(states-ref_states[0]),
                           hidden_abs_vs_fp64=maxabs(x-ref[0]),hidden_abs_vs_fp32=maxabs(x-fp32[0]),
                           hidden_sha256=fe.sha(x)))
        if (i+1)%4 == 0:
            print("verified layer",i+1,flush=True)
    check(set(seen)==set(m["tensors"])-{"ink.weight"},"missing tensor")
    latent = core.project("decoder",x,decoder).reshape(1,64)
    edges = ink_alt.features(images)[:,64:]
    features = np.concatenate((core.mul(latent,np.sqrt(.60),"latent_mix"),edges),axis=1)
    check(np.isfinite(features).all() and maxabs(features)<=1.,"Q24 domain")
    before = now()
    score,pred,qs = head.q24_head(core.q24,features,bank)
    core.parts["q24_packing_and_oracle_inclusive"] = now()-before
    ref_latent = (ref[0] @ decoder.astype("<f8").T).reshape(1,64)
    fp32_latent = (fp32[0] @ decoder.T).reshape(1,64)
    def full_scores(a):
        v = np.concatenate((a*a.dtype.type(np.sqrt(.60)),edges),axis=1)
        return fe.pool(v,bank.astype(v.dtype))
    refs = dict(fp64_body_and_head=full_scores(ref_latent),fp32_body_and_head=full_scores(fp32_latent),
                same_features_fp64_head=fe.pool(features,bank.astype("<f8")))
    comparisons = {}
    for name, z in refs.items():
        check(np.isfinite(z).all(),"float reference")
        margin = float(np.diff(np.sort(z[0])[-2:].astype("<f8"))[0])
        err = maxabs(score-z)
        changed = bool(z.argmax(1)[0]!=pred[0])
        check(not (changed and margin>2*err),"margin mismatch")
        comparisons[name] = dict(scores=z[0].tolist(),top1=int(z.argmax(1)[0]),
                                 max_abs_vs_native=err,margin=margin,changed=changed,
                                 same_by_observed_margin=margin>2*err)
    stats = core.summary()
    check(stats["matrix_sites"]==98 and stats["calls"]==1546
          and core.engine.calls==4944, "unexpected native coverage")
    check(stats["useful_macs"]==2*(32*1024+96*1024**2+1024*32),
          "missing projections")
    qs.update(scores=score[0].tolist(),top1=int(pred[0]),target=int(dataset.target[index]),
              correct=bool(pred[0]==dataset.target[index]))
    result = dict(schema="hepta.native-r50-q38-q24-projection.v1",
                  scope="one real two-event image, original input, 24 full layers, decoder and field",
                  sample=index,images_u8_sha256=fe.sha(dataset.images[index:index+1].astype("u1")),
                  events_sha256=fe.sha(events),numpy=np.__version__,public_compiler=head.HEPTA,
                  sources={p.name:forge.sha(p) for p in [Path(__file__),*[Path(k.__file__) for k in
                      (joint,head,forward,batched,forge,fe,ink,ink_alt,head.perception,joint.h)]]},
                  builds=core.builds,manifest_sha256=joint.PARENT,excluded=["ink.weight"],
                  tensor_count=len(seen),tensor_digest_sha256=sha256(json.dumps(seen,sort_keys=True).encode()).hexdigest(),
                  child_generation=1,bank_sha256=fe.sha(bank),decoder_sha256=fe.sha(decoder),
                  native_summary=stats,sites=core.sites,layer_comparisons=layers,
                  renewal=dict(calls=core.engine.calls,channel_pairs=2*cfg.layers*cfg.width,
                               exact_words=8*cfg.layers*cfg.width,
                               max_state_abs_vs_fp64=max(r["state_abs_vs_fp64"] for r in layers),
                               max_hidden_abs_vs_fp64=max(r["hidden_abs_vs_fp64"] for r in layers),
                               max_hidden_abs_vs_fp32=max(r["hidden_abs_vs_fp32"] for r in layers)),
                  bridge=dict(latent_sha256=fe.sha(latent),edges_sha256=fe.sha(edges),
                              head_input_sha256=fe.sha(features),latent_abs_vs_fp64=maxabs(latent-ref_latent),
                              latent_abs_vs_fp32=maxabs(latent-fp32_latent)),
                  q24=qs,comparisons=comparisons)
    result["timing_ns"]=dict(core.parts,whole_process_test_wall=now()-started,
                             whole_process_test_cpu=time.process_time_ns()-cpu)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--field",type=Path,required=True)
    parser.add_argument("--index",type=int,default=0)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    check(not args.out.exists(),"new output path required")
    with tempfile.TemporaryDirectory(prefix="hia-project-") as tmp:
        report=run(args.root,args.field,args.index,Path(tmp))
    with args.out.open("x") as dst:
        json.dump(report,dst,indent=2,allow_nan=False)
        dst.write("\n")
    print(report["native_summary"],report["timing_ns"],flush=True)
