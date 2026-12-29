"""Actual released dense models, synthetic events and HIA Q24 recurrences only."""
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
STEM = HERE.parent / "causal_stem_20261229"
sys.path.insert(0, str(STEM))
from stem import Stem, F, Q, check, digest
from native import Native
from program import reference

PINS = {"0.1B":"41a03b8bef369ba16e43e6dad44727caeef4a1c9032c6af6cbe34ba7c789b58c",
        "0.5B":"9608726242d8ed2666b0bb22767d1b50e2ca80a7b7502e21bf3a11715437fb32",
        "1B":"a70b49f54a0c117c788e6109436ec5736b17eccb4a3e4fcd4e16a0aa18c94304"}
CUTS = (1e-2,1e-3,1e-4,1e-6,1e-8)


def load(size):
    f = STEM/"results"/size/"weights.npz"
    check(hashlib.sha256(f.read_bytes()).hexdigest()==PINS[size],"weight version")
    return Stem.load(f)


def spectrum(a):
    s = np.linalg.svd(a.astype("d",copy=False), compute_uv=False)
    u = s*s
    return dict(shape=list(a.shape), rank=[int((s>s[0]*e).sum()) for e in CUTS],
                participation=float(u.sum()**2/(u@u)), largest=float(s[0]), smallest=float(s[-1]),
                sv=s.tolist())


def dyadic(a):
    ratios = [[float(x).as_integer_ratio() for x in row] for row in a]
    scale = max(q for row in ratios for _,q in row)
    return [[p*(scale//q) for p,q in row] for row in ratios],scale


def certify(a):
    # Column-pivoted Gram-Schmidt only proposes a square minor.
    # Then verify ||I - B A_minor||_infinity < 1 using integer arithmetic.
    n,m = a.shape
    v = a.astype("d")
    chosen = []
    for _ in range(n):
        j = int(np.argmax((v*v).sum(0)))
        chosen.append(j)
        col = v[:,j]/np.linalg.norm(v[:,j])
        v -= np.outer(col,col@v)
    x = a[:,chosen].astype("d")
    inv = np.linalg.inv(x)
    mat,u = dyadic(x)
    b,w = dyadic(inv)
    D = u*w
    err = max(sum(abs((D if i==j else 0)-sum(t*mat[k][j] for k,t in enumerate(row)))
                  for j in range(n)) for i,row in enumerate(b))
    check(err<D and len(set(chosen))==n,"singular witness")
    return dict(rank=n,columns=chosen,numerator=str(err),denominator=str(D),residual=float(err/D))


def link(model,op):
    # Sixty-four distinct one-event prefixes, all followed by four zeros.
    x = np.zeros((65,1,32),F)
    x[1:33,0] = np.eye(32,dtype=F)
    x[33:,0] = -x[1:33,0]
    h0,state = model.run(x,native=op)
    a = state[0,0,1:]-state[0,0,:1]
    b = state[0,1,1:]-state[0,1,:1]
    del h0
    keys, _ = model.run(np.zeros((65,4,32),F), state, native=op)
    del state, _
    out = model.predict(keys)
    y = out.astype("d").reshape(65,-1)
    y = y[1:]-y[:1]
    # Require that subtracting the zero-prefix output did not round any digit.
    raw,den = dyadic(out.reshape(65,-1))
    delta,unit = dyadic(y)
    check(all((a-b)*unit==c*den for row,diff in zip(raw[1:],delta,strict=True)
              for a,b,c in zip(row,raw[0],diff,strict=True)), "exact centering")
    # Compare with the exact four-channel recurrence on the same prefixes.
    z = reference(np.pad(x,((0,0),(0,4),(0,0))))[:,1:].reshape(65,-1)
    z = z[1:]-z[:1]
    diff = np.max(abs(y[:,None]-y[None,:]),axis=-1)
    # Include the all-zero prefix, too.
    separation = min(float(np.triu(diff,1)[np.triu_indices(64,1)].min()),
                     float(abs(y).max(1).min()))
    check(separation>0,"distinct futures")
    return dict(first_layer_b=certify(a),first_layer_a=certify(b),
                future_minor=certify(y),future=spectrum(y),future_digest=digest(out),
                nonlinear_even_peak=float(abs((y[:32]+y[32:])/2).max()),
                no_memory_reference_peak=float(abs(y[4:32]).max()),
                min_future_separation=separation,
                min_rank4_frobenius_error=float(np.linalg.norm(np.linalg.svd(y,compute_uv=False)[4:])),
                reference=spectrum(z))


class Changed(Stem):
    """Only a private copy of the instantiated model is intervened upon."""
    def matrix(self,layer,site):
        if site in self.drop:
            return np.zeros((self.d,self.d),dtype=F)
        m = super().matrix(layer,site)
        if self.direction is not None and layer == self.layers-1 and site==3:
            m[:,0] += self.direction
        return m


def intervene(m,op):
    x = np.zeros((9,3,32),F)
    x[1:5,0,:4] = np.eye(4,dtype=F)
    x[5:,0,4:8] = -np.eye(4,dtype=F)
    x[1:,1] = (((np.arange(8*32).reshape(8,32)*37+11)%101)/50.-1).astype(F)
    x[1:,2] = np.roll(-x[1:,1],7,axis=1)
    keys,state = m.run(x,native=op)
    y = m.predict(keys).astype("d")
    h = m.head[:,:-1].astype("d")
    u = np.linalg.qr(h.T,mode="reduced")[0]
    null = np.eye(1,m.d)[0]-u@u[0]
    see = h[4]/np.linalg.norm(h[4])
    null /= np.linalg.norm(null)
    changed = {}
    def trial(name,drop=(),direction=None,book=None):
        alt = Changed(m.preset,m.gain,dict(book=m.book if book is None else book,head=m.head))
        alt.drop,alt.direction = drop,direction
        k,s = alt.run(x,native=op)
        a = alt.predict(k).astype("d")
        t = abs(a-y)
        row = dict(changed_states=int(np.count_nonzero(s!=state)),peak_state_ticks=int(abs(s-state).max()),
                   peak_key=float(abs(k-keys).max()), peak_head=float(t.max()),
                   rms_head=float(np.sqrt((t*t).mean())),per_head=t.max((0,1,3)).tolist(),
                   changed_basis_entries=int(np.count_nonzero(alt.C!=m.C)))
        if direction is not None:
            v = (alt.matrix(m.layers-1,3)[:,0].astype("d")-m.matrix(m.layers-1,3)[:,0])
            row.update(realized_norm=float(np.linalg.norm(v)),head_direction_norm=float(np.linalg.norm(h@v)))
            check(row["changed_states"]==0,"last mixer changed recurrence")
        changed[name] = row
    trial("drive",drop=(0,))
    trial("clock",drop=(1,))
    trial("gate",drop=(2,))
    trial("clock_gate",drop=(1,2))
    trial("visible",direction=(.25*see).astype(F))
    trial("null",direction=(.25*null).astype(F))
    book = m.book.copy()
    book[m.d] += F(1/64)
    trial("shared_slot_d",book=book)
    check(changed["null"]["peak_key"]>0 and
          changed["visible"]["peak_head"]>changed["null"]["peak_head"],"contrast")
    check(all(changed[n]["peak_head"]>0 for n in ("drive","clock","gate","clock_gate")),"global effect")
    return changed


def run(size,op):
    m = load(size)
    d = m.d
    manifest = json.loads((STEM/"results"/size/"manifest.json").read_bytes())
    check(m.materialize() == manifest,"expanded model")
    used = np.bincount(((2*np.arange(d,dtype=np.int32)[:,None]+1)*
                        np.arange(1,d,dtype=np.int32)%(4*d)).ravel(),minlength=4*d)
    dead = np.flatnonzero(used==0).tolist()
    check(dead == ([] if d==2560 else [0,d,2*d,3*d]),"basis coverage")
    check(m.head.shape==(28,d+1),"head shape")
    head = m.head[:,:-1].astype("d")
    out = dict(size=size,width=d,layers=m.layers,total_weights=manifest["weights"],
               state_words=2*m.layers*d,expanded_sha256=manifest["sha256"],source_sha256=PINS[size],
               shared=dict(dead=dead,active_book=4*d+1-len(dead),book_d_in_basis=int(used[d]),
                           book_d_across_blocks=int(used[d])*4*m.layers,
                           book_dc_across_blocks=d*4*m.layers),
               head=spectrum(head),head_minor=certify(head),input=spectrum(m.input),
               pred_redundancy_norm=float(np.linalg.norm(head[8:12]-.45*head[4:8])),
               finite=link(m,op),interventions=intervene(m,op))
    return out


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        op = Native(tmp)
        records = []
        for size in PINS:
            records.append(run(size,op))
            print("verified",size,file=sys.stderr,flush=True)
    print(json.dumps(dict(results=records,native=op.report,cuts=CUTS),indent=2,sort_keys=True,allow_nan=False))
