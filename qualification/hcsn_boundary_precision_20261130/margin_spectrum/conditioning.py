"""Choose a directly programmable six-input sender from the wall table alone."""
import json
import time

import numpy as np

from spectrum import BITS, CUBE, H, HERE, quantized_deployment, bits_per_label


def kernel(table, low, high, dtype):
    """Contract the finite wall law for every actual context in the native 8×8 order."""
    bits = BITS[:8, -3:].astype(bool)
    x = np.where(BITS, high, low).astype(dtype)
    def words(t):
        return np.prod(np.where(bits[None], t[:,None], 1-t[:,None]),axis=-1,dtype=dtype)
    z = ((words(x[:,:3]) @ table.astype(dtype).reshape(8,8))*words(x[:,3:])).sum(axis=1)
    return z[CUBE[:, None] ^ CUBE]


def find_sender(table):
    rng = np.random.default_rng(33191)
    best = np.inf
    for _ in range(8192):
        low = rng.uniform(.005,.30,6)
        high = rng.uniform(.70,.995,6)
        matrix = kernel(table,low,high,np.float64)
        vals = np.abs((H @ matrix[0])[1:])
        cond = vals.max()/vals.min()
        if cond < best:
            best = cond
            selected = low,high
    return *selected,best


def run():
    tb = json.loads((HERE/"tables.json").read_text())
    source = np.array(tb["full"])
    f64 = (source-tb["center"])/tb["scale"]
    f32 = (source.astype(np.float32)-np.float32(tb["center"]))/np.float32(tb["scale"])
    before=time.perf_counter()
    low,high,condition = find_sender(f64)
    search_s=time.perf_counter()-before
    bank = kernel(f64,low,high,np.float64)
    native = kernel(f32,low,high,np.float32)
    with np.load(HERE/"coefficients.npz",allow_pickle=False) as counts:
        targets=counts["fitted_logits"];test=counts["test_counts"]
    out = dict(low=low.tolist(),high=high.tolist(),nonconstant_condition=condition,
               selection_seconds=search_s,precision={})
    for prec,actual in (("f64",bank),("f32",native),("f16_store",native.astype(np.float16))):
        for schema,design in (("ideal",bank),("matched",actual)):
            edit,rank = quantized_deployment(actual,np.eye(64),design,prec)
            logits,_ = quantized_deployment(actual,targets,design,prec)
            errors=abs(edit-np.eye(64))
            out["precision"][prec+"_"+schema]=dict(rank=rank,
                exact_at_1e_3=int((errors.max(axis=0)<1e-3).sum()),
                max_target_error=float(np.diag(errors).max()),
                max_old_context_shift=float(errors[~np.eye(64,dtype=bool)].max()),
                test_bits_per_category=bits_per_label(logits,test))
    (HERE/"conditioning.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    run()
