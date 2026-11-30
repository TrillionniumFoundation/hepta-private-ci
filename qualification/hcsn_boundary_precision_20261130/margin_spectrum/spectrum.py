"""Exhaustive finite-alphabet audit of the published HCSN final-wall receiver."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp

HERE = Path(__file__).resolve().parent
CUBE = np.arange(64)
BITS = (CUBE[:, None] >> np.arange(5, -1, -1)) & 1
DEGREE = BITS.sum(axis=1)
H = 1.0 - 2.0 * (DEGREE[CUBE[:, None] & CUBE] % 2)
CORPUS_HASH = "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"


def response(table, reliability, dtype):
    """Use the two three-bit contractions of the native model, for every input/flip."""
    probs = np.where(BITS, (1 + reliability) / 2, (1 - reliability) / 2).astype(dtype)
    def words(p):
        parts = np.where(BITS[:8, -3:][None, :, :], p[:, None, :], 1 - p[:, None, :])
        return np.prod(parts, axis=-1, dtype=dtype)
    left, right = words(probs[:, :3]), words(probs[:, 3:])
    base = ((left @ table.astype(dtype).reshape(8, 8)) * right).sum(axis=1)
    return base[CUBE[:, None] ^ CUBE]


def corpus_counts(part):
    lookup = np.full(256, 26, dtype=np.int64)
    for i in range(26):
        lookup[[65+i, 97+i]] = i
    encoded = lookup[np.frombuffer(part, dtype=np.uint8)]
    vowels = np.isin(encoded, [0, 4, 8, 14, 20])
    history = np.lib.stride_tricks.sliding_window_view(vowels[:-1], 6) @ (1 << np.arange(5, -1, -1))
    return np.bincount(27*history + encoded[6:], minlength=64*27).reshape(64, 27)


def bits_per_label(logits, counts):
    loss = logsumexp(logits.astype(np.float64), axis=1, keepdims=True) - logits
    return float((loss*counts).sum()/(counts.sum()*np.log(2)))


def compile_readout(response_matrix, targets, max_order=6):
    """Walsh diagonalization; the explicit intercept covers the constant mode."""
    gains = H @ response_matrix[0].astype(np.float64)
    spectrum = H.T @ targets / 64
    keep = (DEGREE > 0) & (DEGREE <= max_order) & (np.abs(gains) > 1e-13)
    weight = H[:,keep] @ (spectrum[keep]/gains[keep,None])
    return weight, targets.mean(0), gains


def quantized_deployment(bank, targets, compiler_bank, bits):
    weight, bias, gains = compile_readout(compiler_bank, targets)
    typ = {"f64":np.float64, "f32":np.float32, "f16_store":np.float16}[bits]
    with np.errstate(over="ignore", invalid="ignore"):
        w = weight.astype(typ)
        b = bias.astype(typ)
        if not (np.isfinite(w).all() and np.isfinite(b).all()):
            return None, 0
        acc = np.float64 if bits == "f64" else np.float32
        y = bank.astype(acc) @ w.astype(acc) + b.astype(acc)
    return y, int((abs(gains[1:]) > 1e-13).sum())


def main(data, out):
    raw = data.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CORPUS_HASH:
        raise ValueError("wrong corpus bytes")
    cut = len(raw)*4//5
    train, test = corpus_counts(raw[:cut]), corpus_counts(raw[cut:])
    logs = np.log((train+.5)/(train.sum(1,keepdims=True)+.5*27))
    # Subtract one free softmax offset per row to avoid an unidentifiable common-logit component.
    targets = logs - logs.mean(1, keepdims=True)
    marginal = np.tile(np.log(train.sum(0)+.5),(64,1))
    tables = json.loads((HERE/"tables.json").read_text())
    output = {"train_n":int(train.sum()),"test_n":int(test.sum()),"train_contexts":int((train.sum(1)>0).sum()),
              "test_contexts":int((test.sum(1)>0).sum()),"corpus_sha256":CORPUS_HASH,
              "reference_bpc":bits_per_label(targets,test),"marginal_bpc":bits_per_label(marginal,test),"arms":{}}
    arrays={"train_counts":train, "test_counts":test, "fitted_logits":targets}
    for arm in ("full","off"):
        table = (np.array(tables[arm])-tables["center"])/tables["scale"]
        table32 = (np.array(tables[arm],dtype=np.float32)-np.float32(tables["center"]))/np.float32(tables["scale"])
        for r in (.5,.9):
            tag = f"{arm}_{r:.1f}"
            bank = response(table,r,np.float64)
            original32 = response(table32,r,np.float32)
            expected_gains = (H @ table) * r**DEGREE
            if not np.allclose(bank@H,H*expected_gains,atol=1e-12):
                raise ValueError("Fourier identity failed")
            vals = np.abs(expected_gains[1:])
            sv = np.linalg.svd(bank-bank.mean(),compute_uv=False)
            if not np.allclose(np.sort(vals)[::-1],sv[:63],atol=1e-12):
                raise ValueError("nonconstant singular values disagree")
            row = {"max_gain":float(vals.max()),"min_gain":float(vals.min()),"weakest_mask":int(np.argmin(vals)+1),
                   "condition_nonconstant":float(vals.max()/vals.min()),"degree_test_bpc":[],
                   "energy_by_degree":[float(np.sum(expected_gains[DEGREE==j]**2)/np.sum(vals**2)) for j in range(1,7)],
                   "precision":{}}
            for order in range(7):
                w,b,_=compile_readout(bank,targets,order)
                row["degree_test_bpc"].append(bits_per_label(bank@w+b,test))
            for precision, deployment_bank in (("f64",bank),("f32",original32),
                                                ("f16_store",original32.astype(np.float16))):
                for compiler, design in (("ideal",bank),("matched",deployment_bank)):
                    evals, rank = quantized_deployment(deployment_bank,targets,design,precision)
                    edits,_ = quantized_deployment(deployment_bank,np.eye(64),design,precision)
                    report={"nonconstant_modes_compilable":rank, "finite_corpus_output":evals is not None,
                            "finite_edits":edits is not None}
                    if evals is not None:
                        report.update(held_bpc=bits_per_label(evals,test),max_logit_error=float(abs(evals-targets).max()))
                    if edits is not None:
                        diff=abs(edits-np.eye(64))
                        report.update(max_target_error=float(np.max(np.diag(diff))),
                                      max_old_context_shift=float(diff[~np.eye(64,dtype=bool)].max()),
                                      exact_at_1e_3=int((diff.max(axis=0)<1e-3).sum()))
                    row["precision"][precision+"_"+compiler]=report
            w,b,_=compile_readout(bank,targets)
            arrays[tag+"_weight"]=w
            arrays[tag+"_bias"]=b
            arrays[tag+"_wall"]=bank
            output["arms"][tag]=row
    out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/"coefficients.npz",**arrays)
    (out/"results.json").write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("corpus",type=Path)
    parser.add_argument("--out",type=Path,default=HERE)
    options=parser.parse_args()
    main(options.corpus,options.out)
