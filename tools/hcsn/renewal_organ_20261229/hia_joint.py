"""Same-sample native HIA Q38 renewal -> host decoder -> native HIA Q24 classifier.

Run from a private checkout with the pinned public Hepta source on PYTHONPATH.
The bulk packer changes ctypes call overhead only. Every 20-row transition
is executed by the same pinned binary and checked against an integer oracle.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np
from scipy.special import expit
from sklearn.datasets import load_digits
from tools.hcsn.renewal_organ_20261229 import hia_q38 as h, hia_readout as head
from tools.hcsn.renewal_organ_20261229 import batched, field_edit as fe, forge, forward, ink, ink_alt

Q, S = h.Q, h.S
SIZE = "0.1B"
DIR = Path(h.__file__).parent
PARENT = "c1b046e0e54098d90faaac554495f862fdfc2db80376043949ce4efcf6a06caf"
TEN = "962a9353a83ba2d91e0b669df3255b0b2c8e65f6342c9bca0ab93aef4d2be09b"
OBS = "45c790d81880a808b4bf25d8ae02f37e9f4ed224da9ec7d0f091341a46a731e5"
check = head.check


def build(directory):
    source = DIR / "hia_q38.hepta"
    check(forge.sha(source) == h.ASSEMBLY, "changed recurrence source")
    p = head.assembly.assemble_program(source.read_text("ascii"))
    check(p.sha256 == h.CORE, "changed recurrence Core")
    image = head.native.emit_program_machine(
        p, foreign_buffer_exports=(("positive_affine_carry_q38", 1 << 20),))
    lib = directory / "q38.so"
    head.native.compile_program_machine(image, program=p, output=lib, linker="ld")
    check(forge.sha(lib) == h.ELF, "incompatible Q38 ELF")
    engine = h.CarryNative(elf_path=lib)
    q24, q24_meta = head.build(directory, "q24")
    return engine, q24, dict(q24=q24_meta,
        q38=dict(source_sha256=h.ASSEMBLY, core_sha256=h.CORE, object_sha256=image.sha256,
                 shared_sha256=h.ELF, compiler_sha256=image.implementation_sha256))


def native_step(engine, c, prev, residual):
    # prev and residual have shape [batch, 2, channels]. The first axis of
    # coefficients is [db, g, rb, da, ra]. No sample shares a native row.
    n, _, d = prev.shape
    check(c.shape == (5,n,d) and residual.shape == prev.shape and prev.shape[1] == 2,
          "bad recurrence dimensions")
    check(c.dtype == prev.dtype == residual.dtype == "<i8", "bad recurrence type")
    check(c.min() >= 0 and c.max() <= S and c[:3].sum(0).max() <= S
          and c[3:].sum(0).max() <= S, "nonconvex Q38 row")
    check(prev.min() >= 0 and prev.max() <= Q and residual.min() >= 0 and residual.max() < S,
          "recurrence domain")
    k = (d + 9) // 10
    cut = 10*k - d
    def groups(v):
        return np.pad(v, ((0,0),(0,cut))).reshape(n*k,10)
    cb = np.zeros((n*k,20,5),dtype="<i8")
    xb = np.zeros((n*k,32),dtype="<i8")
    rb = np.empty((n*k,20),dtype="<i8")
    yb = np.empty_like(rb)
    cb[:,:10,0] = np.arange(10)
    cb[:,:10,1] = np.arange(10,20)
    cb[:,10:,0] = np.arange(10,20)
    cb[:,10:,1] = np.arange(10,20)
    for idx in range(3):
        cb[:,:10,2+idx] = groups(c[idx])
    cb[:,10:,2], cb[:,10:,4] = groups(c[3]), groups(c[4])
    if cut:
        cb[k-1::k, 10-cut:10] = 0
        cb[k-1::k, 20-cut:20] = 0
    xb[:,:10], xb[:,10:20] = groups(prev[:,0]), groups(prev[:,1])
    rb[:,:10], rb[:,10:] = groups(residual[:,0]), groups(residual[:,1])
    # Four disjoint contiguous live little-endian buffers per call. The
    # status and each quotient/remainder (including all pad rows) are checked.
    arrays = (cb,xb,yb,rb)
    check(all(a.flags.c_contiguous and a.flags.aligned and a.flags.owndata for a in arrays),
          "foreign buffer layout")
    check(tuple(a.strides[0] for a in arrays) == (800,256,160,160), "ABI stride")
    ac, ax, ay, ar = (a.ctypes.data for a in arrays)
    call = engine._call
    for i in range(n*k):
        if call(ac+i*800,800,ax+i*256,256,ay+i*160,160,ar+i*160,160):
            raise ArithmeticError("HIA Q38 failure")
    engine.calls += n*k
    def unpack(data):
        return np.stack((data[:,:10].reshape(n,-1),data[:,10:].reshape(n,-1)),axis=1)
    y, rem = unpack(yb), unpack(rb)
    check(not y[:,:,d:].any() and not rem[:,:,d:].any(), "nonzero padding")
    y, rem = y[:,:,:d], rem[:,:,:d]
    db,g,bias,da,r = c
    z = np.stack((db*prev[:,0] + g*prev[:,1] + bias*Q, da*prev[:,1] + r*Q),axis=1)+residual
    check(np.array_equal(y,z//S) and np.array_equal(rem,z%S), "Q38 integer oracle mismatch")
    return y, rem


def step64(x, w, cfg, engine=None, first=False):
    def dense(v, key):
        weight = w[key+".weight"]
        if first:  # reproduce the previous ten-row execution order, including BLAS shape
            return v @ weight.T + w[key+".bias"]
        return batched.linear(v, weight, w[key+".bias"])
    u = x / np.sqrt(np.mean(x*x,axis=-1,keepdims=True)+cfg.rms_eps)
    raw = np.stack(forward.coefficients(dense(u,"drive"), dense(u,"time"), cfg))
    check(np.isfinite(raw).all() and raw.min() >= 0 and raw.max() <= 1, "coefficient domain")
    states = np.empty((len(x),2,2,cfg.width), dtype="<f8")
    trace = None
    if engine is None:
        b, a = cfg.initial_boundary, cfg.initial_ready
        for t in range(2):
            db,g,rb,da,ra = raw[:,:,t]
            b, a = db*b + g*a + rb, da*a + ra
            states[:,t,0], states[:,t,1] = b,a
    else:
        check(cfg.initial_boundary == cfg.initial_ready == .5, "unknown initial state")
        prev = np.full((len(x),2,cfg.width),Q//2,dtype="<i8")
        carry = np.zeros_like(prev)
        trace = np.empty((len(x),2,9,cfg.width),dtype="<i8")
        for t in range(2):
            c = np.rint(raw[:,:,t]*S).astype("<i8")
            prev, carry = native_step(engine, c, prev, carry)
            states[:,t] = prev/Q
            trace[:,t,:5] = c.transpose(1,0,2)
            trace[:,t,5:7], trace[:,t,7:] = prev, carry
    result = x + cfg.effective_residual_scale*dense(6*(states[:,:,0]-.375)*expit(dense(u,"gate")), "out")
    return result, states, trace


def report(root, child, n, directory):
    dataset = load_digits()
    check(10 <= n <= len(dataset.images), "need first ten reference samples")
    images = dataset.images[:n]/16.
    events = ink.features(images)
    check(fe.sha(dataset.images[:10].astype("u1")) == OBS, "dataset prefix changed")
    check(np.array_equal(events, ink.features(dataset.images[:n])), "event rescaling changed")
    cfg = forge.program.config_for(SIZE)
    parent = root / SIZE
    manifest = parent / "manifest.json"
    check(forge.sha(manifest) == PARENT, "wrong parent manifest")
    m = json.loads(manifest.read_text())
    check(m["source"] == forge.pin() and m["preset"] == SIZE, "source mismatch")
    used = {}
    def read(key):
        file = parent / (key + ".npy")
        spec = m["tensors"][key]
        check(key not in used and forge.sha(file) == spec["sha256"] and file.stat().st_size == spec["bytes"],
              "tensor identity "+key)
        a = np.load(file,allow_pickle=False)
        check(list(a.shape) == spec["shape"] and a.dtype == "<f4" and a.size == spec["count"]
              and np.isfinite(a).all(), "tensor layout "+key)
        used[key] = spec["sha256"]
        return a
    u = read("input_projection.weight")
    bias = read("input_projection.bias")
    with np.load(child,allow_pickle=False) as z:
        check(z["generation"].item() == 1 and z["parent"].item() == PARENT, "child identity mismatch")
        bank, decoder = z["field"],z["decoder"]
    check(bank.shape == (8640,320) and bank.dtype == "<f4" and fe.sha(bank) == head.perception.EXPECTED,
          "wrong field")
    check(decoder.dtype == "<f4" and decoder.shape == (32,cfg.width)
          and np.array_equal(decoder,64./cfg.width*u.T), "decoder mismatch")
    engine, q24, native = build(directory)
    init = events.astype("<f8") @ u.astype("<f8").T + bias.astype("<f8")
    x = init.copy()
    reference = init.copy()
    x32 = batched.linear(events,u,bias)
    trace, ten = sha256(), sha256()
    audit = []
    spans = [(0,10)] + [(i,min(i+128,n)) for i in range(10,n,128)]
    for i in range(cfg.layers):
        w = {s+"."+k: read(f"blocks.{i}.{s}.{k}") for s in ("drive","time","gate","out")
             for k in ("weight","bias")}
        w64 = {key: a.astype("<f8") for key,a in w.items()}
        state_err = 0.
        htrace = sha256()
        for start, stop in spans:
            sl = slice(start,stop)
            first = start == 0
            x[sl], states, rows = step64(x[sl],w64,cfg,engine,first)
            reference[sl], ref_states, _ = step64(reference[sl],w64,cfg,None,first)
            state_err = max(state_err,float(abs(states-ref_states).max()))
            raw = memoryview(rows).cast("B")
            trace.update(raw)
            htrace.update(raw)
            if first:
                ten.update(raw)
        for start in range(0,n,256):
            x32[start:start+256] = batched.layer(x32[start:start+256],w,cfg)
        audit.append(dict(layer=i, trace_sha256=htrace.hexdigest(), hidden_sha256=fe.sha(x),
                          state_abs=state_err, hidden_abs=float(abs(x-reference).max())))
        if (i+1)%4 == 0:
            print(i+1,engine.calls,flush=True)
    check(ten.hexdigest() == TEN, "legacy ten-image Q38 trajectory mismatch")
    check(set(used) == set(m["tensors"])-{"ink.weight"}, "incomplete body")
    active = n*2*cfg.layers*cfg.width
    check(engine.calls == n*2*cfg.layers*((cfg.width+9)//10), "incomplete native recurrence")
    check(all(np.isfinite(v).all() for v in (x,x32,reference)), "invalid hidden state")

    # The only path to q24 input[:,:64] is x, whose recurrence ran above.
    edges = ink_alt.features(images)[:,64:]
    def decode(z):
        a = z.reshape(-1,cfg.width) @ decoder.astype(z.dtype).T
        return a.reshape(-1,64)
    def observe(frame):
        return np.concatenate((frame*frame.dtype.type(np.sqrt(.60)),edges),axis=1)
    latent = decode(x)
    ref_latent = decode(reference)
    v = observe(latent)
    v64 = observe(ref_latent)
    v32 = observe(decode(x32))
    check(v.dtype == "<f8" and v.shape == (n,320) and np.isfinite(v).all() and abs(v).max() <= 1,
          "invalid bridge")
    check(np.array_equal(v[:,64:],edges), "edge bypass changed")
    bank64 = bank.astype("<f8")
    hybrid_float = fe.pool(v,bank64)
    full_float = fe.pool(v64,bank64)
    host32 = fe.pool(v32,bank)
    no_layers = fe.pool(observe(decode(init)),bank64)
    only_edges = fe.pool(observe(np.zeros_like(latent)),bank64)
    print("native Q24",n,flush=True)
    joint, pred, qs = head.q24_head(q24,v,bank)
    check(np.array_equal(pred,joint.argmax(1)), "dequantized tie discrepancy")
    metrics = {}
    y = dataset.target[:n]
    def compare(name, ref):
        labels = ref.argmax(1)
        delta = abs(joint-ref).max(axis=1)
        ranked = np.sort(ref,axis=1)
        gap = ranked[:,-1]-ranked[:,-2]
        certified = gap>2*delta
        check(not ((pred != labels) & certified).any(), "posterior margin mismatch")
        metrics[name] = dict(correct=int((labels == y).sum()), changed_vs_joint=int((pred != labels).sum()),
                             max_abs_vs_joint=float(delta.max()), min_margin=float(gap.min()),
                             same_by_observed_margin=int(certified.sum()), scores_sha256=fe.sha(ref),
                             first_ten=labels[:10].tolist())
    for key, ref in (("fp64_q38_float_head",hybrid_float),("fp64_all_host",full_float),
                     ("fp32_all_host",host32),("fp64_no_layers",no_layers),("fp64_only_edges",only_edges)):
        compare(key,ref)
    qs.update(correct=int((pred==y).sum()),first_ten=pred[:10].tolist(),labels_sha256=fe.sha(pred))
    return dict(schema="hepta.native-renewal-and-signed-head.v1", samples=n,
                scope="CPU FP64 body with native Q38 renewal, host latent decode and edge bypass, native Q24 head",
                public_compiler=head.HEPTA, builds=native, numpy=np.__version__,
                sources={p.name:forge.sha(p) for p in [Path(__file__), *[Path(module.__file__) for module in
                    (head,h,batched,fe,forge,forward,ink,ink_alt,head.perception)]]},
                dataset=dict(name="sklearn digits original order",images_u8_sha256=fe.sha(dataset.images[:n].astype("u1")),
                             first_10_images_u8_sha256=OBS, target_sha256=fe.sha(y.astype("<i8")),events_sha256=fe.sha(events)),
                identity=dict(preset=SIZE,manifest_sha256=PARENT,body_tensors=len(used),
                              body_scalars=sum(m["tensors"][k]["count"] for k in used),
                              tensor_file_sha256=used,excluded=["ink.weight"],generation=1,
                              field_sha256=fe.sha(bank),decoder_sha256=fe.sha(decoder)),
                recurrence=dict(width=cfg.width,layers=cfg.layers,calls=engine.calls,channel_pair_updates=active,
                                padded_pairs=10*engine.calls-active,exact_active_words=4*active,
                                full_trace_sha256=trace.hexdigest(),legacy_ten_trace_sha256=ten.hexdigest(),
                                legacy_ten_trace_equal=True,max_state_abs=max(a["state_abs"] for a in audit),
                                max_hidden_abs=max(a["hidden_abs"] for a in audit),per_layer=audit),
                bridge=dict(latent_sha256=fe.sha(latent),edges_f32_sha256=fe.sha(edges),
                            joint_inputs_f64_sha256=fe.sha(v),joint_inputs_q24_sha256=fe.sha(np.rint(v*Q).astype("<i8")),
                            fp32_reference_inputs_sha256=fe.sha(v32),latent_abs_vs_fp64=float(abs(latent-ref_latent).max()),
                            latent_abs_vs_no_layers=float(abs(latent-decode(init)).max()),
                            changed_q24_components_vs_fp64=int((np.rint(v*Q)!=np.rint(v64*Q)).sum()),
                            changed_q24_components_vs_no_layers=int((np.rint(v*Q)!=np.rint(observe(decode(init))*Q)).sum()),
                            float_head_abs_due_to_q38=float(abs(hybrid_float-full_float).max())),
                q24_native=qs,comparisons=metrics)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--field",type=Path,required=True)
    p.add_argument("--samples",type=int,default=10)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    check(not args.out.exists(), "new output path required")
    with tempfile.TemporaryDirectory(prefix="hia-joint-") as directory:
        result = report(args.root,args.field,args.samples,Path(directory))
    with args.out.open("x") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")
    print(result["q24_native"],result["comparisons"]["fp64_all_host"], flush=True)
